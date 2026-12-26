"""Admin Console Exam Generation, Quality Assessment & Context-Aware AI Chat service."""

from __future__ import annotations

import json
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

from cet6_studio.generator import generate_exam_llm, generate_exam_offline
from cet6_studio.llm_client import chat_completion, is_llm_configured, resolve_llm_config
from cet6_studio.metrics import DIMENSION_WEIGHTS, assess_exam, load_baseline
from cet6_studio.skill_enhancer import (
    _extract_version,
    enhance_skill_from_assessments,
    generate_skill_from_baseline,
)

REPO_ROOT = Path(__file__).resolve().parents[3]
SKILL_PATH = REPO_ROOT / "skills" / "cet6-exam-generator" / "SKILL.md"
BASELINE_PATH = REPO_ROOT / "data" / "baseline_metrics.json"
NORMALIZED_DIR = REPO_ROOT / "data" / "normalized"


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _load_skill_text() -> tuple[str, str]:
    if not SKILL_PATH.exists():
        generate_skill_from_baseline(load_baseline(BASELINE_PATH), SKILL_PATH)
    text = SKILL_PATH.read_text(encoding="utf-8")
    return text, _extract_version(text)


def _assess_payload(payload: Dict[str, Any]) -> Dict[str, Any]:
    baseline = load_baseline(BASELINE_PATH)
    norm_dir = NORMALIZED_DIR if NORMALIZED_DIR.exists() else None
    return assess_exam(payload, baseline=baseline, normalized_corpus_dir=norm_dir)


def _exam_attempt_stats(conn: sqlite3.Connection) -> Dict[str, Dict[str, Any]]:
    rows = conn.execute(
        """
        SELECT exam_id,
               COUNT(*) AS attempts_count,
               ROUND(AVG(total_score_710), 1) AS avg_score_710,
               MAX(created_at) AS last_attempt_at
        FROM attempts
        GROUP BY exam_id
        """
    ).fetchall()
    return {
        r["exam_id"]: {
            "attempts_count": int(r["attempts_count"] or 0),
            "avg_score_710": float(r["avg_score_710"] or 0.0),
            "last_attempt_at": r["last_attempt_at"] or "",
        }
        for r in rows
    }


def _summarize_sections(payload: Dict[str, Any]) -> Dict[str, Any]:
    sections = payload.get("sections") or {}
    writing = sections.get("writing") or {}
    listening = sections.get("listening") or {}
    ra = sections.get("reading_a_banked_cloze") or {}
    rb = sections.get("reading_b_matching") or {}
    rc = sections.get("reading_c_careful") or {}
    tr = sections.get("translation") or {}
    return {
        "writing_topic": str(writing.get("prompt") or "")[:140],
        "listening_counts": {
            "long_conversations": len(listening.get("long_conversations") or []),
            "passages": len(listening.get("passages") or []),
            "lectures": len(listening.get("lectures") or []),
        },
        "reading_a_blanks": len(ra.get("answers") or {}),
        "reading_b_title": str(rb.get("title") or "")[:100],
        "reading_c_titles": [
            str(p.get("title") or f"Passage {i + 1}")[:80]
            for i, p in enumerate(rc.get("passages") or [])
            if isinstance(p, dict)
        ],
        "translation_snippet": str(tr.get("source_zh") or "")[:100],
    }


