"""Tests for the platform upgrade: bug-fix regressions and new modules."""

from __future__ import annotations

import os
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

from modules import llm
from modules.focus_group import run_focus_group
from modules.insights import generate_insights
from modules.interview_service import find_similar, interview, memory_profile
from modules.journey_engine import Scenario, compare_scenarios, conversion_probability, run_funnel
from modules.module1 import analyze_persona_diversity, generate_persona
from modules.module2 import generate_behavior
from modules.module4 import generate_psychology
from modules.module5 import SyntheticInterviewEngine, detect_topic
from modules.module6 import evaluate_feature
from modules.pipeline import SEGMENT_INCOMES, generate_cohort
from modules.psychometrics import BIG_FIVE, normalize_level
from modules.research_lab import run_concept_test, run_pricing_study
from modules.storage import WorkspaceRepository
from modules.text_analytics import analyze_corpus, sentiment_label, sentiment_score

COHORT = generate_cohort(30, seed=11)


class BugFixRegressionTests(unittest.TestCase):
    def test_module4_honours_seed_and_persona(self) -> None:
        persona = {"occupation": "software engineer", "age": 26, "interests": ["Technology"], "income_range": "50000-80000"}
        self.assertEqual(generate_psychology(persona, seed=5), generate_psychology(persona, seed=5))
        self.assertNotEqual(generate_psychology(persona, seed=5)["big_five"], generate_psychology(persona, seed=6)["big_five"])
        legacy_keys = {"risk_taking", "price_sensitivity", "brand_loyalty", "technology_adoption"}
        self.assertTrue(legacy_keys.issubset(generate_psychology(persona, seed=1)))
        self.assertTrue(all(generate_psychology(persona, seed=1)[k] in ("low", "medium", "high") for k in legacy_keys))

    def test_psychology_case_now_changes_interview_answers(self) -> None:
        # Before the fix, lowercase Module 4 levels never matched "High"/"Low".
        persona = {"behavior": "Value Focused", "psychology": {"technology_adoption": "high"}}
        answer = SyntheticInterviewEngine().generate_answer("Would you use advanced AI features?", persona)["answer"]
        self.assertIn("advanced digital features", answer)
        persona["psychology"]["technology_adoption"] = "low"
        answer = SyntheticInterviewEngine().generate_answer("Would you use advanced AI features?", persona)["answer"]
        self.assertIn("simple and familiar", answer)

    def test_psychology_case_now_changes_feature_ratings(self) -> None:
        high = evaluate_feature("AI Recommendations", {"psychology": {"technology_adoption": "high"}})
        low = evaluate_feature("AI Recommendations", {"psychology": {"technology_adoption": "low"}})
        self.assertGreater(high["rating"], low["rating"])

    def test_confidence_is_deterministic_and_explained(self) -> None:
        persona = {"psychology": {"price_sensitivity": "high"}}
        first = SyntheticInterviewEngine().generate_answer("Is the price affordable?", persona)
        second = SyntheticInterviewEngine().generate_answer("Is the price affordable?", persona)
        self.assertEqual(first["confidence_score"], second["confidence_score"])
        self.assertIn("price sensitivity", first["confidence_basis"])

    def test_topic_detection_uses_whole_words(self) -> None:
        self.assertEqual(detect_topic("Can you explain why you are happy?"), "general")
        self.assertEqual(detect_topic("Would you use AI features?"), "technology")

    def test_diversity_analysis_accepts_enriched_personas(self) -> None:
        analysis = analyze_persona_diversity(COHORT)
        self.assertEqual(analysis["persona_count"], len(COHORT))

    def test_segment_filter_keeps_income_consistent(self) -> None:
        for segment, incomes in SEGMENT_INCOMES.items():
            users = generate_cohort(6, segment=segment, seed=2)
            self.assertTrue(all(u["customer_segment"] == segment and u["income_range"] in incomes for u in users))

    def test_normalize_level(self) -> None:
        self.assertEqual(normalize_level("high"), "High")
        self.assertEqual(normalize_level(None), "Medium")


