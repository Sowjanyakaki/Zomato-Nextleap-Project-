# Phase-Wise Implementation Plan

> **Based on:** [`Docs/context.md`](context.md) · [`Docs/architecture.md`](architecture.md)  
> **Project:** AI-Powered Restaurant Recommendation System (Zomato Use Case)

---

## Overview

This plan breaks the build into **6 phases**, ordered by dependency. Each phase has goals, tasks, deliverables, acceptance criteria, and estimated effort. Phases follow the architecture’s **retrieve-then-reason** flow and the context workflow (ingest → input → filter → LLM → display).

```mermaid
gantt
    title Implementation Timeline (Suggested)
    dateFormat  YYYY-MM-DD
    section Foundation
    Phase 0 Setup           :p0, 2026-05-22, 2d
    section Data
    Phase 1 Data Layer      :p1, after p0, 4d
    section Domain
    Phase 2 Domain Layer    :p2, after p1, 4d
    section AI
    Phase 3 Integration     :p3, after p2, 4d
    section App
    Phase 4 Application     :p4, after p3, 3d
    section UI
    Phase 5 Presentation    :p5, after p4, 3d
    section Polish
    Phase 6 QA & Delivery   :p6, after p5, 3d
```

**Total estimated duration:** ~3 weeks (part-time) or ~1–1.5 weeks (full-time focus)

---

## Phase Summary

| Phase | Name | Primary focus | Context workflow step |
|-------|------|---------------|------------------------|
| 0 | Project setup | Repo, deps, config | — |
| 1 | Data ingestion | HF load, preprocess, repository | Step 1: Data Ingestion |
| 2 | Domain & filtering | Models, filters, budget mapping | Step 3 (partial): Integration prep |
| 3 | LLM integration | Prompt, client, parser | Steps 3–4: Integration + Recommendation Engine |
| 4 | Application orchestration | Validator, orchestrator | Pipeline glue |
| 5 | Presentation layer | UI, forms, cards | Steps 2 & 5: User Input + Output Display |
| 6 | QA, docs & delivery | Tests, README, demo | Success criteria |

---

## Phase 0: Project Setup & Foundation

**Goal:** Establish a runnable Python project skeleton aligned with the architecture folder structure.

**Duration:** 1–2 days

### Tasks

| # | Task | Output |
|---|------|--------|
| 0.1 | Create project directory structure per architecture §6 | `app/`, `data/`, `domain/`, `integration/`, `presentation/`, `tests/` |
| 0.2 | Initialize `requirements.txt` | `datasets`, `pandas`, `huggingface-hub`, `python-dotenv`, `pydantic`, `pytest`, LLM SDK (e.g. `openai`) |
| 0.3 | Add `app/config.py` with env-based settings | `LLM_PROVIDER`, `LLM_API_KEY`, `LLM_MODEL`, `MAX_CANDIDATES_FOR_LLM`, `TOP_N_RECOMMENDATIONS`, `CACHE_DIR` |
| 0.4 | Create `.env.example` and `.gitignore` | Secrets excluded from git |
| 0.5 | Add minimal `README.md` | Setup, run instructions, env vars |
| 0.6 | Create empty `domain/models.py` stubs | `Restaurant`, `UserPreferences`, `Recommendation` DTOs |

### Deliverables

- [ ] Runnable `python -m app.main` (placeholder hello)
- [ ] `pip install -r requirements.txt` succeeds
- [ ] Project structure matches architecture doc

### Acceptance criteria

- Virtual environment works on local machine
- No secrets in repository
- Config loads from `.env` with sensible defaults

### Dependencies

- None (starting phase)

---

## Phase 1: Data Layer — Ingestion & Repository

**Goal:** Load the Hugging Face Zomato dataset, preprocess it, and expose a queryable repository.

**Maps to:** Context §1 Data Ingestion · Architecture §4.5 Data Layer

**Duration:** 3–4 days

### Tasks

