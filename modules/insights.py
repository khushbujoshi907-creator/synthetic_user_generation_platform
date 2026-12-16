"""Automated insight and recommendation engine.

Scans every research artifact in the workspace and emits ranked, evidence-
backed insights. Each insight carries the metric it is based on, its source
module, a type (opportunity / risk / info) and a concrete recommendation.

The rules are transparent and deterministic. They summarise *simulated*
data and are framed as hypotheses to validate with real users.
"""

from __future__ import annotations

from collections import Counter, defaultdict
from statistics import mean
from typing import Any

from modules.text_analytics import analyze_corpus


def _insight(kind: str, title: str, detail: str, metric: str, recommendation: str,
             source: str, priority: float) -> dict[str, Any]:
    return {"type": kind, "title": title, "detail": detail, "metric": metric,
            "recommendation": recommendation, "source": source, "priority": round(priority, 3)}


def feature_insights(users: list[dict[str, Any]]) -> list[dict[str, Any]]:
    ratings = [rating for user in users for rating in user.get("feature_ratings", [])]
    if not ratings:
        return []
    by_feature: dict[str, list[int]] = defaultdict(list)
    for rating in ratings:
        by_feature[rating["feature"]].append(rating["rating"])
    averages = {feature: mean(values) for feature, values in by_feature.items()}
    best = max(averages, key=averages.get)
    worst = min(averages, key=averages.get)
    out = [_insight(
        "opportunity", f"{best} is the strongest feature",
        f"Highest average simulated rating across {len(by_feature[best])} participants.",
        f"{averages[best]:.2f} / 5", f"Lead product messaging and onboarding with {best}.",
        "Product testing", 0.7 + averages[best] / 20,
    )]
    if worst != best and averages[worst] < 3.2:
        out.append(_insight(
            "risk", f"{worst} underperforms",
            "Lowest average simulated rating; many participants are neutral or negative.",
            f"{averages[worst]:.2f} / 5", f"Redesign or deprioritise {worst}; test an alternative concept.",
            "Product testing", 0.6 + (3.2 - averages[worst]) / 5,
        ))

    # Largest segment gap on a single feature.
    segment_scores: dict[tuple[str, str], list[int]] = defaultdict(list)
    user_segment = {user.get("user_id"): user.get("customer_segment", "Unspecified") for user in users}
    for rating in ratings:
        segment_scores[(rating["feature"], user_segment.get(rating["user_id"], "Unspecified"))].append(rating["rating"])
    gaps = []
    for feature in by_feature:
        seg_means = {seg: mean(v) for (feat, seg), v in segment_scores.items() if feat == feature and len(v) >= 2}
        if len(seg_means) >= 2:
            high, low = max(seg_means, key=seg_means.get), min(seg_means, key=seg_means.get)
            gaps.append((seg_means[high] - seg_means[low], feature, high, low, seg_means))
    if gaps:
        gap, feature, high, low, seg_means = max(gaps)
        if gap >= 0.6:
            out.append(_insight(
                "opportunity", f"{feature} splits {high} vs {low}",
                f"{high} rate it {seg_means[high]:.1f}; {low} rate it {seg_means[low]:.1f}.",
                f"{gap:.2f}-point gap", f"Target {feature} at {high} in segment-specific campaigns.",
                "Segment analysis", 0.55 + gap / 5,
            ))
    return out


