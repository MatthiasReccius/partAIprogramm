---
status: resolved
trigger: "at the moment, the interface loads but when a question is submitted, the tool crashes, probably when communicating with the google backend. how can I fix this?"
created: 2026-09-10T14:22:24Z
updated: 2026-10-08T00:00:00Z
---

## Current Focus
<!-- OVERWRITE on each update - reflects NOW -->

reasoning_checkpoint:
  hypothesis: "Google removed/deprecated the `documents` and `:query` sub-resource RPCs of the legacy Semantic Retriever 'corpora' API that retrieval.py/corpus.py depend on for every question submission. The `corpora/{id}` resource itself still exists and answers plain GET/LIST, but `corpora/{id}/documents` and `corpora/{id}:query` now 404 for everyone (external API-side deprecation), not because of a local config/URL bug."
  confirming_evidence:
    - "Live GET https://generativelanguage.googleapis.com/v1beta/corpora/kommunal-o-mat-do-2025 (using the actual deployed Secret-Manager-backed API key) -> 200 OK with real corpus metadata (displayName 'Kommunal-o-mat Dortmund 2025', createTime 2025-09-10T13:09:30Z)."
    - "Live GET the EXACT failing URL from the crash, corpora/kommunal-o-mat-do-2025/documents?pageSize=20, with the same real key -> reproduced 404 with empty body."
    - "Live POST corpora/kommunal-o-mat-do-2025:query with the same real key -> 404 {\"error\":{\"code\":404,\"message\":\"Method not found.\",\"status\":\"NOT_FOUND\"}} — a route-not-registered signal, not a resource-not-found signal."
    - "gcloud run services describe confirms deployed CORPUS_NAME=kommunal-o-mat-do-2025 (bare ID) exactly matches the corpus that DOES exist — ruling out stale/wrong config as the cause."
    - "Web search confirms Google's legacy Semantic Retriever API (corpora/documents/chunks/query) has been superseded by the new Gemini API 'File Search' tool (introduced ~late 2025) — consistent with the RPCs being removed while the base corpora resource still answers."
  falsification_test: "If documents.list/:query worked for ANY other corpus/API key (proving it's project- or key-scoped, not a global deprecation), this hypothesis would be wrong. Not tested — only one corpus/key available — flagged as a blind spot below."
  fix_rationale: "N/A yet — see Resolution. This is not a local code defect; there is no 'minimal code change' that restores a server-side-removed API. Fix requires migrating retrieval.py/corpus.py to a replacement API (e.g. Gemini File Search) or an alternative retrieval mechanism, which is an architecture decision, not a bug patch."
  blind_spots: "Did not test the deprecation against a second/fresh API key or project to fully rule out a project-specific access-tier issue (e.g. a newly-created key lacking some legacy grandfathered scope). Did not check whether Google's docs have an explicit dated sunset announcement for this exact RPC (search was inconclusive on exact date)."
  candidate_causes:
    - "code: none found — corpus.py URL construction and serve/main.py CORPUS_NAME wiring both verified correct against the real deployed corpus name"
    - "environment/external: Google-side deprecation/removal of the Semantic Retriever documents/query RPCs (confirmed via direct live API calls with the real deployed key)"
  and_gate: "no — single external cause (API removal) fully explains 100%-reproducible failure on every question; no second contributing condition needed"

