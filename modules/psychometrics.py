"""Persona-conditioned psychometric simulation.

Generates Big Five (OCEAN) trait scores for a synthetic persona and derives
consumer-psychology attributes from them. Trait priors are shifted by the
persona's occupation, age and interests, then perturbed with seeded noise, so
the same persona + seed always yields the same profile.

These are *simulated* research attributes. The priors are transparent
heuristics inspired by published personality/consumer-behaviour correlations;
they are not a validated psychometric instrument.
"""

from __future__ import annotations

import random
from typing import Any

BIG_FIVE = ("openness", "conscientiousness", "extraversion", "agreeableness", "neuroticism")

CONSUMER_TRAITS = (
    "risk_taking",
    "price_sensitivity",
    "brand_loyalty",
    "technology_adoption",
    "trust_level",
    "impulse_buying",
)

PURCHASE_MOTIVATIONS = (
    "Value for money",
    "Innovation & novelty",
    "Quality & reliability",
    "Convenience",
    "Social status",
)

_OCCUPATION_SHIFTS: dict[str, dict[str, float]] = {
    "student": {"openness": 0.10, "conscientiousness": -0.06, "extraversion": 0.04},
    "software engineer": {"openness": 0.10, "conscientiousness": 0.06, "extraversion": -0.06},
    "business owner": {"extraversion": 0.10, "conscientiousness": 0.08, "neuroticism": -0.04},
    "teacher": {"agreeableness": 0.10, "conscientiousness": 0.08},
    "marketing executive": {"extraversion": 0.12, "openness": 0.05},
    "healthcare professional": {"agreeableness": 0.10, "conscientiousness": 0.10},
    "designer": {"openness": 0.14, "conscientiousness": -0.02},
}

_INTEREST_SHIFTS: dict[str, dict[str, float]] = {
    "Technology": {"openness": 0.04},
    "Travel": {"openness": 0.06, "extraversion": 0.03},
    "Fitness": {"conscientiousness": 0.05, "neuroticism": -0.03},
    "Entertainment": {"extraversion": 0.04},
    "Gaming": {"openness": 0.03, "extraversion": -0.02},
    "Education": {"conscientiousness": 0.04, "openness": 0.03},
    "Fashion": {"extraversion": 0.04, "openness": 0.02},
    "Shopping": {"extraversion": 0.03, "conscientiousness": -0.03},
}

_INCOME_ORDER = ["Below 15000", "15000-30000", "30000-50000", "50000-80000", "Above 80000"]


def _clip(value: float, low: float = 0.02, high: float = 0.98) -> float:
    return max(low, min(high, value))


def level(score: float) -> str:
    """Map a 0-1 score to the low/medium/high vocabulary used by Module 4."""
    if score < 0.40:
        return "low"
    if score < 0.65:
        return "medium"
    return "high"


def normalize_level(value: Any, default: str = "Medium") -> str:
    """Return 'Low' / 'Medium' / 'High' regardless of the input's casing."""
    if not isinstance(value, str) or not value.strip():
        return default
    cleaned = value.strip().casefold()
    return {"low": "Low", "medium": "Medium", "high": "High"}.get(cleaned, default)


def income_index(income_range: Any) -> float:
    """Income range as 0-1 (Below 15000 = 0, Above 80000 = 1); 0.5 when unknown."""
    if income_range in _INCOME_ORDER:
        return _INCOME_ORDER.index(income_range) / (len(_INCOME_ORDER) - 1)
    return 0.5


def _rng_for(persona: dict[str, Any] | None, seed: Any) -> random.Random:
    if seed is not None:
        return random.Random(f"psychometrics:{seed}")
    user_id = (persona or {}).get("user_id")
    if user_id:
        # Stable per persona: the same user always gets the same profile.
        return random.Random(f"psychometrics:{user_id}")
    return random.Random()


def generate_big_five(persona: dict[str, Any] | None = None, seed: Any = None) -> dict[str, float]:
    """Return OCEAN scores in [0, 1], conditioned on persona attributes."""
    persona = persona or {}
    rng = _rng_for(persona, seed)
    scores = {trait: 0.5 for trait in BIG_FIVE}

    for trait, shift in _OCCUPATION_SHIFTS.get(str(persona.get("occupation", "")).casefold(), {}).items():
        scores[trait] += shift
    for interest in persona.get("interests") or []:
        for trait, shift in _INTEREST_SHIFTS.get(str(interest), {}).items():
            scores[trait] += shift

    age = persona.get("age")
    if isinstance(age, int) and not isinstance(age, bool):
        # Maturity effect: conscientiousness/agreeableness rise and
        # neuroticism/openness fall modestly with age.
        maturity = (min(max(age, 18), 75) - 35) / 40
        scores["conscientiousness"] += 0.08 * maturity
        scores["agreeableness"] += 0.05 * maturity
        scores["neuroticism"] -= 0.06 * maturity
        scores["openness"] -= 0.05 * maturity

    return {trait: round(_clip(value + rng.gauss(0, 0.11)), 2) for trait, value in scores.items()}


