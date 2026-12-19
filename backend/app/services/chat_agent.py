"""Function-Area Context-Aware AI Chat with tool-calling & typed inline widgets."""

from __future__ import annotations

import json
import re
import sqlite3
import uuid
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional, Tuple

from cet6_studio.llm_client import chat_completion, is_llm_configured

from ..models import ChatContext
from .analytics import get_drilldown, get_score_analytics
from .pdca_roi import get_roi_recommendation
from .planner import get_current_plan


def _segment_script(script: str) -> List[Dict[str, Any]]:
    """Split a listening script into timestamped lines for seekable playback & looping."""
    raw_lines = [ln.strip() for ln in re.split(r"(?<=[.!?])\s+|\n+", script.strip()) if ln.strip()]
    lines: List[Dict[str, Any]] = []
    cursor = 0.0
    for idx, text in enumerate(raw_lines):
        word_cnt = max(4, len(text.split()))
        dur = round(word_cnt / 2.5, 1)  # ~150 wpm CET-6 pace
        lines.append({"index": idx, "text": text, "start_sec": round(cursor, 1), "end_sec": round(cursor + dur, 1)})
        cursor += dur
    return lines


STOPWORDS = {
    "that", "this", "with", "from", "have", "were", "been", "their", "they", "them",
    "about", "which", "would", "could", "should", "there", "where", "when", "what",
    "into", "more", "most", "some", "such", "than", "then", "also", "only", "very",
    "speaker", "lecture", "passage", "conversation", "according", "correct", "answer",
    "option", "choice", "question", "states", "mentions", "explains",
}


def _content_tokens(text: str) -> set[str]:
    return {
        tok
        for tok in re.findall(r"[a-z]{4,}|\d+", (text or "").lower())
        if tok not in STOPWORDS
    }


def _score_line_for_question(line_text: str, q: Dict[str, Any]) -> float:
    line_tokens = _content_tokens(line_text)
    if not line_tokens:
        return 0.0
    ans_key = str(q.get("answer", "")).strip()
    options = q.get("options") or {}
    ans_text = str(options.get(ans_key, "")) if isinstance(options, dict) else ""
    stem_text = str(q.get("stem", ""))
    expl_text = str(q.get("explanation", ""))

    score = (
        3.0 * len(line_tokens & _content_tokens(ans_text))
        + 2.5 * len(line_tokens & _content_tokens(expl_text))
        + 1.5 * len(line_tokens & _content_tokens(stem_text))
    )
    # Bonus for matching exact multi-word phrases from explanation or answer
    lower_line = line_text.lower()
    for phrase in re.findall(r"['\"]([^'\"]{6,50})['\"]", expl_text):
        if phrase.lower() in lower_line:
            score += 8.0
    return score


