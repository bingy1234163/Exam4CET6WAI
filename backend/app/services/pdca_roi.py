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

SUBSECTION_METHODOLOGIES: Dict[str, Dict[str, Any]] = {
    "listening.lectures": {
        "title": "Contrast Signpost Capture + Q# Evidence Looping",
        "steps": [
            "Preview all question stems and underline nouns/verbs before pressing Play.",
            "Track discourse signposts (however, actually, crucially, in contrast) — CET-6 answers cluster immediately after them.",
            "After submitting, open Review Audio in Chat and loop each missed Q# Evidence line until you hear the exact paraphrase.",
        ],
        "exam_rule": "Never freeze on one missed word — follow the speaker's structure and lock in signpost sentences.",
    },
    "listening.long_conversations": {
        "title": "Speaker-Role Tracking & Opinion Shift Catch",
        "steps": [
            "Identify each speaker's role (e.g., professor vs. student) in the first two turns.",
            "Listen for agreement/disagreement shifts ('That's true, but...', 'Actually I'd rather...').",
            "Shadow 2–3 missed turns at 1.0x using the multi-voice transcript replay.",
        ],
        "exam_rule": "Match the question's subject ('What does the woman suggest?') strictly to that speaker's turns.",
    },
    "listening.passages": {
        "title": "Opening-Thesis + Cause/Effect Note-Taking",
        "steps": [
            "Catch the topic in the first two sentences — Passage Q1 usually tests the opening thesis.",
            "Jot 1-word anchors for cause/effect ('because', 'led to', 'resulted in') and numbers.",
            "Eliminate options that recycle exact audio words with twisted logic.",
        ],
        "exam_rule": "Correct CET-6 passage options almost always paraphrase rather than repeat verbatim phrases.",
    },
    "reading_c_careful": {
        "title": "Stem-Keyword Locate + Evidence-Sentence Verification",
        "steps": [
            "Read the question stem first (questions follow paragraph order in CET-6).",
            "Locate the exact 1–2 evidence sentences in the passage and highlight them to verify inference.",
            "Reject extreme/over-generalized distractors (always, completely, solely) unless explicitly stated.",
        ],
        "exam_rule": "Budget 9–10 minutes per Careful Reading passage; every answer must map to a verifiable sentence.",
    },
    "reading_b_matching": {
        "title": "High-Distinctiveness Keyword Scanning",
        "steps": [
            "Read all 10 statements first and circle unique anchors (names, dates, capitalized terms, rare nouns).",
            "Scan paragraphs A–J once, matching statements to synonym paraphrases rather than reading word-by-word.",
            "Leave ambiguous statements for a quick second pass once 6–7 paragraphs are matched.",
        ],
        "exam_rule": "Finish Paragraph Matching in 12–15 minutes — speed comes from synonym scanning, not full translation.",
    },
    "reading_a_banked_cloze": {
        "title": "Part-of-Speech Tagging Before Meaning",
        "steps": [
            "Classify all 15 word-bank choices by part of speech (n. / v. / adj. / adv.) in 60 seconds.",
            "Check each blank's grammatical slot first to cut 15 choices down to 2–3 candidates.",
            "Verify collocation and context tone (positive/negative) before finalizing.",
        ],
        "exam_rule": "Cap Banked Cloze at 7–8 minutes (5% weight) so Careful Reading never runs short of time.",
    },
    "writing": {
        "title": "3-Paragraph 180-Word Frame + Inline Diff Rewriting",
        "steps": [
            "Spend 3 minutes outlining: Intro (clear thesis, 35w) → Body (2 concrete reasons + transitions, 110w) → Conclusion (35w).",
            "Target 160–200 words with varied sentence openers (Although..., Not only..., Consequently...).",
            "After AI grading, copy 2 improved sentences from the rubric diff and rewrite your weakest paragraph.",
        ],
        "exam_rule": "Stay cleanly inside 150–200 words with zero off-topic drift — clarity beats risky rare words.",
    },
    "translation": {
        "title": "Clause-Split Core-Verb Method + Collocation Upgrade",
        "steps": [
            "Split long Chinese sentences into core Subject + Verb + Object clauses before translating.",
            "Use participial/non-finite phrases ('featuring...', 'driven by...') to link modifier clauses smoothly.",
            "Save missed CET-6 culture/policy collocations from the rubric diff directly into your SRS Wordbook.",
        ],
        "exam_rule": "Never omit a Chinese clause — complete accurate coverage secures Band 3–4 immediately.",
    },
}

AREA_META: Dict[str, Dict[str, Any]] = {
    "listening": {
        "label": "Listening",
        "weight_pct": 35,
        "max_score": 248.5,
        "keys": ["listening.lectures", "listening.long_conversations", "listening.passages"],
    },
    "reading": {
        "label": "Reading",
        "weight_pct": 35,
        "max_score": 248.5,
        "keys": ["reading_c_careful", "reading_b_matching", "reading_a_banked_cloze"],
    },
    "writing": {
        "label": "Writing & Translation",
        "weight_pct": 30,
        "max_score": 213.0,
        "keys": ["writing", "translation"],
    },
}


def compute_section_targets(target_total: int) -> Dict[str, float]:
    """Allocate a 710-scale target score proportionally across the 4 official CET-6 sections."""
    ratio = min(0.95, max(0.45, target_total / 710.0))
    return {
        "listening": round(CET6_SECTION_MAX["listening"] * ratio, 1),
        "reading": round(CET6_SECTION_MAX["reading"] * ratio, 1),
        "writing": round(CET6_SECTION_MAX["writing"] * ratio, 1),
        "translation": round(CET6_SECTION_MAX["translation"] * ratio, 1),
    }

