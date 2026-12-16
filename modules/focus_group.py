"""Multi-agent focus-group simulation with opinion dynamics.

Agents
------
* Moderator: introduces the concept and, each round, probes the most
  contested topic.
* Participant agents (one per synthetic persona): hold a stance in [-1, 1]
  on the concept, speak in extraversion order, and argue from the topic that
  drives their stance (price, features, trust or convenience).
* Analyst: tracks mean stance, polarisation and consensus each round and
  credits influence to speakers whose listeners moved towards them.
* Synthesizer: produces the outcome summary and recommendations; it can be
  narrated by Claude when available (``modules.llm``), otherwise templated.

Opinion update (a weighted DeGroot model with bounded susceptibility)::

    s_i <- (1 - a_i) * s_i + a_i * sum_j(w_ij * s_j) / sum_j(w_ij)
    a_i  = 0.08 + 0.42 * agreeableness_i * (1 - |s_i|)   # persuadability
    w_ij = (0.5 + extraversion_j) * (1.6 if topic_j in concerns_i else 1.0)

All participants and statements are simulated. The dynamics illustrate how
social influence can shift group opinion; they are not observed behaviour.
"""

from __future__ import annotations

import random
from collections import Counter
from statistics import mean, pstdev
from typing import Any

from modules.module6 import DEFAULT_FEATURES, evaluate_feature
from modules.journey_engine import PRICE_LEVELS

TOPICS = ("price", "features", "trust", "convenience")

_TEMPLATES = {
    ("price", "pos"): "Honestly, at a {price} price point this feels fair for what you get. I'd pay for {feature}.",
    ("price", "neg"): "My concern is the price. For a {price} product I'd need much more than {feature} to justify it.",
    ("price", "neu"): "Price will decide it for me. If there's an introductory offer I'd consider trying it.",
    ("features", "pos"): "{feature} is genuinely useful. That alone would make me try it.",
    ("features", "neg"): "I don't see myself using {weak_feature}. The feature set feels unfocused for someone like me.",
    ("features", "neu"): "{feature} sounds interesting, but I'd want to see it working before I'm convinced.",
    ("trust", "pos"): "If it's from a company with good reviews, I'm comfortable signing up quickly.",
    ("trust", "neg"): "I'd be careful. I need to know how my data is handled and how easy returns are.",
    ("trust", "neu"): "Reviews from people like me would matter a lot before I commit.",
    ("convenience", "pos"): "Anything that saves me time wins. {feature} fits how I already shop.",
    ("convenience", "neg"): "If setup takes more than a couple of minutes, I'd drop it.",
    ("convenience", "neu"): "It depends on how simple the first experience is.",
}

_RESPONSE_TO = {
    "pos": "I agree with {name} on that.",
    "neg": "I see {name}'s point, but",
    "neu": "Building on what {name} said,",
}


def _scores(persona: dict[str, Any]) -> dict[str, float]:
    psychology = persona.get("psychology") or {}
    scores = {**(psychology.get("big_five") or {}), **(psychology.get("trait_scores") or {})}
    for key in ("openness", "conscientiousness", "extraversion", "agreeableness", "neuroticism",
                "price_sensitivity", "technology_adoption", "trust_level", "impulse_buying"):
        scores.setdefault(key, 0.5)
    return scores


def _concerns(scores: dict[str, float]) -> set[str]:
    concerns = set()
    if scores["price_sensitivity"] >= 0.6:
        concerns.add("price")
    if scores["trust_level"] <= 0.45 or scores["neuroticism"] >= 0.6:
        concerns.add("trust")
    if scores["technology_adoption"] >= 0.6:
        concerns.add("features")
    if scores["impulse_buying"] >= 0.6 or scores["conscientiousness"] <= 0.4:
        concerns.add("convenience")
    return concerns or {"features"}


