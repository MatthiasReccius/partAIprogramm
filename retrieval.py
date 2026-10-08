from typing import List, Dict, Any
from utils import _meta_get, _post, normalize_question, get_gen_model

# NOTE: this module used to call the legacy Semantic Retriever `corpora:query`
# RPC, which Google removed (see .planning/debug/resolved/question-submit-crash.md).
# It now queries a Gemini API File Search Store instead. Google did not replace
# `:query` with an equivalent standalone semantic-search RPC -- the File Search
# tool only runs *inside* a generateContent call. file_search_query() below
# adapts that response shape back into the old "hits" shape
# ({'chunk': {'data': {'stringValue': ...}, 'customMetadata': [...]},
#   'chunkRelevanceScore': ...}) so build_party_answer_from_hits() and
# everything downstream (serve/main.py, the Jinja template) needs no changes.

_FS_GENERATE_URL_TMPL = "https://generativelanguage.googleapis.com/v1beta/{model}:generateContent"

# We don't need the model's generated answer text here -- rag.py's
# summarize_from_quotes() produces our own tailored summary from the retrieved
# quotes afterwards. But File Search only returns the passages the generated
# answer actually CITES (groundingChunks), so the generation step must not be
# suppressed: an "answer only 'OK'" instruction yields 0 chunks (verified live).
# Thinking is disabled (thinkingBudget 0): otherwise the model burns the token
# limit on thoughts, stops with MAX_TOKENS and the citations are lost.
_RETRIEVAL_GENERATION_CONFIG = {
    "temperature": 0.0,
    "maxOutputTokens": 1024,
    "thinkingConfig": {"thinkingBudget": 0},
}


def _validate_question(q: str, min_len: int = 5, max_len: int = 200) -> str | None:
    if len(q) < min_len:
        return f"Die Frage ist zu kurz (min. {min_len} Zeichen)."
    if len(q) > max_len:
        return f"Die Frage ist zu lang (max. {max_len} Zeichen)."
    return None


def _escape_filter_value(value: str) -> str:
    return value.replace('"', '\\"')


def file_search_query(store_name: str, party: str, query: str) -> list:
    """Query a File Search Store, scoped to one party via metadataFilter, and
    translate groundingChunks/groundingSupports back into the old hits shape."""
    url = _FS_GENERATE_URL_TMPL.format(model=get_gen_model())
    body = {
        "contents": [{"role": "user", "parts": [{"text": query}]}],
        "tools": [{
            "fileSearch": {
                "fileSearchStoreNames": [store_name],
                "metadataFilter": f'party = "{_escape_filter_value(party)}"',
            }
        }],
        "generationConfig": _RETRIEVAL_GENERATION_CONFIG,
    }
    data = _post(url, body).json()
    candidates = data.get("candidates") or []
    if not candidates:
        return []
    grounding = candidates[0].get("groundingMetadata") or {}
    chunks = grounding.get("groundingChunks") or []
    supports = grounding.get("groundingSupports") or []

    # Best confidence score seen for each chunk index, across whichever
    # generated-text segment(s) cited it.
    best_score: Dict[int, float] = {}
    for support in supports:
        indices = support.get("groundingChunkIndices") or []
        scores = support.get("confidenceScores") or []
        for i, idx in enumerate(indices):
            score = scores[i] if i < len(scores) else 0.0
            if score > best_score.get(idx, 0.0):
                best_score[idx] = score

    hits = []
    for idx, chunk in enumerate(chunks):
        ctx = chunk.get("retrievedContext") or {}
        text = (ctx.get("text") or "").strip()
        if not text:
            continue
        title = ctx.get("title") or ""
        _, _, section = title.partition("::")
        section = section or title
        hits.append({
            "chunk": {
                "data": {"stringValue": text},
                "customMetadata": [{"key": "section", "stringValue": section}],
            },
            "chunkRelevanceScore": best_score.get(idx, 0.0),
        })
    return hits


def retrieve_party_hits(store_name: str, party_name: str, question: str, k: int = 2):
    # party_name arrives already canonicalized by answer_per_party_strict()'s
    # "Die PARTEI" -> "Die Partei" fixup, so it's used as-is (matches the old
    # behaviour: the corpus document displayName equalled the canonical party
    # name too). metadataFilter narrows results server-side; no per-party
    # document lookup is needed any more (map_party_to_doc/documents_list are
    # gone from this hot path).
    hits = file_search_query(store_name, party_name, question)
    return hits[:k], party_name

#### Build grounded answers ----
def build_party_answer_from_hits(
    hits: list, 
    question: str, 
    party_display: str,
    max_quotes: int = 3, 
    min_chars: int = 40
    ) -> dict:
    """
    Returns:
      {
        'party': ..., 'status': 'ok'|'no_info',
        'quotes': [
           {'section': str, 'score': float, 'quote': str, 'highlights': [{'start':..,'end':..}]}
        ]
      }
    """
    quotes = []
    for h in hits:
        chunk = h.get("chunk", {})
        text  = ((chunk.get("data") or {}).get("stringValue") or "")
        if not text.strip():
            continue
        section = _meta_get(chunk.get("customMetadata"), "section")
        score   = float(h.get("chunkRelevanceScore", 0.0))

        quotes.append({
            "section": section,
            "score": round(score, 3),
            "quote": text
        })
        if len(quotes) >= max_quotes:
            break

    if not quotes:
        return {
            "party": party_display,
            "status": "no_info",
            "message": f"Das Programm der Partei {party_display} enthält keine eindeutig relevanten Passagen zur Frage."
        }

    return {
        "party": party_display,
        "status": "ok",
        "quotes": quotes
    }

#### Collect per-party quotes ----
# k_retrieve != max_quotes only makes sense if post-retrival re-ranking occurs
def answer_per_party_strict(
    corpus_name: str, 
    question: str, 
    parties: List[str],
    k_retrieve: int = 3, 
    max_quotes: int = 3,
    *,
    max_question_len: int = 200,     # <- neues weiches Limit
    min_question_len: int = 5,       # <- optionales Unterlimit
    truncate_long: bool = False      # <- alternativ: hart kürzen statt ablehnen
) -> List[Dict[str, Any]]:

    results: List[Dict[str, Any]] = []
    q_norm = normalize_question(question)
    err = _validate_question(q_norm, min_question_len, max_question_len)

    if err and not truncate_long:
        # Für jede Partei ein konsistentes Ergebnisobjekt zurückgeben
        for p in parties:
            results.append({
                "party": p,
                "status": "invalid_input",
                "message": err,
                "quotes": [],
                "summary": None,
            })
        return results

    if err and truncate_long:
        # Hartes Kürzen, wenn gewünscht
        q_norm = q_norm[:max_question_len].rstrip()

    for p in parties:
        if p == "Die PARTEI":
            p = "Die Partei"
        hits, party_map = retrieve_party_hits(corpus_name, p, q_norm, k=k_retrieve)
        results.append(
            build_party_answer_from_hits(hits, q_norm, party_map, max_quotes=max_quotes)
        )
    return results
