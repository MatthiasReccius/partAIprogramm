<!-- refreshed: 2026-09-10 -->
# Architecture

**Analysis Date:** 2026-09-10

## System Overview

```text
┌─────────────────────────────────────────────────────────────┐
│                    FastAPI Web Server                        │
│                  `serve/main.py`, `boot.py`                  │
├──────────────────┬──────────────────┬───────────────────────┤
│   Form Handler   │  Question Input  │  Party Selection      │
│   (`/` routes)   │  (Textarea)      │  (Checkboxes)         │
└────────┬─────────┴────────┬─────────┴──────────┬────────────┘
         │                  │                     │
         ▼                  ▼                     ▼
┌─────────────────────────────────────────────────────────────┐
│              Business Logic Layer                            │
│  `retrieval.py` + `rag.py` + `corpus.py` + `utils.py`       │
│  ├─ Semantic Search (Retrieval)                             │
│  ├─ LLM-based Summarization (RAG)                           │
│  └─ Google API Client Management                            │
└────────────────────┬─────────────────────────────────────────┘
                     │
                     ▼
┌─────────────────────────────────────────────────────────────┐
│         Google Generative AI APIs                            │
│  ├─ Semantic Retrieval API (corpora_query)                  │
│  ├─ LLM Generation API (generateContent)                    │
│  └─ Token Counting API (countTokens)                        │
└─────────────────────────────────────────────────────────────┘
```

## Component Responsibilities

| Component | Responsibility | File |
|-----------|----------------|------|
| Boot App | Graceful startup with fallback, environment check | `boot.py` |
| Main App | HTTP request routing, form handling, result rendering | `serve/main.py` |
| Retrieval Engine | Semantic search across party programs | `retrieval.py` |
| RAG Summarizer | LLM-based answer generation from retrieved quotes | `rag.py` |
| Corpus Manager | Google API client for corpora/documents/chunks | `corpus.py` |
| Utilities | Shared helpers: normalization, validation, HTTP calls | `utils.py` |
| Templates | Jinja2 HTML UI for question form and results | `serve/templates/index.html` |
| Static Assets | Party logos and other media | `static/logos/` |

## Pattern Overview

**Overall:** Retrieval-Augmented Generation (RAG) with Parallel Processing

**Key Characteristics:**
- Semantic search for party program retrieval using Google's Corpora API
- LLM-powered summarization of retrieved snippets
- Parallel summarization per party to reduce latency
- Server-side form processing with Jinja2 templating
- External API dependency on Google Generative AI APIs

## Layers

**Presentation Layer:**
- Purpose: Render form input and results to user
- Location: `serve/templates/index.html`
- Contains: HTML form with party checkboxes, question textarea, example questions, collapsible quote sections
- Depends on: FastAPI request/response objects, static assets
- Used by: `serve/main.py` template renderer

**API Layer:**
- Purpose: HTTP routing, request validation, response generation
- Location: `serve/main.py`, `boot.py`
- Contains: FastAPI routes (GET `/` for form, POST `/` for submission), environment loading
- Depends on: `retrieval.py`, `rag.py`, Jinja2Templates, static file mounting
- Used by: HTTP clients, reverse proxies

**Business Logic Layer:**
- Purpose: Orchestrate retrieval and summarization workflows
- Location: `retrieval.py`, `rag.py`
- Contains: Question validation, party-specific retrieval, LLM prompt engineering, parallel summarization coordination
- Depends on: Google APIs, utilities
- Used by: `serve/main.py` request handlers

**Infrastructure Layer:**
- Purpose: API client management and low-level utilities
- Location: `corpus.py`, `utils.py`
- Contains: HTTP wrapper functions, environment variable loading, text normalization, metadata extraction
- Depends on: `requests`, Google Generative AI endpoints, environment variables
- Used by: Business logic layer

## Data Flow

### Primary Request Path (Question Submission)

