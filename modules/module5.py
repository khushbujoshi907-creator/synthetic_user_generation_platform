"""Module 5: rule-based synthetic interview engine.

Fixes over the original implementation (interface unchanged):
* Trait levels are compared case-insensitively. Module 4 emits ``'high'``
  while this module compared against ``"High"``, so psychology never
  influenced answers before.
* ``confidence_score`` is no longer ``randint(65, 95)``. It is derived from
  how strongly persona attributes determine the answer (see
  ``confidence_basis``), so it is reproducible and explainable.
* New topic branches (delivery/convenience, privacy/security, support,
  recommendation) and a ``topic`` field on each result.
"""

import random
import re

from modules.psychometrics import normalize_level


_TOPICS = (
    ("pricing", ("price", "pricing", "cost", "costs", "expensive", "affordable", "budget",
                 "discount", "subscription", "pay", "cheap", "premium", "money")),
    ("technology", ("technology", "feature", "features", "digital", "innovation", "ai",
                    "application", "app", "apps", "smart", "automation", "automated")),
    ("brand", ("brand", "brands", "company", "trust", "reliable", "reputation")),
    ("convenience", ("delivery", "fast", "speed", "convenience", "convenient", "easy",
                     "quick", "quickly", "time")),
    ("privacy", ("privacy", "data", "security", "secure", "safe", "safety")),
    ("support", ("support", "service", "help", "complaint", "return", "returns", "refund")),
    ("advocacy", ("recommend", "friend", "friends", "share", "refer", "review", "reviews")),
)


def detect_topic(question):
    """Return the first research topic whose keywords appear as whole words."""
    words = set(re.findall(r"[a-z]+", question.lower()))
    for topic, keywords in _TOPICS:
        if words.intersection(keywords):
            return topic
    return "general"