def derive_consumer_traits(persona: dict[str, Any], big_five: dict[str, float]) -> dict[str, float]:
    """Derive 0-1 consumer-behaviour scores from OCEAN traits and demographics."""
    o = big_five["openness"]
    c = big_five["conscientiousness"]
    e = big_five["extraversion"]
    a = big_five["agreeableness"]
    n = big_five["neuroticism"]
    interests = set(persona.get("interests") or [])
    age = persona.get("age") if isinstance(persona.get("age"), int) else 35
    youth = _clip((55 - age) / 37, 0.0, 1.0)
    income = income_index(persona.get("income_range"))
    tech_affinity = 1.0 if "Technology" in interests or "Gaming" in interests else 0.0
    tech_job = 1.0 if persona.get("occupation") in ("software engineer", "designer") else 0.0

    return {
        "risk_taking": round(_clip(0.45 * o + 0.30 * (1 - n) + 0.25 * youth), 2),
        "price_sensitivity": round(_clip(0.70 * (1 - income) + 0.20 * c + 0.10 * (1 - e)), 2),
        "brand_loyalty": round(_clip(0.40 * c + 0.35 * (1 - o) + 0.25 * (1 - youth)), 2),
        "technology_adoption": round(
            _clip(0.40 * o + 0.20 * youth + 0.25 * tech_affinity + 0.15 * tech_job), 2
        ),
        "trust_level": round(_clip(0.60 * a + 0.40 * (1 - n)), 2),
        "impulse_buying": round(
            _clip(0.40 * e + 0.40 * (1 - c) + 0.20 * (1.0 if "Shopping" in interests else 0.0)), 2
        ),
    }


def purchase_motivation(persona: dict[str, Any], big_five: dict[str, float], consumer: dict[str, float]) -> str:
    """Pick the dominant purchase motivation by comparing transparent scores."""
    candidates = {
        "Value for money": consumer["price_sensitivity"],
        "Innovation & novelty": 0.6 * big_five["openness"] + 0.4 * consumer["technology_adoption"],
        "Quality & reliability": 0.6 * big_five["conscientiousness"] + 0.4 * income_index(persona.get("income_range")),
        "Convenience": 0.5 * (1 - big_five["conscientiousness"]) + 0.5 * consumer["impulse_buying"],
        "Social status": 0.6 * big_five["extraversion"] + 0.4 * income_index(persona.get("income_range")) - 0.15,
    }
    return max(candidates, key=candidates.get)


def build_psychological_profile(persona: dict[str, Any] | None = None, seed: Any = None) -> dict[str, Any]:
    """Full profile: OCEAN scores, numeric consumer scores and level labels."""
    persona = persona or {}
    big_five = generate_big_five(persona, seed=seed)
    consumer = derive_consumer_traits(persona, big_five)
    # Keep Module 2's income-derived price sensitivity authoritative when present
    # so the two modules never contradict each other.
    module2_price = persona.get("price_sensitivity")
    price_level = (
        normalize_level(module2_price).casefold()
        if isinstance(module2_price, str) and module2_price.strip()
        else level(consumer["price_sensitivity"])
    )
    # Keep the numeric score inside the band of the label it is shown with
    # (low < 0.40 <= medium < 0.65 <= high), so charts and labels agree.
    low, high = {"low": (0.02, 0.39), "medium": (0.40, 0.64), "high": (0.65, 0.98)}[price_level]
    consumer["price_sensitivity"] = round(min(high, max(low, consumer["price_sensitivity"])), 2)
    profile = {
        "risk_taking": level(consumer["risk_taking"]),
        "price_sensitivity": price_level,
        "brand_loyalty": level(consumer["brand_loyalty"]),
        "technology_adoption": level(consumer["technology_adoption"]),
        "trust_level": level(consumer["trust_level"]),
        "impulse_buying": level(consumer["impulse_buying"]),
        "purchase_motivation": purchase_motivation(persona, big_five, consumer),
        "big_five": big_five,
        "trait_scores": consumer,
        "method": "Persona-conditioned psychometric simulation (heuristic priors + seeded noise)",
    }
    return profile