1. **User submits form** (`serve/main.py:39-104`)
   - POST request to `/` with `question` (textarea) and `parties` (list of selected parties)
   
2. **Question validation** (`retrieval.py:5-10`)
   - Check length constraints (5-200 characters after normalization)
   - Normalize Unicode and collapse whitespace (`utils.py:67-71`)

3. **Parallel retrieval per party** (`serve/main.py:50`)
   - Call `answer_per_party_strict()` which:
   - For each party: call `retrieve_party_hits()` (`retrieval.py:24-31`)
   - Query Google Corpora API with semantic search (`retrieval.py:12-16`)
   - Build answer object with quotes and metadata (`retrieval.py:34-78`)

4. **Parallel LLM summarization** (`serve/main.py:53-76`)
   - ThreadPoolExecutor with up to 8 workers
   - For each answer with status="ok": call `summarize_from_quotes()` (`rag.py:13-73`)
   - Constructs detailed prompt with section metadata
   - Calls Google GenerativeAI:generateContent API
   - Populates `summary` field in answer object

5. **Logo resolution** (`serve/main.py:78-94`)
   - Map party names to logo slugs
   - Find logo files by extension preference (SVG/PNG/WEBP/JPG/GIF preferred over PDF)
   - Fuzzy matching for inconsistent naming

6. **Template rendering** (`serve/main.py:97-104`)
   - Render `index.html` with:
     - Selected parties
     - Original question
     - Answers array (with quotes, summaries, logos)
     - Party logo URLs

### Secondary Flow: Corpus Setup (Not typically invoked in production)

1. **Corpus creation** (`corpus.py:14-24`)
   - Create or retrieve corpus via Google API
   - Handle 409 conflict (already exists)

2. **Document creation per party** (`corpus.py:44-54`)
   - One document per party with custom metadata (party name, city, year)

3. **Batch chunk upload** (`corpus.py:65-115`)
   - Ingest party program text as semantic chunks
   - Handle batch failures with fallback to individual item diagnosis
   - Validate chunk content (non-empty, no control characters)

**State Management:**
- No persistent application state; stateless request processing
- Temporary state: answers list assembled during request lifecycle
- Environment variables control corpus name and model configuration
- Google API maintains semantic index state server-side

## Key Abstractions

**Party Answer:**
- Purpose: Encapsulates retrieval + summarization results for a single party
- Structure: `{"party": str, "status": "ok"|"no_info"|"invalid_input", "quotes": [], "summary": str, "logo_url": str}`
- Used in: `build_party_answer_from_hits()`, template rendering

**Quote Object:**
- Purpose: Represents a single retrieved passage from party program
- Structure: `{"section": str, "score": float, "quote": str}`
- Examples: `retrieval.py:59-63`

**Corpus/Document/Chunk Model:**
- Purpose: Google API data model for semantic search
- Pattern: Corpora contain Documents (one per party), Documents contain Chunks (individual passages)
- Metadata: party name, section title, city, year attached to each chunk

## Entry Points

**Web Request Entry:**
- Location: `serve/main.py:29-37` (GET `/`) and `serve/main.py:39-104` (POST `/`)
- Triggers: HTTP GET (show form), HTTP POST (process question)
- Responsibilities: Form rendering, orchestrating retrieval/summarization, error handling

**Boot Entry:**
- Location: `boot.py:27-28`
- Triggers: Application startup (uvicorn)
- Responsibilities: Graceful startup with fallback, environment diagnostics

**Batch Ingestion Entry (admin):**
- Location: `corpus.py:117-162`
- Triggers: `build_lokalomat_corpus(jsonl_file)` (called during corpus setup)
- Responsibilities: Parse JSONL, create corpus/documents, batch upload chunks

## Architectural Constraints