def _select_priority_evidence(
    conn: sqlite3.Connection,
    user_id: str,
    item: Dict[str, Any],
    lines: List[Dict[str, Any]],
    asked_q_num: Optional[int],
    explicit_line_idx: Optional[int],
) -> Tuple[int, Optional[Dict[str, Any]], List[Dict[str, Any]]]:
    """Select the highest-priority answer-evidence sentence: asked Q# -> missed Q# -> first answer-bearing Q#."""
    questions = item.get("questions") or []
    if not lines:
        return (0, None, [])

    missed_nums = {
        int(r["question_number"])
        for r in conn.execute(
            "SELECT question_number FROM mistakes WHERE user_id = ? AND mastered = 0",
            (user_id,),
        ).fetchall()
        if r["question_number"] is not None
    }

    evidence_items: List[Dict[str, Any]] = []
    for q in questions:
        q_num = int(q.get("number", 0))
        best_idx = 0
        best_score = -1.0
        for idx, ln in enumerate(lines):
            sc = _score_line_for_question(ln["text"], q)
            if sc > best_score:
                best_score = sc
                best_idx = idx
        ans_key = str(q.get("answer", "")).strip()
        options = q.get("options") or {}
        ans_text = str(options.get(ans_key, "")) if isinstance(options, dict) else ""
        is_missed = q_num in missed_nums
        evidence_items.append(
            {
                "question_number": q_num,
                "line_index": best_idx,
                "answer": ans_key,
                "answer_text": ans_text,
                "stem": str(q.get("stem", "")),
                "explanation": str(q.get("explanation", "")),
                "missed": is_missed,
                "priority_label": "Missed Q" if is_missed else "Answer Point",
                "match_score": round(best_score, 2),
            }
        )

    # Priority 1: Asked question
    focused_q = next((e for e in evidence_items if asked_q_num and e["question_number"] == asked_q_num), None)
    if focused_q:
        focused_q["priority_label"] = "Asked Q"
        return (focused_q["line_index"], focused_q, evidence_items)

    # Priority 2: Missed question in this item
    missed_q = next((e for e in evidence_items if e["missed"]), None)
    if missed_q:
        return (missed_q["line_index"], missed_q, evidence_items)

    # Priority 3: Highest-match answer-bearing question in this item
    if evidence_items:
        top_q = max(evidence_items, key=lambda e: e["match_score"])
        return (top_q["line_index"], top_q, evidence_items)

    # Fallback if item has no questions
    fallback_idx = explicit_line_idx if explicit_line_idx is not None else min(1, len(lines) - 1)
    return (max(0, min(fallback_idx, len(lines) - 1)), None, [])


def _find_listening_item(conn: sqlite3.Connection, exam_id: str, item_id: Optional[str] = None) -> Dict[str, Any]:
    row = conn.execute("SELECT payload_json FROM exams WHERE id = ?", (exam_id,)).fetchone()
    if not row:
        row = conn.execute("SELECT payload_json FROM exams LIMIT 1").fetchone()
    if not row:
        return {"title": "CET-6 Lecture Clip", "script": "Researchers emphasize that careful calibration improves urban sensor accuracy."}
    payload = json.loads(row["payload_json"])
    listening = payload.get("sections", {}).get("listening", {})
    for sub in ("lectures", "long_conversations", "passages"):
        for item in listening.get(sub, []):
            if item_id and item.get("id") == item_id:
                return item
    # Default to first lecture (highest ROI)
    lectures = listening.get("lectures", [])
    return lectures[0] if lectures else {"title": "CET-6 Lecture Clip", "script": "Listen carefully for contrast signposts such as however and nevertheless."}


def _build_micro_drill_widget(conn: sqlite3.Connection, exam_id: str, section_hint: str) -> Dict[str, Any]:
    row = conn.execute("SELECT payload_json FROM exams WHERE id = ?", (exam_id,)).fetchone()
    if not row:
        row = conn.execute("SELECT payload_json FROM exams LIMIT 1").fetchone()
    questions: List[Dict[str, Any]] = []
    if row:
        payload = json.loads(row["payload_json"])
        if section_hint == "listening":
            items = payload.get("sections", {}).get("listening", {}).get("lectures", [])
            for item in items[:1]:
                for q in item.get("questions", [])[:2]:
                    questions.append(
                        {
                            "question_number": q["number"],
                            "stem": q["stem"],
                            "options": q["options"],
                            "correct_answer": q["answer"],
                            "explanation": q["explanation"],
                        }
                    )
        else:
            passages = payload.get("sections", {}).get("reading_c_careful", {}).get("passages", [])
            for p in passages[:1]:
                for q in p.get("questions", [])[:2]:
                    questions.append(
                        {
                            "question_number": q["number"],
                            "stem": q["stem"],
                            "options": q["options"],
                            "correct_answer": q["answer"],
                            "explanation": q["explanation"],
                        }
                    )
    return {
        "type": "micro_drill",
        "payload": {
            "title": f"3-Min Targeted Micro-Drill ({section_hint.title()})",
            "weak_tag": "signpost" if section_hint == "listening" else "inference",
            "questions": questions,
        },
    }


