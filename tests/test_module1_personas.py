from __future__ import annotations

import csv
import io
import json
import unittest

from modules.module1 import (
    analyze_persona_diversity,
    compare_personas,
    create_custom_persona,
    export_personas,
    generate_bulk_personas,
    generate_persona,
    suggest_personas,
)
from modules.module2 import generate_behavior
from modules.module4 import generate_psychology
from modules.module5 import SyntheticInterviewEngine
from modules.module6 import test_features


class ModuleOnePersonaTests(unittest.TestCase):
    def test_existing_generator_applies_filters_and_keeps_module_contract(self) -> None:
        persona = generate_persona(occupation="teacher", age=42, seed=7)

        self.assertEqual(persona["age"], 42)
        self.assertEqual(persona["occupation"], "teacher")
        self.assertTrue(persona["user_id"])
        self.assertEqual(
            set(persona),
            {
                "user_id", "name", "age", "occupation", "education", "location",
                "income_range", "interests", "shopping_preference", "customer_segment",
            },
        )

    def test_custom_persona_validation_and_unique_ids(self) -> None:
        fields = {
            "name": "Alex",
            "age": 34,
            "occupation": "Researcher",
            "education": "graduate",
            "location": "Toronto",
            "income_range": "30000-50000",
            "interests": "Technology, Reading",
            "shopping_preference": "Both",
        }
        first = create_custom_persona(**fields)
        second = create_custom_persona(**fields)

        self.assertNotEqual(first["user_id"], second["user_id"])
        self.assertEqual(first["interests"], ["Technology", "Reading"])
        self.assertEqual(first["age"], 34)
        with self.assertRaises(ValueError):
            create_custom_persona(**{**fields, "age": 17})
        with self.assertRaises(ValueError):
            create_custom_persona(**{**fields, "interests": " , "})

    def test_smart_suggestions_follow_selected_audience_filters(self) -> None:
        suggestions = suggest_personas(
            target_audience="tech-focused travelers",
            industry="Technology",
            age_group="25-34",
            occupation="",
            income_category="High",
            location="Mumbai",
            count=5,
            seed=13,
        )

        self.assertEqual(len(suggestions), 5)
        self.assertTrue(all(25 <= persona["age"] <= 34 for persona in suggestions))
        self.assertTrue(all(persona["occupation"] == "software engineer" for persona in suggestions))
        self.assertTrue(all(persona["income_range"] == "Above 80000" for persona in suggestions))
        self.assertTrue(all(persona["location"] == "Mumbai" for persona in suggestions))
        self.assertTrue(all("Technology" in persona["interests"] for persona in suggestions))

    def test_bulk_generation_supported_sizes_are_unique_and_filtered(self) -> None:
        for count in (10, 25, 50, 100):
            with self.subTest(count=count):
                personas = generate_bulk_personas(
                    count=count,
                    occupation="teacher",
                    age_range=(30, 45),
                    seed=101,
                )
                signatures = {
                    (
                        persona["name"], persona["age"], persona["occupation"],
                        persona["education"], persona["location"], persona["income_range"],
                        tuple(persona["interests"]), persona["shopping_preference"],
                    )
                    for persona in personas
                }
                self.assertEqual(len(personas), count)
                self.assertEqual(len(signatures), count)
                self.assertEqual(len({persona["user_id"] for persona in personas}), count)
                self.assertTrue(all(persona["occupation"] == "teacher" for persona in personas))
                self.assertTrue(all(30 <= persona["age"] <= 45 for persona in personas))
        with self.assertRaises(ValueError):
            generate_bulk_personas(count=9)

    def test_diversity_analysis_and_comparison(self) -> None:
        personas = generate_bulk_personas(count=10, seed=31)
        analysis = analyze_persona_diversity(personas)
        comparison = compare_personas(personas[:2])

        self.assertGreaterEqual(analysis["score"], 0)
        self.assertLessEqual(analysis["score"], 100)
        self.assertEqual(
            set(analysis["distributions"]),
            {"age", "occupation", "income", "location", "interest"},
        )
        self.assertIn("not a scientifically validated metric", analysis["score_explanation"])
        self.assertEqual(len(comparison), 7)
        self.assertTrue(any(row["different"] for row in comparison))
        with self.assertRaises(ValueError):
            compare_personas(personas[:1])

    def test_csv_json_exports_and_downstream_module_compatibility(self) -> None:
        persona = generate_bulk_personas(count=10, seed=19)[0]
        csv_result = export_personas([persona], "csv")
        json_result = export_personas([persona], "json")

        self.assertEqual(next(csv.DictReader(io.StringIO(csv_result)))["user_id"], persona["user_id"])
        self.assertEqual(json.loads(json_result)[0]["user_id"], persona["user_id"])
        prepared = generate_behavior(persona)
        prepared["psychology"] = generate_psychology(prepared)
        prepared["interview"] = SyntheticInterviewEngine(seed=1).generate_answer(
            "What do you expect from this product?", prepared
        )
        prepared["feature_ratings"] = test_features(prepared)
        self.assertTrue(prepared["behavior"])
        self.assertTrue(prepared["interview"]["answer"])
        self.assertTrue(prepared["feature_ratings"])


if __name__ == "__main__":
    unittest.main()
