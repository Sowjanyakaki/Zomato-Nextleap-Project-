"""CLI entry point for the restaurant recommendation pipeline."""

import argparse
import json
import logging
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from app.orchestrator import RecommendationOrchestrator


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="AI-powered restaurant recommendations (Zomato use case)"
    )
    parser.add_argument("--location", "-l", required=True, help="City or area (e.g. Bangalore, BTM)")
    parser.add_argument(
        "--budget",
        "-b",
        default="medium",
        choices=["low", "medium", "high"],
        help="Budget tier",
    )
    parser.add_argument(
        "--cuisines",
        "-c",
        default="",
        help="Comma-separated cuisines (e.g. Italian,Chinese). Empty = all.",
    )
    parser.add_argument("--min-rating", "-r", type=float, default=0.0, help="Minimum rating 0-5")
    parser.add_argument(
        "--tags",
        "-t",
        default="",
        help="Comma-separated additional preferences (e.g. family-friendly)",
    )
    parser.add_argument(
        "--provider",
        default=None,
        help="LLM provider override: groq | mock (default from LLM_PROVIDER env)",
    )
    parser.add_argument("-v", "--verbose", action="store_true", help="Enable debug logging")
    return parser


def main() -> int:
    args = _build_parser().parse_args()
    logging.basicConfig(
        level=logging.DEBUG if args.verbose else logging.INFO,
        format="%(levelname)s %(name)s: %(message)s",
    )

    cuisines = [c.strip() for c in args.cuisines.split(",") if c.strip()] if args.cuisines else []
    tags = [t.strip() for t in args.tags.split(",") if t.strip()] if args.tags else []

    prefs = {
        "location": args.location,
        "budget_tier": args.budget,
        "cuisines": cuisines,
        "min_rating": args.min_rating,
        "additional_tags": tags,
    }

    llm_client = None
    if args.provider:
        import os

        os.environ["LLM_PROVIDER"] = args.provider
        from integration.llm_client import create_llm_client

        llm_client = create_llm_client(args.provider)

    orchestrator = RecommendationOrchestrator(llm_client=llm_client)
    response = orchestrator.get_recommendations(prefs)

    output = response.model_dump()
    text = json.dumps(output, indent=2, ensure_ascii=False)
    try:
        print(text)
    except UnicodeEncodeError:
        print(text.encode("ascii", errors="replace").decode("ascii"))
    return 0 if response.recommendations or response.message else 1


if __name__ == "__main__":
    is_streamlit = False
    try:
        from streamlit.runtime.scriptrunner import get_script_run_ctx
        if get_script_run_ctx() is not None:
            is_streamlit = True
    except ImportError:
        pass

    if is_streamlit:
        from presentation.ui import render_ui
        render_ui()
    else:
        raise SystemExit(main())