def validate_concept(concept: dict[str, Any]) -> dict[str, Any]:
    if not isinstance(concept, dict):
        raise ValueError("Concept must be a dictionary.")
    name = str(concept.get("name", "")).strip()
    if not name:
        raise ValueError("Give the product concept a name.")
    price_level = concept.get("price_level", "Mid-range")
    if price_level not in PRICE_LEVELS:
        raise ValueError(f"Price level must be one of {', '.join(PRICE_LEVELS)}.")
    features = [str(item).strip() for item in (concept.get("features") or DEFAULT_FEATURES) if str(item).strip()]
    if not features:
        raise ValueError("List at least one concept feature.")
    return {
        "name": name,
        "description": str(concept.get("description", "")).strip(),
        "price_level": price_level,
        "features": features,
    }


def initial_stance(
    persona: dict[str, Any], concept: dict[str, Any], rng: random.Random, noise: float = 0.08
) -> dict[str, Any]:
    """Stance in [-1, 1] from feature appeal (Module 6), price fit and novelty appetite."""
    scores = _scores(persona)
    ratings = {feature: evaluate_feature(feature, persona)["rating"] for feature in concept["features"]}
    feature_appeal = (mean(ratings.values()) - 3) / 2
    price = PRICE_LEVELS[concept["price_level"]]
    price_fit = 1 - 2 * min(1.0, max(0.0, price - (1 - scores["price_sensitivity"])) * 2)
    novelty = 2 * (scores["technology_adoption"] - 0.5)
    stance = 0.5 * feature_appeal + 0.35 * price_fit + 0.15 * novelty + (rng.gauss(0, noise) if noise else 0.0)
    drivers = {
        "price": abs(price_fit) * (0.5 + scores["price_sensitivity"]),
        "features": abs(feature_appeal) * (0.5 + scores["technology_adoption"]),
        "trust": (1 - scores["trust_level"]) * 0.8,
        "convenience": scores["impulse_buying"] * 0.7,
    }
    return {
        "stance": max(-1.0, min(1.0, stance)),
        "topic": max(drivers, key=drivers.get),
        "best_feature": max(ratings, key=ratings.get),
        "weak_feature": min(ratings, key=ratings.get),
        "ratings": ratings,
    }


def _polarity(stance: float) -> str:
    return "pos" if stance > 0.2 else "neg" if stance < -0.2 else "neu"


def _display_names(participants: list[dict[str, Any]]) -> list[str]:
    """Names that tell participants apart in charts and transcripts.

    Generated cohorts reuse first names, so a repeated name gets the occupation,
    then the age, added until every label is unique.
    """
    def label(persona: dict[str, Any], detail: int) -> str:
        name = str(persona.get("name", "Participant"))
        extras = [str(persona.get(key)) for key in ("occupation", "age")[:detail] if persona.get(key)]
        return f"{name} ({', '.join(extras)})" if extras else name

    labels = [label(p, 0) for p in participants]
    for detail in (1, 2):
        repeated = {x for x in labels if labels.count(x) > 1}
        labels = [label(p, detail) if x in repeated else x for p, x in zip(participants, labels)]
    seen: dict[str, int] = {}
    unique = []
    for x in labels:
        seen[x] = seen.get(x, 0) + 1
        unique.append(x if labels.count(x) == 1 else f"{x} #{seen[x]}")
    return unique


