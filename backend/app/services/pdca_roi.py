"""Closed-loop PDCA & ROI-based next-step recommendation service."""

from __future__ import annotations

import json
import sqlite3
from typing import Any, Dict, List

# Official CET-6 section max scores (total 710)
CET6_SECTION_MAX = {
    "listening": 248.5,
    "reading": 248.5,
    "writing": 106.5,
    "translation": 106.5,
}

SUBSECTION_WEIGHTS = {
    "listening.lectures": {"label": "Listening — Lectures & Talks", "weight": 0.20, "max_pts": 142.0, "tab": "listening", "subsection": "lectures"},
    "reading_c_careful": {"label": "Reading C — Careful Reading", "weight": 0.20, "max_pts": 142.0, "tab": "reading", "subsection": "reading_c_careful"},
    "writing": {"label": "Writing (Essay)", "weight": 0.15, "max_pts": 106.5, "tab": "writing", "subsection": "writing"},
    "translation": {"label": "Translation (ZH→EN)", "weight": 0.15, "max_pts": 106.5, "tab": "writing", "subsection": "translation"},
    "reading_b_matching": {"label": "Reading B — Paragraph Matching", "weight": 0.10, "max_pts": 71.0, "tab": "reading", "subsection": "reading_b_matching"},
    "listening.long_conversations": {"label": "Listening — Long Conversations", "weight": 0.08, "max_pts": 56.8, "tab": "listening", "subsection": "long_conversations"},
    "listening.passages": {"label": "Listening — Passages", "weight": 0.07, "max_pts": 49.7, "tab": "listening", "subsection": "passages"},
    "reading_a_banked_cloze": {"label": "Reading A — Banked Cloze", "weight": 0.05, "max_pts": 35.5, "tab": "reading", "subsection": "reading_a_banked_cloze"},
}

MILESTONE_LADDER = [380, 425, 460, 500, 550, 600]


def compute_next_level_target(current_score: int, final_target: int) -> Dict[str, Any]:
    """Decompose final goal into an achievable staged next-level target."""
    next_target = final_target
    for m in MILESTONE_LADDER:
        if m > current_score and m <= final_target:
            next_target = m
            break
    if current_score >= final_target:
        next_target = min(710, final_target + 25)
    prev_floor = max(300, current_score - 30)
    for m in reversed(MILESTONE_LADDER):
        if m <= current_score:
            prev_floor = m
            break
    span = max(1, next_target - prev_floor)
    progress_pct = round(min(100.0, max(0.0, (current_score - prev_floor) / span * 100.0)), 1)
    return {
        "current_score": current_score,
        "next_level_target": next_target,
        "final_target": final_target,
        "score_gap": max(0, next_target - current_score),
        "progress_pct": progress_pct,
    }


