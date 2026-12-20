"""FastAPI entry point for Exam4CET6WAI Iteration 1 MVP Web App."""

from __future__ import annotations

import json
import re
import uuid
from contextlib import asynccontextmanager
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, Optional

from fastapi import Depends, FastAPI, Header, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import Response

from cet6_studio.llm_client import resolve_llm_config

from .db import ensure_user_seeded, get_conn, init_db
from .models import (
    ChatMessageRequest,
    DiagnosticSubmission,
    McqSubmission,
    MistakeRedrillRequest,
    MockExamSubmission,
    PlanGenerateRequest,
    ProfileUpdate,
    SimilarPracticeRequest,
    TaskStatusUpdate,
    TranslationGradeRequest,
    TtsRequest,
    VocabCreateRequest,
    VocabReviewRequest,
    WritingGradeRequest,
)
from .services.analytics import get_drilldown, get_score_analytics
from .services.chat_agent import get_chat_history_bundle, handle_chat_message, prune_expired_chat_messages
from .services.grading import grade_full_mock_exam, grade_mcq_submission, grade_translation, grade_writing
from .services.pdca_roi import get_area_pdca, get_roi_recommendation
from .services.planner import generate_and_save_plan, get_current_plan, toggle_plan_task
from .services.practice_pool import select_similar_practice_item
from .services.tts import infer_dialogue_cast, list_voice_presets, synthesize_audio


@asynccontextmanager
async def lifespan(_app: FastAPI):
    init_db()
    yield


app = FastAPI(
    title="Exam4CET6WAI API",
    version="0.1.0",
    description="Score-ROI PDCA CET-6 preparation backend powering Responsive Web App (Iter 1) and future Mini Program.",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/api/health")
def health() -> Dict[str, Any]:
    resolved = resolve_llm_config()
    return {
        "status": "ok",
        "service": "exam4cet6wai-api",
        "llm_provider": resolved[0] if resolved else "offline",
        "llm_model": resolved[3] if resolved else None,
    }


SESSION_ID_RE = re.compile(r"^[A-Za-z0-9_-]{4,64}$")


def get_user_id(x_session_id: Optional[str] = Header(default=None, alias="X-Session-Id")) -> str:
    """Resolve an isolated per-tester user_id from X-Session-Id (defaults to default-user)."""
    if x_session_id and SESSION_ID_RE.match(x_session_id.strip()):
        return x_session_id.strip()
    return "default-user"


def _user_conn(user_id: str):
    conn = get_conn()
    ensure_user_seeded(conn, user_id)
    return conn


# ---- Profile & Diagnostic ----

@app.get("/api/profile")
def get_profile(user_id: str = Depends(get_user_id)) -> Dict[str, Any]:
    conn = _user_conn(user_id)
    try:
        user = conn.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()
        return {
            "id": user["id"],
            "name": user["name"],
            "target_score": user["target_score"],
            "exam_date": user["exam_date"],
            "persona_version": user["persona_version"],
            "avg_daily_minutes": user["avg_daily_minutes"],
            "weekday_minutes_map": json.loads(user["weekday_minutes_json"] or "{}"),
            "estimated_score": user["estimated_score"],
            "pdca_stage": user["pdca_stage"],
            "chat_retention_days": user["chat_retention_days"] if "chat_retention_days" in user.keys() else 30,
        }
    finally:
        conn.close()


@app.put("/api/profile")
def update_profile(body: ProfileUpdate, user_id: str = Depends(get_user_id)) -> Dict[str, Any]:
    conn = _user_conn(user_id)
    try:
        user = conn.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()
        name = body.name if body.name is not None else user["name"]
        target_score = body.target_score if body.target_score is not None else user["target_score"]
        exam_date = body.exam_date if body.exam_date is not None else user["exam_date"]
        persona = body.persona_version if body.persona_version is not None else user["persona_version"]
        avg_min = body.avg_daily_minutes if body.avg_daily_minutes is not None else user["avg_daily_minutes"]
        wk_map = (
            json.dumps(body.weekday_minutes_map)
            if body.weekday_minutes_map is not None
            else user["weekday_minutes_json"]
        )
        retention_days = (
            body.chat_retention_days
            if body.chat_retention_days is not None
            else (user["chat_retention_days"] if "chat_retention_days" in user.keys() else 30)
        )
        conn.execute(
            """
            UPDATE users
            SET name = ?, target_score = ?, exam_date = ?, persona_version = ?,
                avg_daily_minutes = ?, weekday_minutes_json = ?, chat_retention_days = ?
            WHERE id = ?
            """,
            (name, target_score, exam_date, persona, avg_min, wk_map, retention_days, user_id),
        )
        if body.chat_retention_days is not None:
            prune_expired_chat_messages(conn, user_id=user_id)
        conn.commit()
        generate_and_save_plan(conn, user_id=user_id)
        return get_profile(user_id=user_id)
    finally:
        conn.close()


@app.post("/api/diagnostic/submit")
def submit_diagnostic(body: DiagnosticSubmission, user_id: str = Depends(get_user_id)) -> Dict[str, Any]:
    conn = _user_conn(user_id)
    try:
        return grade_mcq_submission(
            conn=conn,
            exam_id=body.exam_id,
            section="listening",
            subsection="diagnostic",
            answers=body.answers,
            duration_sec=body.duration_sec,
            mode="diagnostic",
            user_id=user_id,
        )
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc))
    finally:
        conn.close()


