"""Five-dimension quantitative quality assessment engine for CET-6 test exams."""

import json
import re
from collections import Counter
from pathlib import Path
from typing import Any, Dict, List, Optional, Set, Tuple

from cet6_studio.normalizer import (
    avg_sentence_length,
    collect_corpus_ngrams,
    count_chinese_chars,
    count_syllables,
    flesch_kincaid_grade,
    lexical_diversity,
    tokenize_english,
)
from cet6_studio.schema import CET6_SPEC, VALID_MCQ_KEYS, validate_exam_structure

DIMENSION_WEIGHTS: Dict[str, float] = {
    "structural_compliance": 0.25,
    "length_and_pacing": 0.20,
    "lexical_and_readability": 0.20,
    "distractor_and_answer_quality": 0.20,
    "originality_and_authenticity": 0.15,
}

DEFAULT_QUALITY_GATES: Dict[str, float] = {
    "overall_min": 85.0,
    "structural_compliance_min": 100.0,
    "length_and_pacing_min": 80.0,
    "lexical_and_readability_min": 75.0,
    "distractor_and_answer_quality_min": 80.0,
    "originality_and_authenticity_min": 85.0,
}


def _range_score(value: float, low: float, high: float) -> float:
    """Return 100.0 when value is within [low, high], decaying linearly outside."""
    if low <= value <= high:
        return 100.0
    if value < low:
        gap = low - value
        span = max(low * 0.5, 1.0)
        return round(max(0.0, 100.0 * (1.0 - gap / span)), 2)
    gap = value - high
    span = max(high * 0.5, 1.0)
    return round(max(0.0, 100.0 * (1.0 - gap / span)), 2)


def _score_to_grade(score: float) -> str:
    if score >= 92:
        return "A"
    if score >= 85:
        return "B"
    if score >= 75:
        return "C"
    if score >= 60:
        return "D"
    return "F"


def _collect_all_mcqs(exam: Dict[str, Any]) -> List[Tuple[str, Dict[str, Any]]]:
    sections = exam.get("sections") or {}
    mcqs: List[Tuple[str, Dict[str, Any]]] = []
    listening = sections.get("listening") or {}
    for sub in ("long_conversations", "passages", "lectures"):
        for item in listening.get(sub) or []:
            for q in item.get("questions") or []:
                mcqs.append((f"listening.{sub}", q))
    rc = sections.get("reading_c_careful") or {}
    for p in rc.get("passages") or []:
        for q in p.get("questions") or []:
            mcqs.append(("reading_c", q))
    return mcqs


def _extract_english_body_texts(exam: Dict[str, Any]) -> List[str]:
    sections = exam.get("sections") or {}
    texts: List[str] = []
    listening = sections.get("listening") or {}
    for sub in ("long_conversations", "passages", "lectures"):
        for item in listening.get(sub) or []:
            if item.get("script"):
                texts.append(str(item["script"]))
    ra = sections.get("reading_a_banked_cloze") or {}
    if ra.get("passage"):
        texts.append(str(ra["passage"]))
    rb = sections.get("reading_b_matching") or {}
    for p in rb.get("paragraphs") or []:
        if isinstance(p, dict) and p.get("text"):
            texts.append(str(p["text"]))
    rc = sections.get("reading_c_careful") or {}
    for p in rc.get("passages") or []:
        if isinstance(p, dict) and p.get("text"):
            texts.append(str(p["text"]))
    return texts