class PsychometricsTests(unittest.TestCase):
    def test_trait_labels_match_their_scores(self) -> None:
        from modules.psychometrics import level

        for user in generate_cohort(120, seed=5):
            psychology = user["psychology"]
            for trait, score in psychology["trait_scores"].items():
                self.assertEqual(psychology[trait], level(score), (user["user_id"], trait, score))

    def test_big_five_scores_bounded_and_occupation_shifted(self) -> None:
        designers = generate_cohort(40, occupation="designer", seed=1)
        teachers = generate_cohort(40, occupation="teacher", seed=1)
        mean = lambda users, t: sum(u["psychology"]["big_five"][t] for u in users) / len(users)  # noqa: E731
        self.assertGreater(mean(designers, "openness"), mean(teachers, "openness"))
        for user in designers:
            self.assertTrue(all(0 <= user["psychology"]["big_five"][t] <= 1 for t in BIG_FIVE))


class StorageTests(unittest.TestCase):
    def setUp(self) -> None:
        self.repo = WorkspaceRepository(Path(tempfile.mkdtemp()) / "test.db")

    def test_users_artifacts_activities_roundtrip(self) -> None:
        self.repo.upsert_users(COHORT[:3])
        self.assertEqual({u["user_id"] for u in self.repo.list_users()}, {u["user_id"] for u in COHORT[:3]})
        self.repo.add_artifact("experiment", {"winner": "A"}, None)
        self.repo.add_artifact("interview", {"answer": "x", "user_id": COHORT[0]["user_id"]}, COHORT[0]["user_id"])
        self.repo.log_activity("Test", "detail")
        self.assertEqual(self.repo.artifact_counts()["experiment"], 1)
        self.assertEqual(self.repo.list_activities()[0]["title"], "Test")
        self.assertEqual(self.repo.delete_users([COHORT[0]["user_id"]]), 1)
        self.assertEqual(self.repo.artifact_counts()["interview"], 0)
        self.repo.reset_workspace()
        self.assertEqual(self.repo.stats()["users"], 0)

    def test_invalid_inputs_rejected(self) -> None:
        with self.assertRaises(ValueError):
            self.repo.add_artifact("unknown", {})
        with self.assertRaises(ValueError):
            self.repo.upsert_users([{"name": "no id"}])


class SimulationTests(unittest.TestCase):
    def test_funnel_is_consistent_and_reproducible(self) -> None:
        first = run_funnel(COHORT, Scenario(), 50, seed=3)
        self.assertEqual(first, run_funnel(COHORT, Scenario(), 50, seed=3))
        self.assertTrue(0 < first["conversion_rate"] < 1)
        for row in first["funnel"]:
            self.assertEqual(row["entered"], row["dropped"] + row["continued"])

    def test_funnel_steps_follow_journey_order(self) -> None:
        from modules.journey_engine import BASE_LOGIT

        result = run_funnel(COHORT, Scenario(), 50, seed=3)
        order = [row["step"] for row in result["funnel"]]
        canonical = [step for step in BASE_LOGIT if step in order]
        self.assertEqual(order, canonical)
        core = [row for row in result["funnel"] if not row["optional"]]
        # A funnel over the steps every session shares can only narrow.
        for earlier, later in zip(core, core[1:]):
            self.assertGreaterEqual(earlier["entered"], later["entered"])

    def test_better_scenario_converts_more(self) -> None:
        bad = Scenario("Bad", "Premium", 0.8, trust_signals=False, guest_checkout=False)
        good = Scenario("Good", "Budget", 0.1, trust_signals=True, discount_offered=True)
        result = compare_scenarios(COHORT, bad, good, 100, seed=1)
        self.assertGreater(result["absolute_lift"], 0)
        self.assertGreater(conversion_probability(COHORT[0], good), conversion_probability(COHORT[0], bad))

    def test_scenario_validation(self) -> None:
        with self.assertRaises(ValueError):
            run_funnel(COHORT, Scenario(ux_friction=2.0))

    def test_focus_group_dynamics(self) -> None:
        concept = {"name": "X", "price_level": "Mid-range", "features": ["Free Delivery", "AI Recommendations"]}
        result = run_focus_group(COHORT[:6], concept, rounds=3, seed=4)
        self.assertEqual(len(result["round_metrics"]), 4)
        self.assertTrue(all(len(p["trajectory"]) == 4 for p in result["participants"]))
        self.assertTrue(all(-1 <= p["final_stance"] <= 1 for p in result["participants"]))
        self.assertLessEqual(result["round_metrics"][-1]["polarization"], result["round_metrics"][0]["polarization"] + 1e-9)
        self.assertEqual(result["summary"]["narrative_source"], "template")
        with self.assertRaises(ValueError):
            run_focus_group(COHORT[:2], concept)


