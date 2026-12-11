"""Unit and integration tests for Exam4CET6WAI (cet6_studio)."""

import copy
import json
import tempfile
import unittest
from pathlib import Path

from cet6_studio.cli import main as cli_main
from cet6_studio.generator import generate_exam_offline
from cet6_studio.metrics import assess_exam
from cet6_studio.normalizer import (
    count_chinese_chars,
    flesch_kincaid_grade,
    reconstruct_text_from_words_json,
)
from cet6_studio.schema import validate_exam_structure
from cet6_studio.skill_enhancer import enhance_skill_from_assessments, generate_skill_from_baseline


class TestSchemaValidation(unittest.TestCase):
    def test_offline_generated_exam_is_structurally_valid(self) -> None:
        exam = generate_exam_offline(exam_id="test-valid-001")
        is_valid, errors, warnings = validate_exam_structure(exam)
        self.assertTrue(is_valid, f"Unexpected schema errors: {errors}")
        self.assertEqual(errors, [])
        self.assertEqual(warnings, [])

    def test_detects_missing_questions_and_duplicate_cloze_answers(self) -> None:
        exam = copy.deepcopy(generate_exam_offline(exam_id="test-broken-001"))
        # Remove one Reading C question
        exam["sections"]["reading_c_careful"]["passages"][0]["questions"].pop()
        # Duplicate a Reading A answer
        exam["sections"]["reading_a_banked_cloze"]["questions"][1]["answer"] = (
            exam["sections"]["reading_a_banked_cloze"]["questions"][0]["answer"]
        )
        is_valid, errors, _ = validate_exam_structure(exam)
        self.assertFalse(is_valid)
        self.assertTrue(any("expected 5 questions" in e for e in errors))
        self.assertTrue(any("duplicate answers" in e for e in errors))


class TestQualityMetrics(unittest.TestCase):
    def test_offline_exam_passes_all_quality_gates(self) -> None:
        exam = generate_exam_offline(exam_id="test-metrics-001")
        report = assess_exam(exam)
        self.assertTrue(report["passed"], f"Expected PASS, got gates={report['quality_gates']}")
        self.assertGreaterEqual(report["overall_score"], 85.0)
        self.assertEqual(report["dimensions"]["structural_compliance"]["score"], 100.0)
        self.assertEqual(report["dimensions"]["distractor_and_answer_quality"]["score"], 100.0)
        self.assertEqual(report["dimensions"]["originality_and_authenticity"]["score"], 100.0)

    def test_detects_skewed_answers_and_longest_option_giveaway(self) -> None:
        exam = copy.deepcopy(generate_exam_offline(exam_id="test-skew-001"))
        # Force all Reading C answers to 'A' and make 'A' artificially long
        for p in exam["sections"]["reading_c_careful"]["passages"]:
            for q in p["questions"]:
                q["answer"] = "A"
                q["options"]["A"] = q["options"]["A"] + " with an overly detailed giveaway clause added here."
        for sub in ("long_conversations", "passages", "lectures"):
            for it in exam["sections"]["listening"][sub]:
                for q in it["questions"]:
                    q["answer"] = "A"
                    q["options"]["A"] = q["options"]["A"] + " with an overly detailed giveaway clause added here."
        report = assess_exam(exam)
        d4 = report["dimensions"]["distractor_and_answer_quality"]["score"]
        self.assertLess(d4, 70.0)
        rule_ids = {r["rule_id"] for r in report["recommendations"]}
        self.assertIn("balance_answer_keys", rule_ids)
        self.assertIn("balance_option_lengths", rule_ids)

    def test_detects_verbatim_reading_b_copy_and_corpus_overlap(self) -> None:
        exam = copy.deepcopy(generate_exam_offline(exam_id="test-orig-001"))
        # Copy 12 verbatim words from paragraph A into statement 36
        para_a = exam["sections"]["reading_b_matching"]["paragraphs"][0]["text"]
        exam["sections"]["reading_b_matching"]["questions"][0]["answer"] = "A"
        exam["sections"]["reading_b_matching"]["questions"][0]["statement"] = " ".join(para_a.split()[:14])

        # Build synthetic corpus n-grams from reading_c passage 1 to simulate copying
        p1_words = [w.lower() for w in exam["sections"]["reading_c_careful"]["passages"][0]["text"].split()]
        fake_ngrams = {" ".join(p1_words[i : i + 6]) for i in range(len(p1_words) - 6)}

        report = assess_exam(exam, corpus_ngrams=fake_ngrams)
        rule_ids = {r["rule_id"] for r in report["recommendations"]}
        self.assertIn("enforce_reading_b_paraphrasing", rule_ids)
        self.assertIn("reduce_corpus_overlap", rule_ids)