| # | Task | File(s) | Details |
|---|------|---------|---------|
| 1.1 | Explore dataset schema | Notebook or script | Load `ManikaSaini/zomato-restaurant-recommendation`; document column names, null rates, sample rows |
| 1.2 | Implement `DatasetLoader` | `data/loader.py` | `load_dataset()` from Hugging Face; handle download errors with retry |
| 1.3 | Implement `Preprocessor` | `data/preprocessor.py` | Strip text, coerce rating to float, normalize cuisines, parse cost fields |
| 1.4 | Map raw rows → `Restaurant` model | `domain/models.py` | id, name, location, city, cuisines, rating, cost, votes |
| 1.5 | Implement `RestaurantRepository` | `data/repository.py` | `ensure_loaded()`, `get_all()`, `count()`; singleton or lazy load |
| 1.6 | Add optional disk cache | `data/repository.py` | Save preprocessed Parquet/pickle to `CACHE_DIR` after first run |
| 1.7 | Smoke test script | `tests/test_data_loader.py` | Assert load > 0 rows; required fields non-null for majority |

### Deliverables

- [ ] `data/loader.py`, `data/preprocessor.py`, `data/repository.py`
- [ ] `Restaurant` entity populated from real data
- [ ] Dataset exploration notes (columns used, dropped rows %)

### Acceptance criteria

- Dataset loads from: https://huggingface.co/datasets/ManikaSaini/zomato-restaurant-recommendation
- Preprocessed data includes: name, location, cuisine, cost, rating
- Second app start uses cache (if enabled) without re-downloading
- Repository returns consistent `Restaurant` objects

### Verification command (conceptual)

```bash
python -c "from data.repository import RestaurantRepository; r = RestaurantRepository(); r.ensure_loaded(); print(r.count())"
```

### Dependencies

- Phase 0 complete

---

## Phase 2: Domain Layer — Filtering & Candidate Preparation

**Goal:** Filter restaurants by user preferences deterministically; prepare compact candidate lists for the LLM.

**Maps to:** Context §3 Integration Layer (filter half) · Architecture §4.3 Domain Layer

**Duration:** 3–4 days

### Tasks

| # | Task | File(s) | Details |
|---|------|---------|---------|
| 2.1 | Finalize `UserPreferences` model | `domain/models.py` | location, budget_tier, cuisines[], min_rating, additional_tags[] |
| 2.2 | Implement `BudgetMapper` | `domain/budget_mapper.py` | Map low/medium/high to cost ranges using dataset percentiles or fixed bands |
| 2.3 | Implement location filter | `domain/filter_service.py` | Case-insensitive city/area match |
| 2.4 | Implement cuisine filter | `domain/filter_service.py` | Intersection with user cuisine list |
| 2.5 | Implement rating filter | `domain/filter_service.py` | `rating >= min_rating` |
| 2.6 | Implement budget filter | `domain/filter_service.py` | Use `BudgetMapper` cost ranges |
| 2.7 | Implement additional-tags pass-through | `domain/filter_service.py` | Keyword match if metadata exists; else defer to LLM prompt |
| 2.8 | Implement `CandidateSerializer` | `domain/filter_service.py` or `domain/serializer.py` | Top 20–50 by rating/votes; compact dict for prompt |
| 2.9 | Unit tests for filters | `tests/test_filter_service.py`, `tests/test_budget_mapper.py` | Delhi, Italian, rating 4.0, medium budget scenarios |

### Deliverables

- [ ] `domain/filter_service.py`, `domain/budget_mapper.py`
- [ ] Documented budget tier thresholds in code comments
- [ ] Unit tests with ≥80% coverage on filter logic

### Acceptance criteria

- Given sample preferences, filter returns only matching restaurants
- Empty filter result handled (returns `[]`, no crash)
- Candidate list capped at `MAX_CANDIDATES_FOR_LLM` (default 30)
- No LLM imports in domain layer

### Sample test scenarios

| Location | Cuisine | Min rating | Budget | Expected |
|----------|---------|------------|--------|----------|
| Bangalore | Italian | 4.0 | medium | Subset of Bangalore Italian restaurants ≥4.0 in cost band |
| Delhi | Chinese | 3.5 | low | Non-empty or empty with clear reason |
| InvalidCity | Any | 0 | high | Empty list |

