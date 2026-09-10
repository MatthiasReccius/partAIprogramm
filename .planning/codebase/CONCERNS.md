# Codebase Concerns

**Analysis Date:** 2026-09-10

## Tech Debt

**Undefined Global Variables and Configuration:**
- Issue: Multiple critical variables are undefined across modules, causing runtime failures
- Files: `corpus.py`, `utils.py`, `retrieval.py`
- Variables undefined: `BASE`, `HEADERS`, `BATCH_SIZE`, `CORPUS_DISPLAY_NAME`, `CORPUS_ID`, `CITY`, `YEAR` (in `corpus.py`); `BASE` in `utils.py`; `document_name` in `corpus.py:58`
- Impact: Application crashes when attempting to access undefined variables. Core API operations fail silently.
- Fix approach: Create a central configuration module (`config.py`) that loads all required variables from environment with proper validation on startup. Define all globals with meaningful defaults and error messages.

**Naming Inconsistencies in Environment Variables:**
- Issue: API key environment variable names are inconsistent across codebase
- Files: `utils.py` (lines 4, 21, 32), `corpus.py`, `retrieval.py`
- Specifics: Line 4 checks `GEMINI_API_KEY`, line 21 uses `GENAI_API_KEY`, line 32 sets `GEN_API_KEY` - three different names for the same key
- Impact: Environment variable lookup failures, code is brittle and confusing for maintainers
- Fix approach: Standardize on a single env var name (recommend `GOOGLE_API_KEY`). Update all references. Add validation function that checks all expected vars exist.

**serve/main.py Code Organization Violation:**
- Issue: Critical application setup code placed after `if __name__ == "__main__"` block
- Files: `serve/main.py` (lines 106-149)
- Specifics: Static file mounting (`app.mount()`, line 111) and helper functions (`_find_logo_filename`, lines 125-149) defined AFTER the main entry point. This means imports of the app will not include these components.
- Impact: When `boot.py` imports `from serve.main import app as real_app`, the app lacks static file routing and utility functions. Logos won't load in production.
- Fix approach: Move lines 111-149 to execute BEFORE line 106 (`if __name__ == "__main__"`). Ensure all app setup completes before entry point.

**Dynamic Imports in Route Handlers:**
- Issue: Modules imported inside route handlers instead of top-level
- Files: `serve/main.py` (lines 47-48 in `submit_question()` route)
- Impact: Performance degradation on every request, inconsistent import behavior, harder to catch import errors at startup
- Fix approach: Move imports to top of file. If circular dependencies exist, refactor to break cycles.

## Known Bugs

**Undefined Variable in _mk_payload Function:**
- Symptoms: `NameError: name 'document_name' is not defined` when batch creating chunks
- Files: `corpus.py:56-63`
- Trigger: Any call to `chunks_batch_create()` → calls `_mk_payload()` which references undefined `document_name`
- Workaround: None - code path is non-functional
- Fix: `document_name` should be a parameter to `_mk_payload()`, not a closure variable. Signature should be `_mk_payload(document_name, items)`.

**Function Signature Mismatch in rag.py:**
- Symptoms: `TypeError` when calling `summarize_from_quotes()` in `print_party_answers_with_summary()`
- Files: `rag.py:81` calls with wrong arguments; function defined at `rag.py:13-16`
- Trigger: `print_party_answers_with_summary()` passes `(a["party"], question, a["quotes"])` but function signature is `(question, quotes)`
- Workaround: Don't call `print_party_answers_with_summary()`
- Fix: Change line 81 to `summarize_from_quotes(question, a["quotes"])` to match function signature.

**Potential KeyError in serve/main.py Logo Resolution:**
- Symptoms: `KeyError` or `AttributeError` when accessing `fname` after None-check failure
- Files: `serve/main.py:93-94`
- Trigger: When `_find_logo_filename(slug)` returns `None`, code still tries to call `.lower()` on it
- Workaround: Missing logos silently fail in UI
- Fix: Add proper None check before line 94: `if fname and not fname.lower().endswith(".pdf")`