# ---- PDCA & ROI Engine ----

@app.get("/api/pdca/roi")
def pdca_roi(user_id: str = Depends(get_user_id)) -> Dict[str, Any]:
    conn = _user_conn(user_id)
    try:
        return get_roi_recommendation(conn, user_id=user_id)
    finally:
        conn.close()


@app.get("/api/pdca/area/{area}")
def pdca_area(area: str, user_id: str = Depends(get_user_id)) -> Dict[str, Any]:
    conn = _user_conn(user_id)
    try:
        return get_area_pdca(conn, area=area, user_id=user_id)
    finally:
        conn.close()


# ---- Daily Plan & Target-Date Roadmap ----

@app.get("/api/plan")
def read_plan(user_id: str = Depends(get_user_id)) -> Dict[str, Any]:
    conn = _user_conn(user_id)
    try:
        return get_current_plan(conn, user_id=user_id)
    finally:
        conn.close()


@app.post("/api/plan/generate")
def regenerate_plan(body: PlanGenerateRequest, user_id: str = Depends(get_user_id)) -> Dict[str, Any]:
    conn = _user_conn(user_id)
    try:
        return generate_and_save_plan(
            conn,
            user_id=user_id,
            target_score=body.target_score,
            exam_date=body.exam_date,
            avg_daily_minutes=body.avg_daily_minutes,
            weekday_minutes_map=body.weekday_minutes_map,
        )
    finally:
        conn.close()


@app.patch("/api/plan/tasks/{task_id}")
def patch_plan_task(task_id: str, body: TaskStatusUpdate, user_id: str = Depends(get_user_id)) -> Dict[str, Any]:
    conn = _user_conn(user_id)
    try:
        return toggle_plan_task(conn, task_id=task_id, completed=body.completed, user_id=user_id)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc))
    finally:
        conn.close()


# ---- Score History, Comparison, Analysis & Drill-Down ----

@app.get("/api/analytics/scores")
def analytics_scores(user_id: str = Depends(get_user_id)) -> Dict[str, Any]:
    conn = _user_conn(user_id)
    try:
        return get_score_analytics(conn, user_id=user_id)
    finally:
        conn.close()


