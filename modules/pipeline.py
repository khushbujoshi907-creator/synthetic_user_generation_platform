"""Single enrichment pipeline shared by the CLI and the web app.

Before this module the persona -> behaviour -> psychology -> interview ->
feature-evaluation chain was duplicated in ``main.py`` and
``frontend/data.py`` with slightly different behaviour (the web app ignored
seeds, and its segment filter produced segments that contradicted income).
"""

from __future__ import annotations

import random
from datetime import datetime, timezone
from typing import Any, Callable

from modules.module1 import INCOME_RANGES, OCCUPATIONS, generate_persona
from modules.module2 import generate_behavior
from modules.module4 import generate_psychology
from modules.module5 import SyntheticInterviewEngine
from modules.module6 import test_features

DEFAULT_QUESTION = "What would make this product valuable to you?"

SEGMENT_INCOMES = {
    "Budget Customer": ["Below 15000"],
    "Regular Customer": ["15000-30000", "30000-50000", "50000-80000"],
    "Premium Customer": ["Above 80000"],
    "Occasional Customer": INCOME_RANGES,
}


def enrich_persona(
    persona: dict[str, Any],
    question: str = DEFAULT_QUESTION,
    seed: int | None = None,
    features: list[str] | None = None,
    interviewer: Callable[[str, dict[str, Any]], dict[str, Any]] | None = None,
) -> dict[str, Any]:
    """Attach behaviour, psychology, an interview answer and feature ratings."""
    if not isinstance(persona, dict):
        raise ValueError("Persona must be a dictionary.")
    if not isinstance(question, str) or not question.strip():
        raise ValueError("Enter a research question before enriching a persona.")
    generate_behavior(persona)
    persona["psychology"] = generate_psychology(persona, seed=seed)
    if interviewer is None:
        persona["interview"] = SyntheticInterviewEngine(seed=seed).generate_answer(question.strip(), persona)
    else:
        persona["interview"] = interviewer(question.strip(), persona)
    persona["feature_ratings"] = test_features(persona, features)
    persona.setdefault("created_at", datetime.now(timezone.utc).isoformat())
    return persona


def generate_cohort(
    count: int,
    question: str = DEFAULT_QUESTION,
    occupation: str | None = None,
    age_range: tuple[int, int] = (18, 45),
    segment: str | None = None,
    seed: int | None = None,
) -> list[dict[str, Any]]:
    """Generate ``count`` fully enriched users with consistent filters."""
    if isinstance(count, bool) or not isinstance(count, int) or not 1 <= count <= 1000:
        raise ValueError("Choose between 1 and 1000 synthetic users.")
    low, high = age_range
    if low < 18 or high > 100 or low > high:
        raise ValueError("Choose a valid age range between 18 and 100.")
    if occupation is not None and occupation not in OCCUPATIONS:
        # Custom occupations are allowed; they simply use default priors.
        occupation = occupation.strip() or None
    if segment is not None and segment not in SEGMENT_INCOMES:
        raise ValueError(f"Unknown customer segment: {segment}")

    rng = random.Random(seed)
    users = []
    for index in range(count):
        user_seed = None if seed is None else seed * 1000 + index
        persona = generate_persona(
            occupation=occupation,
            age=rng.randint(low, high),
            seed=user_seed,
        )
        if segment is not None:
            persona["income_range"] = rng.choice(SEGMENT_INCOMES[segment])
            persona["customer_segment"] = segment
        enrich_persona(persona, question, seed=user_seed)
        users.append(persona)
    return users
