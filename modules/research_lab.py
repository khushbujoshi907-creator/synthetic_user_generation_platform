"""Product research experiments on synthetic audiences.

1. ``run_concept_test``: paired A/B concept test. Every participant scores
   both concepts (within-subject design). Reports the paired t-test,
   Cohen's d_z, a 95% confidence interval for the mean difference, preference
   share and a segment breakdown.
2. ``run_pricing_study``: Van Westendorp Price Sensitivity Meter. Each
   persona answers the four classic price questions, derived from income,
   price sensitivity and concept appeal. Reports the curves, the optimal and
   indifference price points and the acceptable price range.

Statistical tests are computed correctly, but on *simulated* responses.
Significance describes the synthetic sample, not the real market.
"""

from __future__ import annotations

import math
import random
from collections import defaultdict
from statistics import mean, stdev
from typing import Any

from modules.focus_group import initial_stance, validate_concept
from modules.psychometrics import income_index


def concept_appeal(persona: dict[str, Any], concept: dict[str, Any], rng: random.Random | None = None) -> float:
    """0-100 appeal score of a concept for one persona."""
    rng = rng or random.Random(0)
    stance = initial_stance(persona, concept, rng, noise=0.06)["stance"]
    return round((stance + 1) * 50, 2)


def run_concept_test(
    users: list[dict[str, Any]],
    concept_a: dict[str, Any],
    concept_b: dict[str, Any],
    seed: int | None = 11,
    alpha: float = 0.05,
) -> dict[str, Any]:
    from scipy import stats

    if len(users) < 5:
        raise ValueError("Use at least 5 synthetic participants for a concept test.")
    concept_a = validate_concept(concept_a)
    concept_b = validate_concept(concept_b)
    if concept_a["name"] == concept_b["name"]:
        raise ValueError("Give the two concepts different names.")
    rng = random.Random(seed)

    rows = []
    for user in users:
        score_a = concept_appeal(user, concept_a, rng)
        score_b = concept_appeal(user, concept_b, rng)
        rows.append({
            "user_id": user.get("user_id"),
            "user_name": user.get("name", "Synthetic user"),
            "segment": user.get("customer_segment", "Unspecified"),
            "score_a": score_a,
            "score_b": score_b,
            "difference": round(score_b - score_a, 2),
            "prefers": concept_b["name"] if score_b > score_a else concept_a["name"] if score_a > score_b else "No preference",
        })

    a = [row["score_a"] for row in rows]
    b = [row["score_b"] for row in rows]
    diffs = [row["difference"] for row in rows]
    sd_diff = stdev(diffs) if len(diffs) > 1 else 0.0
    if sd_diff == 0:
        t_stat, p_value = (0.0, 1.0)
    else:
        result = stats.ttest_rel(b, a)
        t_stat, p_value = float(result.statistic), float(result.pvalue)
    n = len(diffs)
    se = sd_diff / math.sqrt(n) if n else 0.0
    t_crit = float(stats.t.ppf(1 - alpha / 2, n - 1))
    mean_diff = mean(diffs)
    effect = mean_diff / sd_diff if sd_diff else 0.0
    significant = p_value < alpha
    winner = (
        (concept_b["name"] if mean_diff > 0 else concept_a["name"]) if significant else "No significant winner"
    )

    by_segment: dict[str, list[float]] = defaultdict(list)
    for row in rows:
        by_segment[row["segment"]].append(row["difference"])
    segments = [
        {
            "segment": segment,
            "participants": len(values),
            "mean_difference": round(mean(values), 2),
            "prefers": concept_b["name"] if mean(values) > 0 else concept_a["name"],
        }
        for segment, values in sorted(by_segment.items())
    ]

    return {
        "concept_a": concept_a,
        "concept_b": concept_b,
        "participants": n,
        "mean_a": round(mean(a), 2),
        "mean_b": round(mean(b), 2),
        "mean_difference": round(mean_diff, 2),
        "ci95": [round(mean_diff - t_crit * se, 2), round(mean_diff + t_crit * se, 2)],
        "t_statistic": round(t_stat, 3),
        "p_value": float(f"{p_value:.4g}"),
        "cohens_dz": round(effect, 3),
        "effect_size": _effect_label(effect),
        "significant": significant,
        "alpha": alpha,
        "winner": winner,
        "preference_share_b": round(sum(d > 0 for d in diffs) / n, 3),
        "segments": segments,
        "responses": rows,
        "method": "Within-subject design; paired two-sided t-test (scipy.stats.ttest_rel).",
    }