def interview_insights(interviews: list[dict[str, Any]]) -> list[dict[str, Any]]:
    if len(interviews) < 3:
        return []
    corpus = analyze_corpus(interviews)
    out = []
    negative = corpus["sentiment_distribution"].get("Negative", 0) / corpus["responses"]
    if negative >= 0.2:
        out.append(_insight(
            "risk", "Notable share of negative interview sentiment",
            f"{negative:.0%} of {corpus['responses']} simulated answers are negative.",
            f"avg sentiment {corpus['average_sentiment']:+.2f}",
            "Review the pain points below and address the most frequent one first.",
            "Interview analytics", 0.6 + negative,
        ))
    if corpus["top_pain_points"]:
        top = corpus["top_pain_points"][0]
        out.append(_insight(
            "risk", "Most frequent pain point",
            f"“{top['pain_point']}”", f"{top['mentions']} mention(s)",
            "Turn this pain point into a usability-test task with real users.",
            "Interview analytics", 0.55 + min(top["mentions"], 10) / 40,
        ))
    if corpus["themes"]:
        themes = ", ".join(theme["theme"] for theme in corpus["themes"][:5])
        out.append(_insight(
            "info", "Dominant interview themes", f"TF-IDF themes: {themes}.",
            f"{corpus['responses']} responses", "Use these themes as tags when synthesising research.",
            "Interview analytics", 0.35,
        ))
    return out


def funnel_insights(funnel_runs: list[dict[str, Any]]) -> list[dict[str, Any]]:
    if not funnel_runs:
        return []
    latest = funnel_runs[-1]
    result = latest.get("result", latest)
    out = []
    if result.get("biggest_drop_off"):
        step = next((row for row in result["funnel"] if row["step"] == result["biggest_drop_off"]), None)
        if step:
            fixes = {
                "Compare Prices": "Show price comparisons and value justification on the product page.",
                "Add to Cart": "Add urgency and social proof near the add-to-cart button.",
                "Checkout": "Shorten checkout and offer guest checkout.",
                "Payment": "Add trust badges, more payment methods and a clear refund policy.",
                "Search Product": "Improve search relevance and filters.",
                "Check Discounts": "Surface available offers without a separate step.",
            }
            out.append(_insight(
                "risk", f"Biggest journey drop-off at '{step['step']}'",
                f"{step['drop_off_rate']:.0%} of sessions reaching this step abandon it.",
                f"{step['dropped']:,} of {step['entered']:,} sessions",
                fixes.get(step["step"], "Investigate friction at this step."),
                "Journey simulation", 0.7 + step["drop_off_rate"] / 2,
            ))
    segments = result.get("per_segment") or {}
    if len(segments) >= 2:
        best = max(segments, key=segments.get)
        worst = min(segments, key=segments.get)
        out.append(_insight(
            "info", f"{best} converts best; {worst} converts worst",
            "Simulated conversion by customer segment.",
            f"{segments[best]:.0%} vs {segments[worst]:.0%}",
            f"Design a dedicated offer for {worst} and protect the {best} experience.",
            "Journey simulation", 0.5 + (segments[best] - segments[worst]),
        ))
    return out


def experiment_insights(experiments: list[dict[str, Any]], pricing: list[dict[str, Any]],
                        focus_groups: list[dict[str, Any]]) -> list[dict[str, Any]]:
    out = []
    if experiments:
        test = experiments[-1]
        if test.get("significant"):
            out.append(_insight(
                "opportunity", f"'{test['winner']}' wins the concept test",
                f"Paired t-test p = {test['p_value']:.2g}, {test['effect_size']} effect (d = {test['cohens_dz']}).",
                f"{test['mean_difference']:+.1f} appeal points",
                f"Prioritise '{test['winner']}' and validate with a real-user A/B test.",
                "Concept testing", 0.8,
            ))
        else:
            out.append(_insight(
                "info", "Concept test shows no significant winner",
                f"p = {test['p_value']:.3f}; the concepts perform similarly for this audience.",
                f"{test['mean_difference']:+.1f} points", "Differentiate the concepts further or test other attributes.",
                "Concept testing", 0.45,
            ))
    if pricing:
        study = pricing[-1]
        low, high = study.get("acceptable_range") or [None, None]
        opp = study.get("price_points", {}).get("optimal_price_point")
        if low and high:
            out.append(_insight(
                "opportunity", "Acceptable price range identified",
                f"Van Westendorp range from {low:,.0f} to {high:,.0f}; optimal price point {opp:,.0f}." if opp else
                f"Van Westendorp range from {low:,.0f} to {high:,.0f}.",
                f"reference {study['reference_price']:,.0f}",
                "Anchor the list price inside this range and test the edges with real customers.",
                "Pricing study", 0.65,
            ))
    if focus_groups:
        group = focus_groups[-1]
        summary = group["summary"]
        objections = ", ".join(summary["top_objections"]) or "none"
        out.append(_insight(
            "opportunity" if summary["adoption_intent"] >= 0.5 else "risk",
            f"Focus group: {summary['adoption_intent']:.0%} adoption intent for '{group['concept']['name']}'",
            f"Consensus {summary['consensus']:.0%}; main objections: {objections}.",
            f"stance {summary['final_mean_stance']:+.2f}",
            summary["recommendations"][0] if summary["recommendations"] else "Run a follow-up session.",
            "Multi-agent focus group", 0.6 + abs(summary["final_mean_stance"]) / 3,
        ))
    return out


