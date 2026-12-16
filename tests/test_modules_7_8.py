from __future__ import annotations

import unittest

from modules.module1 import generate_persona
from modules.module7 import DEFAULT_JOURNEY, simulate_journey
from modules.module8 import AGENT_SPEC, run_multi_agent_interaction


class UserJourneyTests(unittest.TestCase):
    def test_low_budget_inserts_discount_step_at_index_two(self) -> None:
        journey = simulate_journey({"budget": "Low"})

        self.assertEqual(journey[2], "Check Discounts")
        self.assertEqual(journey[:2], DEFAULT_JOURNEY[:2])
        self.assertEqual(journey[3:], DEFAULT_JOURNEY[2:])

    def test_module_one_persona_without_budget_uses_default_journey(self) -> None:
        persona = generate_persona()

        self.assertNotIn("budget", persona)
        self.assertEqual(simulate_journey(persona), DEFAULT_JOURNEY)

    def test_invalid_persona_is_rejected(self) -> None:
        with self.assertRaises(ValueError):
            simulate_journey(None)


class MultiAgentTests(unittest.TestCase):
    def test_role_flow_reuses_interview_module_and_returns_insights(self) -> None:
        persona = generate_persona()
        persona.update(
            behavior="Price Conscious",
            decision_style="Compares prices before purchasing",
            customer_segment="Budget Customer",
        )

        result = run_multi_agent_interaction(persona, "What matters most about pricing?", seed=7)

        self.assertEqual(len(result["interaction_flow"]), len(AGENT_SPEC))
        self.assertEqual(len(result["agent_activities"]), len(AGENT_SPEC))
        self.assertTrue(result["simulation_result"]["answer"])
        self.assertTrue(result["final_research_insights"])

    def test_empty_question_is_rejected(self) -> None:
        with self.assertRaises(ValueError):
            run_multi_agent_interaction({}, " ")


if __name__ == "__main__":
    unittest.main()