fix_reasoning_checkpoint:
  hypothesis: "The 500 crash is caused entirely by app code depending on Semantic Retriever RPCs (documents.list, corpora:query) that Google has removed server-side; migrating corpus.py/retrieval.py to the Gemini API File Search Store (create store -> upload one Document per section file with party customMetadata -> query via generateContent's file_search tool with a metadataFilter) replaces the missing functionality 1:1 at the API boundary while preserving the exact Party-Answer/Quote object shapes every downstream consumer (build_party_answer_from_hits, serve/main.py, the Jinja template) already expects, so no downstream code needs to change."
  confirming_evidence:
    - "Live smoke test against the real production API key: fileSearchStores create -> 200 OK; multipart document upload (2-part shape) -> accepted; GET on the store/document resources returns well-formed camelCase JSON matching the fields used in the rewrite (name, displayName, customMetadata, state)."
    - "Live schema-validation test: sending an unrecognized tool field (totallyBogusToolField) returns HTTP 400 'Unknown name ... Cannot find field' — proves the API validates request shape before the billing gate. Both fileSearch/fileSearchStoreNames/metadataFilter (camelCase) and file_search/file_search_store_names/metadata_filter (snake_case) passed that same validation (reached the 429 billing gate, not a 400), confirming the tool-config field names used in retrieval.py's file_search_query() are schema-valid."
    - "GroundingChunk.RetrievedContext's documented fields (document/ragChunk/text/title/uri — no metadata field) directly justify encoding party+section into displayName (title) rather than relying on customMetadata round-tripping into query results, which was cross-checked against community/API-reference sources before writing retrieval.py's title-parsing logic."
  falsification_test: "Once billing is resolved and a real end-to-end question is submitted: if the results page still 500s, or renders but with wrong/garbled section titles, or an empty 'no_info' response for a party known to have relevant program text, this hypothesis (or an implementation detail of it) is wrong and needs revision — NOT YET TESTED, this is exactly what remains blocked."
  fix_rationale: "Addresses the root cause directly (removed RPCs) rather than a symptom — there is no code-only patch for a server-side-removed endpoint; the only real fix is switching to the API Google now offers for this purpose. Preserves architecture/shapes elsewhere to keep the change minimal and reviewable."
  blind_spots: "groundingChunks/groundingSupports response SHAPE (field names, whether title reliably equals the uploaded displayName, whether every retrieved chunk gets a groundingSupports entry or only ones the model happens to cite in its 1-token throwaway generation) is UNVERIFIED — could not be live-tested because every generateContent call currently 429s on billing exhaustion. This is the single biggest risk in the migration and can only be resolved by the pending end-to-end verify step once billing is fixed. Also unverified: whether the minimal 16-token 'OK' generation reliably still populates full grounding metadata for all retrieved chunks (vs. only chunks the short output happens to reference) — if not, k/relevance behavior may need tuning (e.g. raising maxOutputTokens) after real testing."
  candidate_causes:
    - "code: app depended on removed Semantic Retriever RPCs (the original, already-confirmed root cause) — fixed by this migration"
    - "environment/external: Gemini API prepay billing credits depleted for the project (NEW, independent finding — blocks verification of the above fix, not the original crash's cause)"
  and_gate: "no for the original crash (single cause, already confirmed above) — but yes in the sense that BOTH the code migration AND the billing top-up must be true simultaneously before the app can serve a single successful question again; tracked separately in next_action rather than conflated into one root_cause since they have different owners (agent vs. user) and different evidence trails"

