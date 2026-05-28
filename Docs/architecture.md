# System Architecture: AI-Powered Restaurant Recommendation System

> **Source:** Derived from [`Docs/context.md`](context.md) and the Zomato use-case problem statement.

---

## 1. Executive Summary

This document describes the technical architecture for an **AI-powered restaurant recommendation service** inspired by Zomato. The system combines:

1. **Structured data** — Zomato restaurant records from Hugging Face
2. **Deterministic filtering** — Rule-based narrowing by user preferences
3. **LLM reasoning** — Ranking, explanation, and optional summarization
4. **Presentation layer** — Human-readable recommendation cards

The design follows a **retrieve-then-reason** pattern: filter candidates in code first, then delegate judgment and natural-language output to the LLM. This reduces token cost, improves latency, and keeps recommendations grounded in real dataset fields.

---

## 2. Architectural Goals

| Goal | How the architecture supports it |
|------|----------------------------------|
| Preference alignment | Hard filters on location, budget, cuisine, rating before LLM |
| Explainability | LLM generates per-restaurant “why this fits” text from structured context |
| Grounded recommendations | LLM only sees pre-filtered records from the official dataset |
| Clarity for end users | UI renders fixed fields + AI explanation in a consistent card layout |
| Maintainability | Clear separation: ingestion, domain logic, integration, LLM, presentation |

---

## 3. High-Level Architecture

### 3.1 Logical View

```mermaid
flowchart TB
    subgraph Presentation["Presentation Layer"]
        UI[Web / CLI UI]
    end

    subgraph Application["Application Layer"]
        API[Recommendation API / Orchestrator]
        Prefs[Preference Validator]
    end

    subgraph Domain["Domain Layer"]
        Filter[Restaurant Filter Service]
        RankPrep[Candidate Serializer]
    end

    subgraph Integration["Integration Layer"]
        Prompt[Prompt Builder]
        LLM[LLM Client]
        Parser[Response Parser]
    end

    subgraph Data["Data Layer"]
        HF[Hugging Face Dataset Loader]
        Cache[(In-Memory / File Cache)]
        Repo[Restaurant Repository]
    end

    UI --> API
    API --> Prefs
    Prefs --> Filter
    Filter --> Repo
    Repo --> Cache
    Cache --> HF
    Filter --> RankPrep
    RankPrep --> Prompt
    Prompt --> LLM
    LLM --> Parser
    Parser --> API
    API --> UI
```

### 3.2 End-to-End Data Flow

```
┌─────────────┐     ┌──────────────┐     ┌─────────────────┐     ┌─────────────┐     ┌──────────────┐
│ User Input  │────▶│ Validate &   │────▶│ Filter Dataset  │────▶│ Build LLM   │────▶│ Parse & Map  │
│ (prefs)     │     │ Normalize    │     │ (candidates)    │     │ Prompt        │     │ to DTOs      │
└─────────────┘     └──────────────┘     └─────────────────┘     └─────────────┘     └──────────────┘
                                                                                              │
                                                                                              ▼
                       ┌──────────────┐     ┌─────────────────┐     ┌─────────────┐
                       │ Display Cards│◀────│ Optional Summary│◀────│ LLM Rank +  │
                       │ (UI)         │     │                 │     │ Explain     │
                       └──────────────┘     └─────────────────┘     └─────────────┘
```

---

## 4. Layered Architecture

### 4.1 Presentation Layer

**Responsibility:** Collect user preferences and render recommendation results.

| Component | Description |
|-----------|-------------|
| Preference form | Inputs for location, budget, cuisine, min rating, optional tags |
| Results view | Cards showing name, cuisine, rating, cost, AI explanation |
| Loading / error states | Feedback during dataset load and LLM calls |

**Recommended interfaces:**

- **Web UI** — Streamlit, Gradio, or React + REST (good for demos and coursework)
- **CLI** — Optional thin client for scripting and tests

**Output contract (per recommendation):**

```json
{
  "restaurant_name": "string",
  "cuisine": "string",
  "rating": "number",
  "estimated_cost": "string | number",
  "explanation": "string",
  "rank": "number"
}
```

---

### 4.2 Application Layer

**Responsibility:** Orchestrate the recommendation pipeline; no business rules about restaurants beyond coordination.

