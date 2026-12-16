"""Monte-Carlo user-journey simulation with drop-off prediction.

Module 7 returns the ordered step sequence for a persona. This engine walks
that sequence many times per persona. At every step it draws continuation
from a probability that depends on the step, the persona's simulated traits
and a product scenario (price level, UX friction, trust signals, discounts).
The result is a funnel with step-level drop-off, the main friction point
and a conversion rate per persona and per segment.

Probabilities are transparent heuristics, not fitted to observed analytics.
Simulated outcomes are also used as training data for the conversion model
in ``modules.ml_models``.
"""

from __future__ import annotations

import math
import random
from collections import Counter, defaultdict
from dataclasses import asdict, dataclass
from typing import Any

from modules.module7 import simulate_journey
from modules.psychometrics import income_index

# Baseline continuation odds per step, in logit space (sigmoid(2.2) ~ 0.90).
BASE_LOGIT = {
    "Open Application": 3.2,
    "Search Product": 2.2,
    "Check Discounts": 1.9,
    "Compare Prices": 1.8,
    "Add to Cart": 1.5,
    "Checkout": 1.9,
    "Payment": 2.6,
}

PRICE_LEVELS = {"Budget": 0.0, "Mid-range": 0.5, "Premium": 1.0}


@dataclass(frozen=True)
class Scenario:
    """Product context for a journey simulation."""

    name: str = "Baseline"
    price_level: str = "Mid-range"
    ux_friction: float = 0.3          # 0 = effortless, 1 = painful
    trust_signals: bool = True        # reviews, secure-payment badges, return policy
    discount_offered: bool = False
    guest_checkout: bool = True

    def validate(self) -> "Scenario":
        if self.price_level not in PRICE_LEVELS:
            raise ValueError(f"Price level must be one of {', '.join(PRICE_LEVELS)}.")
        if not 0.0 <= float(self.ux_friction) <= 1.0:
            raise ValueError("UX friction must be between 0 and 1.")
        if not str(self.name).strip():
            raise ValueError("Scenario name cannot be empty.")
        return self


def _scores(persona: dict[str, Any]) -> dict[str, float]:
    psychology = persona.get("psychology") or {}
    scores = dict(psychology.get("trait_scores") or {})
    big_five = psychology.get("big_five") or {}
    defaults = {
        "risk_taking": 0.5, "price_sensitivity": 1 - income_index(persona.get("income_range")),
        "brand_loyalty": 0.5, "technology_adoption": 0.5, "trust_level": 0.5, "impulse_buying": 0.5,
    }
    for key, value in defaults.items():
        scores.setdefault(key, value)
    scores["conscientiousness"] = big_five.get("conscientiousness", 0.5)
    scores["neuroticism"] = big_five.get("neuroticism", 0.5)
    return scores


def _sigmoid(value: float) -> float:
    return 1.0 / (1.0 + math.exp(-value))


def step_probability(step: str, persona: dict[str, Any], scenario: Scenario) -> float:
    """Probability that ``persona`` continues past ``step`` in ``scenario``.

    Effects are additive in logit space, so they combine smoothly and the
    probability always stays within (0, 1). Traits are centred at 0.5.
    """
    s = _scores(persona)
    price = PRICE_LEVELS[scenario.price_level]
    friction = float(scenario.ux_friction)
    z = BASE_LOGIT.get(step, 2.0)

    if step == "Open Application":
        z -= 0.8 * friction
    elif step == "Search Product":
        z += 2.0 * (s["technology_adoption"] - 0.5) - 2.0 * friction
    elif step == "Check Discounts":
        z += 1.0 if scenario.discount_offered else -0.4 - 1.5 * (s["price_sensitivity"] - 0.5)
    elif step == "Compare Prices":
        # Affordability gap: price level above what the persona is comfortable with.
        gap = max(0.0, price - (1.0 - s["price_sensitivity"]))
        z -= 3.5 * gap
        z += 1.2 * (s["brand_loyalty"] - 0.5)
        z += 0.6 if scenario.discount_offered else 0.0
    elif step == "Add to Cart":
        z += 2.5 * (s["impulse_buying"] - 0.5) + 1.0 * (s["risk_taking"] - 0.5)
        z -= 1.0 * friction + 1.5 * s["price_sensitivity"] * price
    elif step == "Checkout":
        z -= 2.5 * friction
        z += 0.5 if scenario.guest_checkout else -1.5 * (1.0 - s["conscientiousness"])
        z += 1.5 * (s["trust_level"] - 0.5)
    elif step == "Payment":
        z += 1.0 * (s["trust_level"] - 0.5) - 0.5 * friction
        if not scenario.trust_signals:
            z -= 3.0 * (1.0 - s["trust_level"]) + 1.0 * s["neuroticism"]

    return max(0.01, min(0.995, _sigmoid(z)))


