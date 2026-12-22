"""Recommend restaurants from the command line.

Example: .venv\\Scripts\\python.exe scripts\\recommend_cli.py --location Koramangala
         --budget medium --cuisine Italian --min-rating 4 --extra "quick service"
"""

import argparse
import logging
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from pydantic import ValidationError  # noqa: E402

from src.config import load_settings  # noqa: E402
from src.llm.groq_client import GroqClient  # noqa: E402
from src.models import BudgetTier, RecommendationResult, UserPreferences  # noqa: E402
from src.recommender import recommend  # noqa: E402
from src.store import RestaurantStore, StoreError, UnknownValueError  # noqa: E402


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Recommend restaurants in Bangalore.")
    parser.add_argument("--location", required=True, help='an area, or "Bangalore" for all areas')
    parser.add_argument("--budget", required=True, choices=[tier.value for tier in BudgetTier])
    parser.add_argument("--cuisine", action="append", default=[], help="repeat for several")
    parser.add_argument("--min-rating", type=float, default=3.5)
    parser.add_argument("--extra", default="", help="other wishes; sent to Groq, so nothing private")
    parser.add_argument("--top-k", type=int, default=5, help="number of results, 1 to 10")
    parser.add_argument("--include-unrated", action="store_true")
    parser.add_argument("--verbose", action="store_true", help="show token usage and timing")
    return parser.parse_args()


def print_result(result: RecommendationResult) -> None:
    for notice in result.notices:
        print(f"Note: {notice}")
    if result.summary:
        print(f"\n{result.summary}")
    for item in result.recommendations:
        restaurant = item.restaurant
        rating = "Not yet rated" if restaurant.rating is None else f"{restaurant.rating:.1f}/5"
        cost = restaurant.cost_for_two
        print(f"\n{item.rank}. {restaurant.name} ({restaurant.location})")
        if item.unmet:
            print(f"   Near match: differs on {', '.join(item.unmet)}")
        print(f"   Cuisine: {', '.join(restaurant.cuisines)}")
        print(f"   Rating:  {rating} ({restaurant.votes:,} votes)")
        print(f"   Cost:    {'Not available' if cost is None else f'about ₹{cost:,} for two'}")
        print(f"   {'Why (AI)' if item.ai_explanation else 'From the data'}: {item.explanation}")


def main() -> int:
    for stream in (sys.stdout, sys.stderr):
        stream.reconfigure(encoding="utf-8")  # Windows consoles may not support ₹
    args = parse_args()
    logging.basicConfig(format="%(levelname)s: %(message)s")
    if args.verbose:
        logging.getLogger("src").setLevel(logging.INFO)
    try:
        preferences = UserPreferences(
            location=args.location,
            budget=args.budget,
            cuisines=args.cuisine,
            min_rating=args.min_rating,
            extra_preferences=args.extra,
            top_k=args.top_k,
            include_unrated=args.include_unrated,
        )
        settings = load_settings()
        result = recommend(RestaurantStore.load(), GroqClient(settings), preferences, settings)
    except ValidationError as error:
        for problem in error.errors():
            print(f"Error: {'.'.join(map(str, problem['loc']))}: {problem['msg']}", file=sys.stderr)
        return 1
    except (UnknownValueError, StoreError) as error:
        print(f"Error: {error}", file=sys.stderr)
        return 1
    print_result(result)
    return 0


if __name__ == "__main__":
    sys.exit(main())