def run_focus_group(
    participants: list[dict[str, Any]],
    concept: dict[str, Any],
    rounds: int = 3,
    seed: int | None = None,
    narrate_with_llm: bool = False,
) -> dict[str, Any]:
    if not isinstance(participants, list) or not 3 <= len(participants) <= 12:
        raise ValueError("Choose between 3 and 12 participants for a focus group.")
    if not 1 <= int(rounds) <= 6:
        raise ValueError("Rounds must be between 1 and 6.")
    concept = validate_concept(concept)
    rng = random.Random(seed)

    labels = _display_names(participants)
    agents = []
    for persona, label in zip(participants, labels):
        scores = _scores(persona)
        start = initial_stance(persona, concept, rng)
        agents.append({
            "user_id": persona.get("user_id"),
            "name": label,
            "segment": persona.get("customer_segment"),
            "scores": scores,
            "concerns": _concerns(scores),
            "influence": 0.5 + scores["extraversion"],
            **start,
            "trajectory": [round(start["stance"], 3)],
            "influence_credit": 0.0,
        })

    transcript = [{
        "round": 0, "speaker": "Moderator", "role": "moderator",
        "text": (f"Welcome, everyone. Today we're discussing '{concept['name']}', a "
                 f"{concept['price_level'].lower()} product with {', '.join(concept['features'][:4])}. "
                 "What's your first reaction?"),
    }]
    round_metrics = [_round_metrics(agents, 0)]

    for round_number in range(1, int(rounds) + 1):
        order = sorted(agents, key=lambda agent: agent["scores"]["extraversion"], reverse=True)
        previous = None
        for agent in order:
            polarity = _polarity(agent["stance"])
            text = _TEMPLATES[(agent["topic"], polarity)].format(
                price=concept["price_level"].lower(),
                feature=agent["best_feature"],
                weak_feature=agent["weak_feature"],
            )
            if previous is not None and round_number > 1:
                text = _RESPONSE_TO[polarity].format(name=previous["name"]) + " " + text[0].lower() + text[1:]
            transcript.append({
                "round": round_number, "speaker": agent["name"], "role": "participant",
                "user_id": agent["user_id"], "topic": agent["topic"],
                "stance": round(agent["stance"], 3), "text": text,
            })
            previous = agent

        # Simultaneous opinion update after everyone has spoken.
        before = {id(agent): agent["stance"] for agent in agents}
        updates = {}
        for listener in agents:
            others = [speaker for speaker in agents if speaker is not listener]
            weights = [
                speaker["influence"] * (1.6 if speaker["topic"] in listener["concerns"] else 1.0)
                for speaker in others
            ]
            social = sum(w * before[id(s)] for w, s in zip(weights, others)) / sum(weights)
            alpha = 0.08 + 0.42 * listener["scores"]["agreeableness"] * (1 - abs(before[id(listener)]))
            updates[id(listener)] = (1 - alpha) * before[id(listener)] + alpha * social
            # Credit speakers the listener moved towards.
            moved = updates[id(listener)] - before[id(listener)]
            for weight, speaker in zip(weights, others):
                if moved * (before[id(speaker)] - before[id(listener)]) > 0:
                    speaker["influence_credit"] += abs(moved) * weight / sum(weights)
        for agent in agents:
            agent["stance"] = max(-1.0, min(1.0, updates[id(agent)]))
            agent["trajectory"].append(round(agent["stance"], 3))
        round_metrics.append(_round_metrics(agents, round_number))

        if round_number < int(rounds):
            topic_counts = Counter(agent["topic"] for agent in agents)
            contested = max(
                TOPICS,
                key=lambda topic: pstdev([a["stance"] for a in agents if a["topic"] == topic] or [0])
                + 0.1 * topic_counts[topic],
            )
            transcript.append({
                "round": round_number, "speaker": "Moderator", "role": "moderator",
                "text": _probe(contested, concept),
            })

    final = [agent["stance"] for agent in agents]
    adopters = sum(stance > 0.2 for stance in final)
    rejecters = sum(stance < -0.2 for stance in final)
    shift = mean(abs(agent["trajectory"][-1] - agent["trajectory"][0]) for agent in agents)
    topic_counts = Counter(agent["topic"] for agent in agents)
    negative_topics = Counter(agent["topic"] for agent in agents if agent["stance"] < -0.2)
    positive_topics = Counter(agent["topic"] for agent in agents if agent["stance"] > 0.2)
    influencers = sorted(agents, key=lambda agent: agent["influence_credit"], reverse=True)[:3]

    recommendations = _recommendations(concept, negative_topics, positive_topics, final)
    summary = {
        "adoption_intent": round(adopters / len(agents), 3),
        "rejection_share": round(rejecters / len(agents), 3),
        "final_mean_stance": round(mean(final), 3),
        "polarization": round(pstdev(final), 3),
        "consensus": round(max(0.0, 1 - pstdev(final)), 3),
        "average_opinion_shift": round(shift, 3),
        "dominant_topics": dict(topic_counts.most_common()),
        "top_objections": dict(negative_topics.most_common()),
        "top_drivers": dict(positive_topics.most_common()),
        "key_influencers": [
            {"name": agent["name"], "influence_credit": round(agent["influence_credit"], 3),
             "final_stance": round(agent["stance"], 3)}
            for agent in influencers
        ],
        "recommendations": recommendations,
    }

    narrative = None
    if narrate_with_llm:
        from modules import llm

        material = "\n".join(f"[R{item['round']}] {item['speaker']}: {item['text']}" for item in transcript)
        narrative = llm.summarize(
            "focus_group_transcript",
            material + f"\n\nMetrics: {summary}",
            "Summarise this synthetic focus group for a product team in 5 bullet points: overall "
            "reception, main objections, what changed during discussion, and 2 concrete next steps.",
        )
    summary["narrative"] = narrative or _template_narrative(concept, summary)
    summary["narrative_source"] = "claude" if narrative else "template"

    return {
        "concept": concept,
        "rounds": int(rounds),
        "participants": [
            {
                "user_id": agent["user_id"], "name": agent["name"], "segment": agent["segment"],
                "initial_stance": agent["trajectory"][0], "final_stance": round(agent["stance"], 3),
                "trajectory": agent["trajectory"], "primary_topic": agent["topic"],
                "concerns": sorted(agent["concerns"]), "feature_ratings": agent["ratings"],
            }
            for agent in agents
        ],
        "transcript": transcript,
        "round_metrics": round_metrics,
        "summary": summary,
        "method": "Weighted DeGroot opinion dynamics over persona-conditioned agents (simulated).",
    }