### Dependencies

- Phase 1 complete (repository with loaded data)

---

## Phase 3: Integration Layer — LLM Recommendation Engine

**Goal:** Build prompt construction, LLM invocation, and response parsing with fallbacks.

**Maps to:** Context §4 Recommendation Engine · Architecture §4.4 Integration Layer

**Duration:** 3–4 days

### Tasks

| # | Task | File(s) | Details |
|---|------|---------|---------|
| 3.1 | Define LLM output JSON schema | `integration/schemas.py` or docstring | `{ recommendations: [{ restaurant_name, rank, explanation }], summary? }` |
| 3.2 | Implement `PromptBuilder` | `integration/prompt_builder.py` | System + preferences + candidates + task; constrain to CANDIDATES list only |
| 3.3 | Implement abstract `LLMClient` | `integration/llm_client.py` | `complete(prompt) → str`; provider switch via config |
| 3.4 | Implement provider adapter | `integration/llm_client.py` | OpenAI / Gemini / Ollama (at least one working) |
| 3.5 | Add retries and timeout | `integration/llm_client.py` | Exponential backoff; 30–60s timeout |
| 3.6 | Implement `ResponseParser` | `integration/response_parser.py` | Parse JSON; strip markdown fences; validate schema |
| 3.7 | Implement enrichment merge | `integration/response_parser.py` | Match by name → fill rating, cuisine, cost from dataset (never trust LLM numbers) |
| 3.8 | Implement fallback ranking | `integration/response_parser.py` | On parse/LLM failure: sort by rating + template explanation |
| 3.9 | Unit tests for parser | `tests/test_prompt_builder.py`, `tests/test_parser.py` | Valid JSON, fenced JSON, malformed, empty |

### Deliverables

- [ ] `integration/prompt_builder.py`, `integration/llm_client.py`, `integration/response_parser.py`
- [ ] Working LLM call with real API key (manual test)
- [ ] Fallback path tested without network (mock)

### Acceptance criteria

- LLM returns top N ranked restaurants with explanations
- Optional summary included when prompt requests it
- Parser never returns restaurants not in candidate list
- Rating and cost on final DTOs come from dataset, not LLM
- Invalid JSON triggers retry once, then fallback

### Manual test checklist

- [ ] Prompt renders with 5 sample candidates
- [ ] Live LLM call returns parseable JSON
- [ ] Fallback works when API key missing (mock mode)

### Dependencies

- Phase 2 complete (candidate serializer output)

---

## Phase 4: Application Layer — Orchestration

**Goal:** Wire all layers into a single `get_recommendations()` pipeline with validation and error handling.

**Maps to:** Architecture §4.2 Application Layer · Context end-to-end flow

**Duration:** 2–3 days

### Tasks

| # | Task | File(s) | Details |
|---|------|---------|---------|
| 4.1 | Implement `PreferenceValidator` | `app/validators.py` | Required fields; normalize budget enum; sanitize free text |
| 4.2 | Define `RecommendationResponse` DTO | `domain/models.py` | recommendations[] + optional summary + error/empty message |
| 4.3 | Implement `RecommendationOrchestrator` | `app/orchestrator.py` | Full sequence per architecture §4.2 |
| 4.4 | Handle zero candidates | `app/orchestrator.py` | Skip LLM; return helpful message |
| 4.5 | Add structured logging | `app/orchestrator.py` | Filter counts, LLM latency (optional) |
| 4.6 | Integration test | `tests/test_orchestrator.py` | Mock LLM; end-to-end with real repository (small sample) |
| 4.7 | CLI smoke entry | `app/main.py` | Accept prefs via args or stdin; print JSON results |

### Orchestrator sequence (implement in order)

```
1. validate(prefs) → UserPreferences
2. repository.ensure_loaded()
3. filter_service.filter(prefs) → candidates
4. if empty → return empty response
5. prompt = prompt_builder.build(prefs, candidates)
6. raw = llm_client.complete(prompt)
7. response = parser.parse(raw, candidates)
8. return RecommendationResponse
```

### Deliverables