def list_admin_exams(conn: sqlite3.Connection) -> Dict[str, Any]:
    rows = conn.execute(
        "SELECT id, title, source, quality_score, payload_json, created_at FROM exams ORDER BY created_at DESC"
    ).fetchall()
    stats_map = _exam_attempt_stats(conn)
    _, skill_version = _load_skill_text()
    resolved_llm = resolve_llm_config()
    llm_model = (
        resolved_llm[3]
        if isinstance(resolved_llm, tuple) and len(resolved_llm) >= 4 and resolved_llm[3]
        else (resolved_llm.get("model") if isinstance(resolved_llm, dict) else None)
    ) or "offline"

    exams_out: List[Dict[str, Any]] = []
    passed_count = 0
    total_quality = 0.0
    total_attempts = 0

    for row in rows:
        try:
            payload = json.loads(row["payload_json"])
        except Exception:
            payload = {}
        report = _assess_payload(payload)
        overall = float(report.get("overall_score", row["quality_score"] or 0.0))
        if abs(overall - float(row["quality_score"] or 0.0)) >= 0.05:
            conn.execute("UPDATE exams SET quality_score = ? WHERE id = ?", (overall, row["id"]))
        passed = bool(report.get("passed"))
        if passed:
            passed_count += 1
        total_quality += overall

        st = stats_map.get(row["id"], {"attempts_count": 0, "avg_score_710": 0.0, "last_attempt_at": ""})
        total_attempts += st["attempts_count"]

        dims = report.get("dimensions") or {}
        dim_scores = {k: round(float(dims.get(k, {}).get("score", 0.0)), 1) for k in DIMENSION_WEIGHTS}

        exams_out.append(
            {
                "id": row["id"],
                "title": row["title"],
                "source": row["source"],
                "created_at": row["created_at"],
                "quality_score": overall,
                "grade": report.get("grade", "B"),
                "passed": passed,
                "dimension_scores": dim_scores,
                "recommendations_count": len(report.get("recommendations") or []),
                "error_count": int(dims.get("structural_compliance", {}).get("error_count", 0)),
                "warning_count": int(dims.get("structural_compliance", {}).get("warning_count", 0)),
                "attempts_count": st["attempts_count"],
                "avg_score_710": st["avg_score_710"],
                "last_attempt_at": st["last_attempt_at"],
            }
        )

    conn.commit()
    avg_quality = round(total_quality / len(exams_out), 1) if exams_out else 0.0
    return {
        "exams": exams_out,
        "summary": {
            "total_exams": len(exams_out),
            "passed_gates_count": passed_count,
            "avg_quality_score": avg_quality,
            "total_attempts": total_attempts,
            "skill_version": skill_version,
            "llm_configured": is_llm_configured(),
            "llm_model": llm_model,
        },
    }


def get_admin_exam_detail(conn: sqlite3.Connection, exam_id: str) -> Dict[str, Any]:
    row = conn.execute(
        "SELECT id, title, source, quality_score, payload_json, created_at FROM exams WHERE id = ?",
        (exam_id,),
    ).fetchone()
    if not row:
        raise ValueError(f"Exam '{exam_id}' not found")
    payload = json.loads(row["payload_json"])
    assessment = _assess_payload(payload)
    overall = float(assessment.get("overall_score", 0.0))
    conn.execute("UPDATE exams SET quality_score = ? WHERE id = ?", (overall, exam_id))
    conn.commit()

    sec_rows = conn.execute(
        """
        SELECT section, COUNT(*) AS attempts, ROUND(AVG(total_score_710), 1) AS avg_score_710
        FROM attempts
        WHERE exam_id = ?
        GROUP BY section
        ORDER BY attempts DESC
        """,
        (exam_id,),
    ).fetchall()

    return {
        "id": row["id"],
        "title": row["title"],
        "source": row["source"],
        "created_at": row["created_at"],
        "quality_score": overall,
        "assessment": assessment,
        "section_summary": _summarize_sections(payload),
        "usage_by_section": [dict(r) for r in sec_rows],
    }


