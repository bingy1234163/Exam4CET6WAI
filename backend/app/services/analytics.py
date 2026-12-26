"""Score history, comparison, error/pacing analysis, and click-to-drill-down service."""

from __future__ import annotations

import json
import sqlite3
from typing import Any, Dict, List, Optional

from .pdca_roi import compute_next_level_target

CET6_PACING_BUDGET_SEC = {
    "listening": 13.0,  # ~13s per question
    "reading": 80.0,    # 40 min / 30 questions = 80s per question
}


def get_score_analytics(conn: sqlite3.Connection, user_id: str = "default-user") -> Dict[str, Any]:
    user = conn.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()
    rows = conn.execute(
        "SELECT * FROM attempts WHERE user_id = ? ORDER BY created_at ASC",
        (user_id,),
    ).fetchall()

    timeline: List[Dict[str, Any]] = []
    for r in rows:
        sec = json.loads(r["section_scores_json"] or "{}")
        timeline.append(
            {
                "attempt_id": r["id"],
                "date": r["created_at"][:10],
                "mode": r["mode"],
                "section": r["section"],
                "total_score": r["total_score_710"],
                "writing": round(float(sec.get("writing", 0.0)), 1),
                "listening": round(float(sec.get("listening", 0.0)), 1),
                "reading": round(float(sec.get("reading", 0.0)), 1),
                "translation": round(float(sec.get("translation", 0.0)), 1),
                "duration_sec": r["duration_sec"],
            }
        )

    latest_row = rows[-1] if rows else None
    prev_row = rows[-2] if len(rows) >= 2 else None

    latest_total = int(latest_row["total_score_710"]) if latest_row else int(user["estimated_score"])
    prev_total = int(prev_row["total_score_710"]) if prev_row else latest_total
    final_target = int(user["target_score"]) if user else 425
    milestone = compute_next_level_target(latest_total, final_target)

    latest_sec = json.loads(latest_row["section_scores_json"]) if latest_row else {}
    prev_sec = json.loads(prev_row["section_scores_json"]) if prev_row else latest_sec

    section_targets = {
        "listening": round(milestone["next_level_target"] * 0.35, 1),
        "reading": round(milestone["next_level_target"] * 0.35, 1),
        "writing": round(milestone["next_level_target"] * 0.15, 1),
        "translation": round(milestone["next_level_target"] * 0.15, 1),
    }
    section_max = {"listening": 248.5, "reading": 248.5, "writing": 106.5, "translation": 106.5}

    section_comparison = []
    for sec_key in ["listening", "reading", "writing", "translation"]:
        cur = round(float(latest_sec.get(sec_key, 0.0)), 1)
        prv = round(float(prev_sec.get(sec_key, cur)), 1)
        tgt = section_targets[sec_key]
        section_comparison.append(
            {
                "section": sec_key,
                "current": cur,
                "previous": prv,
                "delta_vs_previous": round(cur - prv, 1),
                "target": tgt,
                "gap_to_target": round(max(0.0, tgt - cur), 1),
                "max_score": section_max[sec_key],
            }
        )

    # Aggregate error tags from mistakes table + latest attempt
    mistake_rows = conn.execute(
        "SELECT error_type, COUNT(*) AS cnt FROM mistakes WHERE user_id = ? AND mastered = 0 GROUP BY error_type",
        (user_id,),
    ).fetchall()
    error_breakdown: Dict[str, int] = dict(latest_sec.get("error_tags", {}))
    for mr in mistake_rows:
        et = mr["error_type"]
        error_breakdown[et] = max(int(error_breakdown.get(et, 0)), int(mr["cnt"]))

    error_tags_sorted = [
        {"error_type": k, "count": v}
        for k, v in sorted(error_breakdown.items(), key=lambda x: x[1], reverse=True)
    ]

    pacing_actual = latest_sec.get("avg_sec_per_q", {"listening": 13.0, "reading": 82.0})
    pacing = [
        {
            "section": sec_k,
            "actual_sec_per_q": round(float(pacing_actual.get(sec_k, budget)), 1),
            "budget_sec_per_q": budget,
            "status": "over_budget" if float(pacing_actual.get(sec_k, budget)) > budget else "on_pace",
        }
        for sec_k, budget in CET6_PACING_BUDGET_SEC.items()
    ]

    subsections = [
        {"subsection": k, "accuracy_pct": round(float(v) * 100, 1)}
        for k, v in latest_sec.get("subsections", {}).items()
    ]

    return {
        "summary": {
            "latest_total": latest_total,
            "previous_total": prev_total,
            "delta_vs_previous": latest_total - prev_total,
            "next_level_target": milestone["next_level_target"],
            "gap_to_next_target": milestone["score_gap"],
            "final_target": final_target,
            "original_goal": milestone["original_goal"],
            "goal_reached": milestone["goal_reached"],
            "suggested_final_target": milestone["next_level_target"],
            "attempts_count": len(timeline),
        },
        "timeline": timeline,
        "section_comparison": section_comparison,
        "subsections": subsections,
        "error_tags": error_tags_sorted,
        "pacing": pacing,
    }