@app.get("/api/analytics/drilldown")
def analytics_drilldown(
    section: Optional[str] = None,
    error_type: Optional[str] = None,
    user_id: str = Depends(get_user_id),
) -> Dict[str, Any]:
    conn = _user_conn(user_id)
    try:
        return get_drilldown(conn, user_id=user_id, section=section, error_type=error_type)
    finally:
        conn.close()


# ---- Exams & Practice ----

@app.get("/api/exams")
def list_exams() -> Dict[str, Any]:
    conn = get_conn()
    try:
        rows = conn.execute("SELECT id, title, source, quality_score, created_at FROM exams ORDER BY created_at DESC").fetchall()
        return {"exams": [dict(r) for r in rows]}
    finally:
        conn.close()


@app.get("/api/exams/{exam_id}")
def get_exam(exam_id: str) -> Dict[str, Any]:
    conn = get_conn()
    try:
        row = conn.execute("SELECT * FROM exams WHERE id = ?", (exam_id,)).fetchone()
        if not row:
            raise HTTPException(status_code=404, detail=f"Exam '{exam_id}' not found")
        return {
            "id": row["id"],
            "title": row["title"],
            "source": row["source"],
            "quality_score": row["quality_score"],
            "payload": json.loads(row["payload_json"]),
        }
    finally:
        conn.close()


@app.post("/api/practice/similar")
def similar_practice(body: SimilarPracticeRequest, user_id: str = Depends(get_user_id)) -> Dict[str, Any]:
    conn = _user_conn(user_id)
    try:
        return select_similar_practice_item(
            conn=conn,
            user_id=user_id,
            section=body.section,
            subsection=body.subsection,
            difficulty_mode=body.difficulty_mode,
            current_item_id=body.current_item_id,
            exclude_ids=body.exclude_ids,
        )
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc))
    finally:
        conn.close()


@app.post("/api/practice/submit-mcq")
def submit_mcq(body: McqSubmission, user_id: str = Depends(get_user_id)) -> Dict[str, Any]:
    conn = _user_conn(user_id)
    try:
        return grade_mcq_submission(
            conn=conn,
            exam_id=body.exam_id,
            section=body.section,
            subsection=body.subsection,
            answers=body.answers,
            duration_sec=body.duration_sec,
            user_id=user_id,
        )
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc))
    finally:
        conn.close()


@app.post("/api/practice/grade-writing")
def api_grade_writing(body: WritingGradeRequest, user_id: str = Depends(get_user_id)) -> Dict[str, Any]:
    conn = _user_conn(user_id)
    try:
        return grade_writing(
            conn=conn,
            exam_id=body.exam_id,
            prompt=body.prompt,
            essay_text=body.essay_text,
            target_band=body.target_band,
            user_id=user_id,
        )
    finally:
        conn.close()


@app.post("/api/mock/submit")
def submit_full_mock(body: MockExamSubmission, user_id: str = Depends(get_user_id)) -> Dict[str, Any]:
    conn = _user_conn(user_id)
    try:
        return grade_full_mock_exam(
            conn=conn,
            exam_id=body.exam_id,
            mcq_answers=body.mcq_answers,
            essay_text=body.essay_text,
            translation_text=body.translation_text,
            duration_sec=body.duration_sec,
            mode=body.mode,
            user_id=user_id,
        )
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc))
    finally:
        conn.close()


@app.post("/api/practice/grade-translation")
def api_grade_translation(body: TranslationGradeRequest, user_id: str = Depends(get_user_id)) -> Dict[str, Any]:
    conn = _user_conn(user_id)
    try:
        return grade_translation(
            conn=conn,
            exam_id=body.exam_id,
            source_chinese=body.source_chinese,
            translation_text=body.translation_text,
            reference_english=body.reference_english,
            target_band=body.target_band,
            user_id=user_id,
        )
    finally:
        conn.close()


# ---- Mistakes & Context-Linked SRS Vocab ----

