# partAIprogramm — Model Latency & Quality Benchmark

## What This Is

partAIprogramm is a FastAPI web app that answers citizens' questions about German party programs. It retrieves passages per party via Gemini File Search and summarizes them per party with a Gemini model. After the migration to Gemini File Search the app runs on a Gemini 3.8 Flash model and is now very slow. This milestone benchmarks the current model against faster candidates, on both latency and answer quality, so the model choice rests on evidence.

## Core Value

A defensible, evidence-based model choice: for each candidate model, know how fast it answers and whether its answers are still correct, so the app can get faster without getting wrong.

## Requirements

### Validated

- ✓ Citizens can ask a question and select parties (SPD, CDU, Grüne, Linke, AfD, FDP, Die PARTEI) — existing
- ✓ Per-party retrieval of program passages via Gemini File Search — existing
- ✓ Per-party LLM summarization of retrieved quotes, run in parallel — existing
- ✓ 9 suggested example questions in the UI — existing

### Active

- [ ] List available Gemini models from the user's API and propose 3 for benchmarking: current Gemini 3.8 Flash, a Gemini 3.5 Flash Lite, and one candidate that is faster still. Verify prices; the user confirms before any benchmark call.
- [ ] Pilot run: 1 suggested question × 7 parties × 1 run × 3 models, to check cost, time and harness correctness before scaling
- [ ] Full run: all 9 suggested questions × 7 parties × 3 repetitions × every model (567 app responses), run sequentially so timings are uncontaminated, through the app's real form-post code path
- [ ] Measure and log latency per run (end-to-end, plus retrieval vs. summarization where observable) and any failures or empty answers
- [ ] Log every raw answer with its question, party, model, run index, retrieved quotes and timings
- [ ] 3 independent validator agents judge every response, correct/incorrect against the retrieved source quotes; every individual validation is kept, plus a unified overall eval (majority vote)
- [ ] Compute inter-annotator agreement (Fleiss' kappa), and precision, recall and F1 of each model against the majority vote
- [ ] Write a high-level analysis (model ranking, latency vs. quality trade-off, recommendation) and a low-level analysis (per question, per party, per run, failure patterns)

### Out of Scope

- Changing the app's production model — this milestone produces a recommendation only; the switch is a separate decision
- Browser-click automation of the UI — the benchmark posts the same form the UI submits; faster and less fragile at 567 runs
- Prompt or retrieval changes — the prompt and retrieval stay fixed so model is the only variable
- Claim-level scoring — user chose response-level correct/incorrect

## Context

- Brownfield Python app: FastAPI + Jinja2, `retrieval.py`, `rag.py`, `serve/main.py`; deployed to Google Cloud Run. The summarization prompt is German, outputs HTML, temperature 0.1.
- Codebase map in `.planning/codebase/` is from 2026-09-10 and predates the File Search migration (commit 8ecf261); parts of `CONCERNS.md` are stale.
- The exact model IDs (and their prices) are unverified; they come from listing the Gemini API.
- The Gemini API key lives in `.env` and is never read into the conversation or logs.

## Constraints

- **Budget**: Gemini spend must stay small (pilot < ~$0.10, full run est. $1–4) and the Claude token spend for validators is ~6–8M tokens for the full run — the user is budget-conscious, so the pilot runs first and any scale-up needs explicit confirmation
- **Fairness**: models run sequentially, with identical prompt, retrieval parameters (k_retrieve=5, max_quotes=5) and questions — otherwise latency numbers are not comparable
- **Independence**: the 3 validators must not see each other's verdicts or the model identity of the response
- **Secrets**: `.env` and the API key must never be printed or committed

## Key Decisions

| Decision | Rationale | Outcome |
|----------|-----------|---------|
| Pilot before full run | Budget protection; validates harness | — Pending |
| Response-level correct/incorrect labels | User preference; simpler than claim-level | — Pending |
| P/R/F1 against majority vote of 3 validators; Fleiss' kappa for agreement | No gold labels exist | — Pending |
| Drive the app via HTTP form posts, not a browser | Same code path, feasible at 567 runs | — Pending |
| Run models sequentially | Uncontaminated latency | — Pending |
| Blind validators (no model names, no other verdicts) | Independence of annotations | — Pending |

## Evolution

This document evolves at phase transitions and milestone boundaries.

**After each phase transition** (via `/gsd-transition`):
1. Requirements invalidated? → Move to Out of Scope with reason
2. Requirements validated? → Move to Validated with phase reference
3. New requirements emerged? → Add to Active
4. Decisions to log? → Add to Key Decisions
5. "What This Is" still accurate? → Update if drifted

**After each milestone** (via `/gsd-complete-milestone`):
1. Full review of all sections
2. Core Value check — still the right priority?
3. Audit Out of Scope — reasons still valid?
4. Update Context with current state

---
*Last updated: 2026-10-09 after initialization*
