# Technology Stack

**Analysis Date:** 2026-09-10

## Languages

**Primary:**
- Python 3 - All backend code and API implementations

## Runtime

**Environment:**
- Python runtime with Procfile-based deployment

**Package Manager:**
- pip - Dependency management via `requirements.txt`
- Lockfile: `requirements.txt` present

## Frameworks

**Core:**
- FastAPI 0.116.1 - REST API web framework
- Uvicorn 0.35.0 - ASGI server for production deployment
- Starlette 0.47.3 - ASGI toolkit (dependency of FastAPI)

**Templating:**
- Jinja2 3.1.6 - HTML template engine

**Data Handling:**
- Pydantic 2.11.7 - Data validation and serialization
- Pydantic-core 2.33.2 - Core validation engine

## Key Dependencies

**Critical:**
- requests 2.32.5 - HTTP client for external APIs (Google Generative Language API calls)
- google API integration via requests library (no official SDK in use)

**Configuration & Environment:**
- python-dotenv 1.1.1 - Environment variable loading from .env
- python-multipart 0.0.20 - Form data parsing for FastAPI

**Async & Concurrency:**
- ThreadPoolExecutor - Built-in Python async parallelism (concurrent.futures)
- asyncio - Built-in async support

**Serialization:**
- PyYAML 6.0.2 - YAML processing

**Communication:**
- websockets 15.0.1 - WebSocket support
- httptools 0.6.4 - HTTP parsing
- h11 0.16.0 - HTTP/1.1 protocol

**Type Support:**
- typing-extensions 4.15.0 - Extended type hints
- typing-inspection 0.4.1 - Type introspection
- annotated-types 0.7.0 - Type annotation utilities

**Utilities:**
- click 8.2.1 - CLI utilities
- colorama 0.4.6 - Colored terminal output
- certifi 2025.8.3 - SSL certificates

**Dependencies:**
- charset-normalizer 3.4.3 - Character encoding detection
- urllib3 2.5.0 - HTTP connection pooling
- idna 3.10 - International domain names
- sniffio 1.3.1 - Async library detection
- markupsafe 3.0.2 - Markup escaping
- anyio 4.10.0 - Async compatibility layer
- watchfiles 1.1.0 - File watching for development

## Configuration

**Environment:**
- Environment variables configured via `.env` file (loaded with `python-dotenv`)
- Required variables:
  - `PORT` - Server port (defaults to 8080)
  - `CORPUS_NAME` - Name of the Google Generative Language API corpus
  - `GEN_MODEL` - Model identifier for generation (e.g., `models/gemini-2.0-flash`)
  - `GENAI_API_KEY` - API key for Google Generative Language API

**Build:**
- Procfile: `web: python boot.py`
- No build tool configuration (no webpack, esbuild, etc.)

## Frontend

**No frontend build pipeline in Python codebase:**
- Static files served directly from `static/` directory
- Templates rendered server-side with Jinja2
- No JavaScript bundler or modern web tooling

## Platform Requirements

**Development:**
- Python 3.x runtime
- pip package manager
- `.env` file with required API keys

**Production:**
- Deployment target: Google Cloud Run (inferred from git commit history: "Funktionierender gcloud deploy")
- Containerization: Not explicitly configured in codebase (likely handled by Cloud Run auto-detection)
- Port: Configurable via `PORT` environment variable (defaults to 8080)
- Single worker mode: Uvicorn runs with `workers=1` in `boot.py`

---

*Stack analysis: 2026-09-10*
