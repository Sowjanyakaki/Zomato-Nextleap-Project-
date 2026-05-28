# Dataset Exploration Notes (Phase 1.1)

> **Source:** `ManikaSaini/zomato-restaurant-recommendation`  
> **URL:** https://huggingface.co/datasets/ManikaSaini/zomato-restaurant-recommendation

## Split & Size

| Property | Value |
|----------|-------|
| Split | `train` only |
| Total rows | 51,717 |

## Raw Columns

| Column | Type | Used in app | Notes |
|--------|------|-------------|-------|
| `name` | string | Yes | Restaurant name; 0% missing |
| `address` | string | Yes | Full address; city extracted from last segment |
| `location` | string | Yes | Area/locality (e.g. Banashankari, BTM); 21 null |
| `cuisines` | string | Yes | Comma-separated; 45 null |
| `rate` | string | Yes | Format `4.1/5`; 7,775 null/empty; 2,208 `"NEW"` |
| `approx_cost(for two people)` | string | Yes | Numeric string (e.g. `800`); 346 null |
| `votes` | int | Yes | Review votes; 0% missing |
| `rest_type` | string | Optional | e.g. Casual Dining |
| `online_order` | string | Optional | Yes/No → boolean |
| `url`, `phone`, `dish_liked`, etc. | string | No | Reserved for future |

## Null Rates (approximate)

| Field | Missing / empty |
|-------|-----------------|
| name | 0% |
| location | 0.04% |
| cuisines | 0.09% |
| rate | 15% |
| cost | 0.7% |
| address | 0% |

## City Extraction

- **Method:** Scan full `address` + `location` for Bangalore markers (`bangalore`, `bengaluru`, etc.)
- **Fallback:** `Bangalore` as default — this dataset is overwhelmingly Bangalore metro area
- **Aliases applied:** Bengaluru, Banglore, Bengalore, BTM Bangalore → `Bangalore`
- **Note:** Delhi, Mumbai, etc. are **not present** in this dataset. User-facing location filter should match `city` or `location` (area). Filtering by `Delhi` will return empty (INPUT-08).

## Rating Parsing

| Input | Parsed value |
|-------|--------------|
| `4.1/5` | `4.1` |
| `NEW` | `None` |
| empty / `-` | `None` |

## Cost Parsing

| Input | Parsed value |
|-------|--------------|
| `800` | `800` |
| `1,200` | `1200` |
| `300-400` | `350` (midpoint) |

No range strings with dash were found in the raw data, but parser supports them.

## Preprocessing Drops

| Rule | Reason |
|------|--------|
| Empty name | DATA-09 |
| Duplicate name + city + location | DATA-14 (~39,580 duplicate raw rows) |

**Final row count:** ~12,137 unique restaurants from 51,717 raw rows.

Rows **without** rating or cost are **kept** for flexible downstream filtering.

## Columns Mapped to `Restaurant` Model

```text
id              ← row index
name            ← name
city            ← extracted from address (+ aliases)
location        ← location (area)
address         ← address
cuisines        ← split cuisines string
rating          ← parsed rate
cost_for_two    ← parsed approx_cost
votes           ← votes
rest_type       ← rest_type
online_order    ← online_order
```

## Cache

- Path: `cache/restaurants.parquet` (configurable via `CACHE_DIR`)
- Second run loads from cache without Hugging Face download when `USE_CACHE=true`

## Regenerate Notes

```bash
python scripts/explore_dataset.py
```
