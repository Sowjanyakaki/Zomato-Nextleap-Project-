# Project Context: AI-Powered Restaurant Recommendation System (Zomato Use Case)

## Overview

Build an **AI-powered restaurant recommendation service** inspired by Zomato. The system suggests restaurants based on user preferences by combining **structured restaurant data** with a **Large Language Model (LLM)** to produce personalized, human-like recommendations.

## Objective

Design and implement an application that:

1. Accepts user preferences (location, budget, cuisine, ratings, and more)
2. Uses a real-world restaurant dataset
3. Uses an LLM to generate personalized, natural-language recommendations
4. Displays clear, useful results to the user

## Data Source

| Item | Detail |
|------|--------|
| Dataset | Zomato restaurant data on Hugging Face |
| URL | https://huggingface.co/datasets/ManikaSaini/zomato-restaurant-recommendation |
| Relevant fields | Restaurant name, location, cuisine, cost, rating, and related attributes |

## System Workflow

### 1. Data Ingestion

- Load and preprocess the Zomato dataset from Hugging Face
- Extract fields needed for filtering and display (name, location, cuisine, cost, rating, etc.)

### 2. User Input

Collect preferences including:

| Preference | Examples |
|------------|----------|
| Location | Delhi, Bangalore |
| Budget | low, medium, high |
| Cuisine | Italian, Chinese |
| Minimum rating | Numeric threshold |
| Additional | family-friendly, quick service, etc. |

### 3. Integration Layer

- Filter and prepare restaurant records that match user input
- Pass structured candidate results into an LLM prompt
- Design prompts so the LLM can reason over options and rank them

### 4. Recommendation Engine (LLM)

The LLM should:

- Rank restaurants against user preferences
- Explain why each recommendation fits
- Optionally summarize the overall set of choices

### 5. Output Display

Present top recommendations in a user-friendly format with:

- Restaurant name
- Cuisine
- Rating
- Estimated cost
- AI-generated explanation (why it was recommended)

## Architecture Summary

```
User preferences → Filter dataset → Structured candidates → LLM (rank + explain) → Formatted UI output
```

## Key Technical Requirements

- **Structured filtering** before LLM calls (location, budget, cuisine, rating, extras)
- **Prompt engineering** for ranking, reasoning, and explanations
- **End-to-end flow**: ingest → input → filter → LLM → display
- **User-facing clarity**: each recommendation should be understandable without reading raw data

## Success Criteria

- Recommendations align with stated preferences
- Results are ranked and explained in natural language
- Output is readable and actionable (name, cuisine, rating, cost, explanation)
- Pipeline uses the specified Hugging Face Zomato dataset

## Source Document

This context is derived from `Docs/Problemstatement.txt`.