def conversion_probability(persona: dict[str, Any], scenario: Scenario | None = None) -> float:
    """Exact simulator conversion probability: the product of step probabilities.

    Used as the Bayes-optimal reference ("oracle") when evaluating the trained
    ML model, which only sees persona features and noisy 0/1 outcomes.
    """
    scenario = (scenario or Scenario()).validate()
    budget = "Low" if persona.get("income_range") == "Below 15000" else "Standard"
    probability = 1.0
    for step in simulate_journey({**persona, "budget": persona.get("budget", budget)}):
        probability *= step_probability(step, persona, scenario)
    return probability


def simulate_session(persona: dict[str, Any], scenario: Scenario, rng: random.Random) -> dict[str, Any]:
    """One stochastic walk through the persona's journey."""
    budget = "Low" if persona.get("income_range") == "Below 15000" else "Standard"
    steps = simulate_journey({**persona, "budget": persona.get("budget", budget)})
    completed = []
    for step in steps:
        if rng.random() > step_probability(step, persona, scenario):
            return {"steps": steps, "completed": completed, "dropped_at": step, "converted": False}
        completed.append(step)
    return {"steps": steps, "completed": completed, "dropped_at": None, "converted": True}


def run_funnel(
    users: list[dict[str, Any]],
    scenario: Scenario | None = None,
    sessions_per_user: int = 200,
    seed: int | None = None,
) -> dict[str, Any]:
    """Simulate sessions for every user and aggregate the funnel."""
    if not users:
        raise ValueError("Select at least one synthetic user for the simulation.")
    if not 10 <= int(sessions_per_user) <= 5000:
        raise ValueError("Sessions per user must be between 10 and 5000.")
    scenario = (scenario or Scenario()).validate()
    rng = random.Random(seed)

    reached: Counter[str] = Counter()
    dropped: Counter[str] = Counter()
    planned: Counter[str] = Counter()   # sessions whose journey includes the step
    step_order: list[str] = []
    per_user = []
    per_segment: dict[str, list[int]] = defaultdict(lambda: [0, 0])

    for user in users:
        conversions = 0
        user_drops: Counter[str] = Counter()
        for _ in range(int(sessions_per_user)):
            session = simulate_session(user, scenario, rng)
            for step in session["steps"]:
                planned[step] += 1
                if step not in step_order:
                    step_order.append(step)
            for step in session["completed"]:
                reached[step] += 1
            if session["dropped_at"]:
                reached[session["dropped_at"]] += 1
                dropped[session["dropped_at"]] += 1
                user_drops[session["dropped_at"]] += 1
            conversions += session["converted"]
        rate = conversions / sessions_per_user
        segment = str(user.get("customer_segment", "Unspecified"))
        per_segment[segment][0] += conversions
        per_segment[segment][1] += sessions_per_user
        per_user.append({
            "user_id": user.get("user_id"),
            "user_name": user.get("name", "Synthetic user"),
            "segment": segment,
            "conversion_rate": round(rate, 4),
            "main_drop_off": user_drops.most_common(1)[0][0] if user_drops else None,
        })

    total_sessions = len(users) * int(sessions_per_user)
    canonical = list(BASE_LOGIT)
    step_order.sort(key=lambda step: canonical.index(step) if step in canonical else len(canonical))
    funnel = []
    for step in step_order:
        entered = reached[step]
        lost = dropped[step]
        funnel.append({
            "step": step,
            "entered": entered,
            "dropped": lost,
            "continued": entered - lost,
            "drop_off_rate": round(lost / entered, 4) if entered else 0.0,
            "share_of_sessions": round(entered / total_sessions, 4),
            # Optional steps (e.g. discount hunting) are only part of some journeys.
            "optional": planned[step] < total_sessions,
        })
    conversions = sum(row["conversion_rate"] * sessions_per_user for row in per_user)
    worst = max(funnel, key=lambda row: row["dropped"]) if funnel else None
    return {
        "scenario": asdict(scenario),
        "sessions_per_user": int(sessions_per_user),
        "total_sessions": total_sessions,
        "participants": len(users),
        "conversion_rate": round(conversions / total_sessions, 4),
        "funnel": funnel,
        "biggest_drop_off": worst["step"] if worst and worst["dropped"] else None,
        "per_user": sorted(per_user, key=lambda row: row["conversion_rate"]),
        "per_segment": {
            segment: round(values[0] / values[1], 4) for segment, values in per_segment.items()
        },
        "method": "Monte-Carlo simulation over trait-conditioned step probabilities (heuristic, not fitted).",
    }


def compare_scenarios(
    users: list[dict[str, Any]],
    scenario_a: Scenario,
    scenario_b: Scenario,
    sessions_per_user: int = 200,
    seed: int | None = None,
) -> dict[str, Any]:
    """Run two scenarios on the same users with common random numbers."""
    result_a = run_funnel(users, scenario_a, sessions_per_user, seed)
    result_b = run_funnel(users, scenario_b, sessions_per_user, seed)
    lift = result_b["conversion_rate"] - result_a["conversion_rate"]
    relative = lift / result_a["conversion_rate"] if result_a["conversion_rate"] else None
    return {
        "a": result_a,
        "b": result_b,
        "absolute_lift": round(lift, 4),
        "relative_lift": round(relative, 4) if relative is not None else None,
        "winner": scenario_b.name if lift > 0 else scenario_a.name if lift < 0 else "Tie",
    }
