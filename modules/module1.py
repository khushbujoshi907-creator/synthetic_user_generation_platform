"""Synthetic persona creation and analysis for the research platform."""

from __future__ import annotations

import csv
import io
import json
import math
import random
import uuid
from collections import Counter
from typing import Any


NAMES = [
    "Rahul", "Priya", "Aman", "Neha", "Arjun", "Sneha", "Riya", "Karan",
    "Ishita", "Kabir", "Ananya", "Dev",
]
OCCUPATIONS = [
    "student",
    "software engineer",
    "business owner",
    "teacher",
    "marketing executive",
    "healthcare professional",
    "designer",
    "other",
]
EDUCATION_LEVELS = ["high school", "graduate", "postgraduate", "diploma"]
LOCATIONS = ["Delhi", "Mumbai", "Bangalore", "Dehradun", "Pune", "Hyderabad"]
INCOME_RANGES = [
    "Below 15000",
    "15000-30000",
    "30000-50000",
    "50000-80000",
    "Above 80000",
]
INTERESTS = [
    "Technology",
    "Shopping",
    "Travel",
    "Fitness",
    "Entertainment",
    "Gaming",
    "Education",
    "Fashion",
]
SHOPPING_PREFERENCES = ["Online Shopping", "Offline Shopping", "Both"]
CUSTOMER_SEGMENTS = [
    "Budget Customer",
    "Premium Customer",
    "Regular Customer",
    "Occasional Customer",
]
AGE_GROUPS = ["18-24", "25-34", "35-44", "45-54", "55-64", "65+"]

_INDUSTRY_PROFILES = {
    "technology": ("software engineer", ["Technology", "Gaming"]),
    "retail": ("marketing executive", ["Shopping", "Fashion"]),
    "fashion": ("designer", ["Fashion", "Shopping"]),
    "education": ("teacher", ["Education", "Technology"]),
    "healthcare": ("healthcare professional", ["Fitness", "Education"]),
    "travel": ("other", ["Travel", "Photography"]),
    "finance": ("business owner", ["Technology", "Education"]),
    "entertainment": ("marketing executive", ["Entertainment", "Gaming"]),
}


def _validate_age(age: int) -> int:
    if isinstance(age, bool) or not isinstance(age, int) or not 18 <= age <= 100:
        raise ValueError("Age must be a whole number between 18 and 100.")
    return age