def assess_exam(
    exam: Dict[str, Any],
    baseline: Optional[Dict[str, Any]] = None,
    corpus_ngrams: Optional[Set[str]] = None,
    normalized_corpus_dir: Optional[Path] = None,
) -> Dict[str, Any]:
    """Assess a CET-6 exam across 5 weighted quality dimensions with clear diagnostics."""
    recommendations: List[Dict[str, Any]] = []
    sections = exam.get("sections") or {}

    # ------------------------------------------------------------------
    # D1: Structural Compliance (25%)
    # ------------------------------------------------------------------
    is_valid, errors, warnings = validate_exam_structure(exam)
    d1_score = max(0.0, round(100.0 - 15.0 * len(errors) - 2.0 * len(warnings), 2))
    if errors:
        recommendations.append(
            {
                "dimension": "structural_compliance",
                "rule_id": "fix_schema_compliance",
                "severity": "critical",
                "message": f"Fix {len(errors)} structural schema error(s): {errors[:3]}",
            }
        )

    # ------------------------------------------------------------------
    # D2: Length & Pacing Fidelity (20%)
    # ------------------------------------------------------------------
    length_checks: Dict[str, Dict[str, Any]] = {}
    length_scores: List[float] = []

    listening = sections.get("listening") or {}
    sub_specs = CET6_SPEC["sections"]["listening"]["subsections"]
    for sub_name, spec in sub_specs.items():
        lo, hi = spec["word_range_per_item"]
        items = listening.get(sub_name) or []
        wcs = [len(tokenize_english(str(it.get("script", "")))) for it in items if isinstance(it, dict)]
        avg_wc = round(sum(wcs) / len(wcs), 1) if wcs else 0.0
        sc = _range_score(avg_wc, lo, hi)
        length_checks[f"listening.{sub_name}"] = {"actual_avg_words": avg_wc, "target_range": [lo, hi], "score": sc}
        length_scores.append(sc)
        if sc < 85:
            recommendations.append(
                {
                    "dimension": "length_and_pacing",
                    "rule_id": f"calibrate_length_listening_{sub_name}",
                    "severity": "high",
                    "message": f"Listening {sub_name} avg length is {avg_wc} words; target {lo}-{hi} words per item.",
                }
            )

    ra = sections.get("reading_a_banked_cloze") or {}
    ra_wc = len(tokenize_english(str(ra.get("passage", ""))))
    ra_lo, ra_hi = CET6_SPEC["sections"]["reading_a_banked_cloze"]["word_range"]
    ra_sc = _range_score(ra_wc, ra_lo, ra_hi)
    length_checks["reading_a_banked_cloze"] = {"actual_words": ra_wc, "target_range": [ra_lo, ra_hi], "score": ra_sc}
    length_scores.append(ra_sc)
    if ra_sc < 85:
        recommendations.append(
            {
                "dimension": "length_and_pacing",
                "rule_id": "calibrate_length_reading_a",
                "severity": "medium",
                "message": f"Reading A Banked Cloze is {ra_wc} words; target {ra_lo}-{ra_hi} words.",
            }
        )

    rb = sections.get("reading_b_matching") or {}
    rb_wc = sum(len(tokenize_english(str(p.get("text", "")))) for p in (rb.get("paragraphs") or []) if isinstance(p, dict))
    rb_lo, rb_hi = CET6_SPEC["sections"]["reading_b_matching"]["word_range"]
    rb_sc = _range_score(rb_wc, rb_lo, rb_hi)
    length_checks["reading_b_matching"] = {"actual_words": rb_wc, "target_range": [rb_lo, rb_hi], "score": rb_sc}
    length_scores.append(rb_sc)
    if rb_sc < 85:
        recommendations.append(
            {
                "dimension": "length_and_pacing",
                "rule_id": "calibrate_length_reading_b",
                "severity": "high",
                "message": f"Reading B Long Reading is {rb_wc} words; target {rb_lo}-{rb_hi} words.",
            }
        )

    rc = sections.get("reading_c_careful") or {}
    rc_wcs = [len(tokenize_english(str(p.get("text", "")))) for p in (rc.get("passages") or []) if isinstance(p, dict)]
    rc_avg = round(sum(rc_wcs) / len(rc_wcs), 1) if rc_wcs else 0.0
    rc_lo, rc_hi = CET6_SPEC["sections"]["reading_c_careful"]["word_range_per_passage"]
    rc_sc = _range_score(rc_avg, rc_lo, rc_hi)
    length_checks["reading_c_careful"] = {"actual_avg_words": rc_avg, "target_range": [rc_lo, rc_hi], "score": rc_sc}
    length_scores.append(rc_sc)
    if rc_sc < 85:
        recommendations.append(
            {
                "dimension": "length_and_pacing",
                "rule_id": "calibrate_length_reading_c",
                "severity": "high",
                "message": f"Reading C Careful Reading avg length is {rc_avg} words/passage; target {rc_lo}-{rc_hi} words.",
            }
        )

    trans = sections.get("translation") or {}
    zh_len = count_chinese_chars(str(trans.get("source_chinese", "")))
    zh_lo, zh_hi = CET6_SPEC["sections"]["translation"]["chinese_char_range"]
    zh_sc = _range_score(zh_len, zh_lo, zh_hi)
    length_checks["translation_chinese"] = {"actual_zh_chars": zh_len, "target_range": [zh_lo, zh_hi], "score": zh_sc}
    length_scores.append(zh_sc)
    if zh_sc < 85:
        recommendations.append(
            {
                "dimension": "length_and_pacing",
                "rule_id": "calibrate_length_translation",
                "severity": "medium",
                "message": f"Translation Chinese source has {zh_len} characters; target {zh_lo}-{zh_hi} Chinese characters.",
            }
        )

    d2_score = round(sum(length_scores) / len(length_scores), 2) if length_scores else 0.0

    # ------------------------------------------------------------------
    # D3: Lexical & Readability Calibration (20%)
    # ------------------------------------------------------------------
    rc_text = "\n\n".join(str(p.get("text", "")) for p in (rc.get("passages") or []) if isinstance(p, dict))
    lecture_text = "\n\n".join(str(it.get("script", "")) for it in (listening.get("lectures") or []) if isinstance(it, dict))
    calib_text = (rc_text + "\n\n" + lecture_text).strip()

    fk_grade = flesch_kincaid_grade(calib_text)
    sent_len = avg_sentence_length(calib_text)
    ttr = lexical_diversity(calib_text)
    tokens = tokenize_english(calib_text)
    complex_ratio = round(
        sum(1 for w in tokens if count_syllables(w) >= 3) / max(1, len(tokens)), 4
    )

    # Use corpus baseline if provided, otherwise CET-6 calibrated target bands
    lr = (baseline or {}).get("length_and_readability") or {}
    fk_base = lr.get("reading_c_flesch_kincaid_grade") or {}
    fk_lo = max(9.5, fk_base.get("p10", 10.0) - 0.8) if fk_base.get("count") else 10.0
    fk_hi = min(14.5, fk_base.get("p90", 13.5) + 0.8) if fk_base.get("count") else 13.8

    fk_sc = _range_score(fk_grade, fk_lo, fk_hi)
    sl_sc = _range_score(sent_len, 16.0, 25.0)
    ttr_sc = _range_score(ttr, 0.36, 0.68)
    cx_sc = _range_score(complex_ratio, 0.14, 0.32)

    d3_score = round((fk_sc * 0.35 + sl_sc * 0.25 + ttr_sc * 0.20 + cx_sc * 0.20), 2)
    if fk_sc < 85:
        recommendations.append(
            {
                "dimension": "lexical_and_readability",
                "rule_id": "calibrate_readability_grade",
                "severity": "high",
                "message": f"Flesch-Kincaid grade is {fk_grade} (target {round(fk_lo, 1)}-{round(fk_hi, 1)}). Adjust academic vocabulary and clause complexity.",
            }
        )
    if cx_sc < 85:
        recommendations.append(
            {
                "dimension": "lexical_and_readability",
                "rule_id": "increase_academic_vocabulary",
                "severity": "medium",
                "message": f"Complex (>=3 syllable) word ratio is {round(complex_ratio * 100, 1)}% (target 14%-32%).",
            }
        )

    # ------------------------------------------------------------------
    # D4: Distractor & Answer Quality (20%)
    # ------------------------------------------------------------------
    mcqs = _collect_all_mcqs(exam)
    ans_counter: Counter = Counter()
    longest_correct = 0
    dup_option_qs = 0
    explained_qs = 0

    for _, q in mcqs:
        ans = str(q.get("answer", "")).strip().upper()
        if ans in VALID_MCQ_KEYS:
            ans_counter[ans] += 1
        opts = q.get("options") if isinstance(q.get("options"), dict) else {}
        vals = [str(opts.get(k, "")).strip() for k in VALID_MCQ_KEYS]
        if len(set(v.lower() for v in vals if v)) < len([v for v in vals if v]):
            dup_option_qs += 1
        if ans in opts and all(opts.get(k) for k in VALID_MCQ_KEYS):
            ans_len = len(str(opts[ans]).strip())
            other_max = max(len(str(opts[k]).strip()) for k in VALID_MCQ_KEYS if k != ans)
            if ans_len > other_max + 8:
                longest_correct += 1
        if len(str(q.get("explanation", "")).strip()) >= 25:
            explained_qs += 1

    mcq_total = max(1, len(mcqs))
    shares = [ans_counter.get(k, 0) / mcq_total for k in VALID_MCQ_KEYS]
    max_skew = max(abs(s - 0.25) for s in shares)
    balance_sc = round(max(0.0, 100.0 - max(0.0, max_skew - 0.08) * 400.0), 2)

    longest_ratio = longest_correct / mcq_total
    symmetry_sc = round(max(0.0, 100.0 - max(0.0, longest_ratio - 0.30) * 250.0), 2)

    uniq_sc = round(max(0.0, 100.0 - (dup_option_qs / mcq_total) * 300.0), 2)
    explain_sc = round((explained_qs / mcq_total) * 100.0, 2)

    d4_score = round(balance_sc * 0.30 + symmetry_sc * 0.25 + uniq_sc * 0.20 + explain_sc * 0.25, 2)

    if balance_sc < 85:
        recommendations.append(
            {
                "dimension": "distractor_and_answer_quality",
                "rule_id": "balance_answer_keys",
                "severity": "medium",
                "message": f"MCQ answer distribution is skewed ({dict(ans_counter)}); aim for ~25% each across A/B/C/D.",
            }
        )
    if symmetry_sc < 85:
        recommendations.append(
            {
                "dimension": "distractor_and_answer_quality",
                "rule_id": "balance_option_lengths",
                "severity": "high",
                "message": f"Correct answer is noticeably longest in {round(longest_ratio * 100, 1)}% of MCQs; keep all 4 options similar in length and structure.",
            }
        )
    if explain_sc < 90:
        recommendations.append(
            {
                "dimension": "distractor_and_answer_quality",
                "rule_id": "require_complete_explanations",
                "severity": "medium",
                "message": f"Only {explained_qs}/{mcq_total} MCQs have detailed explanations (>=25 chars).",
            }
        )

    # ------------------------------------------------------------------
    # D5: Originality & Authenticity (15%)
    # ------------------------------------------------------------------
    if corpus_ngrams is None and normalized_corpus_dir is not None:
        corpus_ngrams = collect_corpus_ngrams(normalized_corpus_dir, n=6)

    body_texts = _extract_english_body_texts(exam)
    gen_ngrams: List[str] = []
    for txt in body_texts:
        toks = [t.lower() for t in tokenize_english(txt)]
        for i in range(0, max(0, len(toks) - 6 + 1)):
            gen_ngrams.append(" ".join(toks[i : i + 6]))

    overlap_ratio = 0.0
    if corpus_ngrams and gen_ngrams:
        hits = sum(1 for ng in gen_ngrams if ng in corpus_ngrams)
        overlap_ratio = round(hits / len(gen_ngrams), 4)
    originality_sc = round(max(0.0, 100.0 - overlap_ratio * 1000.0), 2)

    # Authenticity sub-checks
    auth_points = 0.0
    writing_prompt = str((sections.get("writing") or {}).get("prompt", ""))
    if "150" in writing_prompt:
        auth_points += 25.0
    else:
        recommendations.append(
            {
                "dimension": "originality_and_authenticity",
                "rule_id": "include_writing_word_requirement",
                "severity": "low",
                "message": "Writing prompt should explicitly state the CET-6 150-word requirement.",
            }
        )

    ra_passage = str(ra.get("passage", ""))
    blank_markers = len(re.findall(r"_{2,}|\(\s*\d+\s*\)|\[\s*\d+\s*\]", ra_passage))
    if blank_markers >= 10:
        auth_points += 25.0
    else:
        recommendations.append(
            {
                "dimension": "originality_and_authenticity",
                "rule_id": "mark_banked_cloze_blanks",
                "severity": "medium",
                "message": f"Reading A passage has {blank_markers} visible blank markers; expected 10.",
            }
        )

    # Reading B paraphrase check: statements shouldn't copy 8-word verbatim spans from target paragraph
    para_map = {
        str(p.get("label", "")).upper(): str(p.get("text", "")).lower()
        for p in (rb.get("paragraphs") or [])
        if isinstance(p, dict)
    }
    verbatim_copies = 0
    for q in rb.get("questions") or []:
        stmt_toks = [t.lower() for t in tokenize_english(str(q.get("statement", "")))]
        target_txt = para_map.get(str(q.get("answer", "")).upper(), "")
        copied = False
        for i in range(0, max(0, len(stmt_toks) - 7)):
            span = " ".join(stmt_toks[i : i + 8])
            if span in target_txt:
                copied = True
                break
        if copied:
            verbatim_copies += 1
    if verbatim_copies == 0:
        auth_points += 25.0
    else:
        auth_points += max(0.0, 25.0 - verbatim_copies * 5.0)
        recommendations.append(
            {
                "dimension": "originality_and_authenticity",
                "rule_id": "enforce_reading_b_paraphrasing",
                "severity": "medium",
                "message": f"{verbatim_copies} Reading B statement(s) copy 8+ verbatim words from the target paragraph; paraphrase instead.",
            }
        )

    # Translation authenticity: source must be predominantly Chinese
    zh_src = str(trans.get("source_chinese", ""))
    non_ws = len(re.sub(r"\s+", "", zh_src))
    zh_ratio = count_chinese_chars(zh_src) / max(1, non_ws)
    if zh_ratio >= 0.70:
        auth_points += 25.0
    else:
        recommendations.append(
            {
                "dimension": "originality_and_authenticity",
                "rule_id": "enforce_chinese_translation_source",
                "severity": "high",
                "message": f"Translation source is only {round(zh_ratio * 100, 1)}% Chinese characters; expected authentic Chinese paragraph.",
            }
        )

    d5_score = round(originality_sc * 0.50 + auth_points * 0.50, 2)
    if overlap_ratio > 0.03:
        recommendations.append(
            {
                "dimension": "originality_and_authenticity",
                "rule_id": "reduce_corpus_overlap",
                "severity": "critical",
                "message": f"Detected {round(overlap_ratio * 100, 2)}% 6-gram overlap with real past exams; rewrite passages to be fully original.",
            }
        )

    # ------------------------------------------------------------------
    # Aggregate score & quality gate
    # ------------------------------------------------------------------
    dimensions = {
        "structural_compliance": {
            "score": d1_score,
            "weight": DIMENSION_WEIGHTS["structural_compliance"],
            "is_valid": is_valid,
            "error_count": len(errors),
            "warning_count": len(warnings),
            "errors": errors,
            "warnings": warnings[:10],
        },
        "length_and_pacing": {
            "score": d2_score,
            "weight": DIMENSION_WEIGHTS["length_and_pacing"],
            "details": length_checks,
        },
        "lexical_and_readability": {
            "score": d3_score,
            "weight": DIMENSION_WEIGHTS["lexical_and_readability"],
            "details": {
                "flesch_kincaid_grade": fk_grade,
                "target_fk_range": [round(fk_lo, 2), round(fk_hi, 2)],
                "avg_sentence_words": sent_len,
                "lexical_diversity_ttr": ttr,
                "complex_word_ratio": complex_ratio,
            },
        },
        "distractor_and_answer_quality": {
            "score": d4_score,
            "weight": DIMENSION_WEIGHTS["distractor_and_answer_quality"],
            "details": {
                "mcq_count": len(mcqs),
                "answer_distribution": {k: ans_counter.get(k, 0) for k in VALID_MCQ_KEYS},
                "longest_is_correct_ratio": round(longest_ratio, 4),
                "duplicate_option_questions": dup_option_qs,
                "explanation_coverage": round(explained_qs / mcq_total, 4),
            },
        },
        "originality_and_authenticity": {
            "score": d5_score,
            "weight": DIMENSION_WEIGHTS["originality_and_authenticity"],
            "details": {
                "corpus_6gram_overlap": overlap_ratio,
                "reading_b_verbatim_copies": verbatim_copies,
                "translation_zh_ratio": round(zh_ratio, 4),
                "authenticity_subscore": auth_points,
            },
        },
    }

    overall = round(
        sum(dimensions[k]["score"] * DIMENSION_WEIGHTS[k] for k in DIMENSION_WEIGHTS),
        2,
    )

    gate_checks = {
        "overall_min": overall >= DEFAULT_QUALITY_GATES["overall_min"],
        "structural_compliance_min": d1_score >= DEFAULT_QUALITY_GATES["structural_compliance_min"],
        "length_and_pacing_min": d2_score >= DEFAULT_QUALITY_GATES["length_and_pacing_min"],
        "lexical_and_readability_min": d3_score >= DEFAULT_QUALITY_GATES["lexical_and_readability_min"],
        "distractor_and_answer_quality_min": d4_score >= DEFAULT_QUALITY_GATES["distractor_and_answer_quality_min"],
        "originality_and_authenticity_min": d5_score >= DEFAULT_QUALITY_GATES["originality_and_authenticity_min"],
    }

    return {
        "exam_id": exam.get("id", "unknown"),
        "exam_title": exam.get("title", "Untitled CET-6 Exam"),
        "overall_score": overall,
        "grade": _score_to_grade(overall),
        "passed": all(gate_checks.values()),
        "quality_gates": gate_checks,
        "dimensions": dimensions,
        "recommendations": recommendations,
    }


def load_baseline(path: Optional[Path]) -> Optional[Dict[str, Any]]:
    if path is None or not path.exists():
        return None
    return json.loads(path.read_text(encoding="utf-8"))