def get_roi_recommendation(conn: sqlite3.Connection, user_id: str = "default-user") -> Dict[str, Any]:
    """Compute ROI-ranked focus areas, next-level target, and curated materials."""
    user = conn.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()
    latest = conn.execute(
        "SELECT * FROM attempts WHERE user_id = ? ORDER BY created_at DESC LIMIT 1",
        (user_id,),
    ).fetchone()
    exam = conn.execute("SELECT id, title, payload_json FROM exams LIMIT 1").fetchone()
    unmastered = conn.execute(
        "SELECT COUNT(*) AS c FROM mistakes WHERE user_id = ? AND mastered = 0",
        (user_id,),
    ).fetchone()["c"]

    current_score = int(user["estimated_score"]) if user else 398
    final_target = int(user["target_score"]) if user else 425
    pdca_stage = user["pdca_stage"] if user else "PLAN"

    section_scores: Dict[str, Any] = json.loads(latest["section_scores_json"]) if latest else {}
    sub_acc: Dict[str, float] = section_scores.get("subsections", {})

    # Estimate accuracy for subjective sections from latest 106.5 score
    writing_acc = min(0.95, float(section_scores.get("writing", 62.0)) / 106.5)
    translation_acc = min(0.95, float(section_scores.get("translation", 62.0)) / 106.5)

    rankings: List[Dict[str, Any]] = []
    for key, meta in SUBSECTION_WEIGHTS.items():
        if key == "writing":
            acc = writing_acc
        elif key == "translation":
            acc = translation_acc
        else:
            acc = float(sub_acc.get(key, 0.55))
        headroom = max(0.05, 0.85 - acc)
        # Expected recoverable points on 710 scale
        expected_gain = round(meta["max_pts"] * headroom * 0.45, 1)
        roi_score = round(expected_gain * (1.0 + meta["weight"]), 1)
        rankings.append(
            {
                "key": key,
                "label": meta["label"],
                "tab": meta["tab"],
                "subsection": meta["subsection"],
                "weight_pct": int(meta["weight"] * 100),
                "current_accuracy_pct": round(acc * 100, 1),
                "expected_gain_pts": expected_gain,
                "roi_score": roi_score,
                "rationale": f"{int(meta['weight'] * 100)}% exam weight × {round((1 - acc) * 100)}% error headroom → +{expected_gain} pts potential",
            }
        )

    rankings.sort(key=lambda r: r["roi_score"], reverse=True)
    top_focus = rankings[0]
    secondary_focus = rankings[1]

    milestone = compute_next_level_target(current_score, final_target)

    # Curate concrete materials from the active exam matching top focus areas
    exam_id = exam["id"] if exam else "cet6-mock-demo-001"
    exam_title = exam["title"] if exam else "CET-6 Original Mock Exam"
    selected_materials = [
        {
            "material_id": f"{exam_id}:{top_focus['subsection']}",
            "title": f"{top_focus['label']} — Targeted Set ({exam_title})",
            "tab": top_focus["tab"],
            "subsection": top_focus["subsection"],
            "target_level": f"{milestone['next_level_target']}+",
            "estimated_minutes": 15,
            "reason": f"Highest ROI focus area (+{top_focus['expected_gain_pts']} pts)",
        },
        {
            "material_id": f"{exam_id}:{secondary_focus['subsection']}",
            "title": f"{secondary_focus['label']} — Speed & Accuracy Drill",
            "tab": secondary_focus["tab"],
            "subsection": secondary_focus["subsection"],
            "target_level": f"{milestone['next_level_target']}+",
            "estimated_minutes": 15,
            "reason": f"Second highest ROI (+{secondary_focus['expected_gain_pts']} pts)",
        },
        {
            "material_id": f"{exam_id}:mistakes",
            "title": f"Mistake Book Re-Drill ({unmastered} active items)",
            "tab": "vocab",
            "subsection": "mistakes",
            "target_level": f"{milestone['next_level_target']}+",
            "estimated_minutes": 10,
            "reason": "Close the PDCA Act loop on prior errors before moving on",
        },
    ]

    pdca_steps = [
        {
            "stage": "PLAN",
            "title": "Plan",
            "summary": f"Target {milestone['next_level_target']} (+{milestone['score_gap']} pts) via {top_focus['label']}",
            "active": pdca_stage == "PLAN",
        },
        {
            "stage": "DO",
            "title": "Do",
            "summary": f"Complete curated {top_focus['label']} drill in Main Panel",
            "active": pdca_stage == "DO",
        },
        {
            "stage": "CHECK",
            "title": "Check",
            "summary": "Review Score History delta, pacing & error tags",
            "active": pdca_stage == "CHECK",
        },
        {
            "stage": "ACT",
            "title": "Act",
            "summary": "Drill down in Context Chat + 3-min micro-drill / rewrite",
            "active": pdca_stage == "ACT",
        },
    ]

    return {
        "pdca_stage": pdca_stage,
        "pdca_steps": pdca_steps,
        "milestone": milestone,
        "next_focus_area": top_focus,
        "secondary_focus_area": secondary_focus,
        "roi_rankings": rankings[:5],
        "selected_materials": selected_materials,
        "unmastered_mistakes": unmastered,
    }