def _validate_text(value: str, field: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{field} cannot be empty.")
    return value.strip()


def _income_segment(income_range: str) -> str:
    if income_range == "Below 15000":
        return "Budget Customer"
    if income_range == "Above 80000":
        return "Premium Customer"
    return "Regular Customer"


def _age_range(age_range: tuple[int, int] | None) -> tuple[int, int]:
    if age_range is None:
        return 18, 45
    if (
        not isinstance(age_range, (tuple, list))
        or len(age_range) != 2
        or any(isinstance(value, bool) or not isinstance(value, int) for value in age_range)
    ):
        raise ValueError("Age range must contain two whole-number ages.")
    low, high = age_range
    if low < 18 or high > 100 or low > high:
        raise ValueError("Age range must be between 18 and 100, with minimum <= maximum.")
    return low, high


def _normalize_interests(interests: list[str] | tuple[str, ...] | str) -> list[str]:
    if isinstance(interests, str):
        values = interests.split(",")
    elif isinstance(interests, (list, tuple)):
        values = list(interests)
    else:
        raise ValueError("Interests must be a list of non-empty values.")
    normalized = []
    for interest in values:
        if not isinstance(interest, str) or not interest.strip():
            raise ValueError("Interests cannot contain empty values.")
        cleaned = interest.strip()
        if cleaned not in normalized:
            normalized.append(cleaned)
    if not normalized:
        raise ValueError("Enter at least one interest.")
    return normalized


def _make_persona(
    rng: random.Random,
    age_range: tuple[int, int] = (18, 45),
    occupation: str | None = None,
    income_range: str | None = None,
    location: str | None = None,
    interests: list[str] | None = None,
) -> dict[str, Any]:
    selected_income = income_range or rng.choice(INCOME_RANGES)
    selected_interests = (
        list(interests)
        if interests is not None
        else rng.sample(INTERESTS, 3)
    )
    return {
        "user_id": str(uuid.uuid4()),
        "name": rng.choice(NAMES),
        "age": rng.randint(*age_range),
        "occupation": occupation or rng.choice(OCCUPATIONS),
        "education": rng.choice(EDUCATION_LEVELS),
        "location": location or rng.choice(LOCATIONS),
        "income_range": selected_income,
        "interests": selected_interests,
        "shopping_preference": rng.choice(SHOPPING_PREFERENCES),
        "customer_segment": _income_segment(selected_income),
    }


def generate_persona(occupation=None, age=None, seed=None):
    """Generate one persona while preserving the original Module 1 interface."""
    if occupation is not None:
        occupation = _validate_text(occupation, "Occupation")
    rng = random.Random(seed)
    selected_age = rng.randint(18, 45) if age is None else _validate_age(age)
    persona = _make_persona(rng, (selected_age, selected_age), occupation=occupation)
    return persona


def create_custom_persona(
    name: str,
    age: int,
    occupation: str,
    education: str,
    location: str,
    income_range: str,
    interests: list[str] | tuple[str, ...] | str,
    shopping_preference: str,
) -> dict[str, Any]:
    """Validate and create a manually specified persona."""
    cleaned_name = _validate_text(name, "Name")
    selected_age = _validate_age(age)
    cleaned_occupation = _validate_text(occupation, "Occupation")
    cleaned_education = _validate_text(education, "Education")
    cleaned_location = _validate_text(location, "Location")
    cleaned_income = _validate_text(income_range, "Income range")
    cleaned_shopping = _validate_text(shopping_preference, "Shopping preference")
    cleaned_interests = _normalize_interests(interests)
    if cleaned_income not in INCOME_RANGES:
        raise ValueError("Choose a supported income range.")
    if cleaned_education not in EDUCATION_LEVELS:
        raise ValueError("Choose a supported education level.")
    if cleaned_shopping not in SHOPPING_PREFERENCES:
        raise ValueError("Choose a supported shopping preference.")
    return {
        "user_id": str(uuid.uuid4()),
        "name": cleaned_name,
        "age": selected_age,
        "occupation": cleaned_occupation,
        "education": cleaned_education,
        "location": cleaned_location,
        "income_range": cleaned_income,
        "interests": cleaned_interests,
        "shopping_preference": cleaned_shopping,
        "customer_segment": _income_segment(cleaned_income),
    }


def generate_bulk_personas(
    count: int = 10,
    occupation: str | None = None,
    age_range: tuple[int, int] | None = None,
    seed: int | None = None,
) -> list[dict[str, Any]]:
    """Generate a unique set of 10, 25, 50, or 100 synthetic personas."""
    if isinstance(count, bool) or count not in (10, 25, 50, 100):
        raise ValueError("Bulk generation count must be 10, 25, 50, or 100.")
    if occupation is not None:
        occupation = _validate_text(occupation, "Occupation")
    selected_age_range = _age_range(age_range)
    rng = random.Random(seed)
    personas: list[dict[str, Any]] = []
    seen: set[tuple[Any, ...]] = set()
    attempts = 0
    while len(personas) < count and attempts < count * 100:
        attempts += 1
        persona = _make_persona(rng, selected_age_range, occupation=occupation)
        signature = tuple(
            (key, tuple(sorted(value)) if isinstance(value, list) else value)
            for key, value in persona.items()
            if key != "user_id"
        )
        if signature not in seen:
            seen.add(signature)
            personas.append(persona)
    if len(personas) != count:
        raise RuntimeError("Unable to create enough distinct persona profiles.")
    return personas


def _parse_age_group(age_group: str | None) -> tuple[int, int] | None:
    if age_group is None or not age_group.strip() or age_group.casefold() in {
        "any age", "all ages", "any",
    }:
        return None
    normalized = age_group.strip().replace("–", "-").replace("—", "-")
    if normalized.endswith("+") and normalized[:-1].isdigit():
        low = int(normalized[:-1])
        if 18 <= low <= 100:
            return low, 100
    pieces = normalized.split("-")
    if len(pieces) == 2 and all(piece.strip().isdigit() for piece in pieces):
        return _age_range((int(pieces[0]), int(pieces[1])))
    raise ValueError("Age group must be a range such as 25-34 or an open group such as 65+.")


def suggest_personas(
    target_audience: str,
    industry: str = "",
    age_group: str = "",
    occupation: str = "",
    income_category: str = "",
    location: str = "",
    count: int = 5,
    seed: int | None = None,
) -> list[dict[str, Any]]:
    """Create transparent rule-based persona suggestions from audience criteria."""
    audience = _validate_text(target_audience, "Target audience")
    if isinstance(count, bool) or not isinstance(count, int) or not 1 <= count <= 25:
        raise ValueError("Suggestion count must be between 1 and 25.")
    industry_text = industry.strip() if isinstance(industry, str) else ""
    occupation_text = occupation.strip() if isinstance(occupation, str) else ""
    income_text = income_category.strip() if isinstance(income_category, str) else ""
    location_text = location.strip() if isinstance(location, str) else ""
    selected_age_range = _parse_age_group(age_group)

    profile = next(
        (value for key, value in _INDUSTRY_PROFILES.items() if key in industry_text.casefold()),
        None,
    )
    selected_occupation = occupation_text or (profile[0] if profile else None)
    selected_interests = list(profile[1]) if profile else []
    audience_lower = audience.casefold()
    for keyword, interest in (
        ("tech", "Technology"),
        ("travel", "Travel"),
        ("fitness", "Fitness"),
        ("fashion", "Fashion"),
        ("game", "Gaming"),
        ("student", "Education"),
        ("shop", "Shopping"),
    ):
        if keyword in audience_lower and interest not in selected_interests:
            selected_interests.append(interest)
    selected_interests = selected_interests[:3] or None

    income_lookup = {
        "low": "Below 15000",
        "lower": "Below 15000",
        "budget": "Below 15000",
        "lower-middle": "15000-30000",
        "middle": "30000-50000",
        "mid": "30000-50000",
        "upper-middle": "50000-80000",
        "high": "Above 80000",
        "premium": "Above 80000",
    }
    selected_income = next(
        (
            supported for category, supported in income_lookup.items()
            if category in income_text.casefold()
        ),
        income_text if income_text in INCOME_RANGES else None,
    )
    if selected_income and selected_income not in INCOME_RANGES:
        raise ValueError("Choose a supported income category.")
    if location_text and location_text.casefold() in {item.casefold() for item in LOCATIONS}:
        location_text = next(item for item in LOCATIONS if item.casefold() == location_text.casefold())

    rng = random.Random(seed)
    results = []
    seen: set[tuple[Any, ...]] = set()
    selected_age_range = selected_age_range or (18, 45)
    for _ in range(count * 100):
        persona = _make_persona(
            rng,
            age_range=selected_age_range,
            occupation=selected_occupation,
            income_range=selected_income,
            location=location_text or None,
            interests=selected_interests,
        )
        signature = (
            persona["name"],
            persona["age"],
            persona["occupation"],
            persona["education"],
            persona["location"],
            persona["income_range"],
            tuple(persona["interests"]),
            persona["shopping_preference"],
        )
        if signature not in seen:
            seen.add(signature)
            results.append(persona)
            if len(results) == count:
                return results
    raise RuntimeError("Unable to create enough distinct persona suggestions.")


def _age_bucket(age: Any) -> str:
    if not isinstance(age, int) or isinstance(age, bool):
        return "Unknown"
    if age < 25:
        return "18-24"
    if age < 35:
        return "25-34"
    if age < 45:
        return "35-44"
    if age < 55:
        return "45-54"
    if age < 65:
        return "55-64"
    return "65+"


_SIGNATURE_FIELDS = (
    "name", "age", "occupation", "education", "location",
    "income_range", "interests", "shopping_preference",
)


def analyze_persona_diversity(personas: list[dict[str, Any]]) -> dict[str, Any]:
    """Return descriptive distributions and a clearly heuristic diversity score."""
    if not isinstance(personas, list) or not personas:
        raise ValueError("Provide at least one persona for diversity analysis.")
    if any(not isinstance(persona, dict) for persona in personas):
        raise ValueError("Every persona must be a dictionary.")
    distributions: dict[str, dict[str, int]] = {
        "age": dict(Counter(_age_bucket(persona.get("age")) for persona in personas)),
        "occupation": dict(Counter(str(persona.get("occupation", "Unknown")) for persona in personas)),
        "income": dict(Counter(str(persona.get("income_range", "Unknown")) for persona in personas)),
        "location": dict(Counter(str(persona.get("location", "Unknown")) for persona in personas)),
        "interest": dict(Counter(
            str(interest)
            for persona in personas
            for interest in (persona.get("interests") or ["Unknown"])
        )),
    }
    category_limits = {"age": 6, "occupation": len(OCCUPATIONS), "income": 5, "location": len(LOCATIONS), "interest": len(INTERESTS)}
    component_scores = []
    for dimension, counts in distributions.items():
        total = sum(counts.values())
        entropy = -sum((value / total) * math.log(value / total) for value in counts.values())
        max_entropy = math.log(category_limits[dimension])
        component_scores.append(min(1.0, entropy / max_entropy) if max_entropy else 0.0)
    score = round(100 * sum(component_scores) / len(component_scores))

    # Compare core profile attributes only: enriched personas also carry nested
    # dicts/lists (psychology, feature ratings) that are not hashable/sortable.
    signatures = [
        tuple(
            tuple(sorted(map(str, value))) if isinstance(value, (list, tuple)) else str(value)
            for value in (persona.get(key) for key in _SIGNATURE_FIELDS)
        )
        for persona in personas
    ]
    duplicate_count = len(signatures) - len(set(signatures))
    warnings = []
    if duplicate_count:
        warnings.append(f"{duplicate_count} duplicate profile(s) found, excluding unique IDs.")
    if len(personas) < 5:
        warnings.append("A small sample can make the distribution and score unstable.")
    suggestions = [
        f"Broaden {dimension} values; the observed distribution is concentrated."
        for dimension, component in zip(distributions, component_scores)
        if component < 0.4
    ]
    if not suggestions:
        suggestions.append("Current attribute distributions are relatively balanced; keep checking for underrepresented groups.")
    return {
        "score": score,
        "distributions": distributions,
        "warnings": warnings,
        "suggestions": suggestions,
        "duplicate_count": duplicate_count,
        "persona_count": len(personas),
        "score_explanation": (
            "Heuristic diversity score from 0 to 100. It averages normalized Shannon "
            "entropy across age group, occupation, income, location, and interests; "
            "it is not a scientifically validated metric."
        ),
    }


def compare_personas(personas: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Return side-by-side comparison rows for two or more personas."""
    if not isinstance(personas, list) or len(personas) < 2:
        raise ValueError("Select at least two personas to compare.")
    if any(not isinstance(persona, dict) for persona in personas):
        raise ValueError("Every persona must be a dictionary.")
    fields = (
        ("Age", "age"),
        ("Occupation", "occupation"),
        ("Education", "education"),
        ("Income", "income_range"),
        ("Location", "location"),
        ("Interests", "interests"),
        ("Shopping preferences", "shopping_preference"),
    )
    rows = []
    for label, key in fields:
        values = [
            ", ".join(map(str, persona.get(key, [])))
            if isinstance(persona.get(key), (list, tuple))
            else str(persona.get(key, "—"))
            for persona in personas
        ]
        rows.append({"attribute": label, "values": values, "different": len(set(values)) > 1})
    return rows


def export_personas(personas: list[dict[str, Any]], file_format: str = "json") -> str:
    """Serialize personas as JSON or flattened CSV text."""
    if not isinstance(personas, list) or any(not isinstance(persona, dict) for persona in personas):
        raise ValueError("Personas must be a list of dictionaries.")
    normalized_format = file_format.casefold() if isinstance(file_format, str) else ""
    if normalized_format == "json":
        return json.dumps(personas, ensure_ascii=False, indent=2, default=str)
    if normalized_format != "csv":
        raise ValueError("File format must be 'csv' or 'json'.")
    fields = list(dict.fromkeys(key for persona in personas for key in persona))
    output = io.StringIO(newline="")
    writer = csv.DictWriter(output, fieldnames=fields, extrasaction="ignore")
    writer.writeheader()
    for persona in personas:
        writer.writerow({
            key: json.dumps(value, ensure_ascii=False) if isinstance(value, (dict, list, tuple)) else value
            for key, value in persona.items()
        })
    return output.getvalue()


if __name__ == "__main__":
    user = generate_persona()
    print("\nSYNTHETIC USER PROFILE")
    print("-" * 35)
    for key, value in user.items():
        print(f"{key}: {value}")
