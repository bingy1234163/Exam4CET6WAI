"""Error Replay service: enriches mistakes with original exam questions, hints, 1-week spaced recheck, resolve, takeaways & related areas."""
from __future__ import annotations

import json
import sqlite3
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional

from .grading import _build_evidence_and_strategy, _extract_exam_questions


def _now_utc() -> datetime:
    return datetime.now(timezone.utc)


def _now_iso() -> str:
    return _now_utc().isoformat()


def _parse_iso(ts: str) -> Optional[datetime]:
    raw = (ts or "").strip()
    if not raw:
        return None
    try:
        dt = datetime.fromisoformat(raw.replace("Z", "+00:00"))
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt
    except Exception:
        return None


def _build_hint(error_type: str, subsection: str, search_strategy: str, stem: str) -> Dict[str, str]:
    """Generate non-spoiling analysis + skills hint for Error Replay."""
    et = (error_type or "comprehension_gap").lower()
    sub = (subsection or "").lower()

    analysis_map = {
        "distractor_trap": "This question uses a high-similarity distractor that reuses passage words with a twisted scope, polarity, or subject.",
        "vocabulary_gap": "The key bottleneck is lexical precision — check part-of-speech, collocation, and academic nuance in context.",
        "paraphrase_miss": "The correct option rewrites the original wording using synonyms or structural shifts rather than repeating exact words.",
        "inference_gap": "The answer is implied by cause-effect, contrast, or author attitude rather than stated verbatim.",
        "detail_miss": "A specific number, condition, speaker turn, or qualifier in the source text distinguishes the right answer.",
        "listening_capture": "The decisive cue appears right after a speaker transition, correction, or summary marker in the audio.",
    }
    analysis = analysis_map.get(
        et,
        f"Previous error category: {error_type or 'comprehension'}. Re-read the stem carefully and verify every qualifier against the source text.",
    )

    if search_strategy:
        skill_hint = search_strategy
    elif "reading_a" in sub:
        skill_hint = "Step 1: Determine the blank's required part-of-speech (noun/verb/adj/adv). Step 2: Narrow the word bank to that POS and check collocation & tone."
    elif "reading_b" in sub:
        skill_hint = "Pick 2 rare anchor nouns/numbers from the statement, scan paragraphs for synonyms/paraphrases, and verify full-meaning alignment."
    elif "reading_c" in sub:
        skill_hint = "Questions follow passage order. Locate the matching paragraph, watch contrast markers (however/yet/although), and eliminate extreme distractors."
    elif "listening" in sub:
        skill_hint = "Focus on speaker attitude shifts (actually/but/the point is) and match the conclusion paraphrase instead of isolated echo words."
    else:
        skill_hint = "Identify the core requirement in the prompt, locate the exact supporting clause, and eliminate partially true choices."

    return {
        "analysis": analysis,
        "skill_hint": skill_hint,
        "focus_stem": (stem or "")[:180],
    }


def _build_takeaway(error_type: str, subsection: str, key_phrase: str) -> str:
    sub = (subsection or "").lower()
    if "reading_a" in sub:
        base = "Always lock part-of-speech first, then verify fixed collocations and positive/negative tone before finalizing a Banked Cloze word."
    elif "reading_b" in sub:
        base = "CET-6 Paragraph Matching rewards synonym recognition over exact word matching — confirm the whole claim, not just one shared noun."
    elif "reading_c" in sub:
        base = "In Careful Reading, the right option paraphrases the evidence sentence accurately while distractors exaggerate scope or swap cause/effect."
    elif "listening" in sub:
        base = "In CET-6 Listening, ignore early echoed words and anchor on the final stance after transition words (but, actually, in fact, so)."
    elif "writing" in sub:
        base = "Keep a clear 3-paragraph CET-6 essay structure with explicit topic sentences, concrete reasoning, and varied academic connectors."
    elif "translation" in sub:
        base = "Break long Chinese sentences into core English subject-verb clauses first, then attach modifiers cleanly using participles or relative clauses."
    else:
        base = "Verify every option word-for-word against the evidence clause and note why the distractor failed."

    if key_phrase:
        snippet = key_phrase if len(key_phrase) <= 130 else key_phrase[:127] + "..."
        return f"{base} Anchor evidence: \"{snippet}\""
    return base