| Component | Role |
|-----------|------|
| `RecommendationOrchestrator` | Single entry point: `get_recommendations(preferences) → RecommendationResponse` |
| `PreferenceValidator` | Validate required fields, normalize enums (budget: low/medium/high) |
| `RecommendationResponse` | Top-N list + optional summary string |

**Orchestration sequence:**

1. Validate and normalize user preferences
2. Ensure dataset is loaded (lazy or startup)
3. Invoke filter service → candidate list
4. If zero candidates → return empty state with message (skip LLM)
5. Serialize candidates → invoke integration layer
6. Parse LLM output → map to display DTOs
7. Return to presentation layer

---

### 4.3 Domain Layer

**Responsibility:** Restaurant data model, filtering logic, and candidate preparation. **No LLM calls here.**

#### 4.3.1 Core Entities

| Entity | Fields (conceptual) |
|--------|---------------------|
| `Restaurant` | id, name, location, city/area, cuisines[], rating, cost_for_two, price_range, votes, etc. |
| `UserPreferences` | location, budget_tier, cuisines[], min_rating, additional_tags[] |
| `RestaurantCandidate` | subset of `Restaurant` fields sent to LLM |

#### 4.3.2 Restaurant Filter Service

Applies **deterministic filters** in order (order can be tuned for performance):

| Filter | Logic |
|--------|--------|
| Location | Match city/area/locality (case-insensitive, fuzzy optional) |
| Cuisine | Restaurant cuisines intersect user-selected cuisines |
| Minimum rating | `rating >= min_rating` |
| Budget | Map `low` / `medium` / `high` to cost bands using dataset cost fields |
| Additional tags | Keyword match on name, cuisine, or metadata if available; else pass to LLM only |

**Design note:** If the dataset lacks explicit “family-friendly” flags, document that **additional preferences** are primarily handled in the LLM prompt using available text fields—not invented attributes.

#### 4.3.3 Candidate Serializer

- Limit candidates sent to LLM (e.g. top 20–50 by rating/votes) to control tokens
- Emit compact JSON or markdown table for the prompt
- Include only fields the LLM needs for ranking and explanation

---

### 4.4 Integration Layer

**Responsibility:** Bridge structured data and the LLM; prompt design and response parsing.

#### 4.4.1 Prompt Builder

Constructs a structured prompt containing:

1. **System instructions** — Role, output format (JSON schema), constraints (only recommend from provided list)
2. **User preferences** — Normalized preference object
3. **Candidate restaurants** — Serialized list from filter step
4. **Task** — Rank top N, explain each, optionally summarize

**Example prompt structure (conceptual):**

```
[System]
You are a restaurant recommendation assistant. Only recommend restaurants from the CANDIDATES list.
Return valid JSON matching the schema: { recommendations: [...], summary?: string }

[User Preferences]
{ location, budget, cuisines, min_rating, additional: [...] }

[CANDIDATES]
[ { name, location, cuisine, rating, cost }, ... ]

[Task]
Rank the top 5 restaurants for these preferences. For each, provide a 1–2 sentence explanation.
```

#### 4.4.2 LLM Client

| Concern | Approach |
|---------|----------|
| Provider | OpenAI, Anthropic, Google Gemini, or local Ollama (config via env) |
| Interface | Abstract `LLMClient.complete(prompt) → string` |
| Retries | Exponential backoff on rate limits / timeouts |
| Timeouts | Configurable (e.g. 30–60s) |

#### 4.4.3 Response Parser

- Parse JSON from LLM response (handle markdown code fences)
- Validate against schema; fall back to rule-based ranking if parse fails
- Merge LLM ranks with dataset fields for final DTOs (never trust LLM for numeric rating/cost—use source data)

---

### 4.5 Data Layer

**Responsibility:** Load, cache, and query the Zomato dataset.

| Component | Description |
|-----------|-------------|
| `DatasetLoader` | Load from Hugging Face: `ManikaSaini/zomato-restaurant-recommendation` |
| `Preprocessor` | Clean nulls, normalize location/cuisine strings, parse ratings and costs |
| `RestaurantRepository` | In-memory list or DataFrame with query methods |
| `Cache` | Optional pickle/Parquet cache after first load to avoid repeated HF downloads |

**Dataset source:**

- URL: https://huggingface.co/datasets/ManikaSaini/zomato-restaurant-recommendation
- Loader: `datasets.load_dataset(...)` or `pandas` via Hugging Face `datasets` library