hypothesis: CONFIRMED — external Google API deprecation (see reasoning_checkpoint above), not an app code bug. A SECOND, independent blocker was found while preparing the fix: the project's Gemini API prepay billing credits are depleted (429 RESOURCE_EXHAUSTED on every embedContent/generateContent call) — this does not explain the original crash (the 404 fully does) but WILL block indexing and verification of the File Search fix until resolved by the user.
test: n/a — confirmed via direct live calls to the production Generative Language API using the actual deployed credentials.
expecting: n/a
next_action: |
  RESOLVED 2026-10-08 -- fix deployed (Cloud Run revision kommunal-o-mat-00059-gqq,
  100% traffic) and verified live with a 7-party question (HTTP 200, all parties with
  hits, summaries + quotes with section titles). Session archived to resolved/.
  Everything below is history.

  STATUS 2026-10-08 (supersedes the BLOCKED section below, kept for history):
  - Billing is RESOLVED: live generateContent with models/gemini-3.8-flash -> HTTP 200.
  - NEW finding: models/gemini-2.5-flash returns 404 "no longer available to new
    users" for a freshly created API key. GEN_MODEL (local .env and, very likely,
    the Cloud Run env var) must be switched to models/gemini-3.8-flash.
  - Re-indexing DONE: fileSearchStores/kommunalomat-dortmund-2025-gmfyqivie803 holds
    467 documents (= 467 files in data/sections_txt), 0 failed. Note: only 336 of
    the 467 displayNames are unique (sub-sections 1_/1.1_/1.2_ share a title); the
    resumable skip logic therefore counts per name (Counter).
  - Local end-to-end VERIFIED 2026-10-08: POST / with SPD/CDU/Grüne/Linke -> HTTP 200,
    summaries + quotes + correct section titles ("SPD::Fahrradfahren leicht gemacht").
  - Second code defect found and fixed in retrieval.py: the "answer only 'OK'" system
    instruction + maxOutputTokens 16 made File Search return 0 groundingChunks (Google
    only returns passages the generated answer CITES; and the model's thinking tokens
    exhausted the limit -> finishReason MAX_TOKENS). Now: no instruction,
    maxOutputTokens 1024, thinkingConfig.thinkingBudget 0 (thinkingLevel "minimal" is
    rejected with 400). Verified live for all 7 parties incl. "Die Partei".
  - REMAINING: (1) set Cloud Run env FILE_SEARCH_STORE_NAME and
    GEN_MODEL=models/gemini-3.8-flash; (2) deploy; (3) smoke test the live URL;
    (4) user confirms -> archive_session.
  - Open question: rag.py summarize_from_quotes also calls generateContent with a
    thinking model; summaries rendered fine locally, but token limits there were not
    reviewed.
  - Housekeeping: a leftover store fileSearchStores/kommunal-o-mat-do-2025 (same
    displayName, pendingDocumentsCount 7) exists from the old corpus; not touched.
  - Local run note: requirements.txt pins have no wheels for Python 3.14 (pydantic-core,
    httptools, pyyaml, watchfiles); a venv with unpinned requests, python-dotenv,
    fastapi, uvicorn, jinja2, python-multipart was used instead.

  Original status (2026-09-10): Code migration is COMPLETE (corpus.py, retrieval.py, utils.py, serve/main.py,
  boot.py all rewritten/updated — see Resolution.files_changed). A production
  File Search Store was created: fileSearchStores/kommunalomat-dortmund-2025-gmfyqivie803
  (displayName "Kommunal-o-mat Dortmund 2025", currently EMPTY — no documents
  ingested yet, blocked on billing, see below).

  BLOCKED — human action required before verification can proceed:
  The Gemini API prepay billing credits for project kommunal-o-mat-production are
  depleted (429 RESOURCE_EXHAUSTED on every embedContent/generateContent call —
  confirmed live, Evidence 2026-09-10T16:47:00Z). This blocks:
    (a) build_lokalomat_corpus's document ingestion (every doc embeds -> fails
        with state=STATE_FAILED, exactly as reproduced in the smoke test), AND
    (b) every question-answer request once ingestion succeeds (retrieval AND
        rag.py's existing summarize_from_quotes both call generateContent).
  This is independent of the retrieval-API migration itself — it is not
  something code can fix. User must top up/resolve billing at
  https://ai.studio/projects (or move the project off "prepay" to standard
  Cloud-Billing-metered pay-as-you-go) before the fix can be verified end-to-end.

  Once the user confirms billing is resolved, resume here:
  1. Run: python corpus.py   (indexes all of data/sections_txt/ into the
     already-created store above; ~467 files/documents; prints
     "FILE_SEARCH_STORE_NAME = fileSearchStores/kommunalomat-dortmund-2025-gmfyqivie803"
     on success — confirm no per-file failures in the printed summary).
  2. Set the Cloud Run env var: gcloud run services update kommunal-o-mat
     --region=europe-west3 --project=kommunal-o-mat-production
     --set-env-vars=FILE_SEARCH_STORE_NAME=fileSearchStores/kommunalomat-dortmund-2025-gmfyqivie803
     (also remove the now-unused CORPUS_NAME env var if desired — not required
     for correctness since it's no longer read anywhere).
  3. Deploy the updated code (gcloud run deploy, per existing deploy process —
     not run by the agent in this session).
  4. Verify: submit a real question through the live form for 2-3 different
     parties and confirm a results page renders with summaries + quotes
     (with correct section titles) instead of a 500.
  5. Only after user confirms the above -> archive_session (move debug file to
     resolved/, append knowledge-base.md entry, commit).


## Symptoms
<!-- Written during gathering, then IMMUTABLE -->

expected: Submitting the form renders a results page with each selected party's answer (summary, quotes, logo).
actual: Hard crash / 500 error page every time a question is submitted, for every question and every party selection (100% reproducible).
errors: |
  requests.exceptions.HTTPError: 404 Client Error: Not Found for url: https://generativelanguage.googleapis.com/v1beta/corpora/kommunal-o-mat-do-2025/documents?pageSize=20
  Traceback (Cloud Run / Google buildpack layers):
    requests.models.raise_for_status (requests/models.py:1026)
    utils._get (/workspace/utils.py:41)
    corpus.documents_list (/workspace/corpus.py:37)
    retrieval.map_party_to_doc (/workspace/retrieval.py:19)
    retrieval.retrieve_party_hits (/workspace/retrieval.py:25)
    retrieval.answer_per_party_strict (/workspace/retrieval.py:117)
    serve.main.submit_question (/workspace/serve/main.py:58)
    ... (anyio/starlette/fastapi/uvicorn ASGI stack) ...
reproduction: Load the form, select any party/parties, submit any question (5-200 chars) — fails every time.
started: Worked before; broke recently (exact change that broke it not yet known to user).

## Eliminated
<!-- APPEND only - prevents re-investigating -->

## Evidence
<!-- APPEND only - facts discovered -->

- timestamp: 2026-09-10T14:22:24Z
  checked: User-provided stack trace and codebase map (.planning/codebase/ARCHITECTURE.md)
  found: 404 originates from corpus.documents_list -> utils._get against https://generativelanguage.googleapis.com/v1beta/corpora/kommunal-o-mat-do-2025/documents. This is the Semantic Retrieval "Corpora" API surface, called on EVERY question submission via retrieval.map_party_to_doc (not just the one-time corpus-setup path in corpus.py's build_lokalomat_corpus). ARCHITECTURE.md separately notes corpus.py references several undefined module-level constants (BASE, BATCH_SIZE, CORPUS_ID, CITY, YEAR, HEADERS) that were previously believed to only affect the (rarely invoked) corpus-setup flow — but documents_list is now confirmed to be on the hot request path, so if any of those undefined-constant issues touch documents_list/_get, they're live-crash candidates too, not just dead code.
  implication: The crash is NOT a code bug in the request-handling logic (LOGO_SLUG ordering, error-field-not-rendered) flagged earlier — those are real but secondary issues. The primary crash is an HTTP-layer 404 against the Google Semantic Retrieval corpora endpoint itself, meaning either (a) the corpus "kommunal-o-mat-do-2025" doesn't exist under the configured project/API key, (b) the configured corpus name/ID env var is wrong or was rotated, or (c) the Semantic Retrieval API / corpora feature has been deprecated or changed shape by Google since this last worked.

- timestamp: 2026-09-10T15:05:00Z
  checked: git history of corpus.py (git log -p) across all commits touching documents_list's URL construction
  found: Commit 461cf2d ("Funktionierender gcloud deploy", the most recent app-code commit) changed `url = f"{BASE_API}/{corpus_name}/documents"` to `url = f"{BASE_API}/corpora/{corpus_name}/documents"` (added a literal "corpora/" segment). Same commit also changed serve/main.py's `CORPUS_NAME = os.environ["CORPUS_NAME"]` (fail-fast KeyError if unset) to `os.getenv("CORPUS_NAME")` (silently None if unset), and untracked .env from git.
  implication: Initially looked like a plausible URL-construction bug (e.g. double "corpora/" prefix if CORPUS_NAME already held the full resource path) or a silently-None CORPUS_NAME. Needed to check actual deployed env var value to disambiguate — see next entries.

- timestamp: 2026-09-10T15:10:00Z
  checked: "gcloud run services describe kommunal-o-mat --project=kommunal-o-mat-production --region=europe-west3 (env vars extracted via JSON, secret values excluded from output)"
  found: "Deployed Cloud Run service env vars are GEN_MODEL=models/gemini-2.5-flash, CORPUS_NAME=kommunal-o-mat-do-2025 (bare ID, no 'corpora/' prefix), GENAI_API_KEY=<Secret Manager reference, not read as plaintext>. This bare ID + current code's literal 'corpora/' prefix reconstructs exactly the single-'corpora/'-prefix URL seen in the original crash trace."
  implication: Ruled out URL-construction bug (no double prefix) and ruled out unset/None CORPUS_NAME (env var is present and correct, matches the corpus name in the crash trace verbatim). The app's request to Google is well-formed and targets the right corpus name.

- timestamp: 2026-09-10T15:15:00Z
  checked: "Live calls to the real generativelanguage.googleapis.com API using the actual deployed API key (fetched from Secret Manager into a shell variable, never echoed/logged)"
  found: |
    GET /v1beta/corpora/kommunal-o-mat-do-2025            -> 200 OK, {"name":"corpora/kommunal-o-mat-do-2025","displayName":"Kommunal-o-mat Dortmund 2025","createTime":"2025-09-10T13:09:30Z", ...}
    GET /v1beta/corpora?pageSize=20                        -> 200 OK, lists exactly this one corpus
    GET /v1beta/corpora/kommunal-o-mat-do-2025/documents?pageSize=20  (EXACT failing URL from the crash) -> 404, empty body — reproduced the crash directly against the live API
    POST /v1beta/corpora/kommunal-o-mat-do-2025:query      -> 404 {"error":{"code":404,"message":"Method not found.","status":"NOT_FOUND"}}
    GET /v1/corpora (non-beta API version)                 -> 404
  implication: The corpus resource itself is alive and correctly named/owned by this API key/project — ruling out "corpus deleted/wrong project" entirely. But the specific RPCs the app's hot path depends on (documents.list, corpora.query) both 404, with :query returning an explicit "Method not found" (a route-not-registered signal, distinct from "resource not found"). This is a server-side API surface removal, not an app misconfiguration.

- timestamp: 2026-09-10T15:20:00Z
  checked: Web search for Google Semantic Retriever / corpora API deprecation status and replacement
  found: Google's legacy "Semantic Retriever" API (the corpora/documents/chunks/:query surface this app's corpus.py and retrieval.py are built on) has been superseded by the new Gemini API "File Search" tool, introduced around late 2025, as the supported managed-RAG replacement.
  implication: Corroborates the direct API evidence — this is a known, external, Google-driven API surface deprecation affecting all users of the old Semantic Retriever corpora/documents/query endpoints, not a project-specific or app-specific bug.

