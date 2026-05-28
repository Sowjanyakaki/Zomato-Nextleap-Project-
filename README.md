# AI-Powered Restaurant Recommendation System (Zomato Use Case)

## Phase 4: Orchestration (Complete)

Single entry point wires validate → load → filter → Groq → response.

```bash
python -m app.main --location Bangalore --cuisines Italian --min-rating 4.0 --budget medium
python -m app.main -l BTM -c "North Indian" -b low --provider mock
```

```python
from app.orchestrator import RecommendationOrchestrator

orchestrator = RecommendationOrchestrator()
response = orchestrator.get_recommendations({
    "location": "Bangalore",
    "cuisines": ["Italian"],
    "min_rating": 4.0,
    "budget_tier": "medium",
})
```

## Phase 3: LLM with Groq (Complete)

Rank and explain recommendations using [Groq](https://console.groq.com).

### Setup

1. Copy `.env.example` to `.env`
2. Add your `GROQ_API_KEY` from https://console.groq.com/keys
3. `pip install -r requirements.txt`

### Run

```bash
# Full pipeline: filter + Groq
python scripts/try_llm.py

# Offline (no API key)
set LLM_PROVIDER=mock
python scripts/try_llm.py
```

### Config

| Variable | Default |
|----------|---------|
| `GROQ_API_KEY` | (required for live calls) |
| `GROQ_MODEL` | `llama-3.3-70b-versatile` |
| `LLM_PROVIDER` | `groq` |
| `TOP_N_RECOMMENDATIONS` | `5` |

## Phase 2: Domain Filtering (Complete)

Filter restaurants by location, cuisine, rating, and budget; serialize top candidates for the LLM.

```bash
python scripts/try_filter.py
```

```python
from data.repository import RestaurantRepository
from domain.filter_service import create_filter_service
from domain.models import BudgetTier, UserPreferences

repo = RestaurantRepository()
repo.ensure_loaded()
service = create_filter_service(repo.get_all())
prefs = UserPreferences(location="Bangalore", cuisines=["Italian"], min_rating=4.0, budget_tier=BudgetTier.MEDIUM)
result = service.filter(repo.get_all(), prefs)
print(len(result.candidates), result.serialized_candidates[:2])
```

## Phase 1: Data Layer (Complete)

Loads and preprocesses the [Zomato Hugging Face dataset](https://huggingface.co/datasets/ManikaSaini/zomato-restaurant-recommendation).

### Setup

```bash
pip install -r requirements.txt
```

### Verify data load

```bash
python -c "from data.repository import RestaurantRepository; r = RestaurantRepository(); r.ensure_loaded(); print(r.count())"
```

Expected: ~12,100 unique restaurants (after deduplication from 51,717 raw rows).

### Explore dataset

```bash
python scripts/explore_dataset.py
```

### Run tests

```bash
pytest tests/ -v
```

### Project structure (Phase 1)

```
data/loader.py          # Hugging Face load with retry
data/preprocessor.py    # Clean & map to Restaurant
data/repository.py      # Singleton repo + Parquet cache
domain/models.py        # Restaurant, PreprocessStats
```

See `Docs/dataset-notes.md` for schema details.
