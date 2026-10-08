import json, os, time, unicodedata
from collections import Counter
from pathlib import Path
from dotenv import load_dotenv
load_dotenv()  # must run before `utils` is imported: it reads GENAI_API_KEY at import time
from utils import _get, _post, _delete, _post_multipart, _check_key

# NOTE: this module used to manage the legacy Google "Semantic Retriever"
# corpora/documents/chunks API. Google removed the documents.list and
# corpora:query RPCs that every question submission depended on (confirmed via
# live API calls -- see .planning/debug/resolved/question-submit-crash.md).
# This module now manages a Gemini API "File Search Store" instead: the
# supported managed-RAG replacement (introduced ~late 2025).

FS_BASE = "https://generativelanguage.googleapis.com/v1beta"
FS_UPLOAD_BASE = "https://generativelanguage.googleapis.com/upload/v1beta"

STORE_DISPLAY_NAME = "Kommunal-o-mat Dortmund 2025"
CITY = "Dortmund"
YEAR = "2025"

OPERATION_POLL_INTERVAL_SECONDS = 2
OPERATION_POLL_TIMEOUT_SECONDS = 120


def _nfc(s: str) -> str:
    return unicodedata.normalize("NFC", s or "").strip()


# ---- File Search Store management ----------------------------------------

def stores_list(page_size=20):  # API rejects page_size > 20 for fileSearchStores
    out, token = [], None
    while True:
        params = {"pageSize": page_size}
        if token:
            params["pageToken"] = token
        data = _get(f"{FS_BASE}/fileSearchStores", params).json()
        out.extend(data.get("fileSearchStores", []))
        token = data.get("nextPageToken")
        if not token:
            break
    return out


def store_get(store_name):
    return _get(f"{FS_BASE}/{store_name}").json()


def store_delete(store_name, force=True):
    _delete(f"{FS_BASE}/{store_name}", params={"force": str(force).lower()})


def store_create(display_name):
    r = _post(f"{FS_BASE}/fileSearchStores", {"displayName": display_name})
    if r.status_code == 409:  # already exists
        for s in stores_list():
            if s.get("displayName") == display_name:
                return s["name"]
        raise RuntimeError("File search store exists but not found via list()")
    return r.json()["name"]


def ensure_store(display_name=STORE_DISPLAY_NAME):
    """Idempotent: reuse an existing store with this displayName, or create one.
    Mirrors the old corpora_create()'s create-or-find-by-displayName pattern.

    displayName is NOT unique (a leftover store from the old corpus shares it), so an
    explicitly configured FILE_SEARCH_STORE_NAME always wins over the name lookup."""
    configured = os.getenv("FILE_SEARCH_STORE_NAME")
    if configured:
        return store_get(configured)["name"]  # raises if it does not exist
    for s in stores_list():
        if s.get("displayName") == display_name:
            return s["name"]
    return store_create(display_name)


# ---- Document management ---------------------------------------------------

def _poll_operation(op_name, interval=OPERATION_POLL_INTERVAL_SECONDS, timeout=OPERATION_POLL_TIMEOUT_SECONDS):
    """Poll a long-running uploadToFileSearchStore operation until it carries a
    'response' or 'error'. In practice small files return an already-completed
    operation synchronously (observed live), so this is a safety net for
    larger/slower imports, not the common path."""
    deadline = time.monotonic() + timeout
    while True:
        op = _get(f"{FS_BASE}/{op_name}").json()
        if "response" in op or "error" in op or op.get("done"):
            return op
        if time.monotonic() > deadline:
            raise TimeoutError(f"Timed out waiting for upload operation {op_name}")
        time.sleep(interval)


def _wait_for_document_active(document_name, interval=OPERATION_POLL_INTERVAL_SECONDS, timeout=OPERATION_POLL_TIMEOUT_SECONDS):
    """Poll the Document resource itself until its `state` leaves the
    pending/processing phase. IMPORTANT: a successful uploadToFileSearchStore
    operation only confirms the raw bytes were received -- embedding/indexing
    happens afterwards and can fail (state == a *_FAILED value) with ZERO error
    detail surfaced anywhere in the API (confirmed live: 3/3 smoke-test uploads
    returned a successful operation but ended up in "state": "STATE_FAILED").
    Treating the upload as done without checking this would silently produce an
    empty, un-searchable store."""
    deadline = time.monotonic() + timeout
    last_state = None
    while True:
        doc = _get(f"{FS_BASE}/{document_name}").json()
        last_state = doc.get("state", "")
        if last_state in ("ACTIVE", "STATE_ACTIVE"):  # API returns the STATE_ prefixed enum
            return doc
        if "FAILED" in last_state:
            raise RuntimeError(
                f"Document processing failed (state={last_state}) for {document_name}. "
                "The API does not expose a reason; check embedContent/generateContent "
                "billing status (this failed with prepay-credit exhaustion during "
                "investigation -- see debug session evidence)."
            )
        if time.monotonic() > deadline:
            raise TimeoutError(f"Timed out waiting for document to become ACTIVE: {document_name} (last state={last_state})")
        time.sleep(interval)


