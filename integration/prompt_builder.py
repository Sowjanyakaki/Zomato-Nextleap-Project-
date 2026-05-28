"""Build structured prompts for the recommendation LLM."""

import json

from app.config import TOP_N_RECOMMENDATIONS
from domain.models import UserPreferences

SYSTEM_PROMPT = """You are a restaurant recommendation assistant for Zomato-style dining in India.

RULES:
1. Recommend ONLY restaurants from the CANDIDATES list. Never invent names.
2. Rank the top {top_n} options for the user's preferences.
3. For each pick, write a 1-2 sentence explanation referencing their location, cuisine, budget, or tags.
4. Return valid JSON only — no markdown, no extra text.

OUTPUT JSON SCHEMA:
{{
  "recommendations": [
    {{"restaurant_name": "<exact name from CANDIDATES>", "rank": 1, "explanation": "..."}}
  ],
  "summary": "<optional one sentence overview>"
}}
"""

RETRY_SUFFIX = (
    "\n\nIMPORTANT: Your previous response was invalid. "
    "Return ONLY valid JSON matching the schema above. No markdown fences."
)


class PromptBuilder:
    """Construct system and user messages for the LLM."""

    def build(
        self,
        preferences: UserPreferences,
        serialized_candidates: list[dict],
        top_n: int | None = None,
        retry: bool = False,
    ) -> tuple[str, str]:
        limit = top_n if top_n is not None else TOP_N_RECOMMENDATIONS
        system = SYSTEM_PROMPT.format(top_n=limit)

        prefs_payload = {
            "location": preferences.location,
            "budget_tier": preferences.budget_tier.value,
            "cuisines": preferences.cuisines,
            "min_rating": preferences.min_rating,
            "additional_tags": preferences.additional_tags,
        }

        user_parts = [
            "USER PREFERENCES:",
            json.dumps(prefs_payload, indent=2),
            "",
            f"CANDIDATES ({len(serialized_candidates)} restaurants):",
            json.dumps(serialized_candidates, indent=2),
            "",
            f"TASK: Rank the top {limit} restaurants and explain why each fits.",
        ]

        if retry:
            user_parts.append(RETRY_SUFFIX)

        return system, "\n".join(user_parts)
