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
    ra_passage = ra.get("passage") or ra.get("text") or ""
    for q in ra.get("questions", []):
        qnum = str(q["number"])
        index[qnum] = {
            "section": "reading",
            "subsection": "reading_a_banked_cloze",
            "stem": f"Banked Cloze #{qnum} ({q.get('word', '')})",
            "options": ra.get("word_bank", {}),
            "answer": str(q.get("answer", "")).upper(),
            "explanation": q.get("explanation", ""),
            "source_text": ra_passage,
            "key_phrase": q.get("key_phrase", ""),
            "search_strategy": q.get("search_strategy", ""),
        }

    # Reading B (Matching)
    rb = sections.get("reading_b_matching", {})
    rb_para_map = {str(p.get("label", "")).upper(): str(p.get("text", "")) for p in rb.get("paragraphs", []) if isinstance(p, dict)}
    for q in rb.get("questions", []):
        qnum = str(q["number"])
        ans_label = str(q.get("answer", "")).upper()
        index[qnum] = {
            "section": "reading",
            "subsection": "reading_b_matching",
            "stem": q.get("statement", ""),
            "options": {p["label"]: p["label"] for p in rb.get("paragraphs", [])},
            "answer": ans_label,
            "explanation": q.get("explanation", ""),
            "source_text": rb_para_map.get(ans_label, ""),
            "paragraph_label": ans_label,
            "key_phrase": q.get("key_phrase", ""),
            "search_strategy": q.get("search_strategy", ""),
        }

    # Reading C (Careful Reading)
    rc = sections.get("reading_c_careful", {})
    for passage in rc.get("passages", []):
        p_text = passage.get("text") or passage.get("passage") or ""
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
                "source_text": p_text,
                "key_phrase": q.get("key_phrase", ""),
                "search_strategy": q.get("search_strategy", ""),
            }

    return index


_STOPWORDS = {
    "the", "and", "for", "that", "with", "from", "this", "what", "which", "about",
    "according", "passage", "author", "paragraph", "following", "statement", "true",
    "most", "likely", "speaker", "woman", "man", "why", "how", "does", "did", "are",
    "was", "were", "have", "has", "had", "not", "but", "into", "over", "more", "than",
    "their", "they", "them", "when", "where", "can", "could", "would", "should", "will",
    "been", "being", "also", "only", "very", "some", "many", "much", "such", "there",
    "these", "those", "because", "while", "through", "between", "under", "after", "before",
    "banked", "cloze",
}


def _extract_anchor_keywords(text: str, limit: int = 4) -> List[str]:
    tokens = re.findall(r"[A-Za-z][A-Za-z'-]{2,}|\d+%?", text or "")
    seen: List[str] = []
    for tok in tokens:
        low = tok.lower().strip("'-")
        if len(low) < 3 or low in _STOPWORDS:
            continue
        if low not in [s.lower() for s in seen]:
            seen.append(tok)
        if len(seen) >= limit:
            break
    return seen


