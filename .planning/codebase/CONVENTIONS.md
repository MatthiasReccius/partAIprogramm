# Coding Conventions

**Analysis Date:** 2026-09-10

## Naming Patterns

**Files:**
- Lowercase with underscores for multi-word files (e.g., `boot.py`, `corpus.py`, `retrieval.py`)
- Entry point modules use descriptive names (`serve/main.py` for server application)

**Functions:**
- Snake_case for all functions (e.g., `corpora_list()`, `build_lokalomat_corpus()`, `documents_create()`)
- Private/internal functions prefixed with underscore (e.g., `_post()`, `_get()`, `_check_key()`, `_norm()`, `_meta_get()`)
- Query/retrieval functions typically named `*_list()`, `*_create()`, `*_query()` following REST conventions

**Variables:**
- Snake_case for all variables and parameters
- Global configuration constants use UPPER_CASE (e.g., `GEN_API_KEY`, `HEADERS`, `CORPUS_NAME`)
- Boolean flags often have verb-based names (e.g., `truncate_long`, `diagnose_tokens`)

**Types:**
- Type hints used selectively in functions that interact with external APIs
- Return type annotations present in newer functions (e.g., `retrieval.py`)
- Union types use `|` syntax (Python 3.10+) - see `utils.py` line 14: `-> str | None`

## Code Style

**Formatting:**
- No linter or formatter configured (eslint/prettier equivalents not present)
- Mixed import styles: single-line imports with commas (`import os, sys, traceback`) and multi-line imports both used
- Indentation: 4 spaces (Python standard)
- String quotes: Double quotes preferred, but not enforced

**Imports:**
- Standard library imports at top
- Third-party imports follow (e.g., `requests`, `fastapi`, `dotenv`)
- Relative imports from local modules come last
- No blank line separation between groups in most files
- Example from `boot.py`:
  ```python
  import os, sys, traceback
  from fastapi import FastAPI
  import uvicorn
  ```

**Comments:**
- Sparse, pragmatic comments used only when logic is non-obvious
- Inline comments explain "why" not "what" (e.g., corpus.py line 9: `# already exists`)
- German comments used in domain-specific contexts (e.g., rag.py prompts, utils.py line 45)
- Commented-out code left in for debugging hints (e.g., `serve/main.py` lines 9-10)

## Error Handling

**Patterns:**
- HTTP errors use `.raise_for_status()` for automatic exception raising on 4xx/5xx
- Special handling for 409 (conflict) status codes as expected conditions, not exceptions
- Custom `RuntimeError` for configuration/missing environment variables
- Try/except blocks with fallback behavior in non-critical paths:
  - `corpus.py` lines 70-115: Batch upload failures trigger individual item diagnostics
  - `boot.py` lines 17-25: Import failures logged but don't crash the service

**Return patterns:**
- Functions return `None` to indicate "not found" or "no result"
- API responses unwrapped with `.json().get()` pattern for safe access
- Lists and dicts returned even when empty (never None for collection types)

## Function Design

**Size:**
- Functions range from 3-50 lines; longer functions indicate potential for refactoring
- `build_lokalomat_corpus()` (corpus.py lines 117-162) and `chunks_batch_create()` (corpus.py lines 65-116) are the longest, handling complex workflows

**Parameters:**
- Positional arguments for required inputs
- Keyword-only arguments (after `*`) for optional/tuning parameters (e.g., `retrieval.py` line 88-91)
- Default values provided for most optional parameters
- Type hints increasingly common in newer code

**Return Values:**
- Single return value per function (no tuple unpacking)
- Dictionaries used to return multiple related values (e.g., retrieval.py line 74-78)

## Module Design

**Exports:**
- Modules expose public functions (no `__all__` defined)
- Private functions (prefixed `_`) signal internal use only
- Modules typically focused on a single domain: `corpus.py` (corpus operations), `retrieval.py` (RAG retrieval), `rag.py` (summarization), `utils.py` (shared utilities)

**Dependencies:**
- `utils.py` contains shared helpers and environment configuration
- `corpus.py` depends on Google Generative Language API via `utils.py`
- `retrieval.py` depends on corpus operations and utilities
- `rag.py` depends on Google API for generation
- `serve/main.py` orchestrates all modules

**Global State:**
- API keys and headers cached as module-level constants after validation
- Example: `utils.py` lines 32-37 cache `GEN_API_KEY` and `HEADERS` after initialization
- `serve/main.py` line 24: `ALL_PARTIES` list is a module-level configuration constant

## Docstrings

**Style:**
- Minimal docstrings, used only when return type or structure is non-obvious
- Example from `retrieval.py` lines 41-48:
  ```python
  """
  Returns:
    {
      'party': ..., 'status': 'ok'|'no_info',
      'quotes': [...]
    }
  """
  ```
- No type information in docstrings (rely on type hints instead)

## Logging

**Framework:** `print()` statements for diagnostics and progress

**Patterns:**
- Progress indicators using emoji (corpus.py: `⚠️`, `❌`, `✅` for batch diagnostics)
- Flush output explicitly in some contexts (boot.py: `flush=True` in print calls)
- Error messages in German when user-facing (retrieval.py: "Die Frage ist zu kurz")
- Debug information printed to stdout (corpus.py lines 74-112 diagnostic batch processing)

---

*Convention analysis: 2026-09-10*