**Incorrect API Endpoint Construction in retrieval.py:**
- Symptoms: `corpora_query()` may construct wrong API URL
- Files: `retrieval.py:30` passes `party_path` (a document name like `corpora/X/documents/Y`) to `corpora_query()` which expects `corpus_name`
- Trigger: When retrieving party hits, wrong endpoint is called
- Workaround: None - core retrieval fails
- Fix: Verify whether `corpora_query()` should accept document path or corpus path. Current line 16 constructs `corpora/{corpus_name}:query` which expects corpus, not document.

## Security Considerations

**API Keys Loaded at Module Import Time:**
- Risk: API keys exposed in memory at startup, harder to rotate without restart
- Files: `utils.py:32` (`GEN_API_KEY = get_api_key()`), `rag.py:5` (`GEN_API_KEY = get_api_key()`)
- Current mitigation: Keys stored in environment variables, not hardcoded
- Recommendations: 
  - Consider lazy-loading keys only when needed
  - Never log or print API keys
  - Add guard against accidental key exposure in error messages/tracebacks
  - Implement key rotation without full restart

**No Authentication on Web Endpoints:**
- Risk: Corpus queries and party information are accessible to anyone
- Files: `serve/main.py` - all endpoints
- Current mitigation: None
- Recommendations: 
  - Add rate limiting to prevent abuse
  - Consider adding authentication/authorization if sensitive data
  - Add request validation to prevent injection attacks

**API Response Parsing Without Validation:**
- Risk: Malformed API responses will crash application or expose internal structure
- Files: `rag.py:56-72`, `corpus.py:71`, `retrieval.py:16`
- Current mitigation: `.json()` called directly, `raise_for_status()` only checks HTTP status
- Recommendations:
  - Validate JSON response structure before accessing nested keys
  - Add try-except around `.json()` parsing
  - Log full response on unexpected structure
  - Return safe error responses to users

**Question Input Validation Insufficient:**
- Risk: XSS or injection via question parameter
- Files: `retrieval.py:5-10` validates length only, `serve/main.py:42-43` no validation
- Current mitigation: Length checks only
- Recommendations:
  - Sanitize/escape question before sending to API
  - Validate question contains only expected characters
  - Use parameterized API calls (already done with JSON body)

## Performance Bottlenecks

**Parallel Summarization Error Handling:**
- Problem: If one summarization fails, error stored locally but processing continues
- Files: `serve/main.py:58-76`
- Cause: Errors caught and stored (lines 72-74) but full error raised at end (line 115 in corpus.py)
- Improvement path: 
  - Set timeout on thread pool executor
  - Consider fallback to non-summarized results
  - Add circuit breaker if API repeatedly fails

**Repeated Corpus Document Listing:**
- Problem: `map_party_to_doc()` called per question to list all documents (calls `documents_list()` which paginates through ALL documents)
- Files: `retrieval.py:18-22` called from `retrieve_party_hits()` (line 25)
- Cause: No caching of document list; fetches every request even though corpus is static
- Improvement path: Cache document list at application startup or with TTL. Invalidate on corpus changes.

**Missing Pagination in documents_list():**
- Problem: While function implements pagination internally, it fetches ALL pages on every call
- Files: `corpus.py:26-42`
- Cause: Default parameter `page_size=20` is adequate but could be increased for efficiency
- Improvement path: Consider batch-fetching larger pages if API supports. Cache results.

## Fragile Areas

**corpus.py chunk batch creation:**
- Files: `corpus.py:56-115`
- Why fragile: 
  - Nested try-except blocks make error flow hard to follow (lines 70-115)
  - Diagnosis logic mixed with actual creation logic
  - `_mk_payload()` has closure variable bug (document_name undefined)
  - Fallback mechanism attempts individual uploads which could cascade errors
- Safe modification:
  - Refactor to separate batch upload from diagnostic/fallback logic
  - Create dedicated diagnostic module
  - Add comprehensive logging at each stage
  - Test error paths thoroughly (currently no tests)

**rag.py summarization prompt:**
- Files: `rag.py:13-73`
- Why fragile:
  - Extremely long, complex prompt (lines 29-54) - hard to maintain and reason about
  - No versioning of prompt - changes could break existing behavior
  - Hard-coded temperature (0.1) with no explanation
  - Response parsing assumes specific structure (lines 69-72) without validation
  - No timeout or retry logic on API call