class SyntheticInterviewEngine:

    def __init__(self, seed=None):
        # Kept for backward compatibility; answers are deterministic.
        self.rng = random.Random(seed)
        self.interview_history = []

    def generate_answer(self, question, persona):

        if not isinstance(question, str) or not question.strip():
            raise ValueError("Question cannot be empty")

        if not isinstance(persona, dict):
            raise ValueError("Persona must be a dictionary")

        behavior = persona.get("behavior", "Convenience Focused")
        psychology = persona.get("psychology", {}) or {}

        price_sensitivity = normalize_level(
            psychology.get("price_sensitivity", persona.get("price_sensitivity", "Medium"))
        )
        brand_loyalty = normalize_level(psychology.get("brand_loyalty", "Medium"))
        technology_adoption = normalize_level(psychology.get("technology_adoption", "Medium"))
        trust_level = normalize_level(psychology.get("trust_level", "Medium"))
        impulse_buying = normalize_level(psychology.get("impulse_buying", "Medium"))
        decision_style = psychology.get(
            "decision_making", persona.get("decision_style", "Balanced")
        )

        topic = detect_topic(question)
        driver_level = "Medium"
        driver_name = "behaviour profile"

        if topic == "pricing":
            driver_level, driver_name = price_sensitivity, "price sensitivity"
            if price_sensitivity == "High":
                answer = (
                    "I would prefer affordable pricing and "
                    "attractive discounts. Price is an important "
                    "factor in my purchase decision."
                )
            elif price_sensitivity == "Low":
                answer = (
                    "I am willing to pay more if the product "
                    "provides good quality and useful features."
                )
            else:
                answer = (
                    "I would compare the price with the benefits "
                    "before making a purchase decision."
                )

        elif topic == "technology":
            driver_level, driver_name = technology_adoption, "technology adoption"
            if technology_adoption == "High":
                answer = (
                    "I am interested in trying new technology "
                    "and advanced digital features."
                )
            elif technology_adoption == "Low":
                answer = (
                    "I prefer simple and familiar features "
                    "rather than complicated technology."
                )
            else:
                answer = (
                    "I would try new technology if it is useful "
                    "and easy to understand."
                )

        elif topic == "brand":
            driver_level, driver_name = brand_loyalty, "brand loyalty"
            if brand_loyalty == "High":
                answer = (
                    "I prefer trusted brands and usually "
                    "continue using brands that provide "
                    "consistent experiences."
                )
            elif brand_loyalty == "Low":
                answer = (
                    "I am open to trying different brands "
                    "if they provide better products."
                )
            else:
                answer = (
                    "I consider brand reputation, product "
                    "quality and customer reviews."
                )

        elif topic == "convenience":
            driver_level, driver_name = impulse_buying, "impulse buying"
            if impulse_buying == "High" or behavior == "Convenience Focused":
                driver_level = "High"
                answer = (
                    "Speed and convenience matter a lot to me. If delivery is slow "
                    "or checkout takes too many steps, I usually give up."
                )
            elif impulse_buying == "Low":
                answer = (
                    "I plan my purchases, so I can wait a little longer "
                    "if it means a better price or quality."
                )
            else:
                answer = (
                    "Fast delivery is nice to have, but I would not pay "
                    "much extra for it."
                )

        elif topic == "privacy":
            driver_level, driver_name = trust_level, "trust level"
            if trust_level == "Low":
                answer = (
                    "I am cautious about sharing personal data. I need clear "
                    "privacy controls before I sign up."
                )
            elif trust_level == "High":
                answer = (
                    "I am comfortable sharing some data if it gives me a "
                    "more personalised experience."
                )
            else:
                answer = (
                    "I would read how my data is used and share only "
                    "what is necessary."
                )

        elif topic == "support":
            driver_level, driver_name = trust_level, "trust level"
            if trust_level == "Low":
                answer = (
                    "Reliable customer support and an easy return policy "
                    "are essential before I trust a new service."
                )
            else:
                answer = (
                    "Good support is reassuring, but I rarely need it if "
                    "the product works well."
                )

        elif topic == "advocacy":
            driver_level, driver_name = brand_loyalty, "brand loyalty"
            if brand_loyalty == "High" and trust_level != "Low":
                answer = (
                    "If it consistently works well for me, I would happily "
                    "recommend it to friends and family."
                )
            else:
                answer = (
                    "I only recommend products after using them for a while "
                    "and seeing consistent value."
                )

        else:
            responses = {
                "Price Conscious": (
                    "I would prefer affordable pricing, "
                    "useful benefits and good discounts."
                ),
                "Technology Focused": (
                    "I would prefer advanced features "
                    "and a smooth digital experience."
                ),
                "Value Focused": (
                    "I would prefer good quality "
                    "and value for money."
                ),
                "Quality Focused": (
                    "I would prioritize product quality "
                    "and reliability."
                ),
                "Convenience Focused": (
                    "I would prefer a simple and convenient "
                    "product experience."
                ),
            }
            answer = responses.get(
                behavior,
                "I would evaluate the product based "
                "on my personal requirements."
            )

        # Explain why the user responded this way
        reasoning = (
            f"The response reflects the user's "
            f"{behavior.lower()} behaviour and "
            f"{str(decision_style).lower()} decision-making style."
        )
        if topic != "general":
            reasoning += f" The question is about {topic}, so the persona's {driver_name} ({driver_level.lower()}) drives the answer."

        # Evidence-based confidence: an extreme trait (high/low) determines the
        # answer more strongly than a medium trait; generic questions rely on
        # the broad behaviour label only.
        if topic == "general":
            confidence, basis = 68, "Generic question answered from the behaviour label only"
        elif driver_level in ("High", "Low"):
            confidence, basis = 88, f"Strong {driver_name} signal ({driver_level.lower()})"
        else:
            confidence, basis = 74, f"Moderate {driver_name} signal (medium)"
        if persona.get("psychology"):
            confidence += 4
            basis += "; psychological profile available"

        result = {
            "question": question,
            "answer": answer,
            "reasoning": reasoning,
            "confidence_score": confidence,
            "confidence_basis": basis,
            "topic": topic,
            "user_id": persona.get("user_id"),
        }

        self.interview_history.append(result)

        return result

    def conduct_survey(self, questions, persona):

        if not isinstance(questions, list) or not questions:
            raise ValueError("Questions must be a non-empty list")

        return [
            self.generate_answer(question, persona)
            for question in questions
        ]

    def get_interview_history(self):

        return self.interview_history.copy()


if __name__ == "__main__":

    sample_user = {
        "user_id": "user-001",
        "behavior": "Price Conscious",
        "price_sensitivity": "High",
        "decision_style": "Price Comparison",
        "psychology": {
            "price_sensitivity": "High",
            "brand_loyalty": "Medium",
            "technology_adoption": "Low",
            "decision_making": "Price Comparison",
        },
    }

    engine = SyntheticInterviewEngine()

    questions = [
        "What do you expect from this product?",
        "Would you purchase a premium subscription?",
        "How important is affordable pricing?",
        "Would you use advanced AI features?",
    ]

    print("\nSYNTHETIC USER INTERVIEW")
    print("=" * 50)

    for result in engine.conduct_survey(questions, sample_user):
        print("\nQuestion:", result["question"])
        print("Answer:", result["answer"])
        print("Reasoning:", result["reasoning"])
        print("Confidence:", result["confidence_score"], "%", f"({result['confidence_basis']})")