def generate_and_save_exam(
    conn: sqlite3.Connection,
    topic: str = "Digital Transformation & Sustainable Urban Living",
    mode: str = "auto",
    title: str = "",
) -> Dict[str, Any]:
    """Generate a new CET-6 exam (LLM or offline), assess its 5D quality, and persist to SQLite."""
    clean_topic = (topic or "Digital Transformation & Sustainable Urban Living").strip()[:200]
    mode_norm = (mode or "auto").strip().lower()
    if mode_norm not in ("auto", "llm", "offline"):
        raise ValueError("mode must be 'auto', 'llm', or 'offline'")

    skill_text, skill_version = _load_skill_text()
    ts_slug = datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S")
    fallback_note = ""
    used_mode = "offline"

    if mode_norm in ("auto", "llm") and is_llm_configured():
        try:
            exam = generate_exam_llm(
                skill_text=skill_text,
                topic=clean_topic,
                exam_id=f"cet6-gen-llm-{ts_slug}",
            )
            used_mode = "llm"
        except Exception as exc:
            if mode_norm == "llm":
                raise ValueError(f"LLM generation failed: {exc}") from exc
            fallback_note = f"LLM generation fell back to calibrated offline engine ({exc})."
            exam = generate_exam_offline(
                topic=clean_topic,
                exam_id=f"cet6-gen-offline-{ts_slug}",
                skill_version=skill_version,
            )
            used_mode = "offline"
    else:
        if mode_norm == "llm" and not is_llm_configured():
            fallback_note = "LLM API key not configured; used calibrated offline generator."
        exam = generate_exam_offline(
            topic=clean_topic,
            exam_id=f"cet6-gen-offline-{ts_slug}",
            skill_version=skill_version,
        )
        used_mode = "offline"

    exam_id = str(exam.get("id") or f"cet6-gen-{ts_slug}")
    if title.strip():
        exam["title"] = title.strip()[:160]
    elif not exam.get("title"):
        exam["title"] = f"CET-6 Mock · {clean_topic[:60]}"
    else:
        # Include topic hint so generated exams are distinguishable in the catalog
        if clean_topic[:24].lower() not in str(exam["title"]).lower():
            exam["title"] = f"{exam['title']} ({clean_topic[:48]})"

    # Guarantee unique ID if generated twice in the same second
    existing = conn.execute("SELECT 1 FROM exams WHERE id = ?", (exam_id,)).fetchone()
    if existing:
        exam_id = f"{exam_id}-{datetime.now(timezone.utc).microsecond // 1000:03d}"
        exam["id"] = exam_id

    assessment = _assess_payload(exam)
    overall = float(assessment.get("overall_score", 0.0))
    source = f"generated_{used_mode}"
    now = _now_iso()

    conn.execute(
        """
        INSERT INTO exams (id, title, source, quality_score, payload_json, created_at)
        VALUES (?, ?, ?, ?, ?, ?)
        """,
        (exam_id, str(exam["title"]), source, overall, json.dumps(exam, ensure_ascii=False), now),
    )
    conn.commit()

    return {
        "exam": {
            "id": exam_id,
            "title": str(exam["title"]),
            "source": source,
            "quality_score": overall,
            "grade": assessment.get("grade", "B"),
            "passed": bool(assessment.get("passed")),
            "created_at": now,
        },
        "used_mode": used_mode,
        "fallback_note": fallback_note,
        "assessment": assessment,
    }


def enhance_skill_for_exams(
    conn: sqlite3.Connection,
    exam_ids: Optional[List[str]] = None,
    use_llm: bool = False,
) -> Dict[str, Any]:
    if exam_ids:
        placeholders = ",".join("?" for _ in exam_ids)
        rows = conn.execute(
            f"SELECT payload_json FROM exams WHERE id IN ({placeholders})",
            tuple(exam_ids),
        ).fetchall()
    else:
        rows = conn.execute("SELECT payload_json FROM exams").fetchall()

    if not rows:
        raise ValueError("No exams found to analyze for SKILL.md enhancement")

    reports = [_assess_payload(json.loads(r["payload_json"])) for r in rows]
    return enhance_skill_from_assessments(reports, SKILL_PATH, use_llm=use_llm)