class TestNormalizerHelpers(unittest.TestCase):
    def test_reconstruct_text_and_metrics_helpers(self) -> None:
        words_json = {
            "pages": [
                {
                    "w": [
                        ["Part", 0, 0, 1, 1, 0],
                        ["I", 1, 0, 2, 1, 0],
                        ["Writing", 2, 0, 3, 1, 0],
                        ["Hello", 0, 2, 1, 3, 1],
                        ["world", 1, 2, 2, 3, 1],
                    ]
                }
            ]
        }
        reconstructed = reconstruct_text_from_words_json(words_json)
        self.assertIn("Part I Writing", reconstructed)
        self.assertIn("Hello world", reconstructed)
        self.assertEqual(count_chinese_chars("大学英语六级CET-6"), 6)
        self.assertGreater(
            flesch_kincaid_grade(
                "Interdisciplinary environmental research requires systematic empirical evaluation across metropolitan institutions."
            ),
            12.0,
        )


class TestSkillEnhancerAndCLI(unittest.TestCase):
    def test_skill_init_enhance_and_idempotency(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            tmp = Path(td)
            skill_path = tmp / "skills" / "cet6-exam-generator" / "SKILL.md"
            generate_skill_from_baseline(baseline=None, skill_path=skill_path, version="1.0.0")
            self.assertTrue(skill_path.exists())
            self.assertIn("version: 1.0.0", skill_path.read_text(encoding="utf-8"))

            exam = generate_exam_offline(exam_id="test-enh-001")
            report = assess_exam(exam)
            res1 = enhance_skill_from_assessments([report], skill_path)
            self.assertEqual(res1["status"], "enhanced")
            self.assertEqual(res1["to_version"], "1.1.0")
            self.assertTrue((skill_path.parent / "changelog.json").exists())

            # Second run with same report should be idempotent
            res2 = enhance_skill_from_assessments([report], skill_path)
            self.assertEqual(res2["status"], "unchanged")

    def test_cli_end_to_end(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            tmp = Path(td)
            exam_path = tmp / "exam.json"
            report_path = tmp / "report.json"
            skill_path = tmp / "SKILL.md"

            self.assertEqual(cli_main(["sources"]), 0)
            self.assertEqual(cli_main(["init-skill", "--skill", str(skill_path)]), 0)
            self.assertEqual(
                cli_main(["generate", "--mode", "offline", "--skill", str(skill_path), "--output", str(exam_path)]),
                0,
            )
            self.assertEqual(
                cli_main(["assess", "--exam", str(exam_path), "--output", str(report_path)]),
                0,
            )
            report = json.loads(report_path.read_text(encoding="utf-8"))
            self.assertTrue(report["passed"])
            self.assertEqual(
                cli_main(["enhance-skill", "--reports", str(report_path), "--skill", str(skill_path)]),
                0,
            )


class TestLLMProviderResolution(unittest.TestCase):
    def test_prefers_kimi_then_falls_back_to_deepseek(self) -> None:
        import os
        from unittest.mock import patch
        from cet6_studio.llm_client import resolve_llm_config

        with patch.dict(os.environ, {}, clear=True):
            self.assertIsNone(resolve_llm_config())

        with patch.dict(os.environ, {"DEEPSEEK_API_KEY": "ds-test"}, clear=True):
            cfg = resolve_llm_config()
            self.assertIsNotNone(cfg)
            self.assertEqual(cfg[0], "deepseek")
            self.assertIn("deepseek.com", cfg[2])

        with patch.dict(
            os.environ,
            {"KIMI_API_KEY": "kimi-test", "DEEPSEEK_API_KEY": "ds-test"},
            clear=True,
        ):
            cfg = resolve_llm_config()
            self.assertIsNotNone(cfg)
            self.assertEqual(cfg[0], "kimi")
            self.assertIn("moonshot.cn", cfg[2])


if __name__ == "__main__":
    unittest.main()