def document_upload(store_name, file_path: Path, display_name, custom_metadata=None, mime_type="text/plain"):
    """Upload a single file into a File Search Store as its own Document.

    The upload endpoint requires EXACTLY 2 multipart parts (confirmed live):
    one JSON 'metadata' part (displayName/mimeType/customMetadata) and one
    'file' part with the raw bytes. Sending each field as its own separate
    multipart part (as e.g. curl -F per field would) is REJECTED with
    "Payload parts count different from expected 2".
    """
    metadata = {"displayName": display_name, "mimeType": mime_type}
    if custom_metadata:
        metadata["customMetadata"] = custom_metadata
    files = {
        "metadata": (None, json.dumps(metadata), "application/json"),
        "file": (file_path.name, file_path.read_bytes(), mime_type),
    }
    op = _post_multipart(f"{FS_UPLOAD_BASE}/{store_name}:uploadToFileSearchStore", files).json()
    if "response" not in op and "error" not in op:
        op = _poll_operation(op["name"])
    if "error" in op:
        raise RuntimeError(f"Upload failed for {display_name}: {op['error']}")
    document_name = op["response"]["documentName"]
    _wait_for_document_active(document_name)
    return document_name


def documents_list(store_name, page_size=20):
    """Admin/inspection use only (e.g. build_lokalomat_corpus reporting) -- NOT
    called on the question-answer hot path any more. retrieval.py's
    file_search_query() scopes results to a party via metadataFilter directly,
    so no per-party document lookup is needed at request time."""
    out, token = [], None
    while True:
        params = {"pageSize": page_size}
        if token:
            params["pageToken"] = token
        data = _get(f"{FS_BASE}/{store_name}/documents", params).json()
        out.extend(data.get("documents", []))
        token = data.get("nextPageToken")
        if not token:
            break
    return out


def document_delete(document_name, force=True):
    _delete(f"{FS_BASE}/{document_name}", params={"force": str(force).lower()})


# ---- One-time (re-)indexing -------------------------------------------------

def _party_from_folder(folder_name: str) -> str:
    party = _nfc(folder_name)
    return "Die Partei" if party == "Die PARTEI" else party


def _section_from_filename(file_stem: str) -> str:
    # Section files look like "1.1_Wirtschaftliche Entwicklung...txt" -- the
    # part after the first underscore is the human-readable section title.
    _, _, title = file_stem.partition("_")
    return _nfc(title or file_stem)


def build_lokalomat_corpus(data_dir):
    """Upload every data/sections_txt/{party}/{section}.txt file as its own File
    Search Document into a single shared store, tagged with `party` via
    customMetadata (used server-side for the query-time metadataFilter).

    IMPORTANT: customMetadata does NOT round-trip into the query-time
    groundingChunks response (confirmed against the documented
    GroundingChunk.RetrievedContext fields: document/ragChunk/text/title/uri --
    no metadata field), so the section title is instead encoded into
    displayName as "{party}::{section}" and recovered from
    retrievedContext.title at query time (see retrieval.py).
    """
    _check_key()
    store_name = ensure_store(STORE_DISPLAY_NAME)
    print("Using file search store:", store_name)

    sections_dir = Path(data_dir) / "sections_txt"
    if not sections_dir.is_dir():
        raise RuntimeError(f"Expected section files under {sections_dir}, not found")

    # Resumable: skip sections already present in the store (safe to re-run after a
    # partial/aborted run without creating duplicate documents).
    # displayName is NOT unique: sub-sections ("1_", "1.1_", "1.2_<same title>") share one.
    # Count per name and skip only as many files as the store already holds.
    existing = Counter(d.get("displayName") for d in documents_list(store_name))
    print(f"Store already contains {sum(existing.values())} documents; those will be skipped.")

    uploaded, skipped, failed = 0, 0, []
    for party_dir in sorted(p for p in sections_dir.iterdir() if p.is_dir()):
        party = _party_from_folder(party_dir.name)
        for txt_file in sorted(party_dir.glob("*.txt")):
            section = _section_from_filename(txt_file.stem)
            display_name = f"{party}::{section}"
            if existing[display_name] > 0:
                existing[display_name] -= 1
                skipped += 1
                continue
            try:
                doc_name = document_upload(
                    store_name,
                    txt_file,
                    display_name=display_name,
                    custom_metadata=[
                        {"key": "party", "stringValue": party},
                        {"key": "city", "stringValue": CITY},
                        {"key": "year", "stringValue": YEAR},
                    ],
                )
                uploaded += 1
                print(f"  uploaded ({uploaded}): {display_name} -> {doc_name}")
            except Exception as e:
                failed.append((display_name, str(e)))
                print(f"  FAILED: {display_name}: {e}")

    print(f"Done. Uploaded {uploaded} documents, skipped {skipped} already present, {len(failed)} failed.")
    if failed:
        print("Failed documents:")
        for name, err in failed:
            print(f"  - {name}: {err}")
    return store_name


if __name__ == "__main__":
    # One-time (re-)indexing entrypoint. Usage:
    #   python corpus.py [path-to-data-dir]   (defaults to ./data next to this file)
    #
    # Then set FILE_SEARCH_STORE_NAME on the Cloud Run service to the printed
    # store name, e.g.:
    #   gcloud run services update kommunal-o-mat --region=europe-west3 \
    #     --project=kommunal-o-mat-production \
    #     --set-env-vars=FILE_SEARCH_STORE_NAME=<printed store name>
    import sys
    from dotenv import load_dotenv
    load_dotenv()

    data_dir_arg = sys.argv[1] if len(sys.argv) > 1 else str(Path(__file__).parent / "data")
    result_store_name = build_lokalomat_corpus(data_dir_arg)
    print("\nFILE_SEARCH_STORE_NAME =", result_store_name)