def _effect_label(d: float) -> str:
    size = abs(d)
    if size < 0.2:
        return "negligible"
    if size < 0.5:
        return "small"
    if size < 0.8:
        return "medium"
    return "large"


def _crossing(grid: list[float], falling: list[float], rising: list[float]) -> float | None:
    """Price where a falling curve meets a rising curve (linear interpolation)."""
    for index in range(1, len(grid)):
        d0 = falling[index - 1] - rising[index - 1]
        d1 = falling[index] - rising[index]
        if d0 >= 0 >= d1 and d0 != d1:
            t = d0 / (d0 - d1)
            return round(grid[index - 1] + t * (grid[index] - grid[index - 1]), 2)
    return None


def run_pricing_study(
    users: list[dict[str, Any]],
    reference_price: float,
    concept: dict[str, Any] | None = None,
    seed: int | None = 17,
) -> dict[str, Any]:
    if len(users) < 5:
        raise ValueError("Use at least 5 synthetic participants for a pricing study.")
    try:
        reference_price = float(reference_price)
    except (TypeError, ValueError) as error:
        raise ValueError("Reference price must be a number.") from error
    if not 1 <= reference_price <= 1_000_000:
        raise ValueError("Reference price must be between 1 and 1,000,000.")
    concept = validate_concept(concept) if concept else None
    rng = random.Random(seed)

    answers = []
    for user in users:
        traits = (user.get("psychology") or {}).get("trait_scores") or {}
        price_sensitivity = float(traits.get("price_sensitivity", 0.5))
        appeal = concept_appeal(user, concept, rng) / 100 if concept else 0.5
        # Willingness-to-pay multiplier around the reference price.
        multiplier = (
            0.55 + 0.75 * income_index(user.get("income_range"))
            + 0.35 * (1 - price_sensitivity) + 0.45 * (appeal - 0.5)
        )
        personal = reference_price * max(0.2, multiplier) * math.exp(rng.gauss(0, 0.12))
        answers.append({
            "user_id": user.get("user_id"),
            "user_name": user.get("name", "Synthetic user"),
            "segment": user.get("customer_segment", "Unspecified"),
            "too_cheap": round(personal * 0.45, 2),
            "cheap": round(personal * 0.75, 2),
            "expensive": round(personal * 1.25, 2),
            "too_expensive": round(personal * 1.75, 2),
        })

    low = min(answer["too_cheap"] for answer in answers) * 0.8
    high = max(answer["too_expensive"] for answer in answers) * 1.1
    grid = [round(low + (high - low) * i / 120, 2) for i in range(121)]
    n = len(answers)
    curves = {
        "too_cheap": [sum(a["too_cheap"] >= price for a in answers) / n for price in grid],
        "cheap": [sum(a["cheap"] >= price for a in answers) / n for price in grid],
        "expensive": [sum(a["expensive"] <= price for a in answers) / n for price in grid],
        "too_expensive": [sum(a["too_expensive"] <= price for a in answers) / n for price in grid],
    }
    not_cheap = [1 - value for value in curves["cheap"]]
    not_expensive = [1 - value for value in curves["expensive"]]
    points = {
        "optimal_price_point": _crossing(grid, curves["too_cheap"], curves["too_expensive"]),
        "indifference_price_point": _crossing(grid, curves["cheap"], curves["expensive"]),
        "point_of_marginal_cheapness": _crossing(grid, curves["too_cheap"], not_cheap),
        "point_of_marginal_expensiveness": _crossing(grid, not_expensive, curves["too_expensive"]),
    }
    by_segment: dict[str, list[float]] = defaultdict(list)
    for answer in answers:
        by_segment[answer["segment"]].append((answer["cheap"] + answer["expensive"]) / 2)
    return {
        "reference_price": reference_price,
        "concept": concept,
        "participants": n,
        "grid": grid,
        "curves": {key: [round(v, 4) for v in values] for key, values in curves.items()},
        "price_points": points,
        "acceptable_range": [points["point_of_marginal_cheapness"], points["point_of_marginal_expensiveness"]],
        "segment_fair_price": {segment: round(mean(values), 2) for segment, values in by_segment.items()},
        "responses": answers,
        "method": "Van Westendorp Price Sensitivity Meter on simulated willingness-to-pay.",
    }