- timestamp: 2026-09-10T15:22:00Z
  checked: "Local checkout for source data used by corpus.py's build_lokalomat_corpus(jsonl_file) (searched for *.jsonl and a data/ directory referenced in .gitignore)"
  found: No JSONL files present; `data` is listed in .gitignore and does not currently exist on disk in this checkout.
  implication: The original party-program source text used to build the corpus is not available locally — any migration to a replacement retrieval API (e.g. File Search) would need that source data resupplied/relocated before re-indexing could happen. This affects fix scope/sequencing, not the root cause diagnosis.

- timestamp: 2026-09-10T15:30:00Z
  checked: User decision checkpoint (options A/B/C presented for the migration path, plus whether original source data is available)
  found: |
    DATA_START
    User selected option A — migrate to Gemini API File Search. User confirmed they
    have the original party-program source text (JSONL/PDFs/text) used to build the
    corpus.
    DATA_END
  implication: Proceed with the File Search migration (not self-hosted retrieval, not a stop-gap-only fix). Source data recovery is a prerequisite step but is confirmed available from the user, not a blocker requiring further checkpoint.

- timestamp: 2026-09-10T16:35:00Z
  checked: "Local checkout re-scanned for source data (resume directive flagged data/ now exists, absent at last check)"
  found: "data/ now exists at repo root with full_pdf/ (14 whole-program PDFs/docx, one per party), logos/ (8 files), and sections_txt/{AfD,CDU,Die Partei,FDP,Grüne,Linke,SPD}/ (7 folders matching ALL_PARTIES in serve/main.py exactly, one .txt file per program section per party, e.g. '1.1_Wirtschaftliche Entwicklung...txt', 467 files total across all parties). Filenames encode a section number prefix + underscore + section title, matching the old 'section' metadata field used in the deprecated corpus."
  implication: "Confirmed usable, well-structured source data — no ambiguity in party mapping (folder name = party, already matches ALL_PARTIES/retrieval.py's 'Die PARTEI'->'Die Partei' normalization). sections_txt/ is the natural re-indexing unit: one File Search Document per section .txt file, tagged with party (+ section derived from filename) metadata. No new checkpoint needed for this step."

