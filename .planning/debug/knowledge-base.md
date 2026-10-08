# GSD Debug Knowledge Base

Resolved debug sessions. Used by `gsd-debugger` to surface known-pattern hypotheses at the start of new investigations.

---

## question-submit-crash — Every question submission returned HTTP 500 (Google Semantic Retriever API removed)
- **Date:** 2026-10-08
- **Error patterns:** 500 Internal Server Error, HTTPError 404, corpora/{id}/documents, corpora/{id}:query, "Method not found", Semantic Retriever, generativelanguage.googleapis.com, 429 RESOURCE_EXHAUSTED, prepayment credits are depleted, STATE_FAILED, MAX_TOKENS, groundingChunks empty, "no longer available to new users", failed to resolve version matching 3.11
- **Root cause(s):** Google removed the `documents` and `:query` RPCs of the legacy Semantic Retriever (corpora) API that retrieval.py/corpus.py called on every question; separately the Gemini prepay credits were depleted (429, silent STATE_FAILED on indexing). While migrating: File Search returns only passages the generated answer cites, so an "answer only OK" instruction plus thinking tokens hitting maxOutputTokens produced 0 grounding chunks; the Cloud Run service pinned build env GOOGLE_RUNTIME_VERSION=3.11, which the current builder no longer offers; an unquoted comma-separated `--update-env-vars` value was split by PowerShell and corrupted FILE_SEARCH_STORE_NAME.
- **Fix:** Migrated to a Gemini API File Search Store (corpus.py indexes data/sections_txt as one document per section with party metadata; retrieval.py queries via generateContent + fileSearch tool with a per-party metadataFilter, thinkingBudget 0, maxOutputTokens 1024, no suppressing system instruction). Topped up billing, switched GEN_MODEL to models/gemini-3.8-flash, deployed with GOOGLE_RUNTIME_VERSION=3.13 and quoted env-var arguments (Cloud Run revision kommunal-o-mat-00059-gqq).
- **Files changed:** corpus.py, retrieval.py, utils.py, serve/main.py, boot.py
- **Why not caught:** No gate existed for this class: no tests, no health check or smoke test that performs a real retrieval, and no monitoring of upstream API deprecations; the old deploy configuration (pinned Python 3.11) was never exercised by a rebuild.
- **Recurrence guard:** Partial only. `get_file_search_store_name()` in utils.py:29 fails fast on a missing store env var at import. No regression test or post-deploy smoke test exists yet; until one is added, this KB entry is the guard (suggested: a smoke test that POSTs one question after every deploy, and quoting env-var lists in deploy commands).
---

