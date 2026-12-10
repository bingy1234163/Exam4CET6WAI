"""Canonical CET-6 exam schema and structural validator."""

from typing import Any, Dict, List, Tuple

CET6_SPEC: Dict[str, Any] = {
    "exam": "CET-6",
    "total_score": 710,
    "passing_score": 425,
    "duration_minutes": 130,
    "sections": {
        "writing": {
            "weight_pct": 15,
            "max_score": 106.5,
            "duration_minutes": 30,
            "question_count": 1,
            "min_words": 150,
            "max_words": 200,
        },
        "listening": {
            "weight_pct": 35,
            "max_score": 248.5,
            "duration_minutes": 30,
            "question_count": 25,
            "subsections": {
                "long_conversations": {
                    "count": 2,
                    "questions_total": 8,
                    "points_each": 7.1,
                    "word_range_per_item": (240, 360),
                },
                "passages": {
                    "count": 2,
                    "questions_total": 7,
                    "points_each": 7.1,
                    "word_range_per_item": (200, 300),
                },
                "lectures": {
                    "count": 3,
                    "questions_total": 10,
                    "points_each": 14.2,
                    "word_range_per_item": (320, 480),
                },
            },
        },
        "reading_a_banked_cloze": {
            "weight_pct": 5,
            "max_score": 35.5,
            "question_count": 10,
            "points_each": 3.55,
            "word_bank_size": 15,
            "word_range": (220, 340),
        },
        "reading_b_matching": {
            "weight_pct": 10,
            "max_score": 71.0,
            "question_count": 10,
            "points_each": 7.1,
            "min_paragraphs": 10,
            "max_paragraphs": 16,
            "word_range": (950, 1450),
        },
        "reading_c_careful": {
            "weight_pct": 20,
            "max_score": 142.0,
            "passage_count": 2,
            "questions_per_passage": 5,
            "question_count": 10,
            "points_each": 14.2,
            "word_range_per_passage": (360, 520),
        },
        "translation": {
            "weight_pct": 15,
            "max_score": 106.5,
            "duration_minutes": 30,
            "question_count": 1,
            "chinese_char_range": (160, 240),
        },
    },
}

VALID_MCQ_KEYS = ("A", "B", "C", "D")
VALID_BANK_KEYS = tuple(chr(ord("A") + i) for i in range(15))