- [ ] `app/orchestrator.py`, `app/validators.py`
- [ ] CLI or script demonstrating full pipeline without UI
- [ ] Integration test with mocked LLM

### Acceptance criteria

- Single function call produces final recommendation DTOs
- Empty filter does not call LLM
- LLM failure returns fallback rankings without crash
- All cross-cutting error cases from architecture §9.1 handled

### Dependencies

- Phases 1, 2, 3 complete

---

## Phase 5: Presentation Layer — User Interface

**Goal:** Collect user preferences and display recommendation cards with all required fields.

**Maps to:** Context §2 User Input · §5 Output Display · Architecture §4.1 Presentation Layer

**Duration:** 2–3 days

### Tasks

| # | Task | File(s) | Details |
|---|------|---------|---------|
| 5.1 | Choose UI framework | — | **Recommended:** Streamlit for fastest MVP |
| 5.2 | Build preference form | `presentation/ui.py` | Location, budget (select), cuisine (multi), min rating (slider), additional (text) |
| 5.3 | Wire form → orchestrator | `presentation/ui.py` | On submit, call `get_recommendations()` |
| 5.4 | Build results cards | `presentation/ui.py` | Name, cuisine, rating, cost, explanation, rank |
| 5.5 | Add loading states | `presentation/ui.py` | Spinner during dataset load + LLM call |
| 5.6 | Add error / empty states | `presentation/ui.py` | No matches, API failure, missing API key |
| 5.7 | Optional summary section | `presentation/ui.py` | Display LLM summary above cards |
| 5.8 | Entry point | `app/main.py` | `streamlit run app/main.py` |

### UI field mapping

| User input | Maps to `UserPreferences` |
|------------|---------------------------|
| City dropdown / text | `location` |
| Budget radio | `budget_tier`: low \| medium \| high |
| Cuisine multiselect | `cuisines[]` |
| Rating slider | `min_rating` |
| Additional preferences text | `additional_tags[]` (split by comma) |

### Deliverables

- [ ] Working Streamlit (or chosen) UI
- [ ] Demo flow: submit prefs → see top 5 cards with AI explanations

### Acceptance criteria

- All 5 output fields visible per recommendation (name, cuisine, rating, cost, explanation)
- Form validation prevents empty location
- User sees friendly message when no restaurants match
- App runnable via documented command in README

### Dependencies

- Phase 4 complete

---

## Phase 6: QA, Documentation & Delivery

**Goal:** Harden the application, complete documentation, and verify all success criteria from context.

**Duration:** 2–3 days

### Tasks

| # | Task | Details |
|---|------|---------|
| 6.1 | Expand unit test suite | Filter, budget, parser, validator |
| 6.2 | Manual E2E test matrix | 5+ preference combinations across cities/cuisines |
| 6.3 | Prompt tuning | Refine system prompt for consistent JSON and better explanations |
| 6.4 | Performance check | First load vs cached load timing; log candidate counts |
| 6.5 | Security review | `.env` only; input sanitization in prompts |
| 6.6 | Update README | Install, env setup, run UI, architecture link |
| 6.7 | Final demo script | Record steps or screenshot checklist for submission |
| 6.8 | Optional: deploy | Streamlit Cloud / local Docker (stretch) |

### Success criteria checklist (from context)

| Criterion | Verification |
|-----------|--------------|
| Uses Hugging Face Zomato dataset | Phase 1 loader URL confirmed in README |
| Preferences drive filtering | Phase 2 tests + manual UI test |
| LLM ranks and explains | Phase 3–5 live demo |
| Output shows name, cuisine, rating, cost, explanation | Phase 5 UI inspection |
| Readable, actionable results | Peer review or self-review of 3 sample runs |
| Graceful failures | Disconnect API key test; impossible filter test |

### Deliverables

- [ ] Test suite passes: `pytest tests/`
- [ ] Updated `README.md` with full setup and usage
- [ ] Demo-ready application
- [ ] Known limitations documented (e.g. additional tags without dataset flags)

### Dependencies

- Phases 0–5 complete

---

## Cross-Phase Dependency Graph