def handle_chat_message(
    conn: sqlite3.Connection,
    message: str,
    context: ChatContext,
    voice_mode: bool = False,
    user_id: str = "default-user",
) -> Dict[str, Any]:
    """Process a context-aware user prompt, dispatch tools, and emit typed widgets + audio."""
    msg_lower = message.lower()
    tool_calls: List[Dict[str, Any]] = []
    widgets: List[Dict[str, Any]] = []
    audio_clip: Dict[str, Any] = {}
    reply_parts: List[str] = []

    # 1. Audio replay / listening review intent
    evidence_prompt_block = ""
    if any(k in msg_lower for k in ("replay", "audio", "listen", "clip", "loop", "pronounc", "听", "音频", "重播")) or (
        context.section == "listening" and any(k in msg_lower for k in ("explain", "why", "sentence", "miss"))
    ):
        item = _find_listening_item(conn, context.exam_id, context.audio_item_id)
        script = context.audio_script or item.get("script", "")
        lines = _segment_script(script)
        asked_q_num = context.question_number
        if not asked_q_num:
            qm = re.search(r"\bQ(\d{1,2})\b", message, re.IGNORECASE)
            if qm:
                asked_q_num = int(qm.group(1))
        focus_idx, focused_q, evidence_items = _select_priority_evidence(
            conn,
            user_id=user_id,
            item=item,
            lines=lines,
            asked_q_num=asked_q_num,
            explicit_line_idx=context.focus_line_index,
        )
        tool_calls.append(
            {
                "tool": "seek_audio",
                "args": {
                    "item_id": item.get("id", "lec-1"),
                    "focus_line_index": focus_idx,
                    "question_number": focused_q["question_number"] if focused_q else None,
                },
            }
        )
        clip_payload = {
            "title": context.audio_title or item.get("title", "CET-6 Listening Review Clip"),
            "script_lines": lines,
            "focus_line_index": focus_idx,
            "focused_question": focused_q,
            "evidence_items": evidence_items,
            "speed": 0.9,
        }
        widgets.append({"type": "listening_clip", "payload": clip_payload})
        focused_line_text = lines[focus_idx]["text"] if lines else script[:180]
        audio_clip = {
            "text": focused_line_text,
            "title": (
                f"{clip_payload['title']} · Q{focused_q['question_number']} Evidence"
                if focused_q
                else clip_payload["title"]
            ),
            "speed": 0.9,
        }
        if focused_q:
            reply_parts.append(
                f"Loaded the answer-evidence clip for **Q{focused_q['question_number']}** "
                f"(**{clip_payload['title']}**, line #{focus_idx + 1}, priority: {focused_q['priority_label']}). "
                f"Key sentence: \"{focused_line_text}\" — this supports **{focused_q['answer']}. {focused_q['answer_text']}**. "
                f"{focused_q['explanation']}"
            )
            evidence_prompt_block = (
                f"\nExact played audio sentence (line #{focus_idx + 1}): {focused_line_text}\n"
                f"Focused Question Q{focused_q['question_number']} ({focused_q['priority_label']}): {focused_q['stem']}\n"
                f"Correct Answer: {focused_q['answer']}. {focused_q['answer_text']}\n"
                f"Official Explanation: {focused_q['explanation']}\n"
                "IMPORTANT: Ground your coaching directly in the exact played audio sentence above and explain why it proves the correct answer."
            )
        else:
            reply_parts.append(
                f"Loaded the listening evidence clip (**{clip_payload['title']}**, line #{focus_idx + 1}): "
                f"\"{focused_line_text}\". Use Pause/Resume or single-sentence loop inside the card to review it."
            )
            evidence_prompt_block = f"\nExact played audio sentence (line #{focus_idx + 1}): {focused_line_text}\n"

    # 2. Micro-drill / mistake remediation intent
    if any(k in msg_lower for k in ("drill", "practice", "quiz", "mistake", "weak", "刷", "错题", "练习")):
        sec_hint = context.section if context.section in ("listening", "reading") else "listening"
        tool_calls.append({"tool": "fetch_questions", "args": {"section": sec_hint, "count": 2}})
        widgets.append(_build_micro_drill_widget(conn, context.exam_id, sec_hint))
        reply_parts.append(
            f"Here is a focused **3-minute {sec_hint} micro-drill** targeting your highest-ROI weak pattern. "
            "Answer inline and I will update your PDCA Act progress."
        )

    # 3. ROI / Study plan / Next focus intent
    if any(k in msg_lower for k in ("roi", "plan", "next", "focus", "target", "pdca", "计划", "目标", "重点")):
        roi = get_roi_recommendation(conn, user_id)
        plan = get_current_plan(conn, user_id)
        tool_calls.append({"tool": "get_roi_recommendation", "args": {"user_id": user_id}})
        top = roi["next_focus_area"]
        ms = roi["milestone"]
        widgets.append(
            {
                "type": "pdca_roi_card",
                "payload": {
                    "current_score": ms["current_score"],
                    "next_level_target": ms["next_level_target"],
                    "next_focus_area": top["label"],
                    "expected_gain_pts": top["expected_gain_pts"],
                    "days_remaining": plan["days_remaining"],
                    "phase": plan["phase"],
                    "recommended_action": roi["selected_materials"][0]["title"],
                },
            }
        )
        reply_parts.append(
            f"Your highest-ROI next focus is **{top['label']}** (+{top['expected_gain_pts']} pts potential) "
            f"to move from **{ms['current_score']} → {ms['next_level_target']}** ({plan['days_remaining']} days remaining, {plan['phase']} phase)."
        )

    # 4. Score analytics / drill-down intent
    if any(k in msg_lower for k in ("score", "history", "compare", "analytics", "trend", "分数", "分析", "对比")) or (
        context.active_tab == "analytics" and not reply_parts
    ):
        analytics = get_score_analytics(conn, user_id)
        drill = get_drilldown(conn, user_id, section=context.section)
        tool_calls.append({"tool": "get_score_analysis", "args": {"section": context.section}})
        s = analytics["summary"]
        top_err = analytics["error_tags"][0]["error_type"] if analytics["error_tags"] else "signpost"
        reply_parts.append(
            f"Score trend: **{s['previous_total']} → {s['latest_total']}** ({'+' if s['delta_vs_previous'] >= 0 else ''}{s['delta_vs_previous']} pts), "
            f"**{s['gap_to_next_target']} pts** away from your next level target (**{s['next_level_target']}**). "
            f"Top recurring error tag: **{top_err}** ({drill['count']} active mistakes)."
        )
        if not widgets:
            widgets.append(_build_micro_drill_widget(conn, context.exam_id, context.section or "listening"))

    # 5. Vocab save / sentence breakdown intent
    if context.selected_text or any(k in msg_lower for k in ("word", "vocab", "save", "grammar", "break down", "clause", "词", "句")):
        snippet = context.selected_text or "Metropolitan authorities view fare structures as a behavioral lever to influence congestion."
        words = [w for w in re.findall(r"[A-Za-z]{5,}", snippet)]
        key_word = words[0].lower() if words else "lever"
        tool_calls.append({"tool": "save_vocab", "args": {"word": key_word, "section": context.section or "reading"}})
        widgets.append(
            {
                "type": "vocab_flashcard",
                "payload": {
                    "word": key_word,
                    "meaning": "CET-6 academic keyword extracted from active context",
                    "source_sentence": snippet[:200],
                    "section": context.section or "reading",
                    "saved": False,
                },
            }
        )
        reply_parts.append(
            f"**Context breakdown:** Focus on the main subject-verb core first, then isolate modifiers around **\"{key_word}\"**. "
            "You can save this directly to your Context-Linked SRS Wordbook below."
        )

    # 6. Fallback contextual coaching reply
    if not reply_parts:
        roi = get_roi_recommendation(conn, user_id)
        top = roi["next_focus_area"]
        ctx_desc = f"Main Panel ({context.active_tab}" + (f" · Q{context.question_number}" if context.question_number else "") + ")"
        reply_parts.append(
            f"I can see you are in **{ctx_desc}**. Ask me to **replay a listening clip**, **break down a highlighted sentence**, "
            f"**run a 3-min micro-drill**, or check your **ROI focus ({top['label']})**."
        )
        widgets.append(
            {
                "type": "pdca_roi_card",
                "payload": {
                    "current_score": roi["milestone"]["current_score"],
                    "next_level_target": roi["milestone"]["next_level_target"],
                    "next_focus_area": top["label"],
                    "expected_gain_pts": top["expected_gain_pts"],
                    "days_remaining": get_current_plan(conn, user_id)["days_remaining"],
                    "phase": get_current_plan(conn, user_id)["phase"],
                    "recommended_action": roi["selected_materials"][0]["title"],
                },
            }
        )

    reply_text = " ".join(reply_parts)
    if is_llm_configured():
        try:
            ctx_summary = (
                f"Active tab: {context.active_tab}; Section: {context.section or 'none'}; "
                f"Question: {context.question_number or 'none'}; "
                f"Selected text: {(context.selected_text or '')[:220]}; "
                f"Listening title: {context.audio_title or 'none'}; "
                f"Attached widgets: {[w['type'] for w in widgets]}."
            )
            llm_reply = chat_completion(
                messages=[
                    {
                        "role": "system",
                        "content": (
                            "You are Exam4CET6WAI's CET-6 AI Coach. Give concise, high-ROI, exam-focused "
                            "coaching (2-4 sentences) grounded in the student's active Main Panel context. "
                            "Do not repeat raw JSON; complement any attached inline UI widgets."
                        ),
                    },
                    {
                        "role": "user",
                        "content": (
                            f"Student message: {message}\n"
                            f"Context: {ctx_summary}{evidence_prompt_block}\n"
                            f"Baseline factual summary: {reply_text}"
                        ),
                    },
                ],
                temperature=0.4,
                max_tokens=350,
            )
            if llm_reply and llm_reply.strip():
                reply_text = llm_reply.strip()
        except Exception:
            pass

    if voice_mode and not audio_clip:
        audio_clip = {"text": re.sub(r"\*+", "", reply_text), "title": "AI Coach Voice Reply", "speed": 1.0}

    now_iso = datetime.now(timezone.utc).isoformat()
    conn.execute(
        """
        INSERT INTO chat_messages (id, user_id, role, content, context_json, tool_calls_json, widgets_json, audio_clip_json, created_at)
        VALUES (?, ?, 'user', ?, ?, '[]', '[]', '{}', ?)
        """,
        (f"msg-{uuid.uuid4().hex[:8]}", user_id, message, context.model_dump_json(), now_iso),
    )
    asst_id = f"msg-{uuid.uuid4().hex[:8]}"
    conn.execute(
        """
        INSERT INTO chat_messages (id, user_id, role, content, context_json, tool_calls_json, widgets_json, audio_clip_json, created_at)
        VALUES (?, ?, 'assistant', ?, ?, ?, ?, ?, ?)
        """,
        (
            asst_id,
            user_id,
            reply_text,
            context.model_dump_json(),
            json.dumps(tool_calls, ensure_ascii=False),
            json.dumps(widgets, ensure_ascii=False),
            json.dumps(audio_clip, ensure_ascii=False),
            now_iso,
        ),
    )
    conn.execute("UPDATE users SET pdca_stage = 'ACT' WHERE id = ?", (user_id,))
    prune_expired_chat_messages(conn, user_id=user_id)
    conn.commit()

    return {
        "id": asst_id,
        "role": "assistant",
        "content": reply_text,
        "tool_calls": tool_calls,
        "widgets": widgets,
        "audio_clip": audio_clip or None,
        "created_at": now_iso,
    }