@app.get("/api/mistakes")
def list_mistakes(mastered: Optional[bool] = None, user_id: str = Depends(get_user_id)) -> Dict[str, Any]:
    conn = _user_conn(user_id)
    try:
        q = "SELECT * FROM mistakes WHERE user_id = ?"
        params: list[Any] = [user_id]
        if mastered is not None:
            q += " AND mastered = ?"
            params.append(1 if mastered else 0)
        q += " ORDER BY mastered ASC, created_at DESC"
        rows = conn.execute(q, params).fetchall()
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
        return {"mistakes": items}
    finally:
        conn.close()


@app.post("/api/mistakes/{mistake_id}/redrill")
def redrill_mistake(
    mistake_id: str,
    body: MistakeRedrillRequest,
    user_id: str = Depends(get_user_id),
) -> Dict[str, Any]:
    conn = _user_conn(user_id)
    try:
        row = conn.execute("SELECT * FROM mistakes WHERE id = ? AND user_id = ?", (mistake_id, user_id)).fetchone()
        if not row:
            raise HTTPException(status_code=404, detail="Mistake not found")
        is_correct = body.selected_answer.strip().upper() == str(row["correct_answer"]).upper()
        consec = (int(row["consecutive_correct"]) + 1) if is_correct else 0
        mastered = 1 if consec >= 2 else 0
        conn.execute(
            "UPDATE mistakes SET consecutive_correct = ?, mastered = ? WHERE id = ? AND user_id = ?",
            (consec, mastered, mistake_id, user_id),
        )
        conn.commit()
        return {
            "id": mistake_id,
            "is_correct": is_correct,
            "correct_answer": row["correct_answer"],
            "explanation": row["explanation"],
            "consecutive_correct": consec,
            "mastered": bool(mastered),
        }
    finally:
        conn.close()


@app.get("/api/vocab")
def list_vocab(user_id: str = Depends(get_user_id)) -> Dict[str, Any]:
    conn = _user_conn(user_id)
    try:
        rows = conn.execute(
            "SELECT * FROM vocab_cards WHERE user_id = ? ORDER BY next_review_at ASC",
            (user_id,),
        ).fetchall()
        cards = [
            {
                "id": r["id"],
                "word": r["word"],
                "meaning": r["meaning"],
                "source_sentence": r["source_sentence"],
                "section": r["section"],
                "question_number": r["question_number"],
                "audio_ref": json.loads(r["audio_ref_json"] or "{}"),
                "interval_days": r["interval_days"],
                "ease_factor": r["ease_factor"],
                "next_review_at": r["next_review_at"],
                "reviews_count": r["reviews_count"],
            }
            for r in rows
        ]
        return {"cards": cards}
    finally:
        conn.close()


@app.post("/api/vocab")
def create_vocab(body: VocabCreateRequest, user_id: str = Depends(get_user_id)) -> Dict[str, Any]:
    conn = _user_conn(user_id)
    try:
        card_id = f"vc-{uuid.uuid4().hex[:8]}"
        now_iso = datetime.now(timezone.utc).isoformat()
        conn.execute(
            """
            INSERT INTO vocab_cards (
                id, user_id, word, meaning, source_sentence, section,
                question_number, audio_ref_json, interval_days, ease_factor,
                next_review_at, reviews_count, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, 1.0, 2.5, ?, 0, ?)
            """,
            (
                card_id,
                user_id,
                body.word.strip(),
                body.meaning.strip() or "Saved from CET-6 context",
                body.source_sentence.strip(),
                body.section,
                body.question_number,
                json.dumps(body.audio_ref),
                now_iso,
                now_iso,
            ),
        )
        conn.commit()
        return {"id": card_id, "word": body.word.strip(), "status": "saved"}
    finally:
        conn.close()