class ResearchLabTests(unittest.TestCase):
    def test_concept_test_detects_clear_difference(self) -> None:
        cheap = {"name": "Cheap", "price_level": "Budget", "features": ["Free Delivery", "Cash on Delivery"]}
        pricey = {"name": "Pricey", "price_level": "Premium", "features": ["Subscription Plans"]}
        result = run_concept_test(COHORT, pricey, cheap)
        self.assertTrue(result["significant"])
        self.assertEqual(result["winner"], "Cheap")
        self.assertLess(result["ci95"][0], result["mean_difference"])

    def test_pricing_points_are_ordered(self) -> None:
        study = run_pricing_study(COHORT, 499)
        low, high = study["acceptable_range"]
        self.assertIsNotNone(study["price_points"]["optimal_price_point"])
        self.assertLess(low, high)
        with self.assertRaises(ValueError):
            run_pricing_study(COHORT, -5)


class TextAndInsightTests(unittest.TestCase):
    def test_sentiment(self) -> None:
        self.assertEqual(sentiment_label(sentiment_score("This is great and easy to use")), "Positive")
        self.assertEqual(sentiment_label(sentiment_score("Too expensive and slow")), "Negative")
        self.assertEqual(sentiment_label(sentiment_score("It is not good")), "Negative")

    def test_corpus_and_insights(self) -> None:
        corpus = analyze_corpus([u["interview"] for u in COHORT])
        self.assertEqual(corpus["responses"], len(COHORT))
        self.assertTrue(corpus["themes"])
        insights = generate_insights(COHORT, [u["interview"] for u in COHORT])
        self.assertTrue(insights)
        self.assertEqual(insights, sorted(insights, key=lambda i: i["priority"], reverse=True))


class InterviewServiceTests(unittest.TestCase):
    def setUp(self) -> None:
        self.db = str(Path(tempfile.mkdtemp()) / "mem.db")
        self.user = COHORT[0]

    def test_memory_recall_and_profile(self) -> None:
        first = interview(self.user, "How important is affordable pricing?", use_llm=False, db_path=self.db)
        second = interview(self.user, "How important is pricing to you?", use_llm=False, db_path=self.db)
        self.assertEqual(first["source"], "rule-based")
        self.assertIsNone(first["memory_recall"])
        self.assertIsNotNone(second["memory_recall"])
        self.assertTrue(second["answer"].startswith("As I mentioned before"))
        self.assertEqual(memory_profile(self.user["user_id"], db_path=self.db)["records"], 2)

    def test_find_similar_threshold(self) -> None:
        self.assertIsNone(find_similar([{"questions": "Do you like travel?"}], "How important is pricing?"))


class _FakeMessages:
    def __init__(self, stop_reason="end_turn", text="I love it, honestly.", error=None):
        self.stop_reason, self.text, self.error = stop_reason, text, error

    def create(self, **kwargs):
        if self.error:
            raise self.error
        self.kwargs = kwargs
        return SimpleNamespace(stop_reason=self.stop_reason,
                               content=[SimpleNamespace(type="text", text=self.text)])


