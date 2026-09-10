# External Integrations

**Analysis Date:** 2026-09-10

## APIs & External Services

**Google Generative Language API:**
- Semantic Search / Retrieval - Corpus querying for party documents
  - SDK/Client: `requests` library (HTTP client)
  - Endpoint: `https://generativelanguage.googleapis.com/v1beta/`
  - Auth: API key via `x-goog-api-key` header
  - Env var: `GENAI_API_KEY`
  - Used in: `retrieval.py` (corpora_query function, line 16)

- Content Generation - Text summarization of retrieved passages
  - SDK/Client: `requests` library
  - Endpoint: `https://generativelanguage.googleapis.com/v1beta/{GEN_MODEL}:generateContent`
  - Auth: API key via `x-goog-api-key` header
  - Env var: `GENAI_API_KEY`
  - Model: Configured via `GEN_MODEL` env var (e.g., `models/gemini-2.0-flash`)
  - Used in: `rag.py` (summarize_from_quotes function, lines 56-68)

- Token Counting - Token estimation for input text
  - Endpoint: `https://generativelanguage.googleapis.com/v1beta/{model}:countTokens`
  - Auth: API key via `x-goog-api-key` header
  - Used in: `utils.py` (count_tokens function)
  - Note: Assumes token compatibility between embedding and generation models

## Data Storage

**Databases:**
- Google Generative Language Corpora API - Managed document/chunk storage
  - Type: Semantic search index (provided by Google)
  - Connection: HTTP API via `generativelanguage.googleapis.com`
  - Client: `requests` library
  - Configuration: Corpus name via `CORPUS_NAME` env var
  - Operations:
    - Create corpus: `corpora_create()` in `corpus.py`
    - List corpora: `corpora_list()` in `corpus.py`
    - Manage documents: `documents_create()`, `documents_list()`, `ensure_document()` in `corpus.py`
    - Batch upload chunks: `chunks_batch_create()` in `corpus.py`

**File Storage:**
- Local filesystem only
  - Static files: `static/` directory
  - Party logos: `static/logos/` directory

**Caching:**
- None - No explicit caching layer (results computed per request)

## Authentication & Identity

**Auth Provider:**
- Google Cloud / Google API (no user authentication for end users)
- Server-to-server authentication via API key
  - Key storage: Environment variable `GENAI_API_KEY`
  - Header format: `x-goog-api-key: [key]`
  - Implementation: Set in `get_headers()` function in `utils.py` (lines 26-30)

## Monitoring & Observability

**Error Tracking:**
- None detected - No external error tracking service

**Logs:**
- Standard output/stderr (via print statements)
- Structured error reporting in `boot.py` (lines 22-24) - Exception traceback to Cloud Run logs

## CI/CD & Deployment

**Hosting:**
- Google Cloud Run (inferred from git commit "Funktionierender gcloud deploy")

**CI Pipeline:**
- Not configured in codebase (likely GitHub Actions or Cloud Build, not visible)

**Local Development:**
- Procfile supports local development via `python boot.py`

## Environment Configuration

**Required env vars:**
- `PORT` - Server port (defaults to "8080")
- `CORPUS_NAME` - Google Generative Language API corpus identifier
- `GEN_MODEL` - Generation model identifier (e.g., `models/gemini-2.0-flash`)
- `GENAI_API_KEY` - Google Generative Language API key (SENSITIVE)

**Optional env vars:**
- None identified in codebase

**Secrets location:**
- `.env` file (environment variables loaded via `dotenv` in `serve/main.py`, line 1)
- NOTE: .env file should never be committed (credentials contain API keys)

## Webhooks & Callbacks

**Incoming:**
- None - Application is a standard HTTP server, no webhook endpoints

**Outgoing:**
- None - Application makes outbound requests only to Google APIs

## API Response Handling

**Generative Language API responses:**
- Corpus query: Returns `{"relevantChunks": [...]}` (processed in `retrieval.py`, line 16)
- Content generation: Returns `{"candidates": [{"content": {"parts": [{"text": "..."}]}}]}` (processed in `rag.py`, lines 70-72)
- Document list: Returns `{"documents": [...], "nextPageToken": "..."}` (paginated in `corpus.py`, lines 34-41)

## Error Handling

**API Errors:**
- HTTP errors via `requests.raise_for_status()` in `utils.py` (lines 11, 41, 51)
- HTTP 409 Conflict handled specifically for corpus creation (already exists, line 19 in `corpus.py`)
- Batch creation falls back to individual item diagnosis on failure (`corpus.py`, lines 72-115)
- Exception handling in serve/main.py summarization (lines 65-66) - errors stored in response

---

*Integration audit: 2026-09-10*
