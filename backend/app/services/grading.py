"""MCQ scoring, Mistake Book auto-logging, and CET-6 106.5-scale Writing/Translation rubric grading."""

from __future__ import annotations

import json
import re
import sqlite3
import sys
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Tuple

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from cet6_studio.llm_client import chat_completion, is_llm_configured


def _extract_exam_questions(exam_payload: Dict[str, Any]) -> Dict[str, Dict[str, Any]]:
    """Index all objective questions in a canonical CET-6 exam by string question number."""
    index: Dict[str, Dict[str, Any]] = {}
    sections = exam_payload.get("sections", {})

    # Listening
    listening = sections.get("listening", {})
    for sub in ("long_conversations", "passages", "lectures"):
        for item in listening.get(sub, []):
            for q in item.get("questions", []):
                qnum = str(q["number"])
                index[qnum] = {
                    "section": "listening",
                    "subsection": f"listening.{sub}",
                    "item_id": item.get("id", ""),
                    "item_title": item.get("title", ""),
                    "script": item.get("script", ""),
                    "stem": q.get("stem", ""),
                    "options": q.get("options", {}),
                    "answer": str(q.get("answer", "")).upper(),
                    "explanation": q.get("explanation", ""),
                }

    # Reading A (Banked Cloze)
    ra = sections.get("reading_a_banked_cloze", {})
    for q in ra.get("questions", []):
        qnum = str(q["number"])
        index[qnum] = {
            "section": "reading",
            "subsection": "reading_a_banked_cloze",
            "stem": f"Banked Cloze #{qnum} ({q.get('word', '')})",
            "options": ra.get("word_bank", {}),
            "answer": str(q.get("answer", "")).upper(),
            "explanation": q.get("explanation", ""),
        }

    # Reading B (Matching)
    rb = sections.get("reading_b_matching", {})
    for q in rb.get("questions", []):
        qnum = str(q["number"])
        index[qnum] = {
            "section": "reading",
            "subsection": "reading_b_matching",
            "stem": q.get("statement", ""),
            "options": {p["label"]: p["label"] for p in rb.get("paragraphs", [])},
            "answer": str(q.get("answer", "")).upper(),
            "explanation": q.get("explanation", ""),
        }

    # Reading C (Careful Reading)
    rc = sections.get("reading_c_careful", {})
    for passage in rc.get("passages", []):
        for q in passage.get("questions", []):
            qnum = str(q["number"])
            index[qnum] = {
                "section": "reading",
                "subsection": "reading_c_careful",
                "item_id": passage.get("id", ""),
                "item_title": passage.get("title", ""),
                "stem": q.get("stem", ""),
                "options": q.get("options", {}),
                "answer": str(q.get("answer", "")).upper(),
                "explanation": q.get("explanation", ""),
            }

    return index


def _infer_error_type(subsection: str) -> str:
    if subsection == "listening.lectures":
        return "signpost"
    if subsection == "reading_a_banked_cloze":
        return "vocab"
    if subsection == "reading_c_careful":
        return "inference"
    if subsection == "reading_b_matching":
        return "pacing"
    return "inference"