- timestamp: 2026-09-10T16:40:00Z
  checked: "Web research (WebSearch) on the current Gemini API 'File Search' tool: store creation (POST /v1beta/fileSearchStores), document upload (multipart POST to /upload/v1beta/fileSearchStores/{store}:uploadToFileSearchStore), and query-time usage (generateContent with tools:[{file_search:{file_search_store_names:[...], metadata_filter:'party = \"X\"'}}]), since this API postdates training data and shape could not be assumed"
  found: "Confirmed camelCase REST field names via live smoke test (see next entries), multipart upload requires EXACTLY 2 parts: a 'metadata' part (application/json: displayName/mimeType/customMetadata) and a 'file' part (the raw bytes) -- curl -F per-field produced 3 parts and was rejected with 'Payload parts count different from expected 2' until combined into one JSON metadata part. Community reports (Google AI Developer forum threads found via search) describe File Search as a new, still-unstable surface: documents stuck in STATE_PENDING, 503s, and STATE_FAILED with no error detail exposed via the API -- consistent with what was then reproduced live."
  implication: "Have a verified, working multipart upload shape to implement against. Also forewarned that STATE_FAILED can occur with zero error detail from the API itself -- meant per-document failures needed root-causing via an out-of-band test (embedContent/generateContent direct calls), not by trusting the Document resource's 'state' field alone."

