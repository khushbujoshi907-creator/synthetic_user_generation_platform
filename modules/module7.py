"""User journey simulation for synthetic personas."""

from __future__ import annotations

DEFAULT_JOURNEY = [
    "Open Application",
    "Search Product",
    "Compare Prices",
    "Add to Cart",
    "Checkout",
    "Payment",
]


def simulate_journey(persona: dict) -> list[str]:
    """Return a simple shopping journey, with a discount check for low budgets.

    Module 1 personas do not currently define ``budget``. Missing values are
    intentionally treated as a standard journey; callers may pass a derived
    budget scenario without modifying the original persona.
    """
    if not isinstance(persona, dict):
        raise ValueError("Persona must be a dictionary.")

    journey = DEFAULT_JOURNEY.copy()
    if persona.get("budget") == "Low":
        journey.insert(2, "Check Discounts")
    return journey