MILESTONE_LADDER = [380, 425, 460, 500, 550, 600, 650, 700]


def compute_next_level_target(current_score: int, final_target: int) -> Dict[str, Any]:
    """Decompose final goal into an achievable staged next-level target.

    Always steps upward above current_score (even when current_score has already
    surpassed final_target) so high scorers advance to the next milestone tier.
    """
    goal_reached = current_score >= final_target
    effective_final = final_target
    if goal_reached:
        next_target = min(710, current_score + 25)
        for m in MILESTONE_LADDER:
            if m > current_score:
                next_target = m
                break
        effective_final = max(final_target, next_target)
    else:
        next_target = final_target
        for m in MILESTONE_LADDER:
            if m > current_score and m <= final_target:
                next_target = m
                break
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
        "final_target": effective_final,
        "original_goal": final_target,
        "goal_reached": goal_reached,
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

    current_score = (
        int(latest["total_score_710"])
        if latest and latest["total_score_710"] is not None
        else (int(user["estimated_score"]) if user else 398)
    )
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
                "methodology": SUBSECTION_METHODOLOGIES.get(key, {}),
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
        "all_rankings": rankings,
        "selected_materials": selected_materials,
        "unmastered_mistakes": unmastered,
        "section_targets": compute_section_targets(milestone["next_level_target"]),
    }


def get_area_pdca(conn: sqlite3.Connection, area: str, user_id: str = "default-user") -> Dict[str, Any]:
    """Function-area level (micro) PDCA summary sharing the same ROI/methodology engine."""
    normalized = area if area in AREA_META else "listening"
    meta = AREA_META[normalized]
    macro = get_roi_recommendation(conn, user_id)
    milestone = macro["milestone"]
    section_targets = macro["section_targets"]

    attempts = conn.execute(
        "SELECT section_scores_json FROM attempts WHERE user_id = ? ORDER BY created_at DESC LIMIT 2",
        (user_id,),
    ).fetchall()
    latest_scores = json.loads(attempts[0]["section_scores_json"]) if attempts else {}
    prev_scores = json.loads(attempts[1]["section_scores_json"]) if len(attempts) > 1 else latest_scores

    if normalized == "writing":
        current_score = round(
            float(latest_scores.get("writing", 62.0)) + float(latest_scores.get("translation", 62.0)), 1
        )
        previous_score = round(
            float(prev_scores.get("writing", 62.0)) + float(prev_scores.get("translation", 62.0)), 1
        )
        target_score = round(section_targets["writing"] + section_targets["translation"], 1)
        mistake_count = conn.execute(
            "SELECT COUNT(*) AS c FROM mistakes WHERE user_id = ? AND mastered = 0 AND section IN ('writing', 'translation')",
            (user_id,),
        ).fetchone()["c"]
    else:
        current_score = round(float(latest_scores.get(normalized, 128.0)), 1)
        previous_score = round(float(prev_scores.get(normalized, 128.0)), 1)
        target_score = section_targets[normalized]
        mistake_count = conn.execute(
            "SELECT COUNT(*) AS c FROM mistakes WHERE user_id = ? AND mastered = 0 AND section = ?",
            (user_id, normalized),
        ).fetchone()["c"]

    delta = round(current_score - previous_score, 1)
    area_rankings = [r for r in macro["all_rankings"] if r["key"] in meta["keys"]]
    area_rankings.sort(key=lambda r: r["roi_score"], reverse=True)
    priority_sub = area_rankings[0] if area_rankings else macro["next_focus_area"]
    target_acc_pct = round(min(92.0, max(65.0, (milestone["next_level_target"] / 710.0) * 100.0 + 5.0)), 1)

    if normalized == "listening":
        act_text = "Submit drill → open Review Audio in Chat → loop each missed Q# Evidence line"
    elif normalized == "reading":
        act_text = "Highlight missed evidence sentences → Ask Chat → save key words to SRS"
    else:
        act_text = "Submit draft → apply 2 inline rubric diffs → save reusable 550-band phrases"

    pdca_steps = [
        {
            "stage": "PLAN",
            "title": "Plan",
            "summary": f"Reach {target_score}/{meta['max_score']} (+{max(0.0, round(target_score - current_score, 1))} pts) · Focus {priority_sub['label']}",
        },
        {
            "stage": "DO",
            "title": "Do",
            "summary": f"Apply '{priority_sub['methodology'].get('title', 'Targeted Drill')}' on {priority_sub['label']}",
        },
        {
            "stage": "CHECK",
            "title": "Check",
            "summary": f"Current {current_score} ({'+' if delta >= 0 else ''}{delta} vs. prev) · {priority_sub['current_accuracy_pct']}% vs. {target_acc_pct}% target",
        },
        {
            "stage": "ACT",
            "title": "Act",
            "summary": act_text if mistake_count == 0 else f"{act_text} ({mistake_count} active mistake{'s' if mistake_count != 1 else ''})",
        },
    ]

    return {
        "area": normalized,
        "label": meta["label"],
        "weight_pct": meta["weight_pct"],
        "current_score": current_score,
        "previous_score": previous_score,
        "delta_vs_previous": delta,
        "target_score": target_score,
        "max_score": meta["max_score"],
        "gap_to_target": max(0.0, round(target_score - current_score, 1)),
        "target_accuracy_pct": target_acc_pct,
        "milestone": milestone,
        "priority_subsection": priority_sub,
        "subsections": area_rankings,
        "unmastered_mistakes": mistake_count,
        "pdca_steps": pdca_steps,
    }
