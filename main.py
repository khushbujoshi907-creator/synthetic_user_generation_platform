
import argparse
import json
from pprint import pprint

from modules.module1 import generate_persona
from modules.module2 import generate_behavior
from modules.module3 import UserMemory
from modules.module4 import generate_psychology
from modules.module5 import SyntheticInterviewEngine
from modules.module6 import test_features, compare_features


DEFAULT_QUESTION = "What do you expect from this product?"


def generate_user(question=DEFAULT_QUESTION, seed=None):
    """
    Generate one complete synthetic user
    using all six project modules.
    """

    # Module 1: Generate persona
    user = generate_persona(seed=seed)

    # Module 2: Generate behaviour
    generate_behavior(user)

    # Module 4: Generate psychology
    user["psychology"] = generate_psychology(
        user,
        seed=seed
    )

    # Module 5: Conduct interview
    interview_engine = SyntheticInterviewEngine(
        seed=seed
    )

    interview = interview_engine.generate_answer(
        question,
        user
    )

    user["interview"] = interview

    # Module 3: Store persistent memory
    memory = UserMemory(
        user_id=user["user_id"]
    )

    memory.add_memory(
        question,
        interview["answer"]
    )

    user["memory"] = memory.show_memory()

    # Module 6: Evaluate product features
    user["feature_ratings"] = test_features(user)

    return user


def generate_users(count=1, question=DEFAULT_QUESTION, seed=None):
    """
    Generate multiple synthetic users.
    """

    if count < 1:
        raise ValueError("Count must be at least 1")

    users = []

    for index in range(count):

        user_seed = (
            seed + index
            if seed is not None
            else None
        )

        user = generate_user(
            question=question,
            seed=user_seed
        )

        users.append(user)

    return users


def main(argv=None):

    parser = argparse.ArgumentParser(
        description="AI-powered Synthetic User Generation Platform"
    )

    parser.add_argument(
        "--count",
        type=int,
        default=1,
        help="Number of synthetic users to generate"
    )

    parser.add_argument(
        "--question",
        default=DEFAULT_QUESTION,
        help="Product research interview question"
    )

    parser.add_argument(
        "--seed",
        type=int,
        help="Random seed for reproducibility"
    )

    parser.add_argument(
        "--format",
        choices=("text", "json"),
        default="text",
        help="Output format"
    )

    args = parser.parse_args(argv)

    if args.count < 1:
        parser.error("--count must be at least 1")

    if not args.question.strip():
        parser.error("Question cannot be empty")

    # Generate synthetic users
    users = generate_users(
        count=args.count,
        question=args.question,
        seed=args.seed
    )

    # Aggregate feature evaluation results
    all_feature_results = [
        user["feature_ratings"]
        for user in users
    ]

    feature_comparison = compare_features(
        all_feature_results
    )

    # Final research output
    result = {

        "project": "Synthetic User Generation Platform",

        "total_users": len(users),

        "research_question": args.question,

        "synthetic_users": users,

        "feature_comparison": feature_comparison

    }

    if args.format == "json":

        print(
            json.dumps(
                result,
                indent=2,
                ensure_ascii=False
            )
        )

    else:

        print("\nSYNTHETIC USER RESEARCH PLATFORM")
        print("=" * 55)

        print("\nTotal Users:", len(users))

        print("\nResearch Question:")
        print(args.question)

        for index, user in enumerate(users, start=1):

            print(f"\nUSER {index}")
            print("-" * 40)

            pprint(user, sort_dicts=False)

        print("\nFEATURE COMPARISON")
        print("=" * 55)

        pprint(feature_comparison, sort_dicts=False)

    return 0


def run_streamlit():
    from frontend.app import render_app

    render_app()


def _is_streamlit_session():
    try:
        from streamlit.runtime.scriptrunner import get_script_run_ctx
    except ImportError:
        return False

    return get_script_run_ctx(suppress_warning=True) is not None


if __name__ == "__main__":
    if _is_streamlit_session():
        run_streamlit()
    else:
        raise SystemExit(main())