def delete_admin_exam(conn: sqlite3.Connection, exam_id: str) -> Dict[str, Any]:
    total = conn.execute("SELECT COUNT(*) AS c FROM exams").fetchone()["c"]
    if total <= 1:
        raise ValueError("Cannot delete the last remaining exam in the catalog")
    row = conn.execute("SELECT id FROM exams WHERE id = ?", (exam_id,)).fetchone()
    if not row:
        raise ValueError(f"Exam '{exam_id}' not found")
    conn.execute("DELETE FROM exams WHERE id = ?", (exam_id,))
    conn.commit()
    return {"deleted": True, "exam_id": exam_id}


def _build_rule_based_chat_reply(
    message: str,
    catalog: Dict[str, Any],
    detail: Optional[Dict[str, Any]],
) -> tuple[str, List[Dict[str, Any]]]:
    summary = catalog["summary"]
    exams = catalog["exams"]
    suggested_actions: List[Dict[str, Any]] = []

    lines: List[str] = []
    if detail:
        a = detail["assessment"]
        dims = a.get("dimensions") or {}
        recs = a.get("recommendations") or []
        lines.append(
            f"**Exam Status — `{detail['title']}` (`{detail['id']}`):** "
            f"**{a['overall_score']}/100 (Grade {a['grade']})** · "
            f"{'All 6 quality gates PASSED' if a['passed'] else 'Some quality gates NEED ATTENTION'}."
        )
        lines.append("")
        lines.append("**5-Dimension Quality Breakdown:**")
        for k, weight in DIMENSION_WEIGHTS.items():
            sc = dims.get(k, {}).get("score", 0.0)
            label = k.replace("_", " ").title()
            lines.append(f"- **{label}** ({int(weight * 100)}%): `{sc}/100`")

        if recs:
            lines.append("")
            lines.append("**Top Improvement Recommendations:**")
            for rec in recs[:5]:
                lines.append(
                    f"- `[{rec.get('severity', 'medium').upper()}]` **{rec.get('dimension')}**: {rec.get('message')}"
                )
            suggested_actions.append(
                {
                    "type": "enhance_skill",
                    "label": "Auto-Enhance SKILL.md from These Diagnostics",
                    "exam_id": detail["id"],
                }
            )
        else:
            lines.append("")
            lines.append(
                "No failing quality rules detected on this exam. You can still diversify topics or generate a fresh LLM exam for students."
            )
        suggested_actions.append(
            {
                "type": "generate_exam",
                "label": "Generate Improved Exam on AI & Climate Policy",
                "topic": "Artificial Intelligence Governance & Climate Resilience",
            }
        )
    else:
        lines.append(
            f"**Exam Catalog Status:** **{summary['total_exams']}** total exams · "
            f"**{summary['passed_gates_count']}/{summary['total_exams']}** pass all 6 CET-6 quality gates · "
            f"Avg Quality **{summary['avg_quality_score']}/100** · "
            f"`SKILL.md` v{summary['skill_version']} · **{summary['total_attempts']}** student attempts."
        )
        if exams:
            weakest = min(exams, key=lambda x: x["quality_score"])
            strongest = max(exams, key=lambda x: x["quality_score"])
            lines.append("")
            lines.append(
                f"- **Strongest:** `{strongest['title']}` (**{strongest['quality_score']}/100**, Grade {strongest['grade']})"
            )
            lines.append(
                f"- **Needs Most Attention:** `{weakest['title']}` (**{weakest['quality_score']}/100**, {weakest['recommendations_count']} recommendations)"
            )
            if weakest["recommendations_count"] > 0:
                suggested_actions.append(
                    {
                        "type": "enhance_skill",
                        "label": f"Enhance SKILL.md from {weakest['id']}",
                        "exam_id": weakest["id"],
                    }
                )
        suggested_actions.append(
            {
                "type": "generate_exam",
                "label": "Generate New CET-6 Exam (Bioethics & Public Health)",
                "topic": "Biotechnology Ethics & Global Public Health",
            }
        )

    if any(w in message.lower() for w in ("improve", "fix", "better", "upgrade", "提升", "优化", "改进")):
        lines.append("")
        lines.append(
            "**Next Steps to Improve:** 1) Click **Enhance SKILL.md** to lock failing rules into the generator prompt; "
            "2) Generate a new exam with a targeted CET-6 theme; 3) Verify all 6 quality gates pass before students take it."
        )

    return "\n".join(lines), suggested_actions