def grade_mcq_submission(
    conn: sqlite3.Connection,
    exam_id: str,
    section: str,
    subsection: str,
    answers: Dict[str, str],
    duration_sec: int,
    user_id: str = "default-user",
    mode: str = "section_drill",
) -> Dict[str, Any]:
    row = conn.execute("SELECT payload_json FROM exams WHERE id = ?", (exam_id,)).fetchone()
    if not row:
        raise ValueError(f"Exam '{exam_id}' not found")
    exam_payload = json.loads(row["payload_json"])
    q_index = _extract_exam_questions(exam_payload)

    correct_count = 0
    total_graded = 0
    results: List[Dict[str, Any]] = []
    now_iso = datetime.now(timezone.utc).isoformat()

    for qnum_str, user_ans_raw in answers.items():
        qmeta = q_index.get(str(qnum_str))
        if not qmeta:
            continue
        total_graded += 1
        user_ans = str(user_ans_raw).strip().upper()
        correct_ans = qmeta["answer"]
        is_correct = user_ans == correct_ans
        if is_correct:
            correct_count += 1
        else:
            err_type = _infer_error_type(qmeta["subsection"])
            audio_ref = (
                {"item_id": qmeta.get("item_id", ""), "focus_line_index": 0, "speed": 1.0}
                if qmeta["section"] == "listening"
                else {}
            )
            conn.execute(
                """
                INSERT INTO mistakes (
                    id, user_id, exam_id, section, subsection, question_number,
                    prompt_snippet, user_answer, correct_answer, error_type,
                    explanation, audio_ref_json, consecutive_correct, mastered, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 0, 0, ?)
                """,
                (
                    f"mk-{uuid.uuid4().hex[:8]}",
                    user_id,
                    exam_id,
                    qmeta["section"],
                    qmeta["subsection"],
                    int(qnum_str),
                    qmeta["stem"][:220],
                    user_ans,
                    correct_ans,
                    err_type,
                    qmeta["explanation"],
                    json.dumps(audio_ref),
                    now_iso,
                ),
            )

        results.append(
            {
                "question_number": int(qnum_str),
                "subsection": qmeta["subsection"],
                "user_answer": user_ans,
                "correct_answer": correct_ans,
                "is_correct": is_correct,
                "explanation": qmeta["explanation"],
            }
        )

    accuracy = (correct_count / total_graded) if total_graded > 0 else 0.0

    # Update estimated section & total 710 score based on latest attempt + this drill
    latest = conn.execute(
        "SELECT section_scores_json, total_score_710 FROM attempts WHERE user_id = ? ORDER BY created_at DESC LIMIT 1",
        (user_id,),
    ).fetchone()
    sec_scores: Dict[str, Any] = (
        json.loads(latest["section_scores_json"])
        if latest
        else {"writing": 62.0, "listening": 128.0, "reading": 138.0, "translation": 62.0, "subsections": {}, "error_tags": {}}
    )
    if section in ("listening", "reading"):
        # Blend 40% new drill accuracy into section score (max 248.5)
        new_sec_est = round(248.5 * (0.35 + 0.60 * accuracy), 1)
        prev_sec = float(sec_scores.get(section, 130.0))
        sec_scores[section] = round(prev_sec * 0.6 + new_sec_est * 0.4, 1)
    if subsection:
        subs = sec_scores.setdefault("subsections", {})
        subs[subsection] = round(accuracy, 2)

    total_710 = int(
        round(
            float(sec_scores.get("writing", 62.0))
            + float(sec_scores.get("listening", 128.0))
            + float(sec_scores.get("reading", 138.0))
            + float(sec_scores.get("translation", 62.0))
        )
    )
    attempt_id = f"att-{uuid.uuid4().hex[:8]}"
    conn.execute(
        """
        INSERT INTO attempts (
            id, user_id, exam_id, mode, section, total_score_710,
            section_scores_json, duration_sec, answers_json, feedback_json, created_at
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            attempt_id,
            user_id,
            exam_id,
            mode,
            section,
            total_710,
            json.dumps(sec_scores),
            duration_sec,
            json.dumps(answers),
            json.dumps({"correct": correct_count, "total": total_graded}),
            now_iso,
        ),
    )
    conn.execute(
        "UPDATE users SET estimated_score = ?, pdca_stage = 'CHECK' WHERE id = ?",
        (total_710, user_id),
    )
    conn.commit()

    return {
        "attempt_id": attempt_id,
        "correct_count": correct_count,
        "total_graded": total_graded,
        "accuracy_pct": round(accuracy * 100, 1),
        "estimated_total_710": total_710,
        "pdca_next_stage": "CHECK",
        "results": results,
    }


def _cet6_band(score_106_5: float) -> Tuple[str, str]:
    if score_106_5 >= 92:
        return ("Band 5 (14 pts / 550+ level)", "Strong coherence, precise academic diction, minimal errors.")
    if score_106_5 >= 78:
        return ("Band 4 (11 pts / 500 level)", "Clear argument and solid grammar with room for lexical variety.")
    if score_106_5 >= 64:
        return ("Band 3 (8 pts / 425 pass level)", "Addresses prompt adequately; strengthen transitions and collocations.")
    return ("Band 2 (5 pts / below 425)", "Needs clearer structure, fewer grammar slips, and stronger length/coverage.")


def grade_writing(
    conn: sqlite3.Connection,
    exam_id: str,
    prompt: str,
    essay_text: str,
    target_band: int = 425,
    user_id: str = "default-user",
) -> Dict[str, Any]:
    words = re.findall(r"[A-Za-z']+", essay_text)
    word_count = len(words)
    sentences = [s.strip() for s in re.split(r"[.!?]+", essay_text) if s.strip()]
    unique_ratio = (len({w.lower() for w in words}) / word_count) if word_count else 0.0

    # Try live LLM grading if configured; fallback deterministically if offline or error
    llm_result = None
    if is_llm_configured() and word_count >= 20:
        try:
            raw = chat_completion(
                messages=[
                    {
                        "role": "system",
                        "content": (
                            "You are a strict CET-6 writing examiner. Return JSON with keys: "
                            "score_106_5 (float 0-106.5), summary (str), "
                            "diffs (list of {original, improved, reason}), upgrade_550_sample (str)."
                        ),
                    },
                    {
                        "role": "user",
                        "content": f"Prompt: {prompt}\nTarget level: {target_band}\nEssay ({word_count} words):\n{essay_text}",
                    },
                ],
                response_format_json=True,
                temperature=0.3,
            )
            llm_result = json.loads(raw)
        except Exception:
            llm_result = None

    if llm_result and "score_106_5" in llm_result:
        score = round(min(106.5, max(20.0, float(llm_result["score_106_5"]))), 1)
        summary = str(llm_result.get("summary", ""))
        diffs = llm_result.get("diffs", [])
        upgrade_sample = str(llm_result.get("upgrade_550_sample", ""))
    else:
        # Deterministic CET-6 rubric scoring
        length_score = 30.0 if 150 <= word_count <= 220 else max(8.0, 30.0 - abs(word_count - 175) * 0.25)
        lex_score = min(28.0, unique_ratio * 42.0)
        connectors = sum(
            1
            for c in ("however", "moreover", "furthermore", "therefore", "consequently", "in addition", "while", "although")
            if c in essay_text.lower()
        )
        cohesion_score = min(24.0, 12.0 + connectors * 3.5)
        sentence_score = 20.0 if len(sentences) >= 6 else max(8.0, len(sentences) * 3.2)
        score = round(min(102.0, max(35.0, length_score + lex_score + cohesion_score + sentence_score)), 1)

        diffs = []
        first_sent = sentences[0] if sentences else essay_text[:100]
        if word_count < 150:
            diffs.append(
                {
                    "original": f"[Word count: {word_count} words]",
                    "improved": "Expand body paragraph with 1 concrete campus/society example to reach 150–200 words.",
                    "reason": "CET-6 Writing requires at least 150 words; short essays are capped in Band 2–3.",
                }
            )
        if first_sent:
            diffs.append(
                {
                    "original": first_sent,
                    "improved": f"With rapid technological shifts reshaping higher education, {first_sent[0].lower() + first_sent[1:] if len(first_sent) > 1 else first_sent}",
                    "reason": "Opening with a contextual subordinate clause raises syntactic complexity toward 500–550 band.",
                }
            )
        if connectors < 2:
            diffs.append(
                {
                    "original": "Abrupt transition between arguments",
                    "improved": "Use explicit academic signposts ('Admittedly, ...; nevertheless, ...; consequently, ...').",
                    "reason": "Clear logical cohesion is explicitly rewarded in CET-6 Band 4–5.",
                }
            )

        summary = (
            f"Word count: {word_count} (CET-6 target: 150–200). "
            f"Lexical diversity: {round(unique_ratio * 100)}%. "
            f"Discourse connectors detected: {connectors}."
        )
        upgrade_sample = (
            "Admittedly, digital tools streamline routine revision; nevertheless, university students must "
            "cultivate independent analytical judgment so that technology augments rather than replaces critical thinking."
        )

    band_label, band_note = _cet6_band(score)
    _record_subjective_attempt(conn, user_id, exam_id, "writing", score)

    return {
        "section": "writing",
        "score_106_5": score,
        "band": band_label,
        "band_note": band_note,
        "word_count": word_count,
        "summary": summary,
        "diffs": diffs,
        "upgrade_550_sample": upgrade_sample,
    }


def grade_translation(
    conn: sqlite3.Connection,
    exam_id: str,
    source_chinese: str,
    translation_text: str,
    reference_english: str = "",
    target_band: int = 425,
    user_id: str = "default-user",
) -> Dict[str, Any]:
    words = re.findall(r"[A-Za-z']+", translation_text)
    word_count = len(words)
    sentences = [s.strip() for s in re.split(r"[.!?]+", translation_text) if s.strip()]

    ref_words = {w.lower() for w in re.findall(r"[A-Za-z]{4,}", reference_english)}
    user_words = {w.lower() for w in words if len(w) >= 4}
    overlap = (len(ref_words & user_words) / len(ref_words)) if ref_words else 0.45

    llm_result = None
    if is_llm_configured() and word_count >= 10:
        try:
            raw = chat_completion(
                messages=[
                    {
                        "role": "system",
                        "content": (
                            "You are a strict CET-6 Translation grader (106.5-point scale). Return JSON ONLY: "
                            '{"score_106_5": float, "summary": str, '
                            '"diffs": [{"original": str, "improved": str, "reason": str}], '
                            '"upgrade_550_sample": str}.'
                        ),
                    },
                    {
                        "role": "user",
                        "content": (
                            f"Target band: {target_band}\nChinese source: {source_chinese}\n"
                            f"Reference English: {reference_english}\nStudent translation:\n{translation_text}"
                        ),
                    },
                ],
                temperature=0.2,
                max_tokens=900,
                json_mode=True,
            )
            llm_result = json.loads(raw)
        except Exception:
            llm_result = None

    if llm_result and "score_106_5" in llm_result:
        score = round(min(106.5, max(20.0, float(llm_result["score_106_5"]))), 1)
        summary = str(llm_result.get("summary", ""))
        diffs = llm_result.get("diffs", [])
        upgrade_sample = str(llm_result.get("upgrade_550_sample", ""))
    else:
        base = 48.0 + min(34.0, overlap * 68.0) + min(18.0, word_count * 0.16)
        score = round(min(101.0, max(35.0, base)), 1)
        diffs = [
            {
                "original": sentences[0] if sentences else translation_text[:100],
                "improved": (reference_english.split(".")[0] + ".") if reference_english else "In recent years, Chinese universities have steadily advanced low-carbon campus initiatives.",
                "reason": "Use concise participial/non-finite structures and idiomatic CET-6 culture/policy collocations.",
            }
        ]
        if word_count < 60:
            diffs.append(
                {
                    "original": f"[Translation length: {word_count} words]",
                    "improved": "Ensure every clause in the Chinese source paragraph is translated without omission.",
                    "reason": "Missing clauses cause major accuracy deductions on the 106.5 CET-6 scale.",
                }
            )
        summary = f"Translated {word_count} English words across {len(sentences)} sentence(s). Key-term coverage: {round(overlap * 100)}%."
        upgrade_sample = reference_english[:320] if reference_english else diffs[0]["improved"]

    band_label, band_note = _cet6_band(score)
    _record_subjective_attempt(conn, user_id, exam_id, "translation", score)
    return {
        "section": "translation",
        "score_106_5": score,
        "band": band_label,
        "band_note": band_note,
        "word_count": word_count,
        "summary": summary,
        "diffs": diffs,
        "upgrade_550_sample": upgrade_sample,
    }


def _record_subjective_attempt(
    conn: sqlite3.Connection,
    user_id: str,
    exam_id: str,
    section: str,
    score_106_5: float,
) -> None:
    latest = conn.execute(
        "SELECT section_scores_json FROM attempts WHERE user_id = ? ORDER BY created_at DESC LIMIT 1",
        (user_id,),
    ).fetchone()
    sec_scores = (
        json.loads(latest["section_scores_json"])
        if latest
        else {"writing": 62.0, "listening": 128.0, "reading": 138.0, "translation": 62.0, "subsections": {}, "error_tags": {}}
    )
    sec_scores[section] = score_106_5
    total_710 = int(
        round(
            float(sec_scores.get("writing", 62.0))
            + float(sec_scores.get("listening", 128.0))
            + float(sec_scores.get("reading", 138.0))
            + float(sec_scores.get("translation", 62.0))
        )
    )
    now_iso = datetime.now(timezone.utc).isoformat()
    conn.execute(
        """
        INSERT INTO attempts (
            id, user_id, exam_id, mode, section, total_score_710,
            section_scores_json, duration_sec, answers_json, feedback_json, created_at
        ) VALUES (?, ?, ?, 'section_drill', ?, ?, ?, 600, '{}', '{}', ?)
        """,
        (f"att-{uuid.uuid4().hex[:8]}", user_id, exam_id, section, total_710, json.dumps(sec_scores), now_iso),
    )
    conn.execute(
        "UPDATE users SET estimated_score = ?, pdca_stage = 'ACT' WHERE id = ?",
        (total_710, user_id),
    )
    conn.commit()
