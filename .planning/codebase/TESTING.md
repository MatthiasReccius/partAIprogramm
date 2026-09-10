# Testing Patterns

**Analysis Date:** 2026-09-10

## Test Framework

**Status:** Not implemented

No testing framework is currently configured in this codebase. No pytest, unittest, or other Python testing infrastructure exists.

**Recommendation:** Introduce pytest for testing. Add to `requirements.txt`:
- `pytest` - test runner
- `pytest-cov` - coverage measurement
- `pytest-asyncio` - for async function testing (relevant for FastAPI)
- `httpx` - async HTTP client for testing FastAPI endpoints

## Test File Organization

**Current State:** No test files present

**Proposed Structure:**
- Tests should be co-located with source code in a `tests/` directory at project root
- Test files follow pattern: `test_<module_name>.py`
- Example layout:
  ```
  tests/
  ├── test_corpus.py      # Tests for corpus.py
  ├── test_retrieval.py    # Tests for retrieval.py
  ├── test_rag.py          # Tests for rag.py
  ├── test_utils.py        # Tests for utils.py
  ├── test_boot.py         # Tests for boot.py
  └── serve/
      └── test_main.py     # Tests for serve/main.py
  ```

**Naming Convention:**
- Test functions named `test_<function_name>()` for unit tests
- Test functions named `test_<operation>_<scenario>()` for behavior tests (e.g., `test_corpora_create_duplicate()`)

## Test Structure

**Proposed Suite Organization:**

FastAPI endpoint tests should use:
```python
from fastapi.testclient import TestClient
from serve.main import app

client = TestClient(app)

def test_form_page_get():
    response = client.get("/")
    assert response.status_code == 200
    assert "parties" in response.text
```

Utility function tests should use simple assertions:
```python
from utils import _norm, normalize_question

def test_norm_unicode():
    assert _norm("Grüne") == "Grüne"
    assert _norm("  SPD  ") == "SPD"

def test_normalize_question_whitespace():
    assert normalize_question("What  is   this?") == "What is this?"
```

## Mocking

**Framework:** Not configured

**Recommended Approach:** Use `unittest.mock` from standard library or `pytest-mock` plugin

**What to Mock:**
- Google Generative Language API calls (expensive, rate-limited)
- External HTTP requests (`requests` library calls)
- Environment variable access (`os.getenv()`)

**Example Mock Pattern:**
```python
from unittest.mock import patch, MagicMock

@patch('utils.requests.post')
def test_summarize_with_mock_api(mock_post):
    mock_response = MagicMock()
    mock_response.json.return_value = {
        "candidates": [{
            "content": {"parts": [{"text": "Summary text"}]}
        }]
    }
    mock_post.return_value = mock_response
    
    result = summarize_from_quotes("question", [])
    assert result is not None
```

**What NOT to Mock:**
- Utility functions like `_norm()`, `normalize_question()` - test directly
- Data structure manipulation and transformations
- Business logic in `retrieval.py` (mock API calls instead)

## Fixtures and Factories

**Current State:** No fixtures defined

**Proposed Fixture Locations:**
- Central fixtures in `tests/conftest.py` (pytest discovers this automatically)

**Example Fixtures:**
```python
# tests/conftest.py
import pytest

@pytest.fixture
def mock_corpus_name():
    return "corpora/test-corpus-12345"

@pytest.fixture
def sample_document():
    return {
        "name": "corpora/test/documents/doc123",
        "displayName": "SPD",
        "customMetadata": [
            {"key": "party", "stringValue": "SPD"},
            {"key": "city", "stringValue": "Example City"},
        ]
    }

@pytest.fixture
def sample_hits():
    return [
        {
            "chunk": {
                "data": {"stringValue": "Sample policy text"},
                "customMetadata": [
                    {"key": "section", "stringValue": "Wirtschaft"}
                ]
            },
            "chunkRelevanceScore": 0.85
        }
    ]
```

**Test Data Location:**
- Keep JSON/fixture data in `tests/fixtures/` directory
- Example: `tests/fixtures/sample_corpus_response.json` for mock API responses

## Coverage

**Requirements:** Not enforced

**Recommendation:** Aim for >70% coverage on:
- `retrieval.py` - core RAG pipeline
- `utils.py` - critical shared utilities
- `serve/main.py` - endpoint routing

Lower priority:
- `corpus.py` - corpus management (heavy API integration)
- `rag.py` - summarization (depends on external API)

**View Coverage:**
```bash
# Run tests with coverage
pytest --cov=. --cov-report=html tests/

# View in browser
open htmlcov/index.html
```

## Test Types

**Unit Tests:**
- Scope: Individual functions (e.g., `_norm()`, `_validate_question()`)
- Approach: No external API calls, mocked dependencies
- Location: `tests/test_<module>.py`
- Example: Testing `normalize_question()` with various Unicode and whitespace inputs

**Integration Tests:**
- Scope: Multi-function workflows (e.g., `answer_per_party_strict()` with mocked corpus queries)
- Approach: Mock external APIs but test logic across multiple functions
- Location: `tests/test_<module>.py` with integration markers
- Example:
  ```python
  @pytest.mark.integration
  def test_answer_per_party_workflow(mock_corpus_query):
      results = answer_per_party_strict("corpus", "question", ["SPD", "CDU"])
      assert len(results) == 2
      assert all(r["party"] in ["SPD", "CDU"] for r in results)
  ```

**E2E Tests:**
- Status: Not implemented
- Would require: Live corpus, actual API credentials
- Optional: Use Docker container or test environment for E2E validation
- Approach: Run against staging API key with test corpus, verify end-to-end flow

## Common Patterns to Implement

**Async Testing (FastAPI):**
```python
from fastapi.testclient import TestClient

def test_submit_question():
    response = client.post(
        "/",
        data={
            "question": "What is your policy on education?",
            "parties": ["SPD", "CDU"]
        }
    )
    assert response.status_code == 200
    assert "SPD" in response.text or "CDU" in response.text
```

**Error Testing:**
```python
def test_validate_question_too_short():
    err = _validate_question("hi")
    assert err is not None
    assert "zu kurz" in err

def test_validate_question_too_long():
    err = _validate_question("a" * 201)
    assert err is not None
    assert "zu lang" in err

def test_validate_question_valid():
    err = _validate_question("This is a valid question about policy?")
    assert err is None
```

**Environment Variable Testing:**
```python
from unittest.mock import patch

@patch.dict('os.environ', {'GENAI_API_KEY': ''})
def test_missing_api_key():
    with pytest.raises(RuntimeError, match="Missing required env var"):
        get_api_key()
```

## Recommended pytest.ini

```ini
[pytest]
minversion = 7.0
testpaths = tests
python_files = test_*.py
python_classes = Test*
python_functions = test_*
addopts = -v --strict-markers
markers =
    integration: marks tests as integration tests (deselect with '-m "not integration"')
    slow: marks tests as slow (deselect with '-m "not slow"')
    api: marks tests as requiring external API (deselect with '-m "not api"')
```

---

*Testing analysis: 2026-09-10*