```mermaid
flowchart TD
    P0[Phase 0: Setup] --> P1[Phase 1: Data]
    P1 --> P2[Phase 2: Domain]
    P2 --> P3[Phase 3: LLM Integration]
    P3 --> P4[Phase 4: Orchestrator]
    P4 --> P5[Phase 5: UI]
    P5 --> P6[Phase 6: QA & Delivery]

    P2 -.->|candidate JSON| P3
    P3 -.->|parsed DTOs| P4
    P4 -.->|RecommendationResponse| P5
```

---

## Milestones

| Milestone | After phase | Demo capability |
|-----------|-------------|-----------------|
| **M1: Data ready** | Phase 1 | Print restaurant count and sample row |
| **M2: Smart filter** | Phase 2 | Print filtered candidates for test prefs (no LLM) |
| **M3: AI recommendations** | Phase 3 | CLI prints ranked list with explanations |
| **M4: Full pipeline** | Phase 4 | One command returns complete JSON response |
| **M5: User-facing app** | Phase 5 | Streamlit demo for stakeholders |
| **M6: Submission ready** | Phase 6 | Tests pass, README complete, success criteria met |

---

## Risk Register & Mitigations

| Risk | Impact | Mitigation | Phase |
|------|--------|------------|-------|
| Dataset schema differs from docs | High | Phase 1.1 exploration script first | 1 |
| Cost column not parseable | Medium | Flexible regex in preprocessor; document fallback tiers | 1, 2 |
| LLM returns invalid JSON | Medium | Schema in prompt; parser fallback; retry | 3 |
| API rate limits / cost | Medium | Cap candidates; use smaller model (gpt-4o-mini) | 3 |
| No matches for strict filters | Low | Empty state UX; suggest broader criteria | 4, 5 |
| Slow first HF download | Low | Disk cache; show loading in UI | 1, 5 |

---

## Optional Parallel Work (Time-Saving)

If working in a team of 2+, these can overlap **after Phase 1**:

| Track A | Track B |
|---------|---------|
| Phase 2 (filters) | Phase 3 prompt draft (mock candidates) |
| Phase 4 orchestrator | Phase 5 UI mock (static cards) |

Merge when Phase 2 outputs real candidates.

---

## File Checklist (Final State)

```
zomato-recommendation/
├── app/
│   ├── main.py              ✓ Phase 0, 5
│   ├── orchestrator.py      ✓ Phase 4
│   ├── config.py            ✓ Phase 0
│   └── validators.py        ✓ Phase 4
├── domain/
│   ├── models.py            ✓ Phase 0, 1, 2, 4
│   ├── filter_service.py    ✓ Phase 2
│   └── budget_mapper.py     ✓ Phase 2
├── data/
│   ├── loader.py            ✓ Phase 1
│   ├── preprocessor.py      ✓ Phase 1
│   └── repository.py        ✓ Phase 1
├── integration/
│   ├── prompt_builder.py    ✓ Phase 3
│   ├── llm_client.py        ✓ Phase 3
│   └── response_parser.py   ✓ Phase 3
├── presentation/
│   └── ui.py                ✓ Phase 5
├── tests/                   ✓ Phases 1–4, 6
├── Docs/
│   ├── context.md
│   ├── architecture.md
│   └── implementation-plan.md
├── requirements.txt         ✓ Phase 0
├── .env.example             ✓ Phase 0
└── README.md                ✓ Phase 0, 6
```

---

## Quick Start: What to Do Today

1. **Phase 0** — Create folders, `requirements.txt`, `config.py`, `.env.example`
2. **Phase 1.1** — Run a one-off script to inspect the Hugging Face dataset columns
3. **Phase 1.2–1.5** — Implement loader → preprocessor → repository
4. Stop and verify **Milestone M1** before moving to filters

---

## Related Documents

| Document | Role |
|----------|------|
| [`Docs/context.md`](context.md) | Goals, workflow, success criteria |
| [`Docs/architecture.md`](architecture.md) | Components, layers, schemas, error handling |
| [`Docs/implementation-plan.md`](implementation-plan.md) | This document — phased execution plan |