def _build_related_areas(section: str, subsection: str, error_type: str) -> List[Dict[str, str]]:
    sec = (section or "").lower()
    sub = (subsection or "").lower()
    et = (error_type or "").lower()

    areas: List[Dict[str, str]] = []
    if sec == "listening":
        if "long_conversations" in sub:
            areas.append({
                "label": "Listening · Passages (Section B)",
                "tab": "listening",
                "section": "listening",
                "subsection": "listening.passages",
                "reason": "Expand from dialogue cues to longer academic passages",
            })
        elif "passages" in sub:
            areas.append({
                "label": "Listening · Lectures (Section C)",
                "tab": "listening",
                "section": "listening",
                "subsection": "listening.lectures",
                "reason": "Step up to high-weight 2-point lecture questions",
            })
        else:
            areas.append({
                "label": "Listening · Long Conversations (Section A)",
                "tab": "listening",
                "section": "listening",
                "subsection": "listening.long_conversations",
                "reason": "Reinforce rapid speaker-transition detection",
            })
        areas.append({
            "label": "Flashcards · Listening Dictation",
            "tab": "vocab",
            "section": "vocab",
            "subsection": "dictation",
            "reason": "Consolidate spoken vocabulary recognition",
        })
        areas.append({
            "label": "Reading C · Careful Reading",
            "tab": "reading",
            "section": "reading",
            "subsection": "reading_c_careful",
            "reason": "Cross-train paraphrase & inference logic in text",
        })
    elif sec == "reading":
        if "reading_a" in sub:
            areas.append({
                "label": "Flashcards · Context Cloze",
                "tab": "vocab",
                "section": "vocab",
                "subsection": "cloze",
                "reason": "Drill collocations & POS in real sentences",
            })
            areas.append({
                "label": "Reading C · Careful Reading",
                "tab": "reading",
                "section": "reading",
                "subsection": "reading_c_careful",
                "reason": "Apply academic vocabulary in high-weight comprehension",
            })
        elif "reading_b" in sub:
            areas.append({
                "label": "Reading C · Careful Reading",
                "tab": "reading",
                "section": "reading",
                "subsection": "reading_c_careful",
                "reason": "Deepen paraphrase & evidence-locating precision",
            })
            areas.append({
                "label": "Reading A · Banked Cloze",
                "tab": "reading",
                "section": "reading",
                "subsection": "reading_a_banked_cloze",
                "reason": "Strengthen synonym & academic lexicon breadth",
            })
        else:
            areas.append({
                "label": "Reading B · Paragraph Matching",
                "tab": "reading",
                "section": "reading",
                "subsection": "reading_b_matching",
                "reason": "Speed up scanning and paraphrase recognition",
            })
            areas.append({
                "label": "Flashcards · CET-6 Core Deck",
                "tab": "vocab",
                "section": "vocab",
                "subsection": "core",
                "reason": "Lock high-frequency academic words from passages",
            })
        if "vocab" in et or "lexical" in et:
            areas.append({
                "label": "Writing & Translation",
                "tab": "writing",
                "section": "writing",
                "subsection": "writing",
                "reason": "Turn passive reading words into active output",
            })
    else:
        areas.append({
            "label": "Reading C · Careful Reading",
            "tab": "reading",
            "section": "reading",
            "subsection": "reading_c_careful",
            "reason": "Study authentic academic phrasing and structure",
        })
        areas.append({
            "label": "FlashCard · CET-6 Core",
            "tab": "vocab",
            "section": "vocab",
            "subsection": "core",
            "reason": "Build active collocations for writing & translation",
        })

    return areas[:3]


def _load_exam_cache(conn: sqlite3.Connection, exam_ids: List[str]) -> Dict[str, Dict[str, Any]]:
    cache: Dict[str, Dict[str, Any]] = {}
    unique_ids = [eid for eid in set(exam_ids) if eid]
    for eid in unique_ids:
        row = conn.execute("SELECT id, title, payload_json FROM exams WHERE id = ?", (eid,)).fetchone()
        if not row:
            continue
        try:
            exam_data = json.loads(row["payload_json"])
            q_index = _extract_exam_questions(exam_data)
            # Also store full Reading B paragraphs for context display
            rb_paras = exam_data.get("sections", {}).get("reading_b_matching", {}).get("paragraphs", [])
            cache[eid] = {
                "title": row["title"],
                "q_index": q_index,
                "rb_paragraphs": rb_paras,
            }
        except Exception:
            continue
    return cache