def _build_evidence_and_strategy(qnum_str: str, qmeta: Dict[str, Any]) -> Tuple[str, str]:
    """Derive exact key phrase in source text and CET-6 search strategy for an MCQ result."""
    explicit_kp = str(qmeta.get("key_phrase") or "").strip()
    explicit_strat = str(qmeta.get("search_strategy") or "").strip()
    subsection = str(qmeta.get("subsection") or "")
    source_text = str(qmeta.get("source_text") or qmeta.get("script") or "").strip()
    stem = str(qmeta.get("stem") or "")
    explanation = str(qmeta.get("explanation") or "")
    correct_ans = str(qmeta.get("answer") or "").upper()
    options = qmeta.get("options") or {}
    correct_opt_text = str(options.get(correct_ans, ""))

    key_phrase = explicit_kp
    if not key_phrase and source_text:
        if subsection == "reading_a_banked_cloze":
            # Locate the exact sentence containing blank #qnum
            pat = re.compile(rf"[^.!?\n]*\(?{re.escape(qnum_str)}\)?[^.!?\n]*[.!?]?")
            m = pat.search(source_text)
            if m:
                key_phrase = re.sub(r"\s+", " ", m.group(0)).strip()[:220]
        else:
            # Score sentences in source_text by content-word overlap with correct option + stem + explanation
            sentences = [
                re.sub(r"\s+", " ", s).strip()
                for s in re.split(r"(?<=[.!?])\s+|\n+", source_text)
                if len(s.strip()) >= 18
            ]
            query_tokens = {
                t.lower()
                for t in _extract_anchor_keywords(f"{correct_opt_text} {stem} {explanation}", limit=16)
            }
            best_sent = ""
            best_score = -1
            for s in sentences:
                s_low = s.lower()
                score = sum(1 for qt in query_tokens if qt in s_low)
                if score > best_score:
                    best_score = score
                    best_sent = s
            if best_sent:
                snippet = best_sent[:220] + ("..." if len(best_sent) > 220 else "")
                if subsection == "reading_b_matching" and qmeta.get("paragraph_label"):
                    key_phrase = f"[{qmeta['paragraph_label']}] \"{snippet}\""
                else:
                    key_phrase = f"\"{snippet}\""

    search_strategy = explicit_strat
    if not search_strategy:
        anchors = _extract_anchor_keywords(stem, limit=3)
        anchor_str = ", ".join(f"'{a}'" for a in anchors) if anchors else "key nouns/numbers in the question"
        if subsection == "reading_a_banked_cloze":
            search_strategy = (
                f"1) Check the grammar slot around blank #{qnum_str} to lock its part of speech; "
                f"2) Narrow the 15-word bank to matching POS candidates; "
                f"3) Confirm collocation and tone with the surrounding clause."
            )
        elif subsection == "reading_b_matching":
            search_strategy = (
                f"Scan paragraph topic/concluding lines for anchor concepts ({anchor_str}) and their synonyms/paraphrases "
                f"(CET-6 rarely repeats exact wording), then verify the full claim in Paragraph [{correct_ans}]."
            )
        elif subsection == "reading_c_careful":
            search_strategy = (
                f"1) Locate the target paragraph using stem anchors ({anchor_str}) following sequential CET-6 question order; "
                f"2) Read the anchor sentence ±1 sentence for contrast/cause signposts (however, yet, therefore); "
                f"3) Match the paraphrased option and rule out extreme or out-of-scope distractors."
            )
        else:
            search_strategy = (
                f"Listen for stem anchors ({anchor_str}) and speaker transition cues (actually, however, the main reason), "
                f"then select the option that paraphrases the speaker's conclusion."
            )

    return key_phrase, search_strategy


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
    if exam_id.startswith("pool:"):
        from .practice_pool import get_pool_item_questions

        q_index = get_pool_item_questions(exam_id[5:])
        if not q_index:
            raise ValueError(f"Practice pool item '{exam_id}' not found")
    else:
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

        key_phrase, search_strategy = _build_evidence_and_strategy(str(qnum_str), qmeta)
        results.append(
            {
                "question_number": int(qnum_str),
                "subsection": qmeta["subsection"],
                "user_answer": user_ans,
                "correct_answer": correct_ans,
                "is_correct": is_correct,
                "explanation": qmeta["explanation"],
                "key_phrase": key_phrase,
                "search_strategy": search_strategy,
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
    persist_attempt: bool = True,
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
                            "You are a concise CET-6 writing examiner. Return compact JSON ONLY with keys: "
                            "score_106_5 (float 0-106.5), summary (str, <=2 sentences), "
                            "diffs (up to 3 items of {original, improved, reason}), "
                            "upgrade_550_sample (str, complete 3-paragraph CET-6 550-band model essay of 160-200 words separated by \\n\\n)."
                        ),
                    },
                    {
                        "role": "user",
                        "content": f"Prompt: {prompt}\nTarget level: {target_band}\nEssay ({word_count} words):\n{essay_text}",
                    },
                ],
                response_format_json=True,
                temperature=0.3,
                max_tokens=2048,
                timeout=20,
            )
            llm_result = json.loads(raw)
        except Exception:
            llm_result = None

    if llm_result and "score_106_5" in llm_result:
        grading_source = "ai_llm"
        score = round(min(106.5, max(20.0, float(llm_result["score_106_5"]))), 1)
        summary = str(llm_result.get("summary", ""))
        diffs = llm_result.get("diffs", [])
        upgrade_sample = str(llm_result.get("upgrade_550_sample", ""))
    else:
        grading_source = "rule_based"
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
            "In an era of rapid technological and social transformation, university students are increasingly "
            "expected to balance efficiency with independent analytical judgment. Admittedly, modern digital "
            "tools streamline routine academic work and broaden access to high-quality information; nevertheless, "
            "unreflective reliance on convenience can gradually weaken deep reasoning.\n\n"
            "From a practical perspective, sustainable academic growth depends on deliberate habits rather than "
            "passive consumption. On campus, for instance, students who first formulate their own thesis, verify "
            "primary evidence, and then use digital resources strictly for refinement consistently produce more "
            "persuasive arguments than peers who outsource initial thinking. Moreover, cultivating disciplined "
            "self-evaluation equips graduates to adapt to complex workplace challenges where clear judgment matters "
            "far more than rote recall.\n\n"
            "Consequently, both universities and learners should treat emerging tools as cognitive amplifiers "
            "rather than substitutes for rigorous effort. Only by combining technological fluency with critical "
            "reflection can today's students achieve lasting excellence in higher education and beyond."
        )

    band_label, band_note = _cet6_band(score)
    if persist_attempt:
        _record_subjective_attempt(conn, user_id, exam_id, "writing", score)

    return {
        "section": "writing",
        "grading_source": grading_source,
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
    persist_attempt: bool = True,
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
                            '"upgrade_550_sample": str (complete full 550-band English translation of the entire Chinese passage without truncation)}.'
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
                max_tokens=2048,
                response_format_json=True,
                timeout=20,
            )
            llm_result = json.loads(raw)
        except Exception:
            llm_result = None

    if llm_result and "score_106_5" in llm_result:
        grading_source = "ai_llm"
        score = round(min(106.5, max(20.0, float(llm_result["score_106_5"]))), 1)
        summary = str(llm_result.get("summary", ""))
        diffs = llm_result.get("diffs", [])
        upgrade_sample = str(llm_result.get("upgrade_550_sample", ""))
    else:
        grading_source = "rule_based"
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
        upgrade_sample = reference_english.strip() if reference_english else diffs[0]["improved"]

    band_label, band_note = _cet6_band(score)
    if persist_attempt:
        _record_subjective_attempt(conn, user_id, exam_id, "translation", score)
    return {
        "section": "translation",
        "grading_source": grading_source,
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


def grade_full_mock_exam(
    conn: sqlite3.Connection,
    exam_id: str,
    mcq_answers: Dict[str, str],
    essay_text: str = "",
    translation_text: str = "",
    duration_sec: int = 7800,
    mode: str = "timed",
    user_id: str = "default-user",
) -> Dict[str, Any]:
    """Score a full 4-section simulated CET-6 exam and return the 5-part Whole-Exam PDCA report."""
    from .pdca_roi import (
        CET6_SECTION_MAX,
        SUBSECTION_METHODOLOGIES,
        SUBSECTION_WEIGHTS,
        compute_section_targets,
        get_roi_recommendation,
    )
    from .planner import generate_and_save_plan

    row = conn.execute("SELECT title, payload_json FROM exams WHERE id = ?", (exam_id,)).fetchone()
    if not row:
        raise ValueError(f"Exam '{exam_id}' not found")
    exam_title = row["title"]
    exam_payload = json.loads(row["payload_json"])
    q_index = _extract_exam_questions(exam_payload)
    sections = exam_payload.get("sections", {})

    prev_attempt = conn.execute(
        "SELECT total_score_710 FROM attempts WHERE user_id = ? ORDER BY created_at DESC LIMIT 1",
        (user_id,),
    ).fetchone()
    previous_total = int(prev_attempt["total_score_710"]) if prev_attempt else 398

    now_iso = datetime.now(timezone.utc).isoformat()
    sub_totals: Dict[str, List[int]] = {}
    error_tags: Dict[str, int] = {}
    section_correct: Dict[str, int] = {"listening": 0, "reading": 0}
    section_total: Dict[str, int] = {"listening": 0, "reading": 0}
    answered_mcq = 0
    missed_logged = 0

    for qnum, qmeta in q_index.items():
        sec = qmeta["section"]
        sub = qmeta["subsection"]
        section_total[sec] = section_total.get(sec, 0) + 1
        sub_totals.setdefault(sub, [0, 0])[1] += 1

        chosen = str(mcq_answers.get(qnum, "")).strip().upper()
        if chosen:
            answered_mcq += 1
        is_correct = bool(chosen) and chosen == qmeta["answer"]
        if is_correct:
            section_correct[sec] = section_correct.get(sec, 0) + 1
            sub_totals[sub][0] += 1
        elif chosen:
            err_type = _infer_error_type(sub)
            error_tags[err_type] = error_tags.get(err_type, 0) + 1
            audio_ref = (
                {"item_id": qmeta.get("item_id", ""), "title": qmeta.get("item_title", ""), "script": qmeta.get("script", "")}
                if sec == "listening"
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
                    sec,
                    sub,
                    int(qnum) if qnum.isdigit() else 0,
                    qmeta.get("stem", "")[:220],
                    chosen,
                    qmeta["answer"],
                    err_type,
                    qmeta.get("explanation", ""),
                    json.dumps(audio_ref),
                    now_iso,
                ),
            )
            missed_logged += 1

    listening_acc = (section_correct["listening"] / section_total["listening"]) if section_total["listening"] else 0.0
    reading_acc = (section_correct["reading"] / section_total["reading"]) if section_total["reading"] else 0.0
    listening_score = round(CET6_SECTION_MAX["listening"] * listening_acc, 1)
    reading_score = round(CET6_SECTION_MAX["reading"] * reading_acc, 1)

    user_row = conn.execute("SELECT target_score FROM users WHERE id = ?", (user_id,)).fetchone()
    target_band = int(user_row["target_score"]) if user_row else 425

    if essay_text.strip():
        writing_rubric = grade_writing(
            conn=conn,
            exam_id=exam_id,
            prompt=sections.get("writing", {}).get("prompt", ""),
            essay_text=essay_text,
            target_band=target_band,
            user_id=user_id,
            persist_attempt=False,
        )
        writing_score = float(writing_rubric["score_106_5"])
    else:
        writing_score = 0.0
        writing_rubric = {
            "section": "writing",
            "score_106_5": 0.0,
            "band": "Not submitted",
            "band_note": "No essay submitted in this mock run.",
            "word_count": 0,
            "summary": "Write 150–200 words to receive rubric scoring and inline diffs.",
            "diffs": [],
            "upgrade_550_sample": "",
        }

    if translation_text.strip():
        tr_data = sections.get("translation", {})
        translation_rubric = grade_translation(
            conn=conn,
            exam_id=exam_id,
            source_chinese=tr_data.get("source_chinese", ""),
            translation_text=translation_text,
            reference_english=tr_data.get("reference_english", ""),
            target_band=target_band,
            user_id=user_id,
            persist_attempt=False,
        )
        translation_score = float(translation_rubric["score_106_5"])
    else:
        translation_score = 0.0
        translation_rubric = {
            "section": "translation",
            "score_106_5": 0.0,
            "band": "Not submitted",
            "band_note": "No translation submitted in this mock run.",
            "word_count": 0,
            "summary": "Translate all Chinese clauses to receive 106.5-scale rubric feedback.",
            "diffs": [],
            "upgrade_550_sample": "",
        }

    subsections_map = {
        sub: round((corr / tot), 3) if tot else 0.0
        for sub, (corr, tot) in sub_totals.items()
    }
    total_710 = int(round(writing_score + listening_score + reading_score + translation_score))
    sec_scores = {
        "writing": writing_score,
        "listening": listening_score,
        "reading": reading_score,
        "translation": translation_score,
        "subsections": subsections_map,
        "error_tags": error_tags,
    }

    attempt_id = f"att-mock-{uuid.uuid4().hex[:8]}"
    conn.execute(
        """
        INSERT INTO attempts (
            id, user_id, exam_id, mode, section, total_score_710,
            section_scores_json, duration_sec, answers_json, feedback_json, created_at
        ) VALUES (?, ?, ?, 'full_mock', 'all', ?, ?, ?, ?, ?, ?)
        """,
        (
            attempt_id,
            user_id,
            exam_id,
            total_710,
            json.dumps(sec_scores),
            duration_sec,
            json.dumps({"mcq_count": answered_mcq, "essay_words": writing_rubric["word_count"], "translation_words": translation_rubric["word_count"], "mode": mode}),
            json.dumps({"missed_logged": missed_logged}),
            now_iso,
        ),
    )
    conn.execute(
        "UPDATE users SET estimated_score = ?, pdca_stage = 'CHECK' WHERE id = ?",
        (total_710, user_id),
    )
    conn.commit()

    # Refresh Study Plan and compute unified 5-part Whole-Exam PDCA Feedback Report
    generate_and_save_plan(conn, user_id=user_id)
    roi = get_roi_recommendation(conn, user_id=user_id)
    milestone = roi["milestone"]
    sec_targets = compute_section_targets(milestone["next_level_target"])

    section_breakdown = [
        {
            "section": sec,
            "label": {"writing": "Writing", "listening": "Listening", "reading": "Reading", "translation": "Translation"}[sec],
            "score": round(sec_scores[sec], 1),
            "max_score": CET6_SECTION_MAX[sec],
            "target": sec_targets[sec],
            "gap_to_target": max(0.0, round(sec_targets[sec] - sec_scores[sec], 1)),
            "accuracy_pct": round((sec_scores[sec] / CET6_SECTION_MAX[sec]) * 100, 1),
        }
        for sec in ("writing", "listening", "reading", "translation")
    ]

    subsection_breakdown = [
        {
            "key": key,
            "label": SUBSECTION_WEIGHTS[key]["label"],
            "tab": SUBSECTION_WEIGHTS[key]["tab"],
            "subsection": SUBSECTION_WEIGHTS[key]["subsection"],
            "weight_pct": int(SUBSECTION_WEIGHTS[key]["weight"] * 100),
            "correct": sub_totals.get(key, [0, 0])[0] if key in sub_totals else None,
            "total": sub_totals.get(key, [0, 0])[1] if key in sub_totals else None,
            "accuracy_pct": (
                round(subsections_map[key] * 100, 1)
                if key in subsections_map
                else round((sec_scores[key] / 106.5) * 100, 1)
            ),
        }
        for key in SUBSECTION_WEIGHTS
    ]

    top_methodologies = [
        {
            "key": r["key"],
            "label": r["label"],
            "tab": r["tab"],
            "subsection": r["subsection"],
            "expected_gain_pts": r["expected_gain_pts"],
            "methodology": SUBSECTION_METHODOLOGIES.get(r["key"], {}),
        }
        for r in roi["roi_rankings"][:3]
    ]

    report = {
        "attempt_id": attempt_id,
        "exam_id": exam_id,
        "exam_title": exam_title,
        "mode": mode,
        "duration_sec": duration_sec,
        "created_at": now_iso,
        "analysis": {
            "total_score": total_710,
            "previous_total": previous_total,
            "delta_vs_previous": total_710 - previous_total,
            "answered_mcq": answered_mcq,
            "total_mcq": len(q_index),
            "missed_logged": missed_logged,
            "section_breakdown": section_breakdown,
            "subsection_breakdown": subsection_breakdown,
            "error_tags": [
                {"error_type": k, "count": v}
                for k, v in sorted(error_tags.items(), key=lambda item: -item[1])
            ],
            "writing_rubric": writing_rubric,
            "translation_rubric": translation_rubric,
        },
        "priority": roi["roi_rankings"],
        "suggested_materials": roi["selected_materials"],
        "methodologies": top_methodologies,
        "target": {
            "milestone": milestone,
            "section_targets": sec_targets,
        },
    }

    conn.execute(
        "UPDATE attempts SET answers_json = ?, feedback_json = ? WHERE id = ?",
        (
            json.dumps(
                {
                    "mcq_count": answered_mcq,
                    "mcq_answers": mcq_answers,
                    "essay_words": writing_rubric["word_count"],
                    "translation_words": translation_rubric["word_count"],
                    "mode": mode,
                }
            ),
            json.dumps(report),
            attempt_id,
        ),
    )
    conn.commit()
    from .answer_store import enforce_user_storage_quota
    enforce_user_storage_quota(conn, user_id)
    conn.commit()
    return report