def get_user_retention_days(conn: sqlite3.Connection, user_id: str = "default-user") -> int:
    row = conn.execute("SELECT chat_retention_days FROM users WHERE id = ?", (user_id,)).fetchone()
    if row and row["chat_retention_days"]:
        return max(1, min(365, int(row["chat_retention_days"])))
    return 30


def prune_expired_chat_messages(conn: sqlite3.Connection, user_id: str = "default-user") -> int:
    """Delete chat messages older than the user's configured retention limit (default 30 days)."""
    days = get_user_retention_days(conn, user_id)
    cutoff = (datetime.now(timezone.utc) - timedelta(days=days)).isoformat()
    cur = conn.execute(
        "DELETE FROM chat_messages WHERE user_id = ? AND created_at < ?",
        (user_id, cutoff),
    )
    return cur.rowcount or 0


def _row_to_chat_msg(r: sqlite3.Row) -> Dict[str, Any]:
    return {
        "id": r["id"],
        "role": r["role"],
        "content": r["content"],
        "context": json.loads(r["context_json"] or "{}"),
        "tool_calls": json.loads(r["tool_calls_json"] or "[]"),
        "widgets": json.loads(r["widgets_json"] or "[]"),
        "audio_clip": json.loads(r["audio_clip_json"] or "{}") or None,
        "created_at": r["created_at"],
    }


