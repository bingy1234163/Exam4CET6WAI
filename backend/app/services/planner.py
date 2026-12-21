"""Daily plan and plan-to-target-date generator (with Iter 2/3 weekday-budget hooks)."""

from __future__ import annotations

import json
import sqlite3
from datetime import date, datetime, timezone
from typing import Any, Dict, List, Optional

from .pdca_roi import get_roi_recommendation


def _compute_days_remaining(exam_date_str: str) -> int:
    try:
        target = date.fromisoformat(exam_date_str[:10])
    except ValueError:
        return 30
    delta = (target - date.today()).days
    return max(1, delta)


def _determine_phase(days_remaining: int) -> str:
    if days_remaining > 45:
        return "Foundation"
    if days_remaining > 14:
        return "Intensive"
    return "Sprint"


def generate_and_save_plan(
    conn: sqlite3.Connection,
    user_id: str = "default-user",
    target_score: Optional[int] = None,
    exam_date: Optional[str] = None,
    avg_daily_minutes: Optional[int] = None,
    weekday_minutes_map: Optional[Dict[str, int]] = None,
) -> Dict[str, Any]:
    """Generate a daily checklist and milestone roadmap anchored to target exam date."""
    user = conn.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()
    eff_target = target_score if target_score is not None else int(user["target_score"])
    eff_date = exam_date if exam_date is not None else str(user["exam_date"])
    eff_avg_min = avg_daily_minutes if avg_daily_minutes is not None else int(user["avg_daily_minutes"])
    eff_weekdays = (
        weekday_minutes_map
        if weekday_minutes_map is not None
        else json.loads(user["weekday_minutes_json"] or "{}")
    )

    conn.execute(
        """
        UPDATE users
        SET target_score = ?, exam_date = ?, avg_daily_minutes = ?, weekday_minutes_json = ?
        WHERE id = ?
        """,
        (eff_target, eff_date, eff_avg_min, json.dumps(eff_weekdays), user_id),
    )

    days_remaining = _compute_days_remaining(eff_date)
    phase = _determine_phase(days_remaining)
    roi = get_roi_recommendation(conn, user_id)
    top = roi["next_focus_area"]
    sec = roi["secondary_focus_area"]
    milestone = roi["milestone"]

    # Determine today's budget (uses weekday map if provided, else avg_daily_minutes)
    today_key = date.today().strftime("%a")
    today_budget = int(eff_weekdays.get(today_key, eff_avg_min))

    tasks: List[Dict[str, Any]] = [
        {
            "id": "task-1",
            "title": f"ROI Focus: {top['label']}",
            "section": top["tab"],
            "subsection": top["subsection"],
            "pdca_stage": "DO",
            "estimated_minutes": min(20, max(10, int(today_budget * 0.4))),
            "reason": f"+{top['expected_gain_pts']} pts potential toward {milestone['next_level_target']}",
            "completed": False,
        },
        {
            "id": "task-2",
            "title": f"Secondary Focus: {sec['label']}",
            "section": sec["tab"],
            "subsection": sec["subsection"],
            "pdca_stage": "DO",
            "estimated_minutes": min(20, max(10, int(today_budget * 0.35))),
            "reason": f"Build speed & accuracy (+{sec['expected_gain_pts']} pts)",
            "completed": False,
        },
        {
            "id": "task-3",
            "title": "PDCA Check & Audio/Chat Drill-Down",
            "section": "analytics",
            "subsection": "drilldown",
            "pdca_stage": "CHECK",
            "estimated_minutes": 8,
            "reason": "Inspect score delta & replay missed audio/passage evidence in Chat",
            "completed": False,
        },
        {
            "id": "task-4",
            "title": f"Mistake Re-Drill & Context Vocab SRS ({roi['unmastered_mistakes']} mistakes)",
            "section": "vocab",
            "subsection": "mistakes",
            "pdca_stage": "ACT",
            "estimated_minutes": 10,
            "reason": "Lock in context-linked vocabulary & close weak error tags",
            "completed": False,
        },
    ]

    # Target-date milestone roadmap
    eff_final = max(eff_target, milestone["next_level_target"])
    roadmap = [
        {
            "phase": "Foundation",
            "window": f"Days 1–{max(1, int(days_remaining * 0.35))}",
            "target_score": min(eff_final, max(410, milestone["current_score"] + 15)),
            "focus": "High-weight Listening Lectures + Careful Reading core habits",
            "active": phase == "Foundation",
        },
        {
            "phase": "Intensive",
            "window": f"Days {max(2, int(days_remaining * 0.35) + 1)}–{max(3, int(days_remaining * 0.8))}",
            "target_score": min(eff_final, max(425, milestone["next_level_target"])),
            "focus": "PDCA error elimination + Writing/Translation rubric rewrites",
            "active": phase == "Intensive",
        },
        {
            "phase": "Sprint",
            "window": f"Final {max(1, days_remaining - int(days_remaining * 0.8))} days",
            "target_score": eff_final,
            "focus": "Timed pacing drills, Mistake Book clearance & template lock-in",
            "active": phase == "Sprint",
        },
    ]

    now_iso = datetime.now(timezone.utc).isoformat()
    conn.execute("DELETE FROM study_plans WHERE user_id = ?", (user_id,))
    conn.execute(
        """
        INSERT INTO study_plans (
            id, user_id, target_score, exam_date, days_remaining,
            phase, tasks_json, roadmap_json, updated_at
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            f"plan-{user_id}",
            user_id,
            eff_target,
            eff_date,
            days_remaining,
            phase,
            json.dumps(tasks, ensure_ascii=False),
            json.dumps(roadmap, ensure_ascii=False),
            now_iso,
        ),
    )
    conn.commit()
    return get_current_plan(conn, user_id)


def get_current_plan(conn: sqlite3.Connection, user_id: str = "default-user") -> Dict[str, Any]:
    row = conn.execute(
        "SELECT * FROM study_plans WHERE user_id = ? ORDER BY updated_at DESC LIMIT 1",
        (user_id,),
    ).fetchone()
    if not row:
        return generate_and_save_plan(conn, user_id)
    user = conn.execute("SELECT avg_daily_minutes, weekday_minutes_json FROM users WHERE id = ?", (user_id,)).fetchone()
    tasks = json.loads(row["tasks_json"])
    completed_count = sum(1 for t in tasks if t.get("completed"))
    return {
        "id": row["id"],
        "target_score": row["target_score"],
        "exam_date": row["exam_date"],
        "days_remaining": _compute_days_remaining(row["exam_date"]),
        "phase": row["phase"],
        "avg_daily_minutes": int(user["avg_daily_minutes"]) if user else 45,
        "weekday_minutes_map": json.loads(user["weekday_minutes_json"] or "{}") if user else {},
        "completed_count": completed_count,
        "total_tasks": len(tasks),
        "tasks": tasks,
        "roadmap": json.loads(row["roadmap_json"]),
        "updated_at": row["updated_at"],
    }


def toggle_plan_task(
    conn: sqlite3.Connection,
    task_id: str,
    completed: bool,
    user_id: str = "default-user",
) -> Dict[str, Any]:
    plan = get_current_plan(conn, user_id)
    tasks = plan["tasks"]
    found = False
    for t in tasks:
        if t["id"] == task_id:
            t["completed"] = completed
            found = True
            break
    if not found:
        raise KeyError(f"Task '{task_id}' not found")
    conn.execute(
        "UPDATE study_plans SET tasks_json = ?, updated_at = ? WHERE id = ?",
        (json.dumps(tasks, ensure_ascii=False), datetime.now(timezone.utc).isoformat(), plan["id"]),
    )
    conn.commit()
    return get_current_plan(conn, user_id)