- timestamp: 2026-09-10T16:45:00Z
  checked: "Live smoke test against the real deployed API key: created a throwaway fileSearchStores 'debug-smoketest-store', uploaded 3 small sample .txt documents (with and without customMetadata, two sizes) via the confirmed 2-part multipart shape, then GET each document"
  found: "All 3 uploads returned success from the upload call itself (operation with 'response'/documentName present, no error), but every uploaded document's GET showed \"state\": \"STATE_FAILED\" within ~1 second of createTime (not stuck-pending, not size-related -- 225 bytes and 712 bytes both failed identically; with and without customMetadata both failed identically). GET on the store itself confirmed failedDocumentsCount: \"3\". No error/reason field is exposed anywhere in the API for why documents failed."
  implication: "STATE_FAILED is 100% reproducible and NOT explained by request shape (ruled out customMetadata, size, mimeType as causes via isolation) -- points to a server-side processing failure during embedding, not a client-side request bug. Needed a direct, non-File-Search embedding/generation call to isolate the cause."

- timestamp: 2026-09-10T16:47:00Z
  checked: "Direct live calls, same real deployed API key, bypassing File Search entirely: POST /v1beta/models/gemini-embedding-001:embedContent and POST /v1beta/models/gemini-2.5-flash:generateContent (the exact model rag.py's summarize_from_quotes already depends on) with trivial test payloads"
  found: |
    Both calls returned:
    HTTP 429 RESOURCE_EXHAUSTED
    {"error":{"code":429,"message":"Your prepayment credits are depleted. Please go to AI Studio at https://ai.studio/projects to manage your project and billing. Learn more at https://ai.google.dev/gemini-api/docs/billing#prepay.","status":"RESOURCE_EXHAUSTED"}}
    Confirmed via `gcloud beta billing projects describe kommunal-o-mat-production`: billingEnabled: true (a Cloud Billing account IS linked), and confirmed via `gcloud services api-keys list` the API key has no method-level restriction (only scoped to generativelanguage.googleapis.com, no narrower restriction) -- ruling out a key-restriction or missing-Cloud-Billing-link explanation.
  implication: |
    SECOND, INDEPENDENT ROOT CAUSE FOUND, orthogonal to the Semantic Retriever API deprecation: this Google Cloud project's Gemini API "prepay" balance is depleted. This blocks EVERY billed model call project-wide -- embedContent (which File Search silently depends on for indexing, explaining the STATE_FAILED documents with no visible error) AND generateContent (which rag.py's summarize_from_quotes already calls on the hot path today, independent of any retrieval-API choice). This is NOT something code can fix: Cloud Billing being "enabled" (billingEnabled: true) is a different thing from the Gemini API's separate "prepay credits" balance being non-zero -- these are billed/tracked separately per the error message's own framing ("go to AI Studio ... to manage your project and billing" / "Learn more ... /billing#prepay"). Requires a human action (top up prepay credits in AI Studio, or switch the key/project to standard Cloud-Billing-metered pay-as-you-go) before ANY question can be answered end-to-end, regardless of which retrieval API is used. Test artifacts (throwaway 'debug-smoketest-store' and its 3 failed documents) were deleted via DELETE .../fileSearchStores/debugsmoketeststore-vlrqd0j5oyor?force=true (200 OK) to avoid leaving cruft.