def _round_metrics(agents: list[dict[str, Any]], round_number: int) -> dict[str, Any]:
    stances = [agent["stance"] for agent in agents]
    return {
        "round": round_number,
        "mean_stance": round(mean(stances), 3),
        "polarization": round(pstdev(stances), 3),
        "supporters": sum(s > 0.2 for s in stances),
        "opponents": sum(s < -0.2 for s in stances),
    }


def _probe(topic: str, concept: dict[str, Any]) -> str:
    return {
        "price": f"Price keeps coming up. What would make a {concept['price_level'].lower()} price feel worth it?",
        "features": "Opinions on the features differ. Which one would you actually use every week?",
        "trust": "Several of you mentioned trust. What would reassure you before signing up?",
        "convenience": "Let's talk about effort. Where would you give up during the first use?",
    }[topic]


def _recommendations(concept, negative_topics, positive_topics, final) -> list[str]:
    actions = {
        "price": "Test an entry-level tier or introductory discount; price is the leading objection.",
        "trust": "Add visible trust signals (reviews, secure-payment badges, clear return and data policies).",
        "features": "Focus the feature set; lead messaging with the best-rated feature and cut the weakest.",
        "convenience": "Reduce onboarding friction: guest checkout, fewer steps and faster delivery options.",
    }
    recommendations = [actions[topic] for topic, _ in negative_topics.most_common(2)]
    if positive_topics:
        topic = positive_topics.most_common(1)[0][0]
        recommendations.append(f"Double down on {topic}; it is what supporters cite most.")
    if mean(final) > 0.3:
        recommendations.append("Reception is positive: validate with a small real-user pilot.")
    elif mean(final) < -0.1:
        recommendations.append("Reception is negative: revisit positioning before further investment.")
    return recommendations or ["Opinions are balanced; run real-user interviews to break the tie."]


def _template_narrative(concept, summary) -> str:
    objections = ", ".join(summary["top_objections"]) or "none dominant"
    drivers = ", ".join(summary["top_drivers"]) or "none dominant"
    return (
        f"'{concept['name']}' reached {summary['adoption_intent']:.0%} simulated adoption intent "
        f"with {summary['consensus']:.0%} consensus. Main objections: {objections}. "
        f"Main drivers: {drivers}. Average opinion shift during discussion was "
        f"{summary['average_opinion_shift']:.2f} on a -1 to 1 scale."
    )