- **Threading:** Single uvicorn worker (no load balancing) but uses ThreadPoolExecutor for parallel summarization (max 8 workers to respect Google API quotas)
- **Global state:** 
  - `GEN_API_KEY` loaded from environment at module import (`rag.py:5`, `utils.py:32`)
  - `HEADERS` dict cached globally (`rag.py:11`, `utils.py:34-37`)
  - Party name constants hardcoded in `serve/main.py:24` and `serve/main.py:113-121`
- **Circular imports:** None detected; linear dependency: `boot.py` → `serve/main.py` → `retrieval.py`/`rag.py` → `corpus.py`/`utils.py`
- **External API dependency:** 100% reliant on Google Generative AI availability; no fallback or caching of summaries
- **Deployment:** Designed for Google Cloud Run (reads `PORT` env var, expects `GENAI_API_KEY` and `CORPUS_NAME`)

## Anti-Patterns

### Missing Constant Definitions

**What happens:** `corpus.py` references `BASE`, `BATCH_SIZE`, `CORPUS_DISPLAY_NAME`, `CORPUS_ID`, `CITY`, `YEAR`, `HEADERS` without defining them

**Why it's wrong:** Code cannot execute the corpus management functions; only retrieval + summarization works in production

**Do this instead:** Add missing constant definitions to `corpus.py`:
```python
BASE = "https://generativelanguage.googleapis.com/v1beta"
BATCH_SIZE = 100
CORPUS_DISPLAY_NAME = os.getenv("CORPUS_DISPLAY_NAME", "Lokalomat")
CORPUS_ID = os.getenv("CORPUS_ID")
CITY = os.getenv("CITY", "Unknown")
YEAR = os.getenv("YEAR", "2024")
HEADERS = get_headers()
```

### Undefined Import at Line 81

**What happens:** `serve/main.py:80` references `LOGO_SLUG` dict, but definition is at line 113 (after it's used)

**Why it's wrong:** Would cause NameError if code path executes before module parsing completes; order dependency is implicit

**Do this instead:** Move `LOGO_SLUG` and `_find_logo_filename()` to module top-level (after imports, before route handlers)

### Incomplete Error Handling in Summarization

**What happens:** `serve/main.py:65-66` catches exceptions but stores error in `summary_error` field that template doesn't render

**Why it's wrong:** User sees no feedback if summarization fails; result appears incomplete/broken

**Do this instead:** Add error display to template or populate `summary` field with error message in `serve/main.py:74`

### Direct Function Call in rag.py

**What happens:** `rag.py:81` calls `summarize_from_quotes()` with wrong argument order in `print_party_answers_with_summary()` (question should come first)

**Why it's wrong:** Dead code path (function never called in production); inconsistent with actual function signature

**Do this instead:** Match function signature or remove dead code path

## Error Handling

**Strategy:** Graceful degradation per party; no halt-on-first-error

**Patterns:**
- **Retrieval failure:** Return `{"party": X, "status": "no_info", "message": "..."}` if no quotes found
- **Invalid input:** Return `{"status": "invalid_input", "message": "..."}` for all parties on validation error
- **Summarization failure:** Catch exception, set `summary_status: "error"`, populate `summary_error` (template doesn't render)
- **Boot failure:** Boot app returns minimal `/__boot` endpoint diagnostics; never crashes

## Cross-Cutting Concerns

**Logging:** 
- `boot.py` uses `print(..., flush=True)` for startup diagnostics
- No structured logging; no log aggregation

**Validation:** 
- Question length: 5-200 characters (`retrieval.py:5-10`)
- Text normalization: NFC Unicode + whitespace collapse (`utils.py:67-71`)
- Chunk validation: non-empty, no control characters (`corpus.py:84-93`)

**Authentication:** 
- API key passed via `x-goog-api-key` header (set from `GENAI_API_KEY` env var)
- No user authentication; all requests treated as public/anonymous

**Rate Limiting:**
- No explicit rate limiting; relies on Google API quotas
- Parallel summarization capped at 8 workers to reduce quota burn

---

*Architecture analysis: 2026-09-10*
