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
