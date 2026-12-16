
def generate_behavior(persona):

    if not isinstance(persona, dict):
        raise ValueError("Persona must be a dictionary")

    occupation = persona.get("occupation")
    income = persona.get("income_range", "")
    interests = persona.get("interests", [])
    
    # Primary behaviour
    if occupation == "student":
        behavior = "Price Conscious"

    elif occupation == "software engineer":
        behavior = "Technology Focused"

    elif occupation == "business owner":
        behavior = "Value Focused"

    elif occupation == "teacher":
        behavior = "Quality Focused"

    else:
        behavior = "Convenience Focused"

    # Price sensitivity
    if income == "Below 15000":
        price_sensitivity = "High"

    elif income in ["15000-30000", "30000-50000"]:
        price_sensitivity = "Medium"

    else:
        price_sensitivity = "Low"

    # Decision-making style
    if behavior == "Price Conscious":
        decision_style = "Compares prices before purchasing"

    elif behavior == "Technology Focused":
        decision_style = "Researches product features"

    elif behavior == "Value Focused":
        decision_style = "Evaluates quality and value"

    elif behavior == "Quality Focused":
        decision_style = "Prioritizes reliability and quality"

    else:
        decision_style = "Prefers simple purchasing decisions"

    # Purchase frequency
    if "Shopping" in interests:
        purchase_habit = "Frequent"

    else:
        purchase_habit = "Occasional"

    # Discount preference
    discount_preference = (
        "High"
        if price_sensitivity == "High"
        else "Moderate"
        if price_sensitivity == "Medium"
        else "Low"
    )

    # Add behavioural attributes
    persona["behavior"] = behavior
    persona["price_sensitivity"] = price_sensitivity
    persona["decision_style"] = decision_style
    persona["purchase_habit"] = purchase_habit
    persona["discount_preference"] = discount_preference

    return persona


if __name__ == "__main__":

    sample_user = {
        "name": "Rahul",
        "occupation": "student",
        "income_range": "Below 15000",
        "interests": ["Technology", "Gaming", "Education"]
    }

    result = generate_behavior(sample_user)

    print("\nUSER BEHAVIOUR PROFILE")
    print("=" * 40)

    for key, value in result.items():
        print(f"{key}: {value}")