def _group_exchanges(messages: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """Group sequential user+assistant messages into titled chat exchanges."""
    exchanges: List[Dict[str, Any]] = []
    i = 0
    while i < len(messages):
        msg = messages[i]
        if msg["role"] == "user":
            pair = [msg]
            if i + 1 < len(messages) and messages[i + 1]["role"] == "assistant":
                pair.append(messages[i + 1])
                i += 2
            else:
                i += 1
            raw_title = " ".join(msg["content"].split())
            title = raw_title if len(raw_title) <= 68 else raw_title[:65] + "…"
            exchanges.append(
                {
                    "id": msg["id"],
                    "title": title or "Chat exchange",
                    "created_at": msg["created_at"],
                    "active_tab": msg.get("context", {}).get("active_tab", "dashboard"),
                    "messages": pair,
                }
            )
        else:
            raw_title = " ".join(msg["content"].split())
            title = raw_title if len(raw_title) <= 68 else raw_title[:65] + "…"
            exchanges.append(
                {
                    "id": msg["id"],
                    "title": title or "Coach note",
                    "created_at": msg["created_at"],
                    "active_tab": msg.get("context", {}).get("active_tab", "dashboard"),
                    "messages": [msg],
                }
            )
            i += 1
    return exchanges


def get_chat_history_bundle(
    conn: sqlite3.Connection,
    user_id: str = "default-user",
    active_tab: Optional[str] = None,
    recent_chats: int = 2,
) -> Dict[str, Any]:
    """Return function-area-scoped chat history: last N chats by default + full retained title list."""
    deleted = prune_expired_chat_messages(conn, user_id=user_id)
    if deleted:
        conn.commit()

    retention_days = get_user_retention_days(conn, user_id)
    if active_tab:
        rows = conn.execute(
            """
            SELECT * FROM chat_messages
            WHERE user_id = ? AND json_extract(context_json, '$.active_tab') = ?
            ORDER BY created_at ASC, rowid ASC
            """,
            (user_id, active_tab),
        ).fetchall()
    else:
        rows = conn.execute(
            "SELECT * FROM chat_messages WHERE user_id = ? ORDER BY created_at ASC, rowid ASC",
            (user_id,),
        ).fetchall()

    all_msgs = [_row_to_chat_msg(r) for r in rows]
    exchanges = _group_exchanges(all_msgs)
    keep_n = max(1, min(50, int(recent_chats)))
    recent_exchanges = exchanges[-keep_n:] if exchanges else []
    recent_messages = [m for ex in recent_exchanges for m in ex["messages"]]

    return {
        "active_tab": active_tab or "all",
        "retention_days": retention_days,
        "total_chats": len(exchanges),
        "messages": recent_messages,
        "history_titles": list(reversed(exchanges)),
    }


def get_chat_history(conn: sqlite3.Connection, user_id: str = "default-user", limit: int = 40) -> List[Dict[str, Any]]:
    prune_expired_chat_messages(conn, user_id=user_id)
    rows = conn.execute(
        "SELECT * FROM chat_messages WHERE user_id = ? ORDER BY created_at ASC LIMIT ?",
        (user_id, limit),
    ).fetchall()
    return [_row_to_chat_msg(r) for r in rows]