- timestamp: 2026-10-08T00:00:00Z
  checked: "Live generateContent ping with a new local API key (loaded from .env, never printed): first with models/gemini-2.5-flash, then models/gemini-3.8-flash"
  found: |
    gemini-2.5-flash -> HTTP 404 "This model models/gemini-2.5-flash is no longer available to new users. Please update your code to use models/gemini-3.8-flash".
    gemini-3.8-flash -> HTTP 200 (response "pong").
  implication: "Prepay billing blocker is resolved (no more 429). GEN_MODEL must move to models/gemini-3.8-flash for new keys; production's existing key/model may be grandfathered but should not be relied on."

- timestamp: 2026-10-08T00:00:00Z
  checked: "First runs of `python corpus.py` against the real store"
  found: |
    Four defects in the rewritten corpus.py, all fixed: (1) load_dotenv() ran in __main__ AFTER `from utils import ...`, which reads GENAI_API_KEY at import time -> RuntimeError; (2) stores_list() used pageSize=50, API rejects >20 (400 "page_size must be between 1 and 20"); (3) _wait_for_document_active() compared state to "ACTIVE" but the API returns "STATE_ACTIVE" -> every upload timed out after 120s although documents were active; (4) ensure_store() matched by displayName, which is NOT unique (old store kommunal-o-mat-do-2025 shares it) -> now honours FILE_SEARCH_STORE_NAME first. Also made the upload resumable (skips displayNames already in the store).
  implication: "Documents do reach STATE_ACTIVE with working billing, i.e. the STATE_FAILED seen on 2026-09-10 was caused by the depleted credits. Embedding/indexing path is verified; query path (groundingChunks shape) still is not."

- timestamp: 2026-10-08T00:00:00Z
  checked: "Local end-to-end run, then raw File Search responses per party"
  found: |
    With the 'answer only OK' system instruction and maxOutputTokens 16, File Search returned 0 groundingChunks (Google only returns passages the generated answer CITES) and the thinking model hit MAX_TOKENS. With thinkingBudget 0, maxOutputTokens 1024 and no instruction every party (7/7) returned chunks with titles like "SPD::Fahrradfahren leicht gemacht".
  implication: "retrieval.py fixed; the 'party::section' displayName encoding parses correctly via title.partition('::')."

- timestamp: 2026-10-08T16:24:00Z
  checked: "First `gcloud run deploy --source .` (run by the user; the agent's own deploy attempt was blocked by the production-deploy permission guard)"
  found: |
    Cloud Build failed: "Using Python version from GOOGLE_RUNTIME_VERSION: 3.11 ... failed to resolve version matching: 3.11". The service had build env GOOGLE_RUNTIME_VERSION=3.11 stored from the 2025-09 deploy; the current google-24 builder only offers 3.13/3.14. The failed build changed nothing (revision 00057 kept serving).
  implication: "Deploy with --update-build-env-vars=GOOGLE_RUNTIME_VERSION=3.13 (3.14 has no wheels for the pinned pydantic-core etc.)."

- timestamp: 2026-10-08T16:32:00Z
  checked: "Live POST after the successful deploy of revision 00058; Cloud Run logs and revision env vars"
  found: |
    500 on every question. Logs: HTTPError 400 for .../models/gemini-2.5-flash:generateContent. Revision env showed GEN_MODEL still models/gemini-2.5-flash and FILE_SEARCH_STORE_NAME="fileSearchStores/...gmfyqivie803GEN_MODEL=models/gemini-3.8-flash": the unquoted comma-separated --update-env-vars value was split by PowerShell (comma = array operator) and re-joined without the comma.
  implication: "Fixed by re-running `gcloud run services update ... --update-env-vars=\"A=...,B=...\"` with the value quoted; revision 00059 has the correct values and the live smoke test passed."

## Resolution
<!-- OVERWRITE as understanding evolves -->

root_cause: |
  Google has removed/deprecated the `documents` and `:query` sub-resource RPCs of the
  legacy "Semantic Retriever" corpora API that this app's corpus.py/retrieval.py are
  built on. The corpus resource `corpora/kommunal-o-mat-do-2025` itself still exists
  and correctly answers plain GET/LIST (confirmed live), and the app's own URL
  construction and CORPUS_NAME configuration are correct and match it exactly — but
  `corpora/{id}/documents` (used by every question submission via
  retrieval.map_party_to_doc -> corpus.documents_list) and `corpora/{id}:query` (used
  by retrieval.corpora_query) both now return 404 against the live production API,
  with `:query` returning an explicit "Method not found" (route-not-registered, not
  resource-not-found). This is confirmed as an external, Google-side API surface
  removal (superseded by the new Gemini API "File Search" tool, ~late 2025), not a
  local code or configuration bug.