def ml_insights(ml_runs: list[dict[str, Any]]) -> list[dict[str, Any]]:
    out = []
    model = next((run for run in reversed(ml_runs) if run.get("model_type") == "conversion_propensity"), None)
    if model:
        drivers = ", ".join(item["feature"] for item in model["feature_importance"][:3])
        out.append(_insight(
            "info", "Top conversion drivers (trained model)",
            f"Permutation importance from the {model['selected_model']} model: {drivers}.",
            f"hold-out AUC {model['metrics']['roc_auc']:.2f}",
            "Design segment strategies around these drivers; they are learned from simulated behaviour.",
            "ML Studio", 0.6,
        ))
    segmentation = next((run for run in reversed(ml_runs) if run.get("model_type") == "segmentation"), None)
    if segmentation:
        largest = max(segmentation["profiles"], key=lambda profile: profile["size"])
        out.append(_insight(
            "info", f"Largest ML segment: {largest['name']}",
            f"KMeans found {segmentation['k']} segments (silhouette {segmentation['silhouette']:.2f}).",
            f"{largest['share']:.0%} of users", "Build a persona narrative for each discovered segment.",
            "ML Studio", 0.5,
        ))
    return out


def audience_insights(users: list[dict[str, Any]]) -> list[dict[str, Any]]:
    if not users:
        return []
    out = []
    segments = Counter(user.get("customer_segment", "Unspecified") for user in users)
    top, count = segments.most_common(1)[0]
    if count / len(users) > 0.6 and len(users) >= 8:
        out.append(_insight(
            "risk", "Audience is concentrated in one segment",
            f"{top} makes up most of the synthetic audience, which can bias every result.",
            f"{count / len(users):.0%} {top}",
            "Generate additional users for under-represented segments before drawing conclusions.",
            "Audience", 0.5 + count / len(users) / 3,
        ))
    motivations = Counter((user.get("psychology") or {}).get("purchase_motivation") for user in users)
    motivations.pop(None, None)
    if motivations:
        motive, freq = motivations.most_common(1)[0]
        out.append(_insight(
            "info", f"Dominant purchase motivation: {motive}",
            "Derived from the simulated psychological profiles.",
            f"{freq / len(users):.0%} of users", f"Frame the value proposition around “{motive.lower()}”.",
            "Psychology", 0.4,
        ))
    return out


def generate_insights(
    users: list[dict[str, Any]],
    interviews: list[dict[str, Any]] | None = None,
    funnel_runs: list[dict[str, Any]] | None = None,
    experiments: list[dict[str, Any]] | None = None,
    pricing: list[dict[str, Any]] | None = None,
    focus_groups: list[dict[str, Any]] | None = None,
    ml_runs: list[dict[str, Any]] | None = None,
) -> list[dict[str, Any]]:
    """All insights, highest priority first."""
    insights = [
        *feature_insights(users),
        *interview_insights(interviews or []),
        *funnel_insights(funnel_runs or []),
        *experiment_insights(experiments or [], pricing or [], focus_groups or []),
        *ml_insights(ml_runs or []),
        *audience_insights(users),
    ]
    return sorted(insights, key=lambda item: item["priority"], reverse=True)