class LLMFallbackTests(unittest.TestCase):
    def setUp(self) -> None:
        llm.set_mode("auto")
        self.db = str(Path(tempfile.mkdtemp()) / "mem.db")

    def tearDown(self) -> None:
        llm._client = None
        llm._state["disabled_until"] = 0.0
        llm.set_mode(os.getenv("SYNTH_LLM_MODE", "auto"))

    def _install(self, messages) -> None:
        llm._client = SimpleNamespace(beta=SimpleNamespace(messages=messages))

    def test_claude_answer_is_used_and_labelled(self) -> None:
        fake = _FakeMessages()
        self._install(fake)
        result = interview(COHORT[1], "Would you try this app?", use_llm=True, db_path=self.db)
        self.assertEqual(result["answer"], "I love it, honestly.")
        self.assertTrue(result["source"].startswith("claude"))
        self.assertEqual(fake.kwargs["model"], llm.MODEL)

    def test_refusal_falls_back_to_rules(self) -> None:
        self._install(_FakeMessages(stop_reason="refusal"))
        result = interview(COHORT[1], "Would you try this app?", use_llm=True, db_path=self.db)
        self.assertEqual(result["source"], "rule-based")

    def test_connection_error_trips_breaker(self) -> None:
        import anthropic

        error = anthropic.APIConnectionError(request=mock.Mock())
        self._install(_FakeMessages(error=error))
        self.assertIsNone(llm.complete("system", "prompt"))
        self.assertFalse(llm.is_enabled())
        self.assertIn("APIConnectionError", llm.status()["last_error"])

    def test_missing_credentials_fall_back(self) -> None:
        # The SDK raises a plain TypeError when no API key or sign-in is configured.
        error = TypeError("Could not resolve authentication method.")
        self._install(_FakeMessages(error=error))
        result = interview(COHORT[1], "Would you try this app?", use_llm=True, db_path=self.db)
        self.assertEqual(result["source"], "rule-based")
        self.assertFalse(llm.is_enabled())
        self.assertIn("TypeError", llm.status()["last_error"])

    def test_status_reports_missing_credentials_before_any_call(self) -> None:
        llm._client = SimpleNamespace(api_key=None, auth_token=None, credentials=None,
                                      beta=SimpleNamespace(messages=_FakeMessages()))
        self.assertFalse(llm.has_credentials())
        self.assertFalse(llm.status()["active"])
        self.assertIn("No credentials", llm.status()["label"])
        llm._client = SimpleNamespace(api_key="sk-test", auth_token=None, credentials=None,
                                      beta=SimpleNamespace(messages=_FakeMessages()))
        self.assertTrue(llm.is_enabled())

    def test_off_mode_never_calls(self) -> None:
        fake = _FakeMessages()
        self._install(fake)
        llm.set_mode("off")
        self.assertIsNone(llm.complete("system", "prompt"))
        self.assertFalse(hasattr(fake, "kwargs"))


class MachineLearningTests(unittest.TestCase):
    def test_segmentation(self) -> None:
        from modules.ml_models import segment_users

        result = segment_users(COHORT)
        self.assertEqual(len(result["assignments"]), len(COHORT))
        self.assertTrue(-1 <= result["silhouette"] <= 1)
        self.assertEqual(sum(p["size"] for p in result["profiles"]), len(COHORT))
        with self.assertRaises(ValueError):
            segment_users(COHORT[:3])

    def test_conversion_model_learns_signal(self) -> None:
        from modules.ml_models import predict_conversion, train_conversion_model

        bundle = train_conversion_model(size=400, seed=3, save=False)
        metrics = bundle["metadata"]["metrics"]
        self.assertGreater(metrics["roc_auc"], 0.6)          # clearly better than chance
        self.assertLessEqual(metrics["roc_auc"], metrics["oracle_auc"] + 0.08)
        probabilities = predict_conversion(bundle, COHORT[:5])
        self.assertTrue(all(0 <= p <= 1 for p in probabilities))


if __name__ == "__main__":
    unittest.main()