@app.post("/api/vocab/{card_id}/review")
def review_vocab(
    card_id: str,
    body: VocabReviewRequest,
    user_id: str = Depends(get_user_id),
) -> Dict[str, Any]:
    conn = _user_conn(user_id)
    try:
        row = conn.execute("SELECT * FROM vocab_cards WHERE id = ? AND user_id = ?", (card_id, user_id)).fetchone()
        if not row:
            raise HTTPException(status_code=404, detail="Vocab card not found")
        interval = float(row["interval_days"])
        ease = float(row["ease_factor"])
        if body.rating == "again":
            interval = 0.5
            ease = max(1.3, ease - 0.2)
        elif body.rating == "hard":
            interval = max(1.0, interval * 1.2)
            ease = max(1.3, ease - 0.05)
        elif body.rating == "good":
            interval = max(1.0, interval * ease)
        else:  # easy
            interval = max(2.0, interval * ease * 1.3)
            ease = min(3.0, ease + 0.1)

        next_review = (datetime.now(timezone.utc) + timedelta(days=interval)).isoformat()
        conn.execute(
            """
            UPDATE vocab_cards
            SET interval_days = ?, ease_factor = ?, next_review_at = ?, reviews_count = reviews_count + 1
            WHERE id = ? AND user_id = ?
            """,
            (round(interval, 2), round(ease, 2), next_review, card_id, user_id),
        )
        conn.commit()
        return {
            "id": card_id,
            "interval_days": round(interval, 2),
            "ease_factor": round(ease, 2),
            "next_review_at": next_review,
        }
    finally:
        conn.close()


# ---- Context-Aware Chat & Audio ----

@app.get("/api/chat/history")
def chat_history(
    active_tab: Optional[str] = None,
    recent_chats: int = 2,
    user_id: str = Depends(get_user_id),
) -> Dict[str, Any]:
    conn = _user_conn(user_id)
    try:
        return get_chat_history_bundle(
            conn,
            user_id=user_id,
            active_tab=active_tab,
            recent_chats=recent_chats,
        )
    finally:
        conn.close()


@app.post("/api/chat/message")
def chat_message(body: ChatMessageRequest, user_id: str = Depends(get_user_id)) -> Dict[str, Any]:
    conn = _user_conn(user_id)
    try:
        return handle_chat_message(
            conn=conn,
            message=body.message,
            context=body.context,
            voice_mode=body.voice_mode,
            user_id=user_id,
        )
    finally:
        conn.close()


@app.delete("/api/chat/history")
def clear_chat_history(
    active_tab: Optional[str] = None,
    user_id: str = Depends(get_user_id),
) -> Dict[str, str]:
    conn = _user_conn(user_id)
    try:
        if active_tab:
            conn.execute(
                "DELETE FROM chat_messages WHERE user_id = ? AND json_extract(context_json, '$.active_tab') = ?",
                (user_id, active_tab),
            )
        else:
            conn.execute("DELETE FROM chat_messages WHERE user_id = ?", (user_id,))
        conn.commit()
        return {"status": "cleared"}
    finally:
        conn.close()


@app.get("/api/audio/voices")
def audio_voices() -> Dict[str, Any]:
    return {"voices": list_voice_presets()}


@app.post("/api/audio/tts")
def audio_tts(body: TtsRequest) -> Response:
    result = synthesize_audio(
        body.text,
        base_wpm=body.base_wpm,
        voice_preset=body.voice_preset,
        dialogue_mode=body.dialogue_mode,
        speaker_voices=body.speaker_voices,
    )
    if not result:
        raise HTTPException(
            status_code=501,
            detail="Server TTS binary is unavailable; use browser speechSynthesis fallback.",
        )
    audio_bytes, media_type = result
    cast = infer_dialogue_cast(body.text, overrides=body.speaker_voices) if body.dialogue_mode else {}
    headers = {"Cache-Control": "public, max-age=3600"}
    if cast:
        headers["X-Dialogue-Cast"] = json.dumps(cast)
    return Response(
        content=audio_bytes,
        media_type=media_type,
        headers=headers,
    )