def get_drilldown(
    conn: sqlite3.Connection,
    user_id: str = "default-user",
    section: Optional[str] = None,
    error_type: Optional[str] = None,
) -> Dict[str, Any]:
    """Return concrete missed questions and chat-ready summary for a clicked analytics slice."""
    query = "SELECT * FROM mistakes WHERE user_id = ?"
    params: List[Any] = [user_id]
    if section:
        query += " AND section = ?"
        params.append(section)
    if error_type:
        query += " AND error_type = ?"
        params.append(error_type)
    query += " ORDER BY mastered ASC, created_at DESC"

    rows = conn.execute(query, params).fetchall()
    items = [
        {
            "id": r["id"],
            "exam_id": r["exam_id"],
            "section": r["section"],
            "subsection": r["subsection"],
            "question_number": r["question_number"],
            "prompt_snippet": r["prompt_snippet"],
            "user_answer": r["user_answer"],
            "correct_answer": r["correct_answer"],
            "error_type": r["error_type"],
            "explanation": r["explanation"],
            "audio_ref": json.loads(r["audio_ref_json"] or "{}"),
            "consecutive_correct": r["consecutive_correct"],
            "mastered": bool(r["mastered"]),
        }
        for r in rows
    ]
    return {
        "filter": {"section": section, "error_type": error_type},
        "count": len(items),
        "mistakes": items,
        "suggested_chat_prompt": (
            f"Drill down on my {section or 'recent'} mistakes"
            + (f" (error type: {error_type})" if error_type else "")
            + " and give me a 3-minute micro-drill."
        ),
    }


def list_mock_history(
    conn: sqlite3.Connection,
    user_id: str = "default-user",
    limit: int = 20,
) -> List[Dict[str, Any]]:
    rows = conn.execute(
        """
        SELECT id, exam_id, total_score_710, section_scores_json, duration_sec, answers_json, created_at
        FROM attempts
        WHERE user_id = ? AND mode = 'full_mock'
        ORDER BY created_at DESC
        LIMIT ?
        """,
        (user_id, limit),
    ).fetchall()
    out: List[Dict[str, Any]] = []
    for r in rows:
        sec = json.loads(r["section_scores_json"] or "{}")
        ans = json.loads(r["answers_json"] or "{}")
        out.append(
            {
                "attempt_id": r["id"],
                "exam_id": r["exam_id"],
                "created_at": r["created_at"],
                "date": r["created_at"][:10],
                "total_score": int(r["total_score_710"]),
                "duration_sec": int(r["duration_sec"] or 0),
                "sim_mode": ans.get("mode", "timed"),
                "writing": round(float(sec.get("writing", 0.0)), 1),
                "listening": round(float(sec.get("listening", 0.0)), 1),
                "reading": round(float(sec.get("reading", 0.0)), 1),
                "translation": round(float(sec.get("translation", 0.0)), 1),
            }
        )
    return out