**Preprocessing checklist:**

- Strip whitespace from text fields
- Coerce rating to float; drop or impute invalid rows
- Normalize cuisine (split multi-cuisine strings, lowercase for matching)
- Map cost fields to budget tiers for filtering
- Deduplicate by restaurant name + location if needed

---

## 5. Component Interaction (Sequence Diagram)

```mermaid
sequenceDiagram
    actor User
    participant UI as Presentation
    participant Orch as Orchestrator
    participant Val as Validator
    participant Fil as Filter Service
    participant Repo as Repository
    participant Prompt as Prompt Builder
    participant LLM as LLM Client
    participant Par as Response Parser

    User->>UI: Submit preferences
    UI->>Orch: get_recommendations(prefs)
    Orch->>Val: validate(prefs)
    Val-->>Orch: UserPreferences
    Orch->>Repo: ensure_loaded()
    Repo-->>Orch: ready
    Orch->>Fil: filter(prefs)
    Fil->>Repo: get_all() / query
    Repo-->>Fil: restaurants
    Fil-->>Orch: candidates[]

    alt no candidates
        Orch-->>UI: empty result
    else has candidates
        Orch->>Prompt: build(prefs, candidates)
        Prompt-->>Orch: prompt
        Orch->>LLM: complete(prompt)
        LLM-->>Orch: raw response
        Orch->>Par: parse(raw, candidates)
        Par-->>Orch: RecommendationResponse
        Orch-->>UI: recommendations + summary
    end

    UI-->>User: Display cards
```

---

## 6. Recommended Project Structure

```
zomato-recommendation/
├── app/
│   ├── main.py                 # Entry (Streamlit / FastAPI / CLI)
│   ├── orchestrator.py         # Pipeline coordination
│   └── config.py               # Env-based settings
├── domain/
│   ├── models.py               # Restaurant, UserPreferences, DTOs
│   ├── filter_service.py       # Deterministic filtering
│   └── budget_mapper.py        # low/medium/high → cost ranges
├── data/
│   ├── loader.py               # Hugging Face load
│   ├── preprocessor.py         # Cleaning & normalization
│   └── repository.py           # Query interface
├── integration/
│   ├── prompt_builder.py
│   ├── llm_client.py
│   └── response_parser.py
├── presentation/
│   └── ui.py                   # Forms & result cards
├── tests/
│   ├── test_filter_service.py
│   ├── test_prompt_builder.py
│   └── test_parser.py
├── Docs/
│   ├── context.md
│   ├── architecture.md
│   └── Problemstatement.txt
├── requirements.txt
├── .env.example                # API keys (not committed)
└── README.md
```

---

## 7. Technology Stack (Suggested)

| Layer | Options | Notes |
|-------|---------|-------|
| Language | Python 3.10+ | Strong HF + LLM ecosystem |
| Dataset | `datasets`, `pandas` | Hugging Face integration |
| LLM SDK | `openai`, `anthropic`, `google-generativeai` | Pluggable behind interface |
| Web UI | Streamlit (fastest) or FastAPI + React | Match team skill |
| Config | `pydantic-settings`, `python-dotenv` | Secrets via environment |
| Testing | `pytest` | Unit tests for filter + parser |

---

## 8. Configuration & Environment

| Variable | Purpose |
|----------|---------|
| `LLM_PROVIDER` | openai \| anthropic \| gemini \| ollama |
| `LLM_API_KEY` | Provider API key |
| `LLM_MODEL` | Model name (e.g. gpt-4o-mini) |
| `MAX_CANDIDATES_FOR_LLM` | Cap candidates in prompt (default: 30) |
| `TOP_N_RECOMMENDATIONS` | Final count shown to user (default: 5) |
| `HF_DATASET_NAME` | Override dataset id if needed |
| `CACHE_DIR` | Local path for preprocessed cache |

---

## 9. Cross-Cutting Concerns

### 9.1 Error Handling

| Scenario | Behavior |
|----------|----------|
| Dataset download fails | Retry; show user-friendly error with HF link |
| No restaurants match filters | Return message suggesting broader criteria; do not call LLM |
| LLM timeout / failure | Fallback: sort candidates by rating, generic explanation template |
| Invalid LLM JSON | Retry once with “JSON only”; else fallback ranking |

### 9.2 Security

