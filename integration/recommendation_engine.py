"""Orchestrate prompt → Groq LLM → parse with retry and fallback."""

import logging

from app.config import TOP_N_RECOMMENDATIONS
from domain.models import RecommendationResponse, Restaurant, UserPreferences
from integration.llm_client import LLMClient, LLMError, create_llm_client
from integration.prompt_builder import PromptBuilder
from integration.response_parser import ParseError, ResponseParser

logger = logging.getLogger(__name__)


class RecommendationEngine:
    """
    Generate ranked recommendations with explanations via Groq.

    Flow: build prompt → call LLM → parse & enrich → retry once → fallback.
    """

    def __init__(
        self,
        llm_client: LLMClient | None = None,
        prompt_builder: PromptBuilder | None = None,
        response_parser: ResponseParser | None = None,
    ) -> None:
        self._llm = llm_client or create_llm_client()
        self._prompt_builder = prompt_builder or PromptBuilder()
        self._parser = response_parser or ResponseParser()

    def recommend(
        self,
        preferences: UserPreferences,
        candidates: list[Restaurant],
        serialized_candidates: list[dict] | None = None,
        top_n: int | None = None,
    ) -> RecommendationResponse:
        if not candidates:
            return RecommendationResponse(
                recommendations=[],
                message="No candidates to recommend.",
            )

        limit = top_n if top_n is not None else TOP_N_RECOMMENDATIONS
        serialized = serialized_candidates
        if serialized is None:
            from domain.serializer import CandidateSerializer

            serialized = CandidateSerializer.serialize(candidates, preferences)

        system, user = self._prompt_builder.build(
            preferences, serialized, top_n=limit, retry=False
        )

        try:
            raw = self._llm.complete(system, user)
            return self._parser.parse(raw, candidates, preferences, top_n=limit)
        except ParseError as exc:
            logger.warning("Parse failed, retrying once: %s", exc)
            try:
                _, user_retry = self._prompt_builder.build(
                    preferences, serialized, top_n=limit, retry=True
                )
                raw = self._llm.complete(system, user_retry)
                return self._parser.parse(raw, candidates, preferences, top_n=limit)
            except (ParseError, LLMError) as retry_exc:
                logger.warning("Retry failed, using fallback: %s", retry_exc)
                return self._parser.fallback(candidates, preferences, top_n=limit)
        except LLMError as exc:
            logger.warning("LLM failed, using fallback: %s", exc)
            return self._parser.fallback(candidates, preferences, top_n=limit)