- Safe modification:
  - Extract prompt to separate template file with versioning
  - Add response validation before accessing nested keys
  - Add error handling for malformed responses
  - Document temperature choice and allow override
  - Consider using structured output format if API supports

**serve/main.py file structure:**
- Files: `serve/main.py`
- Why fragile:
  - Code after `if __name__ == "__main__"` unreachable on import
  - Logo resolution logic hardcoded with party name mapping
  - Party name normalization duplicated (also in retrieval.py:115-116)
  - Template response construction repeated with hardcoded keys
- Safe modification:
  - Reorganize file to execute setup before main block
  - Extract logo mapping to configuration
  - Extract party name normalization to utils
  - Create response template builder function
  - Add comprehensive tests before refactoring

## Test Coverage Gaps

**Zero Test Coverage:**
- What's not tested: Entire application - no unit, integration, or e2e tests
- Files: All Python files lack test counterparts
- Risk: 
  - Regression bugs undetected until production
  - Refactoring impossible without breakage
  - Edge cases (empty queries, malformed API responses, network failures) untested
  - Party name mapping and corpus queries never validated
- Priority: High

**Specific untested functionality:**
- `corpus.py` batch chunk creation with error diagnosis (lines 56-115)
- `retrieval.py` question validation and party mapping (lines 24-31)
- `rag.py` prompt construction and response parsing (lines 13-73)
- `serve/main.py` parallel summarization with error handling (lines 52-76)
- `serve/main.py` logo file resolution (lines 125-149)

**Missing fixture/factory definitions:**
- No test data for parties, corpus names, questions
- No mock API responses
- No test database or environment setup

## Missing Critical Features

**No Logging Framework:**
- Problem: Only `print()` statements used; no structured logging
- Impact: Debugging production issues impossible. No audit trail.
- Blocks: Monitoring, alerting, compliance logging

**No Rate Limiting:**
- Problem: API can be called unlimited times, risking quota exhaustion
- Impact: Cost overruns, service degradation
- Blocks: Production deployment without risk

**No Caching Layer:**
- Problem: Same queries re-computed every time despite static corpus
- Impact: High latency, high API costs
- Blocks: Scaling to many concurrent users

**No Error Tracking (Sentry/similar):**
- Problem: Errors in production only visible in console logs if captured
- Impact: Silent failures, poor visibility
- Blocks: SRE/observability

**No Input Sanitization:**
- Problem: Questions passed directly to API
- Impact: Potential injection attacks or API errors
- Blocks: Production security

## Dependencies at Risk

**Google Generative AI SDK Not Listed:**
- Risk: Core dependency (`google.generativeai` or similar) missing from `requirements.txt`
- Impact: Application cannot run - imports will fail
- Migration plan: Check if API calls use `requests` library directly (they do). Verify all Google API SDKs are available. Add explicit dependency.

**Inconsistent Dependency Versions:**
- Risk: Some dependencies pinned to specific old versions; may have security issues
- Files: `requirements.txt` (corrupted encoding - spaces between chars, unusual)
- Specifics: `fastapi==0.116.1` is from Sept 2024; check for security patches
- Recommendation: Run `pip audit` to check for CVEs. Update via scheduled security pipeline.

**Missing Optional Dependencies:**
- Risk: Production features may depend on libraries not listed
- Impact: Silent import failures in certain code paths
- Recommendation: Audit all imports and ensure all are in requirements.txt

## Scaling Limits

**In-Memory Document Cache:**
- Current capacity: Entire document list fetched and held in memory per request
- Limit: With thousands of documents, memory per request grows
- Scaling path: Implement Redis or similar for distributed caching. Paginate document lists on API side.

**Single-Worker Uvicorn:**
- Current capacity: Only 1 worker (see `serve/main.py:108` and `boot.py:28`)
- Limit: Sequential request processing; no parallelism
- Scaling path: Increase workers based on CPU count. Use load balancer. Consider async/await refactoring.

**Thread Pool for Summarization:**
- Current capacity: Max 8 workers (see `serve/main.py:56`)
- Limit: If >8 parties have answers, sequential queueing occurs
- Scaling path: Make max_workers configurable. Consider async approach instead of ThreadPoolExecutor.

---

*Concerns audit: 2026-09-10*
