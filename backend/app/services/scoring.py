from __future__ import annotations

import json
import sqlite3
import uuid
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List


ACTION_WEIGHTS = {
    "mock_exam": {"label": "Simulate Mock Exam", "points_per": 120, "tab": "mock"},
    "section_drill": {"label": "Section Practice Drill", "points_per": 40, "tab": "reading"},
    "error_resolved": {"label": "Error Replay Resolved / Mastered", "points_per": 25, "tab": "errors"},
    "flashcard_review": {"label": "FlashCard Review", "points_per": 5, "tab": "vocab"},
    "plan_task_done": {"label": "Study Plan Task Completed", "points_per": 30, "tab": "dashboard"},
    "self_score_checkin": {"label": "Self-Score Check-in", "points_per": 20, "tab": "scoring"},
    "ai_coach_question": {"label": "AI Coach Study Question", "points_per": 10, "tab": "dashboard"},
}

LEVEL_TIERS = [
    (0, "Bronze Starter"),
    (300, "Silver Challenger"),
    (900, "Gold Contender"),
    (2000, "Platinum Scholar"),
    (4000, "CET-6 Master"),
]


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _level_info(total_points: int) -> Dict[str, Any]:
    current_label = LEVEL_TIERS[0][1]
    current_floor = 0
    next_threshold = LEVEL_TIERS[1][0]
    next_label = LEVEL_TIERS[1][1]
    for idx, (floor, label) in enumerate(LEVEL_TIERS):
        if total_points >= floor:
            current_label = label
            current_floor = floor
            if idx + 1 < len(LEVEL_TIERS):
                next_threshold = LEVEL_TIERS[idx + 1][0]
                next_label = LEVEL_TIERS[idx + 1][1]
            else:
                next_threshold = floor
                next_label = "Max Tier"
    span = max(1, next_threshold - current_floor)
    progress_pct = 100 if next_threshold <= current_floor else min(100, round(((total_points - current_floor) / span) * 100))
    return {
        "level": current_label,
        "next_level": next_label,
        "next_level_points": next_threshold,
        "points_to_next": max(0, next_threshold - total_points),
        "progress_pct": progress_pct,
    }


def compute_cet6_self_score(
    listening_a: int,
    listening_b: int,
    listening_c: int,
    reading_a: int,
    reading_b: int,
    reading_c: int,
    writing_raw: float,
    translation_raw: float,
) -> Dict[str, Any]:
    la = max(0, min(8, int(listening_a)))
    lb = max(0, min(7, int(listening_b)))
    lc = max(0, min(10, int(listening_c)))
    ra = max(0, min(10, int(reading_a)))
    rb = max(0, min(10, int(reading_b)))
    rc = max(0, min(10, int(reading_c)))
    wr = max(0.0, min(15.0, float(writing_raw)))
    tr = max(0.0, min(15.0, float(translation_raw)))

    listening_score = round(la * 7.1 + lb * 7.1 + lc * 14.2, 1)
    reading_score = round(ra * 3.55 + rb * 7.1 + rc * 14.2, 1)
    writing_score = round((wr / 15.0) * 106.5, 1)
    translation_score = round((tr / 15.0) * 106.5, 1)
    total_score_710 = min(710, int(round(listening_score + reading_score + writing_score + translation_score)))

    return {
        "listening_a": la,
        "listening_b": lb,
        "listening_c": lc,
        "reading_a": ra,
        "reading_b": rb,
        "reading_c": rc,
        "writing_raw": wr,
        "translation_raw": tr,
        "listening_score": listening_score,
        "reading_score": reading_score,
        "writing_score": writing_score,
        "translation_score": translation_score,
        "total_score_710": total_score_710,
    }