def admin_exam_ai_chat(
    conn: sqlite3.Connection,
    message: str,
    exam_id: Optional[str] = None,
    history: Optional[List[Dict[str, str]]] = None,
) -> Dict[str, Any]:
    """Context-aware Admin AI Chat to discuss exam status, explain metrics, and recommend improvements."""
    catalog = list_admin_exams(conn)
    detail: Optional[Dict[str, Any]] = None
    if exam_id:
        try:
            detail = get_admin_exam_detail(conn, exam_id)
        except ValueError:
            detail = None

    _, rule_actions = _build_rule_based_chat_reply(message, catalog, detail)

    if is_llm_configured():
        context_blob: Dict[str, Any] = {
            "catalog_summary": catalog["summary"],
            "catalog_exams": [
                {
                    "id": e["id"],
                    "title": e["title"],
                    "source": e["source"],
                    "quality_score": e["quality_score"],
                    "grade": e["grade"],
                    "passed": e["passed"],
                    "dimension_scores": e["dimension_scores"],
                    "recommendations_count": e["recommendations_count"],
                    "attempts_count": e["attempts_count"],
                    "avg_score_710": e["avg_score_710"],
                }
                for e in catalog["exams"][:20]
            ],
        }
        if detail:
            context_blob["selected_exam"] = {
                "id": detail["id"],
                "title": detail["title"],
                "source": detail["source"],
                "overall_score": detail["assessment"]["overall_score"],
                "grade": detail["assessment"]["grade"],
                "passed": detail["assessment"]["passed"],
                "quality_gates": detail["assessment"]["quality_gates"],
                "dimensions": detail["assessment"]["dimensions"],
                "recommendations": detail["assessment"]["recommendations"],
                "section_summary": detail["section_summary"],
                "usage_by_section": detail["usage_by_section"],
            }

        system_prompt = (
            "You are the Exam4CET6WAI Admin Exam Generation & Quality Advisor. "
            "You help administrators inspect CET-6 mock exam status, explain the 5-dimension quality assessment "
            "(Structural Compliance 25%, Length & Pacing 20%, Lexical & Readability 20%, "
            "Distractor & Answer Quality 20%, Originality & Authenticity 15%), diagnose weaknesses, "
            "and propose concrete improvements to SKILL.md or new exam topics. "
            "Be concise, data-grounded, and reply in the same language as the admin (English or Chinese). "
            "Always cite actual scores, gate results, and recommendations from the live JSON context below.\n\n"
            f"LIVE_EXAM_STUDIO_CONTEXT:\n{json.dumps(context_blob, ensure_ascii=False)}"
        )

        msgs: List[Dict[str, str]] = [{"role": "system", "content": system_prompt}]
        for turn in (history or [])[-8:]:
            role = turn.get("role")
            content = str(turn.get("content") or "").strip()
            if role in ("user", "assistant") and content:
                msgs.append({"role": role, "content": content[:2000]})
        msgs.append({"role": "user", "content": message.strip()[:2000]})

        try:
            reply = chat_completion(messages=msgs, temperature=0.4).strip()
            if reply:
                return {
                    "reply": reply,
                    "source": "llm",
                    "exam_id": detail["id"] if detail else None,
                    "suggested_actions": rule_actions,
                }
        except Exception:
            pass

    fallback_reply, fallback_actions = _build_rule_based_chat_reply(message, catalog, detail)
    return {
        "reply": fallback_reply,
        "source": "rule_based",
        "exam_id": detail["id"] if detail else None,
        "suggested_actions": fallback_actions,
    }