def validate_exam_structure(exam: Dict[str, Any]) -> Tuple[bool, List[str], List[str]]:
    """Validate an exam dictionary against the canonical CET-6 schema.

    Returns (is_valid, errors, warnings).
    """
    errors: List[str] = []
    warnings: List[str] = []

    if not isinstance(exam, dict):
        return False, ["Exam payload must be a JSON object."], []

    for field in ("id", "title", "exam_type", "sections"):
        if field not in exam:
            errors.append(f"Missing top-level field: '{field}'")

    if exam.get("exam_type") != "CET-6":
        errors.append(f"Expected exam_type='CET-6', got {exam.get('exam_type')!r}")

    sections = exam.get("sections")
    if not isinstance(sections, dict):
        errors.append("'sections' must be a JSON object.")
        return False, errors, warnings

    # 1. Writing
    writing = sections.get("writing")
    if not isinstance(writing, dict):
        errors.append("Missing section: 'writing'")
    else:
        if not writing.get("prompt") or len(str(writing["prompt"]).strip()) < 20:
            errors.append("Writing prompt is missing or too short.")
        if not writing.get("reference_essay"):
            warnings.append("Writing section has no 'reference_essay'.")

    # 2. Listening (25 questions: 8 long_conversations + 7 passages + 10 lectures)
    listening = sections.get("listening")
    if not isinstance(listening, dict):
        errors.append("Missing section: 'listening'")
    else:
        sub_specs = CET6_SPEC["sections"]["listening"]["subsections"]
        total_q = 0
        for sub_name, spec in sub_specs.items():
            items = listening.get(sub_name)
            if not isinstance(items, list):
                errors.append(f"Listening missing subsection list: '{sub_name}'")
                continue
            if len(items) != spec["count"]:
                errors.append(
                    f"Listening '{sub_name}' expected {spec['count']} items, got {len(items)}"
                )
            sub_q = 0
            for idx, item in enumerate(items):
                if not isinstance(item, dict):
                    errors.append(f"Listening '{sub_name}[{idx}]' must be an object.")
                    continue
                if not item.get("script") and not item.get("audio_ref"):
                    warnings.append(
                        f"Listening '{sub_name}[{idx}]' has neither 'script' nor 'audio_ref'."
                    )
                qs = item.get("questions", [])
                if not isinstance(qs, list) or not qs:
                    errors.append(f"Listening '{sub_name}[{idx}]' has no questions.")
                    continue
                sub_q += len(qs)
                for q in qs:
                    _validate_mcq(q, f"listening.{sub_name}[{idx}]", errors, warnings)
            if sub_q != spec["questions_total"]:
                errors.append(
                    f"Listening '{sub_name}' expected {spec['questions_total']} questions, got {sub_q}"
                )
            total_q += sub_q
        if total_q != 25:
            errors.append(f"Listening total questions expected 25, got {total_q}")

    # 3. Reading A - Banked Cloze (10 blanks, 15 word bank options)
    ra = sections.get("reading_a_banked_cloze")
    if not isinstance(ra, dict):
        errors.append("Missing section: 'reading_a_banked_cloze'")
    else:
        if not ra.get("passage"):
            errors.append("Reading A missing 'passage'.")
        bank = ra.get("word_bank")
        if not isinstance(bank, dict) or len(bank) != 15:
            errors.append(
                f"Reading A 'word_bank' expected 15 entries (A-O), got {len(bank) if isinstance(bank, dict) else 0}"
            )
        else:
            missing_keys = [k for k in VALID_BANK_KEYS if k not in bank]
            if missing_keys:
                errors.append(f"Reading A 'word_bank' missing keys: {missing_keys}")
        qs = ra.get("questions", [])
        if not isinstance(qs, list) or len(qs) != 10:
            errors.append(
                f"Reading A expected 10 questions, got {len(qs) if isinstance(qs, list) else 0}"
            )
        else:
            answers = []
            for q in qs:
                ans = str(q.get("answer", "")).strip().upper()
                if ans not in VALID_BANK_KEYS:
                    errors.append(f"Reading A Q{q.get('number')} invalid answer: {ans!r}")
                answers.append(ans)
            if len(set(answers)) < len(answers):
                errors.append("Reading A has duplicate answers across blanks (each word used once).")

    # 4. Reading B - Long Reading Paragraph Matching (10 statements)
    rb = sections.get("reading_b_matching")
    if not isinstance(rb, dict):
        errors.append("Missing section: 'reading_b_matching'")
    else:
        paras = rb.get("paragraphs", [])
        if not isinstance(paras, list) or not (10 <= len(paras) <= 16):
            errors.append(
                f"Reading B expected 10-16 paragraphs, got {len(paras) if isinstance(paras, list) else 0}"
            )
        valid_labels = {str(p.get("label", "")).strip().upper() for p in paras if isinstance(p, dict)}
        qs = rb.get("questions", [])
        if not isinstance(qs, list) or len(qs) != 10:
            errors.append(
                f"Reading B expected 10 questions, got {len(qs) if isinstance(qs, list) else 0}"
            )
        else:
            for q in qs:
                ans = str(q.get("answer", "")).strip().upper()
                if valid_labels and ans not in valid_labels:
                    errors.append(
                        f"Reading B Q{q.get('number')} answer {ans!r} not in paragraph labels {sorted(valid_labels)}"
                    )
                if not q.get("statement"):
                    errors.append(f"Reading B Q{q.get('number')} missing 'statement'.")

    # 5. Reading C - Careful Reading (2 passages x 5 MCQs = 10)
    rc = sections.get("reading_c_careful")
    if not isinstance(rc, dict):
        errors.append("Missing section: 'reading_c_careful'")
    else:
        passages = rc.get("passages", [])
        if not isinstance(passages, list) or len(passages) != 2:
            errors.append(
                f"Reading C expected 2 passages, got {len(passages) if isinstance(passages, list) else 0}"
            )
        else:
            for idx, p in enumerate(passages):
                if not isinstance(p, dict) or not p.get("text"):
                    errors.append(f"Reading C passage[{idx}] missing 'text'.")
                    continue
                qs = p.get("questions", [])
                if not isinstance(qs, list) or len(qs) != 5:
                    errors.append(
                        f"Reading C passage[{idx}] expected 5 questions, got {len(qs) if isinstance(qs, list) else 0}"
                    )
                for q in qs:
                    _validate_mcq(q, f"reading_c.passages[{idx}]", errors, warnings)

    # 6. Translation
    trans = sections.get("translation")
    if not isinstance(trans, dict):
        errors.append("Missing section: 'translation'")
    else:
        if not trans.get("source_chinese") or len(str(trans["source_chinese"]).strip()) < 40:
            errors.append("Translation 'source_chinese' is missing or too short.")
        if not trans.get("reference_english"):
            warnings.append("Translation section has no 'reference_english'.")

    return len(errors) == 0, errors, warnings


def _validate_mcq(
    q: Dict[str, Any],
    context: str,
    errors: List[str],
    warnings: List[str],
) -> None:
    if not isinstance(q, dict):
        errors.append(f"{context}: question must be an object.")
        return
    qnum = q.get("number", "?")
    opts = q.get("options")
    if not isinstance(opts, dict):
        errors.append(f"{context} Q{qnum}: 'options' must be a dict with keys A-D.")
    else:
        missing = [k for k in VALID_MCQ_KEYS if k not in opts or not str(opts[k]).strip()]
        if missing:
            errors.append(f"{context} Q{qnum}: missing/empty options {missing}.")
    ans = str(q.get("answer", "")).strip().upper()
    if ans not in VALID_MCQ_KEYS:
        errors.append(f"{context} Q{qnum}: answer must be in A-D, got {ans!r}.")
    if not q.get("explanation"):
        warnings.append(f"{context} Q{qnum}: missing 'explanation'.")