def save_self_score(
    conn: sqlite3.Connection,
    user_id: str,
    label: str,
    listening_a: int,
    listening_b: int,
    listening_c: int,
    reading_a: int,
    reading_b: int,
    reading_c: int,
    writing_raw: float,
    translation_raw: float,
    note: str = "",
) -> Dict[str, Any]:
    calc = compute_cet6_self_score(
        listening_a=listening_a,
        listening_b=listening_b,
        listening_c=listening_c,
        reading_a=reading_a,
        reading_b=reading_b,
        reading_c=reading_c,
        writing_raw=writing_raw,
        translation_raw=translation_raw,
    )
    score_id = f"self-{uuid.uuid4().hex[:10]}"
    now = _now_iso()
    clean_label = (label or "CET-6 Self-Assessment").strip()[:120]
    clean_note = (note or "").strip()[:400]

    conn.execute(
        """
        INSERT INTO self_scores (
            id, user_id, label,
            listening_a, listening_b, listening_c,
            reading_a, reading_b, reading_c,
            writing_raw, translation_raw,
            listening_score, reading_score, writing_score, translation_score,
            total_score_710, note, created_at
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            score_id,
            user_id,
            clean_label,
            calc["listening_a"],
            calc["listening_b"],
            calc["listening_c"],
            calc["reading_a"],
            calc["reading_b"],
            calc["reading_c"],
            calc["writing_raw"],
            calc["translation_raw"],
            calc["listening_score"],
            calc["reading_score"],
            calc["writing_score"],
            calc["translation_score"],
            calc["total_score_710"],
            clean_note,
            now,
        ),
    )
    conn.commit()
    row = conn.execute("SELECT * FROM self_scores WHERE id = ?", (score_id,)).fetchone()
    return dict(row)


def delete_self_score(conn: sqlite3.Connection, user_id: str, score_id: str) -> bool:
    cur = conn.execute(
        "DELETE FROM self_scores WHERE id = ? AND user_id = ?",
        (score_id, user_id),
    )
    conn.commit()
    return cur.rowcount > 0


def get_scoring_overview(conn: sqlite3.Connection, user_id: str) -> Dict[str, Any]:
    now = datetime.now(timezone.utc)
    today_prefix = now.date().isoformat()
    cutoff_7d = (now - timedelta(days=7)).isoformat()

    user = conn.execute("SELECT target_score, estimated_score FROM users WHERE id = ?", (user_id,)).fetchone()
    target_score = int(user["target_score"]) if user else 425

    attempts = conn.execute(
        "SELECT id, mode, section, total_score_710, created_at FROM attempts WHERE user_id = ? ORDER BY created_at DESC",
        (user_id,),
    ).fetchall()
    mistakes = conn.execute(
        "SELECT id, section, mastered, resolved, created_at FROM mistakes WHERE user_id = ?",
        (user_id,),
    ).fetchall()
    vocab_rows = conn.execute(
        "SELECT id, section, reviews_count, created_at FROM vocab_cards WHERE user_id = ?",
        (user_id,),
    ).fetchall()
    plan_row = conn.execute(
        "SELECT tasks_json, updated_at FROM study_plans WHERE user_id = ? ORDER BY updated_at DESC LIMIT 1",
        (user_id,),
    ).fetchone()
    chat_rows = conn.execute(
        "SELECT id, created_at FROM chat_messages WHERE user_id = ? AND role = 'user'",
        (user_id,),
    ).fetchall()
    self_rows = conn.execute(
        "SELECT * FROM self_scores WHERE user_id = ? ORDER BY created_at DESC LIMIT 30",
        (user_id,),
    ).fetchall()

    mock_attempts = [a for a in attempts if (a["section"] == "all" or "mock" in str(a["mode"]).lower())]
    drill_attempts = [a for a in attempts if a not in mock_attempts]
    resolved_mistakes = [m for m in mistakes if int(m["mastered"] or 0) == 1 or int(m["resolved"] or 0) == 1]
    total_fc_reviews = sum(int(v["reviews_count"] or 0) for v in vocab_rows)

    completed_tasks = 0
    if plan_row:
        try:
            tasks = json.loads(plan_row["tasks_json"] or "[]")
            completed_tasks = sum(1 for t in tasks if t.get("status") == "done")
        except Exception:
            completed_tasks = 0

    counts = {
        "mock_exam": len(mock_attempts),
        "section_drill": len(drill_attempts),
        "error_resolved": len(resolved_mistakes),
        "flashcard_review": total_fc_reviews,
        "plan_task_done": completed_tasks,
        "self_score_checkin": len(self_rows),
        "ai_coach_question": len(chat_rows),
    }

    by_action: List[Dict[str, Any]] = []
    total_points = 0
    for key, meta in ACTION_WEIGHTS.items():
        cnt = counts[key]
        pts = cnt * meta["points_per"]
        total_points += pts
        by_action.append(
            {
                "action": key,
                "label": meta["label"],
                "count": cnt,
                "points_per": meta["points_per"],
                "points": pts,
                "tab": meta["tab"],
            }
        )
    for item in by_action:
        item["share_pct"] = round((item["points"] / total_points) * 100) if total_points > 0 else 0

    # Points by period (Today & Last 7 Days)
    def _period_points(since_iso: str, prefix_only: bool = False) -> int:
        def _match(ts: str) -> bool:
            return ts.startswith(since_iso) if prefix_only else ts >= since_iso

        pts = 0
        pts += sum(1 for a in mock_attempts if _match(str(a["created_at"]))) * ACTION_WEIGHTS["mock_exam"]["points_per"]
        pts += sum(1 for a in drill_attempts if _match(str(a["created_at"]))) * ACTION_WEIGHTS["section_drill"]["points_per"]
        pts += sum(1 for m in resolved_mistakes if _match(str(m["created_at"]))) * ACTION_WEIGHTS["error_resolved"]["points_per"]
        pts += sum(1 for s in self_rows if _match(str(s["created_at"]))) * ACTION_WEIGHTS["self_score_checkin"]["points_per"]
        pts += sum(1 for c in chat_rows if _match(str(c["created_at"]))) * ACTION_WEIGHTS["ai_coach_question"]["points_per"]
        pts += sum(int(v["reviews_count"] or 0) for v in vocab_rows if _match(str(v["created_at"]))) * ACTION_WEIGHTS["flashcard_review"]["points_per"]
        return pts

    points_today = _period_points(today_prefix, prefix_only=True)
    points_7d = _period_points(cutoff_7d, prefix_only=False)

    # Breakdown by section
    section_defs = [
        ("listening", "Listening", "listening"),
        ("reading", "Reading", "reading"),
        ("writing", "Writing", "writing"),
        ("translation", "Translation", "writing"),
        ("vocab", "FlashCard & Vocab", "vocab"),
        ("mock", "Full Mock & Self-Score", "mock"),
    ]
    by_section: List[Dict[str, Any]] = []
    for sec_key, sec_label, nav_tab in section_defs:
        if sec_key == "vocab":
            cnt = total_fc_reviews
            pts = cnt * ACTION_WEIGHTS["flashcard_review"]["points_per"]
        elif sec_key == "mock":
            cnt = len(mock_attempts) + len(self_rows)
            pts = len(mock_attempts) * ACTION_WEIGHTS["mock_exam"]["points_per"] + len(self_rows) * ACTION_WEIGHTS["self_score_checkin"]["points_per"]
        else:
            sec_drills = [a for a in drill_attempts if str(a["section"]).lower() == sec_key]
            sec_resolved = [m for m in resolved_mistakes if str(m["section"]).lower() == sec_key]
            cnt = len(sec_drills) + len(sec_resolved)
            pts = len(sec_drills) * ACTION_WEIGHTS["section_drill"]["points_per"] + len(sec_resolved) * ACTION_WEIGHTS["error_resolved"]["points_per"]
        by_section.append(
            {
                "section": sec_key,
                "label": sec_label,
                "actions_count": cnt,
                "points": pts,
                "tab": nav_tab,
            }
        )

    latest_exam_score = int(attempts[0]["total_score_710"]) if attempts else (int(user["estimated_score"]) if user else 398)
    latest_self_score = int(self_rows[0]["total_score_710"]) if self_rows else None

    return {
        "summary": {
            "total_points": total_points,
            "points_today": points_today,
            "points_7d": points_7d,
            "latest_exam_score": latest_exam_score,
            "latest_self_score": latest_self_score,
            "target_score": target_score,
            **_level_info(total_points),
        },
        "by_action": by_action,
        "by_section": by_section,
        "by_period": [
            {"period": "today", "label": "Today", "points": points_today},
            {"period": "7d", "label": "Last 7 Days", "points": points_7d},
            {"period": "all", "label": "All-Time", "points": total_points},
        ],
        "self_scores": [dict(r) for r in self_rows],
    }