def _enrich_mistake_row(
    row: sqlite3.Row,
    exam_cache: Dict[str, Dict[str, Any]],
    now: datetime,
) -> Dict[str, Any]:
    eid = row["exam_id"]
    qnum_str = str(row["question_number"])
    exam_entry = exam_cache.get(eid)
    qmeta: Dict[str, Any] = {}
    exam_title = eid
    source_text = ""
    options: Dict[str, str] = {}
    original_stem = row["prompt_snippet"]
    item_title = ""

    if exam_entry:
        exam_title = exam_entry.get("title") or eid
        qmeta = exam_entry.get("q_index", {}).get(qnum_str, {})
        if qmeta:
            original_stem = qmeta.get("stem") or row["prompt_snippet"]
            raw_opts = qmeta.get("options") or {}
            if isinstance(raw_opts, dict):
                options = {str(k).upper(): str(v) for k, v in raw_opts.items()}
            item_title = str(qmeta.get("item_title") or "")
            if qmeta.get("subsection") == "reading_b_matching":
                rb_paras = exam_entry.get("rb_paragraphs") or []
                if rb_paras:
                    source_text = "\n\n".join(
                        f"[{p.get('label', '')}] {p.get('text', '')}"
                        for p in rb_paras
                        if isinstance(p, dict)
                    )
                    # Enrich options with short preview of each paragraph
                    options = {
                        str(p.get("label", "")).upper(): f"Paragraph {p.get('label', '')} — {str(p.get('text', ''))[:90]}..."
                        for p in rb_paras
                        if isinstance(p, dict) and p.get("label")
                    }
            else:
                source_text = str(qmeta.get("source_text") or qmeta.get("script") or "")

    key_phrase, search_strategy = _build_evidence_and_strategy(qnum_str, qmeta) if qmeta else ("", "")
    hint = _build_hint(row["error_type"], row["subsection"], search_strategy, original_stem)
    takeaway = _build_takeaway(row["error_type"], row["subsection"], key_phrase)
    related_areas = _build_related_areas(row["section"], row["subsection"], row["error_type"])

    resolved_val = bool(row["resolved"]) if "resolved" in row.keys() else bool(row["mastered"])
    next_review_at = str(row["next_review_at"] or "") if "next_review_at" in row.keys() else ""
    last_reviewed_at = str(row["last_reviewed_at"] or "") if "last_reviewed_at" in row.keys() else ""

    next_dt = _parse_iso(next_review_at)
    is_scheduled = bool(not resolved_val and next_dt is not None and next_dt > now)
    days_until_review = max(0, int((next_dt - now).total_seconds() // 86400) + 1) if is_scheduled and next_dt else 0
    replay_status = "resolved" if resolved_val else ("scheduled" if is_scheduled else "due")

    return {
        "id": row["id"],
        "exam_id": eid,
        "exam_title": exam_title,
        "section": row["section"],
        "subsection": row["subsection"],
        "question_number": row["question_number"],
        "prompt_snippet": row["prompt_snippet"],
        "original_stem": original_stem,
        "options": options,
        "source_text": source_text,
        "item_title": item_title,
        "user_answer": str(row["user_answer"] or "").upper(),
        "correct_answer": str(row["correct_answer"] or "").upper(),
        "error_type": row["error_type"],
        "explanation": row["explanation"] or qmeta.get("explanation", ""),
        "key_phrase": key_phrase,
        "search_strategy": search_strategy,
        "hint": hint,
        "takeaway": takeaway,
        "related_areas": related_areas,
        "audio_ref": json.loads(row["audio_ref_json"] or "{}"),
        "consecutive_correct": int(row["consecutive_correct"] or 0),
        "mastered": bool(row["mastered"]),
        "resolved": resolved_val,
        "next_review_at": next_review_at,
        "last_reviewed_at": last_reviewed_at,
        "days_until_review": days_until_review,
        "replay_status": replay_status,
        "created_at": row["created_at"],
    }


def list_error_replay(
    conn: sqlite3.Connection,
    user_id: str,
    *,
    section: Optional[str] = None,
    subsection: Optional[str] = None,
    order: str = "desc",
    range_days: Optional[int] = 30,
    date_from: Optional[str] = None,
    date_to: Optional[str] = None,
    include_scheduled: bool = False,
    include_resolved: bool = False,
) -> Dict[str, Any]:
    now = _now_utc()
    q = "SELECT * FROM mistakes WHERE user_id = ?"
    params: List[Any] = [user_id]

    if section and section != "all":
        if section == "writing":
            q += " AND section IN ('writing', 'translation')"
        else:
            q += " AND section = ?"
            params.append(section)

    if subsection and subsection != "all":
        q += " AND subsection = ?"
        params.append(subsection)

    # Date range filtering (default: last 30 days = 1 month; 0 means all time)
    if date_from:
        q += " AND created_at >= ?"
        params.append(date_from)
    elif range_days is not None and range_days > 0:
        cutoff = (now - timedelta(days=range_days)).isoformat()
        q += " AND created_at >= ?"
        params.append(cutoff)

    if date_to:
        # Include the entire end day if YYYY-MM-DD
        end_bound = f"{date_to}T23:59:59+00:00" if len(date_to) == 10 else date_to
        q += " AND created_at <= ?"
        params.append(end_bound)

    sort_dir = "ASC" if (order or "").lower() == "asc" else "DESC"
    q += f" ORDER BY created_at {sort_dir}"

    rows = conn.execute(q, params).fetchall()
    exam_cache = _load_exam_cache(conn, [r["exam_id"] for r in rows])

    all_enriched = [_enrich_mistake_row(r, exam_cache, now) for r in rows]

    due_count = sum(1 for item in all_enriched if item["replay_status"] == "due")
    scheduled_count = sum(1 for item in all_enriched if item["replay_status"] == "scheduled")
    resolved_count = sum(1 for item in all_enriched if item["replay_status"] == "resolved")

    visible: List[Dict[str, Any]] = []
    for item in all_enriched:
        st = item["replay_status"]
        if st == "due":
            visible.append(item)
        elif st == "scheduled" and include_scheduled:
            visible.append(item)
        elif st == "resolved" and include_resolved:
            visible.append(item)

    return {
        "items": visible,
        "counts": {
            "due": due_count,
            "scheduled": scheduled_count,
            "resolved": resolved_count,
            "total_in_range": len(all_enriched),
        },
        "order": "asc" if sort_dir == "ASC" else "desc",
        "range_days": range_days,
    }


def submit_error_replay(
    conn: sqlite3.Connection,
    user_id: str,
    mistake_id: str,
    selected_answer: str,
) -> Optional[Dict[str, Any]]:
    row = conn.execute(
        "SELECT * FROM mistakes WHERE id = ? AND user_id = ?",
        (mistake_id, user_id),
    ).fetchone()
    if not row:
        return None

    now = _now_utc()
    now_iso = now.isoformat()
    cleaned = (selected_answer or "").strip().upper()
    correct_ans = str(row["correct_answer"] or "").strip().upper()
    is_correct = cleaned == correct_ans

    if is_correct:
        consec = int(row["consecutive_correct"] or 0) + 1
        # Default: reappear 1 week later on first correct answer unless user clicks Mark Resolved;
        # after 2 consecutive correct replays, mark mastered automatically.
        mastered_val = 1 if consec >= 2 else int(row["mastered"] or 0)
        resolved_val = int(row["resolved"] or 0)
        next_review_iso = "" if resolved_val else (now + timedelta(days=7)).isoformat()
        conn.execute(
            """
            UPDATE mistakes
            SET consecutive_correct = ?, mastered = ?, next_review_at = ?, last_reviewed_at = ?
            WHERE id = ? AND user_id = ?
            """,
            (consec, mastered_val, next_review_iso, now_iso, mistake_id, user_id),
        )
    else:
        consec = 0
        next_review_iso = ""
        conn.execute(
            """
            UPDATE mistakes
            SET consecutive_correct = 0, next_review_at = '', last_reviewed_at = ?, resolved = 0, mastered = 0
            WHERE id = ? AND user_id = ?
            """,
            (now_iso, mistake_id, user_id),
        )
    conn.commit()

    updated = conn.execute(
        "SELECT * FROM mistakes WHERE id = ? AND user_id = ?",
        (mistake_id, user_id),
    ).fetchone()
    exam_cache = _load_exam_cache(conn, [updated["exam_id"]])
    enriched = _enrich_mistake_row(updated, exam_cache, now)

    return {
        "id": mistake_id,
        "is_correct": is_correct,
        "selected_answer": cleaned,
        "correct_answer": correct_ans,
        "explanation": enriched["explanation"],
        "key_phrase": enriched["key_phrase"],
        "search_strategy": enriched["search_strategy"],
        "takeaway": enriched["takeaway"],
        "related_areas": enriched["related_areas"],
        "consecutive_correct": consec,
        "mastered": bool(updated["mastered"]),
        "resolved": bool(updated["resolved"]),
        "next_review_at": next_review_iso,
        "can_resolve": is_correct and not bool(updated["resolved"]),
    }


def resolve_error_replay(
    conn: sqlite3.Connection,
    user_id: str,
    mistake_id: str,
    resolved: bool = True,
) -> Optional[Dict[str, Any]]:
    row = conn.execute(
        "SELECT * FROM mistakes WHERE id = ? AND user_id = ?",
        (mistake_id, user_id),
    ).fetchone()
    if not row:
        return None

    now_iso = _now_iso()
    if resolved:
        conn.execute(
            """
            UPDATE mistakes
            SET resolved = 1, mastered = 1, resolved_at = ?, next_review_at = ''
            WHERE id = ? AND user_id = ?
            """,
            (now_iso, mistake_id, user_id),
        )
    else:
        conn.execute(
            """
            UPDATE mistakes
            SET resolved = 0, mastered = 0, resolved_at = '', next_review_at = ''
            WHERE id = ? AND user_id = ?
            """,
            (mistake_id, user_id),
        )
    conn.commit()
    return {
        "id": mistake_id,
        "resolved": resolved,
        "mastered": resolved,
        "resolved_at": now_iso if resolved else "",
    }