fix: |
  Migrated off the removed Semantic Retriever corpora API to the Gemini API File
  Search Store (the supported managed-RAG replacement):
  - corpus.py: rewritten from scratch. Manages a File Search Store (create/get/
    list/delete), document upload (2-part multipart, confirmed shape), a
    _wait_for_document_active() guard so silent embedding failures (state=
    STATE_FAILED, observed to carry zero error detail from the API) are surfaced
    as real exceptions instead of false "success", and build_lokalomat_corpus()
    re-indexing every data/sections_txt/{party}/{section}.txt file as its own
    Document (customMetadata.party for query-time filtering; party+section
    encoded into displayName since customMetadata does not round-trip into query
    results). Added a `python corpus.py` CLI entrypoint (none existed before).
  - retrieval.py: replaced map_party_to_doc/documents_list/corpora_query with
    file_search_query(), which calls generateContent with the file_search tool
    (metadataFilter scoped to one party server-side) and translates
    groundingChunks/groundingSupports back into the exact old "hits" shape, so
    build_party_answer_from_hits/answer_per_party_strict/serve/main.py/the
    template needed ZERO changes.
  - utils.py: added _delete/_post_multipart helpers and get_file_search_store_name()
    (fail-fast, matching the existing get_api_key/get_gen_model pattern); fixed
    _check_key() referencing an undefined `GEMINI_API_KEY` global (would have
    NameError'd the instant build_lokalomat_corpus() ran) since it's directly
    called on the path being rewritten.
  - serve/main.py: CORPUS_NAME (silent os.getenv, could be None) replaced with
    STORE_NAME = get_file_search_store_name() (fail-fast), used in the one
    answer_per_party_strict() call site.
  - boot.py: /__boot diagnostic endpoint updated to report the new env var name.
  A production store was created: fileSearchStores/kommunalomat-dortmund-2025-gmfyqivie803
  (empty — ingestion and deploy are pending, see Current Focus).
  Deliberately NOT touched (out of migration scope per user's checkpoint answer):
  LOGO_SLUG-defined-after-use ordering in serve/main.py (harmless — resolved by
  call time, not import time) and summary_error swallowed-not-rendered in the
  template.
verification: |
  Root cause (original crash) confirmed via direct live calls to production
  generativelanguage.googleapis.com using the actual deployed API key (GET
  corpora/{id} -> 200; GET corpora/{id}/documents -> 404 reproducing the crash
  exactly; POST corpora/{id}:query -> 404 "Method not found").

  FINAL 2026-10-08: billing resolved; 467 documents indexed (0 failed); fix deployed
  as Cloud Run revision kommunal-o-mat-00059-gqq (Python 3.13, GEN_MODEL
  models/gemini-3.8-flash, FILE_SEARCH_STORE_NAME fileSearchStores/kommunalomat-
  dortmund-2025-gmfyqivie803). Live smoke test with all 7 parties: HTTP 200, 0 of 7
  parties reported "no relevant passages", summaries and quotes rendered (SPD output
  read in full; the other six were only checked for the absence of the no-info /
  error markers). User confirmed archiving.
  Known follow-up (not part of this bug): a 7-party request took ~116 s because
  retrieval in answer_per_party_strict runs sequentially per party.

  Earlier status (2026-09-10): Fix verification is BLOCKED, not yet performed: a second, independent issue
  (Gemini API prepay billing credits depleted for the project — 429
  RESOURCE_EXHAUSTED on every embedContent/generateContent call, confirmed live)
  prevents both the one-time re-indexing AND any real end-to-end question
  submission from succeeding right now, regardless of the code fix's
  correctness. This requires human action (top up/resolve billing at
  https://ai.studio/projects) before verification can proceed. See next_action
  for the exact resume steps once that's done.
files_changed:
  - corpus.py
  - retrieval.py
  - utils.py
  - serve/main.py
  - boot.py