- Store API keys in `.env`; never commit secrets
- Do not send user PII beyond preferences to LLM unless required
- Sanitize user free-text inputs before embedding in prompts (injection mitigation)

### 9.3 Performance

- Load dataset once at startup or lazy singleton
- Pre-filter aggressively before LLM
- Cache preprocessed DataFrame locally after first run
- Limit prompt size via `MAX_CANDIDATES_FOR_LLM`

### 9.4 Observability (Optional)

- Log filter counts: total → after each filter stage
- Log prompt token estimate and LLM latency
- Structured logs for debugging ranking quality

---

## 10. Budget Tier Mapping (Domain Logic)

Because user budget is **low / medium / high**, the domain layer should map dataset cost fields to tiers:

```mermaid
flowchart LR
    Prefs[User: budget=medium] --> Mapper[BudgetMapper]
    Mapper --> Range[Cost range e.g. 300–700]
    Range --> Filter[Filter restaurants where cost in range]
```

**Implementation approach:**

1. Inspect dataset cost column (`approx_cost(for two people)`, `average_cost`, etc.)
2. Compute percentiles (33/66) or fixed INR bands per city if data varies
3. Document thresholds in `budget_mapper.py` for transparency

---

## 11. LLM Output Schema

Enforce structured output for reliable parsing:

```json
{
  "recommendations": [
    {
      "restaurant_name": "Example Bistro",
      "rank": 1,
      "explanation": "Matches your Italian preference and high rating in Bangalore."
    }
  ],
  "summary": "These options balance your medium budget with top ratings in your area."
}
```

**Post-processing rule:** After parsing, **enrich** each item from the candidate `Restaurant` record by name match (rating, cuisine, cost)—do not rely on LLM-extracted numbers.

---

## 12. Deployment Architecture

### 12.1 Local / Demo

```mermaid
flowchart LR
    Dev[Developer Machine] --> App[Streamlit / FastAPI]
    App --> HF[Hugging Face Hub]
    App --> LLM_API[LLM Provider API]
```

### 12.2 Cloud (Optional Extension)

```mermaid
flowchart TB
    User[Browser] --> CDN[Static UI]
    CDN --> API[Cloud Run / Render / Railway]
    API --> Cache[(Redis / disk cache)]
    API --> HF
    API --> LLM_API
```

For coursework, **local Streamlit + HF + cloud LLM** is usually sufficient.

---

## 13. Testing Strategy

| Test type | Target |
|-----------|--------|
| Unit | `FilterService` — location, cuisine, rating, budget |
| Unit | `BudgetMapper` — tier boundaries |
| Unit | `ResponseParser` — valid JSON, fenced JSON, malformed |
| Integration | Loader + preprocessor on small HF sample |
| Manual | End-to-end preference scenarios (Delhi + Italian + high rating) |

---

## 14. Mapping to Context Workflow

| Context workflow step | Architecture component(s) |
|-----------------------|-------------------------|
| 1. Data Ingestion | `DatasetLoader`, `Preprocessor`, `RestaurantRepository` |
| 2. User Input | Presentation layer + `PreferenceValidator` |
| 3. Integration Layer | `FilterService`, `CandidateSerializer`, `PromptBuilder` |
| 4. Recommendation Engine | `LLMClient`, `ResponseParser` |
| 5. Output Display | Presentation layer + `RecommendationResponse` DTOs |

---

## 15. Success Criteria (Architecture Alignment)

From project context, the architecture is successful when:

- [ ] All recommendations originate from the Hugging Face Zomato dataset
- [ ] User preferences drive deterministic pre-filtering
- [ ] LLM provides ranking, explanations, and optional summary
- [ ] UI shows name, cuisine, rating, cost, and AI explanation
- [ ] Failures degrade gracefully without crashing the app

---

## 16. Future Extensions (Out of Scope for MVP)

- User accounts and saved preference profiles
- Vector search (embeddings) for semantic “vibe” matching
- Multi-turn chat (“show me something cheaper”)
- A/B testing of prompt templates
- Feedback loop to tune filters and prompts

---

## 17. Related Documents

| Document | Purpose |
|----------|---------|
| [`Docs/context.md`](context.md) | Project goals, workflow, success criteria |
| [`Docs/Problemstatement.txt`](Problemstatement.txt) | Original problem statement |
| `Docs/architecture.md` | This document — technical design |