def get_attempt_detail(
    conn: sqlite3.Connection,
    attempt_id: str,
    user_id: str = "default-user",
) -> Dict[str, Any]:
    """Return full drilldown detail for a recorded attempt (including saved 5-part report for full_mock)."""
    from .pdca_roi import (
        CET6_SECTION_MAX,
        SUBSECTION_METHODOLOGIES,
        SUBSECTION_WEIGHTS,
        compute_section_targets,
        get_roi_recommendation,
    )

    row = conn.execute(
        "SELECT * FROM attempts WHERE id = ? AND user_id = ?",
        (attempt_id, user_id),
    ).fetchone()
    if not row:
        raise ValueError(f"Attempt '{attempt_id}' not found")

    sec_scores = json.loads(row["section_scores_json"] or "{}")
    answers = json.loads(row["answers_json"] or "{}")
    feedback = json.loads(row["feedback_json"] or "{}")
    mode = row["mode"]
    section = row["section"]
    total_710 = int(row["total_score_710"])

    # Fetch related mistakes for drilldown
    m_query = "SELECT * FROM mistakes WHERE user_id = ?"
    m_params: List[Any] = [user_id]
    if section and section != "all":
        m_query += " AND section = ?"
        m_params.append(section)
    elif row["exam_id"]:
        m_query += " AND exam_id = ?"
        m_params.append(row["exam_id"])
    m_query += " ORDER BY mastered ASC, created_at DESC LIMIT 30"
    m_rows = conn.execute(m_query, m_params).fetchall()
    mistakes = [
        {
            "id": mr["id"],
            "exam_id": mr["exam_id"],
            "section": mr["section"],
            "subsection": mr["subsection"],
            "question_number": mr["question_number"],
            "prompt_snippet": mr["prompt_snippet"],
            "user_answer": mr["user_answer"],
            "correct_answer": mr["correct_answer"],
            "error_type": mr["error_type"],
            "explanation": mr["explanation"],
            "audio_ref": json.loads(mr["audio_ref_json"] or "{}"),
            "consecutive_correct": mr["consecutive_correct"],
            "mastered": bool(mr["mastered"]),
        }
        for mr in m_rows
    ]

    report: Optional[Dict[str, Any]] = None
    if mode == "full_mock":
        if isinstance(feedback, dict) and "analysis" in feedback and "priority" in feedback:
            report = feedback
        else:
            # Backward-compatible synthesis for full_mock rows saved before full report persistence
            exam_row = conn.execute("SELECT title FROM exams WHERE id = ?", (row["exam_id"],)).fetchone()
            exam_title = exam_row["title"] if exam_row else row["exam_id"]
            roi = get_roi_recommendation(conn, user_id=user_id)
            milestone = roi["milestone"]
            sec_targets = compute_section_targets(milestone["next_level_target"])
            subs_map = sec_scores.get("subsections", {})
            err_tags = sec_scores.get("error_tags", {})
            report = {
                "attempt_id": row["id"],
                "exam_id": row["exam_id"],
                "exam_title": exam_title,
                "mode": answers.get("mode", "timed"),
                "duration_sec": int(row["duration_sec"] or 0),
                "created_at": row["created_at"],
                "analysis": {
                    "total_score": total_710,
                    "previous_total": total_710,
                    "delta_vs_previous": 0,
                    "answered_mcq": int(answers.get("mcq_count", 0)),
                    "total_mcq": 55,
                    "missed_logged": int(feedback.get("missed_logged", len(mistakes))),
                    "section_breakdown": [
                        {
                            "section": sec,
                            "label": sec.capitalize(),
                            "score": round(float(sec_scores.get(sec, 0.0)), 1),
                            "max_score": CET6_SECTION_MAX[sec],
                            "target": sec_targets[sec],
                            "gap_to_target": max(0.0, round(sec_targets[sec] - float(sec_scores.get(sec, 0.0)), 1)),
                            "accuracy_pct": round((float(sec_scores.get(sec, 0.0)) / CET6_SECTION_MAX[sec]) * 100, 1),
                        }
                        for sec in ("writing", "listening", "reading", "translation")
                    ],
                    "subsection_breakdown": [
                        {
                            "key": key,
                            "label": SUBSECTION_WEIGHTS[key]["label"],
                            "tab": SUBSECTION_WEIGHTS[key]["tab"],
                            "subsection": SUBSECTION_WEIGHTS[key]["subsection"],
                            "weight_pct": int(SUBSECTION_WEIGHTS[key]["weight"] * 100),
                            "correct": None,
                            "total": None,
                            "accuracy_pct": (
                                round(float(subs_map[key]) * 100, 1)
                                if key in subs_map
                                else round((float(sec_scores.get(key, 0.0)) / 106.5) * 100, 1)
                            ),
                        }
                        for key in SUBSECTION_WEIGHTS
                    ],
                    "error_tags": [
                        {"error_type": k, "count": v}
                        for k, v in sorted(err_tags.items(), key=lambda item: -item[1])
                    ],
                },
                "priority": roi["roi_rankings"],
                "suggested_materials": roi["selected_materials"],
                "methodologies": [
                    {
                        "key": r["key"],
                        "label": r["label"],
                        "tab": r["tab"],
                        "subsection": r["subsection"],
                        "expected_gain_pts": r["expected_gain_pts"],
                        "methodology": SUBSECTION_METHODOLOGIES.get(r["key"], {}),
                    }
                    for r in roi["roi_rankings"][:3]
                ],
                "target": {"milestone": milestone, "section_targets": sec_targets},
            }

    return {
        "attempt_id": row["id"],
        "exam_id": row["exam_id"],
        "mode": mode,
        "section": section,
        "total_score_710": total_710,
        "duration_sec": int(row["duration_sec"] or 0),
        "created_at": row["created_at"],
        "section_scores": {
            "writing": round(float(sec_scores.get("writing", 0.0)), 1),
            "listening": round(float(sec_scores.get("listening", 0.0)), 1),
            "reading": round(float(sec_scores.get("reading", 0.0)), 1),
            "translation": round(float(sec_scores.get("translation", 0.0)), 1),
        },
        "subsections": [
            {"subsection": k, "accuracy_pct": round(float(v) * 100, 1)}
            for k, v in sec_scores.get("subsections", {}).items()
        ],
        "feedback_summary": feedback if mode != "full_mock" else {"missed_logged": len(mistakes)},
        "report": report,
        "mistakes": mistakes,
        "suggested_chat_prompt": (
            f"Review my {mode.replace('_', ' ')} attempt ({total_710}/710 on {row['created_at'][:10]}) "
            f"and tell me the top 2 weaknesses to fix next."
        ),
    }
