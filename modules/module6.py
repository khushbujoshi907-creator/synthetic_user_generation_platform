"""Module 6: product feature evaluation by synthetic personas.

Fix: trait levels are now compared case-insensitively (Module 4 emits
'high' while this module compared against "High", so psychology had no
effect). Trust level and impulse buying from the extended psychology
profile now also inform ratings.
"""

from collections import defaultdict

from modules.psychometrics import normalize_level


DEFAULT_FEATURES = [

    "Free Delivery",

    "Cash on Delivery",

    "AI Recommendations",

    "Express Delivery",

    "Subscription Plans"

]


def evaluate_feature(feature, persona):

    if not isinstance(persona, dict):
        raise ValueError("Persona must be a dictionary")

    behavior = persona.get(
        "behavior", "Convenience Focused"
    )

    psychology = persona.get("psychology", {})

    price_sensitivity = normalize_level(psychology.get(
        "price_sensitivity",
        persona.get("price_sensitivity", "Medium")
    ))

    technology_adoption = normalize_level(psychology.get(
        "technology_adoption", "Medium"
    ))

    trust_level = normalize_level(psychology.get("trust_level", "Medium"))

    impulse_buying = normalize_level(psychology.get("impulse_buying", "Medium"))

    if not isinstance(feature, str) or not feature.strip():
        raise ValueError("Feature names cannot be empty")

    feature_lower = feature.lower()

    # Base feature score
    rating = 3
    reasons = []

    # Price-based evaluation
    if "free" in feature_lower or "discount" in feature_lower:

        if price_sensitivity == "High":
            rating += 2
            reasons.append("Strong price sensitivity")

        elif price_sensitivity == "Medium":
            rating += 1
            reasons.append("Moderate interest in savings")

    # Technology-based evaluation
    if any(word in feature_lower for word in [
        "ai", "digital", "smart", "recommendation"
    ]):

        if technology_adoption == "High":
            rating += 2
            reasons.append("High technology adoption")

        elif technology_adoption == "Low":
            rating -= 1
            reasons.append("Low technology adoption")

    # Behaviour-based evaluation
    if behavior == "Convenience Focused":

        if any(word in feature_lower for word in [
            "express", "delivery", "convenience"
        ]):
            rating += 1
            reasons.append("Preference for convenience")

    elif behavior == "Price Conscious":

        if any(word in feature_lower for word in [
            "free", "discount", "cash"
        ]):
            rating += 1
            reasons.append("Preference for affordable services")

    elif behavior == "Value Focused":

        if any(word in feature_lower for word in [
            "subscription", "quality", "premium"
        ]):
            rating += 1
            reasons.append("Preference for long-term value")

    # Trust-based evaluation: low-trust users value risk-reducing options
    if any(word in feature_lower for word in [
        "cash on delivery", "return", "refund", "guarantee", "secure", "privacy"
    ]):
        if trust_level == "Low":
            rating += 1
            reasons.append("Low trust favours risk-reducing options")

    # Impulse-based evaluation: impulsive buyers reward instant gratification
    if any(word in feature_lower for word in ["express", "instant", "one-click", "same day"]):
        if impulse_buying == "High":
            rating += 1
            reasons.append("High impulse buying")

    # Commitment-based evaluation: price-sensitive users resist subscriptions
    if "subscription" in feature_lower and price_sensitivity == "High":
        rating -= 1
        reasons.append("Price sensitivity resists recurring cost")

    rating = max(1, min(5, rating))

    if rating >= 4:
        sentiment = "Positive"

    elif rating == 3:
        sentiment = "Neutral"

    else:
        sentiment = "Negative"

    purchase_intention = (
        "High" if rating >= 4
        else "Moderate" if rating == 3
        else "Low"
    )

    return {

        "feature": feature,

        "user_id": persona.get("user_id"),

        "rating": rating,

        "sentiment": sentiment,

        "purchase_intention": purchase_intention,

        "reason": (
            "; ".join(reasons)
            if reasons
            else "Based on general customer preferences"
        )

    }


def test_features(persona, features=None):

    if not isinstance(persona, dict):
        raise ValueError("Persona must be a dictionary")

    if features is None:
        features = DEFAULT_FEATURES

    if not isinstance(features, list) or not features:
        raise ValueError("Features must be a non-empty list")

    results = []

    for feature in features:

        if not isinstance(feature, str) or not feature.strip():
            raise ValueError("Feature names cannot be empty")

        result = evaluate_feature(feature, persona)

        results.append(result)

    return results


# ``test_features`` is product API, not a unit test: stop pytest collecting it.
test_features.__test__ = False


def compare_features(all_results):

    if not all_results:
        raise ValueError("No feature evaluation results provided")

    summary = defaultdict(list)

    for user_results in all_results:

        for result in user_results:

            summary[result["feature"]].append(
                result["rating"]
            )

    comparison = []

    for feature, ratings in summary.items():

        average_rating = round(
            sum(ratings) / len(ratings), 2
        )

        comparison.append({

            "feature": feature,

            "average_rating": average_rating,

            "total_responses": len(ratings),

            "research_status": (
                "Highly Preferred"
                if average_rating >= 4
                else "Moderately Preferred"
                if average_rating >= 3
                else "Needs Improvement"
            )

        })

    comparison.sort(
        key=lambda item: item["average_rating"],
        reverse=True
    )

    return comparison


if __name__ == "__main__":

    sample_user = {

        "user_id": "user-001",

        "behavior": "Price Conscious",

        "price_sensitivity": "High",

        "psychology": {

            "price_sensitivity": "High",

            "technology_adoption": "Medium"

        }

    }

    results = test_features(sample_user)

    print("\nFEATURE EVALUATION")
    print("=" * 50)

    for result in results:

        print("\nFeature:", result["feature"])

        print("Rating:", result["rating"], "/ 5")

        print("Sentiment:", result["sentiment"])

        print("Purchase Intention:", result["purchase_intention"])

        print("Reason:", result["reason"])

