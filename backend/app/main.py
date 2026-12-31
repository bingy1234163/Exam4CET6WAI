"""FastAPI entry point for Exam4CET6WAI Iteration 1 MVP Web App."""

from __future__ import annotations

import base64
import json
import re
import sqlite3
import uuid
from contextlib import asynccontextmanager
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, Optional

from fastapi import Depends, FastAPI, Header, HTTPException, Query, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import RedirectResponse, Response

from cet6_studio.llm_client import resolve_llm_config

from .db import ensure_user_seeded, get_conn, init_db
from .models import (
    AccountProfileUpdate,
    AdminAppConfigUpdateRequest,
    AdminExamChatRequest,
    AdminExamEnhanceSkillRequest,
    AdminExamGenerateRequest,
    AdminIssueReportUpdateRequest,
    AdminRolePermissionsUpdateRequest,
    AdminSqlQueryRequest,
    AdminUserPlanRequest,
    AdminUserUpdateRequest,
    AnswerSettingsUpdateRequest,
    ChangePasswordRequest,
    ChatMessageRequest,
    DeleteAccountRequest,
    DiagnosticSubmission,
    FlashcardCsvImportRequest,
    FlashcardFunPackRequest,
    IssueReportCreateRequest,
    LoginRequest,
    McqSubmission,
    MistakeRedrillRequest,
    MistakeResolveRequest,
    MockExamSubmission,
    NotificationSettingsUpdateRequest,
    NotificationTestRequest,
    OAuthSandboxCompleteRequest,
    PaymentOrderCreateRequest,
    PaymentWebhookRequest,
    PlanGenerateRequest,
    ProfileUpdate,
    RegisterRequest,
    SaveAnswersRequest,
    SimilarPracticeRequest,
    TaskStatusUpdate,
    TranslationGradeRequest,
    TtsRequest,
    VocabCreateRequest,
    VocabReviewRequest,
    WritingGradeRequest,
    CustomExamGenerateRequest,
    SelfScoreCreateRequest,
    MpRoomCreateRequest,
    MpRoomJoinRequest,
    MpRoomAnswerRequest,
    MpChallengeCreateRequest,
    MpChallengeSubmitRequest,
    MpSquadCreateRequest,
    MpSquadJoinRequest,
    SocietyListingCreateRequest,
    SocietyAcquireRequest,
    SocietyChatPostRequest,
    SocietyPostCreateRequest,
    WordbookLoadRequest,
    FlashcardFileImportRequest,
)
from .services.admin_console import (
    ALL_PERMISSIONS,
    admin_set_user_plan,
    get_admin_analytics_overview,
    get_app_config,
    get_effective_role_permissions,
    reset_role_permissions,
    run_readonly_analytics_query,
    update_app_config,
    update_role_permissions,
)
from .services.admin_exam_studio import generate_and_save_exam
from .services.analytics import get_attempt_detail, get_drilldown, get_score_analytics, list_mock_history
from .services.error_replay import (
    list_error_replay,
    resolve_error_replay,
    submit_error_replay,
)
from .services.answer_store import (
    delete_user_answers,
    get_answer_settings,
    load_user_answers,
    save_user_answers,
    update_answer_settings,
)
from .services.auth import (
    ROLE_PERMISSIONS,
    admin_update_user,
    change_user_password,
    complete_oauth_login,
    delete_user_account,
    list_oauth_providers,
    list_registered_users,
    login_local_user,
    register_local_user,
    resolve_session_user,
    revoke_session_token,
    role_has_permission,
    serialize_auth_user,
    start_oauth_flow,
    unlink_oauth_provider,
    update_account_profile,
)
from .services.chat_agent import get_chat_history_bundle, handle_chat_message, prune_expired_chat_messages
from .services.flashcard_engine import (
    create_flashcard,
    get_flashcard_stats,
    import_csv_cards,
    list_decks,
    list_flashcards,
    review_flashcard,
    seed_cet6_wordbook,
)
from .services.wordbooks import (
    get_wordbook_by_id,
    get_wordbook_words,
    import_flashcard_file,
    list_wordbooks,
    load_wordbook,
)
from .services.fun_vocab_pack import generate_fun_word_pack
from .services.log_viewer import (
    create_issue_from_log_entry,
    export_logs_jsonl,
    get_auto_monitor_status,
    record_exception,
    record_log_entry,
    search_logs,
    set_auto_monitor_enabled,
)
from .services.issue_tracker import (
    create_issue_report,
    dispatch_alert,
    get_notification_settings,
    list_issue_reports,
    update_issue_report,
    update_notification_settings,
)
from .services.grading import grade_full_mock_exam, grade_mcq_submission, grade_translation, grade_writing
from .services.payments import (
    PAYMENT_PLANS,
    complete_sandbox_order,
    create_payment_order,
    get_ai_coach_quota,
    get_payment_order,
    get_payment_providers_status,
    get_user_entitlement,
    list_payment_orders,
    mark_order_paid,
    record_ai_coach_usage,
    refund_payment_order,
    verify_webhook_signature,
)
from .services.pdca_roi import get_area_pdca, get_roi_recommendation
from .services.planner import generate_and_save_plan, get_current_plan, toggle_plan_task
from .services.scoring import delete_self_score, get_scoring_overview, save_self_score
from .services.multiplayer import (
    create_async_challenge,
    create_room,
    create_squad,
    get_async_challenge,
    get_leaderboard_and_squads,
    get_room_state,
    join_room,
    join_squad,
    list_open_rooms,
    start_room,
    submit_async_challenge,
    submit_room_answer,
)
from .services.society import (
    acquire_listing,
    create_listing,
    create_plaza_post,
    get_wallet_summary,
    like_plaza_post,
    list_chat_messages,
    list_marketplace,
    list_plaza_posts,
    post_chat_message,
)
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


@app.middleware("http")
async def structured_log_middleware(request: Request, call_next):
    import time as _time

    start = _time.perf_counter()
    path = request.url.path
    method = request.method
    try:
        response = await call_next(request)
        duration_ms = (_time.perf_counter() - start) * 1000.0
        if not path.startswith("/api/admin/logs"):
            status = response.status_code
            lvl = "ERROR" if status >= 500 else ("WARN" if status >= 400 else "INFO")
            record_log_entry(
                level=lvl,
                service="backend",
                message=f"{method} {path} -> {status}",
                method=method,
                path=path,
                status_code=status,
                duration_ms=duration_ms,
            )
        return response
    except Exception as exc:
        duration_ms = (_time.perf_counter() - start) * 1000.0
        record_exception(method=method, path=path, exc=exc, duration_ms=duration_ms)
        raise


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


def _extract_bearer(authorization: Optional[str]) -> Optional[str]:
    if authorization and authorization.lower().startswith("bearer "):
        return authorization[7:].strip() or None
    return None


def get_auth_context(
    authorization: Optional[str] = Header(default=None, alias="Authorization"),
    x_session_id: Optional[str] = Header(default=None, alias="X-Session-Id"),
) -> Dict[str, Any]:
    """Resolve authenticated Bearer session first; fall back to anonymous guest X-Session-Id."""
    token = _extract_bearer(authorization)
    if token:
        conn = get_conn()
        try:
            resolved = resolve_session_user(conn, token)
            if resolved:
                return resolved
        finally:
            conn.close()
    guest_id = (
        x_session_id.strip()
        if x_session_id and SESSION_ID_RE.match(x_session_id.strip())
        else "default-user"
    )
    return {
        "user_id": guest_id,
        "role": "guest",
        "is_guest": True,
        "authenticated": False,
    }


def get_user_id(auth: Dict[str, Any] = Depends(get_auth_context)) -> str:
    return auth["user_id"]


def require_permission(permission: str):
    def _checker(auth: Dict[str, Any] = Depends(get_auth_context)) -> Dict[str, Any]:
        if not auth["authenticated"]:
            raise HTTPException(status_code=401, detail="Authentication required.")
        conn = get_conn()
        try:
            matrix = get_effective_role_permissions(conn)
            role_perms = matrix.get(auth["role"], [])
        finally:
            conn.close()
        if permission not in role_perms and not role_has_permission(auth["role"], permission):
            raise HTTPException(
                status_code=403,
                detail=f"Permission denied: requires '{permission}' (role: '{auth['role']}').",
            )
        return auth

    return _checker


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
            "default_wordbook": (user["default_wordbook"] if "default_wordbook" in user.keys() and user["default_wordbook"] else "cet6_core"),
            "show_chinese": bool(user["show_chinese"]) if "show_chinese" in user.keys() and user["show_chinese"] is not None else True,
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
        default_wordbook = (
            body.default_wordbook.strip()
            if body.default_wordbook is not None and body.default_wordbook.strip()
            else (user["default_wordbook"] if "default_wordbook" in user.keys() and user["default_wordbook"] else "cet6_core")
        )
        show_chinese = (
            (1 if body.show_chinese else 0)
            if body.show_chinese is not None
            else (int(user["show_chinese"]) if "show_chinese" in user.keys() and user["show_chinese"] is not None else 1)
        )
        conn.execute(
            """
            UPDATE users
            SET name = ?, target_score = ?, exam_date = ?, persona_version = ?,
                avg_daily_minutes = ?, weekday_minutes_json = ?, chat_retention_days = ?, default_wordbook = ?, show_chinese = ?
            WHERE id = ?
            """,
            (name, target_score, exam_date, persona, avg_min, wk_map, retention_days, default_wordbook, show_chinese, user_id),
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


@app.get("/api/analytics/attempts/{attempt_id}")
def analytics_attempt_detail(
    attempt_id: str,
    user_id: str = Depends(get_user_id),
) -> Dict[str, Any]:
    conn = _user_conn(user_id)
    try:
        return get_attempt_detail(conn, attempt_id=attempt_id, user_id=user_id)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc))
    finally:
        conn.close()


@app.get("/api/mock/history")
def mock_history(user_id: str = Depends(get_user_id)) -> Dict[str, Any]:
    conn = _user_conn(user_id)
    try:
        return {"attempts": list_mock_history(conn, user_id=user_id)}
    finally:
        conn.close()


@app.get("/api/scoring/overview")
def scoring_overview(user_id: str = Depends(get_user_id)) -> Dict[str, Any]:
    conn = get_conn()
    try:
        return get_scoring_overview(conn, user_id)
    finally:
        conn.close()


@app.post("/api/scoring/self-score")
def scoring_save_self_score(
    body: SelfScoreCreateRequest,
    user_id: str = Depends(get_user_id),
) -> Dict[str, Any]:
    conn = get_conn()
    try:
        saved = save_self_score(
            conn=conn,
            user_id=user_id,
            label=body.label,
            listening_a=body.listening_a,
            listening_b=body.listening_b,
            listening_c=body.listening_c,
            reading_a=body.reading_a,
            reading_b=body.reading_b,
            reading_c=body.reading_c,
            writing_raw=body.writing_raw,
            translation_raw=body.translation_raw,
            note=body.note,
        )
        return {"self_score": saved, "overview": get_scoring_overview(conn, user_id)}
    finally:
        conn.close()


@app.delete("/api/scoring/self-score/{score_id}")
def scoring_delete_self_score(
    score_id: str,
    user_id: str = Depends(get_user_id),
) -> Dict[str, Any]:
    conn = get_conn()
    try:
        deleted = delete_self_score(conn, user_id, score_id)
        if not deleted:
            raise HTTPException(status_code=404, detail="Self-score entry not found")
        return {"deleted": True, "overview": get_scoring_overview(conn, user_id)}
    finally:
        conn.close()


# ---- Multiplayer Arena (Rooms, Speed Duels, Async Challenges, Squads & Leaderboard) ----

@app.get("/api/multiplayer/rooms")
def mp_list_rooms() -> Dict[str, Any]:
    conn = get_conn()
    try:
        return {"rooms": list_open_rooms(conn)}
    finally:
        conn.close()


@app.post("/api/multiplayer/rooms")
def mp_create_room(
    body: MpRoomCreateRequest,
    user_id: str = Depends(get_user_id),
) -> Dict[str, Any]:
    conn = get_conn()
    try:
        return create_room(
            conn=conn,
            user_id=user_id,
            display_name=body.display_name,
            mode=body.mode,
            topic=body.topic,
            include_bot=body.include_bot,
            wordbook_id=body.wordbook_id,
        )
    finally:
        conn.close()


@app.get("/api/multiplayer/rooms/{code}")
def mp_get_room(
    code: str,
    user_id: str = Depends(get_user_id),
) -> Dict[str, Any]:
    conn = get_conn()
    try:
        return get_room_state(conn, code, user_id)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    finally:
        conn.close()


@app.post("/api/multiplayer/rooms/{code}/join")
def mp_join_room(
    code: str,
    body: MpRoomJoinRequest,
    user_id: str = Depends(get_user_id),
) -> Dict[str, Any]:
    conn = get_conn()
    try:
        return join_room(conn, code, user_id, body.display_name)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    finally:
        conn.close()


@app.post("/api/multiplayer/rooms/{code}/start")
def mp_start_room(
    code: str,
    user_id: str = Depends(get_user_id),
) -> Dict[str, Any]:
    conn = get_conn()
    try:
        return start_room(conn, code, user_id)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    finally:
        conn.close()


@app.post("/api/multiplayer/rooms/{code}/answer")
def mp_answer_room(
    code: str,
    body: MpRoomAnswerRequest,
    user_id: str = Depends(get_user_id),
) -> Dict[str, Any]:
    conn = get_conn()
    try:
        return submit_room_answer(
            conn=conn,
            code=code,
            user_id=user_id,
            question_index=body.question_index,
            choice=body.choice,
            elapsed_ms=body.elapsed_ms,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    finally:
        conn.close()


@app.post("/api/multiplayer/challenges")
def mp_create_challenge(
    body: MpChallengeCreateRequest,
    user_id: str = Depends(get_user_id),
) -> Dict[str, Any]:
    conn = get_conn()
    try:
        return create_async_challenge(
            conn=conn,
            user_id=user_id,
            display_name=body.display_name,
            mode=body.mode,
            topic=body.topic,
            wordbook_id=body.wordbook_id,
        )
    finally:
        conn.close()


@app.get("/api/multiplayer/challenges/{code}")
def mp_get_challenge(code: str) -> Dict[str, Any]:
    conn = get_conn()
    try:
        return get_async_challenge(conn, code)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    finally:
        conn.close()


@app.post("/api/multiplayer/challenges/{code}/submit")
def mp_submit_challenge(
    code: str,
    body: MpChallengeSubmitRequest,
    user_id: str = Depends(get_user_id),
) -> Dict[str, Any]:
    conn = get_conn()
    try:
        return submit_async_challenge(
            conn=conn,
            code=code,
            user_id=user_id,
            display_name=body.display_name,
            answers=body.answers,
            duration_sec=body.duration_sec,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    finally:
        conn.close()


@app.get("/api/multiplayer/leaderboard")
def mp_leaderboard(user_id: str = Depends(get_user_id)) -> Dict[str, Any]:
    conn = get_conn()
    try:
        return get_leaderboard_and_squads(conn, user_id)
    finally:
        conn.close()


@app.post("/api/multiplayer/squads")
def mp_create_squad(
    body: MpSquadCreateRequest,
    user_id: str = Depends(get_user_id),
) -> Dict[str, Any]:
    conn = get_conn()
    try:
        return create_squad(
            conn=conn,
            user_id=user_id,
            display_name=body.display_name,
            name=body.name,
            weekly_goal_points=body.weekly_goal_points,
        )
    finally:
        conn.close()


@app.post("/api/multiplayer/squads/{code}/join")
def mp_join_squad(
    code: str,
    body: MpSquadJoinRequest,
    user_id: str = Depends(get_user_id),
) -> Dict[str, Any]:
    conn = get_conn()
    try:
        return join_squad(conn, code, user_id, body.display_name)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    finally:
        conn.close()


# ---- WAI Society & Ecosystem (Wallet, Marketplace, Multi-Channel Chat, Plaza Feed) ----

@app.get("/api/society/wallet")
def society_wallet(user_id: str = Depends(get_user_id)) -> Dict[str, Any]:
    conn = get_conn()
    try:
        return get_wallet_summary(conn, user_id)
    finally:
        conn.close()


@app.get("/api/society/listings")
def society_listings(
    category: str = "all",
    trade_mode: str = "all",
    q: str = "",
) -> Dict[str, Any]:
    conn = get_conn()
    try:
        return {"listings": list_marketplace(conn, category=category, trade_mode=trade_mode, q=q)}
    finally:
        conn.close()


@app.post("/api/society/listings")
def society_create_listing(
    body: SocietyListingCreateRequest,
    user_id: str = Depends(get_user_id),
) -> Dict[str, Any]:
    conn = get_conn()
    try:
        item = create_listing(
            conn=conn,
            user_id=user_id,
            seller_name=body.seller_name,
            app_scope=body.app_scope,
            category=body.category,
            trade_mode=body.trade_mode,
            title=body.title,
            description=body.description,
            price_coins=body.price_coins,
            price_cash=body.price_cash,
            cash_currency=body.cash_currency,
            exchange_want=body.exchange_want,
            payload_note=body.payload_note,
        )
        return {"listing": item, "listings": list_marketplace(conn)}
    finally:
        conn.close()


@app.post("/api/society/listings/{listing_id}/acquire")
def society_acquire_listing(
    listing_id: str,
    body: SocietyAcquireRequest,
    user_id: str = Depends(get_user_id),
) -> Dict[str, Any]:
    conn = get_conn()
    try:
        return acquire_listing(
            conn=conn,
            user_id=user_id,
            buyer_name=body.buyer_name,
            listing_id=listing_id,
            exchange_offer=body.exchange_offer,
            payment_method=body.payment_method,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    finally:
        conn.close()


@app.get("/api/society/chat")
def society_chat_list(channel: str = "plaza") -> Dict[str, Any]:
    conn = get_conn()
    try:
        return list_chat_messages(conn, channel=channel)
    finally:
        conn.close()


@app.post("/api/society/chat")
def society_chat_post(
    body: SocietyChatPostRequest,
    user_id: str = Depends(get_user_id),
) -> Dict[str, Any]:
    conn = get_conn()
    try:
        return post_chat_message(
            conn=conn,
            channel=body.channel,
            user_id=user_id,
            display_name=body.display_name,
            content=body.content,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    finally:
        conn.close()


@app.get("/api/society/posts")
def society_posts_list() -> Dict[str, Any]:
    conn = get_conn()
    try:
        return {"posts": list_plaza_posts(conn)}
    finally:
        conn.close()


@app.post("/api/society/posts")
def society_posts_create(
    body: SocietyPostCreateRequest,
    user_id: str = Depends(get_user_id),
) -> Dict[str, Any]:
    conn = get_conn()
    try:
        return {
            "posts": create_plaza_post(
                conn=conn,
                user_id=user_id,
                display_name=body.display_name,
                tag=body.tag,
                title=body.title,
                body=body.body,
            )
        }
    finally:
        conn.close()


@app.post("/api/society/posts/{post_id}/like")
def society_posts_like(post_id: str) -> Dict[str, Any]:
    conn = get_conn()
    try:
        return {"posts": like_plaza_post(conn, post_id)}
    finally:
        conn.close()


# ---- Exams & Practice ----

@app.get("/api/exams")
def list_exams() -> Dict[str, Any]:
    conn = get_conn()
    try:
        rows = conn.execute("SELECT id, title, source, quality_score, created_at FROM exams ORDER BY created_at DESC").fetchall()
        exams = []
        for r in rows:
            d = dict(r)
            src = str(d.get("source") or "")
            d["category"] = "custom" if (src.startswith("user_custom") or src.startswith("generated_")) else "oob"
            exams.append(d)
        return {"exams": exams}
    finally:
        conn.close()


@app.post("/api/exams/generate-custom")
def generate_custom_exam(
    body: CustomExamGenerateRequest,
    user_id: str = Depends(get_user_id),
) -> Dict[str, Any]:
    _ = user_id
    conn = get_conn()
    try:
        focus_note = f" | Focus: {body.focus_section}" if body.focus_section != "full" else ""
        diff_note = f" | Difficulty: {body.difficulty}" if body.difficulty != "standard" else ""
        wb = get_wordbook_by_id(body.wordbook_id) if body.wordbook_id else None
        wb_note = ""
        if wb:
            sample_words = [str(w.get("word") or "") for w in wb["items"][:8] if w.get("word")]
            wb_note = f" | Wordbook: {wb['name']} ({', '.join(sample_words)})"
        combined_topic = f"{body.prompt.strip()}{focus_note}{diff_note}{wb_note}"[:240]
        res = generate_and_save_exam(
            conn,
            topic=combined_topic,
            mode=body.mode,
            title=body.title,
        )
        exam_id = res["exam"]["id"]
        used_mode = res.get("used_mode", "offline")
        custom_source = f"user_custom_{used_mode}"
        conn.execute("UPDATE exams SET source = ? WHERE id = ?", (custom_source, exam_id))
        conn.commit()
        res["exam"]["source"] = custom_source
        res["exam"]["category"] = "custom"
        res["user_request"] = {
            "prompt": body.prompt.strip(),
            "focus_section": body.focus_section,
            "difficulty": body.difficulty,
            "wordbook_id": wb["id"] if wb else None,
            "wordbook_name": wb["name"] if wb else None,
        }
        return res
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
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


@app.get("/api/error-replay")
def get_error_replay(
    section: Optional[str] = None,
    subsection: Optional[str] = None,
    order: str = "desc",
    range_days: int = 30,
    date_from: Optional[str] = None,
    date_to: Optional[str] = None,
    include_scheduled: bool = False,
    include_resolved: bool = False,
    user_id: str = Depends(get_user_id),
) -> Dict[str, Any]:
    conn = _user_conn(user_id)
    try:
        return list_error_replay(
            conn,
            user_id,
            section=section,
            subsection=subsection,
            order=order,
            range_days=range_days,
            date_from=date_from,
            date_to=date_to,
            include_scheduled=include_scheduled,
            include_resolved=include_resolved,
        )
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
        res = submit_error_replay(conn, user_id, mistake_id, body.selected_answer)
        if not res:
            raise HTTPException(status_code=404, detail="Mistake not found")
        return res
    finally:
        conn.close()


@app.post("/api/mistakes/{mistake_id}/resolve")
def resolve_mistake(
    mistake_id: str,
    body: MistakeResolveRequest,
    user_id: str = Depends(get_user_id),
) -> Dict[str, Any]:
    conn = _user_conn(user_id)
    try:
        res = resolve_error_replay(conn, user_id, mistake_id, resolved=body.resolved)
        if not res:
            raise HTTPException(status_code=404, detail="Mistake not found")
        return res
    finally:
        conn.close()


@app.get("/api/vocab")
def list_vocab(user_id: str = Depends(get_user_id)) -> Dict[str, Any]:
    conn = _user_conn(user_id)
    try:
        return {"cards": list_flashcards(conn, user_id)}
    finally:
        conn.close()


@app.post("/api/vocab")
def create_vocab(body: VocabCreateRequest, user_id: str = Depends(get_user_id)) -> Dict[str, Any]:
    conn = _user_conn(user_id)
    try:
        card = create_flashcard(
            conn,
            user_id=user_id,
            word=body.word,
            meaning=body.meaning,
            source_sentence=body.source_sentence,
            section=body.section,
            question_number=body.question_number,
            audio_ref=body.audio_ref,
            deck_id=body.deck_id,
            phonetic=body.phonetic,
            pos=body.pos,
            meaning_en=body.meaning_en,
            collocations=body.collocations,
            roots_affixes=body.roots_affixes,
            confusable_words=body.confusable_words,
            mnemonic=body.mnemonic,
        )
        return {"id": card["id"], "word": card["word"], "status": "saved", "card": card}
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
        updated = review_flashcard(conn, user_id, card_id, body.rating)
        if not updated:
            raise HTTPException(status_code=404, detail="Vocab card not found")
        return {
            "id": card_id,
            "interval_days": updated["interval_days"],
            "ease_factor": updated["ease_factor"],
            "next_review_at": updated["next_review_at"],
            "card": updated,
        }
    finally:
        conn.close()


# ---- WordRememberWAI FSRS Flashcards ----

@app.get("/api/flashcards/decks")
def flashcards_decks(user_id: str = Depends(get_user_id)) -> Dict[str, Any]:
    conn = _user_conn(user_id)
    try:
        return {"decks": list_decks(conn, user_id)}
    finally:
        conn.close()


@app.get("/api/flashcards/cards")
def flashcards_list(
    deck_id: str = "all",
    filter_mode: str = "all",
    user_id: str = Depends(get_user_id),
) -> Dict[str, Any]:
    conn = _user_conn(user_id)
    try:
        return {"cards": list_flashcards(conn, user_id, deck_id=deck_id, filter_mode=filter_mode)}
    finally:
        conn.close()


@app.post("/api/flashcards/cards")
def flashcards_create(
    body: VocabCreateRequest,
    user_id: str = Depends(get_user_id),
) -> Dict[str, Any]:
    conn = _user_conn(user_id)
    try:
        card = create_flashcard(
            conn,
            user_id=user_id,
            word=body.word,
            meaning=body.meaning,
            source_sentence=body.source_sentence,
            section=body.section,
            question_number=body.question_number,
            audio_ref=body.audio_ref,
            deck_id=body.deck_id or "custom",
            phonetic=body.phonetic,
            pos=body.pos,
            meaning_en=body.meaning_en,
            collocations=body.collocations,
            roots_affixes=body.roots_affixes,
            confusable_words=body.confusable_words,
            mnemonic=body.mnemonic,
        )
        return {"card": card}
    finally:
        conn.close()


@app.delete("/api/flashcards/cards/{card_id}")
def flashcards_delete(
    card_id: str,
    user_id: str = Depends(get_user_id),
) -> Dict[str, Any]:
    conn = _user_conn(user_id)
    try:
        cur = conn.execute("DELETE FROM vocab_cards WHERE id = ? AND user_id = ?", (card_id, user_id))
        conn.commit()
        if cur.rowcount == 0:
            raise HTTPException(status_code=404, detail="Flashcard not found")
        return {"deleted": True, "id": card_id}
    finally:
        conn.close()


@app.post("/api/flashcards/cards/{card_id}/review")
def flashcards_review(
    card_id: str,
    body: VocabReviewRequest,
    user_id: str = Depends(get_user_id),
) -> Dict[str, Any]:
    conn = _user_conn(user_id)
    try:
        updated = review_flashcard(conn, user_id, card_id, body.rating)
        if not updated:
            raise HTTPException(status_code=404, detail="Flashcard not found")
        return {"card": updated}
    finally:
        conn.close()


@app.post("/api/flashcards/seed-cet6")
def flashcards_seed_cet6(user_id: str = Depends(get_user_id)) -> Dict[str, Any]:
    conn = _user_conn(user_id)
    try:
        res = seed_cet6_wordbook(conn, user_id)
        return {**res, "decks": list_decks(conn, user_id)}
    finally:
        conn.close()


@app.post("/api/flashcards/import-csv")
def flashcards_import_csv(
    body: FlashcardCsvImportRequest,
    user_id: str = Depends(get_user_id),
) -> Dict[str, Any]:
    conn = _user_conn(user_id)
    try:
        res = import_csv_cards(conn, user_id, body.csv_text, deck_id=body.deck_id)
        return {**res, "decks": list_decks(conn, user_id)}
    finally:
        conn.close()


@app.get("/api/flashcards/wordbooks")
def flashcards_wordbooks(user_id: str = Depends(get_user_id)) -> Dict[str, Any]:
    conn = _user_conn(user_id)
    try:
        return {"wordbooks": list_wordbooks(conn, user_id)}
    finally:
        conn.close()


@app.get("/api/flashcards/wordbooks/{book_id}/words")
def flashcards_wordbook_words(
    book_id: str,
    limit: int = Query(default=0, ge=0, le=2000),
    user_id: str = Depends(get_user_id),
) -> Dict[str, Any]:
    _ = user_id
    try:
        return get_wordbook_words(book_id=book_id, limit=limit)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@app.post("/api/flashcards/wordbooks/{book_id}/load")
def flashcards_wordbook_load(
    book_id: str,
    body: WordbookLoadRequest,
    user_id: str = Depends(get_user_id),
) -> Dict[str, Any]:
    conn = _user_conn(user_id)
    try:
        res = load_wordbook(conn, user_id, book_id=book_id, batch_size=body.batch_size)
        return {
            **res,
            "decks": list_decks(conn, user_id),
            "wordbooks": list_wordbooks(conn, user_id),
        }
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    finally:
        conn.close()


@app.post("/api/flashcards/import-file")
def flashcards_import_file(
    body: FlashcardFileImportRequest,
    user_id: str = Depends(get_user_id),
) -> Dict[str, Any]:
    conn = _user_conn(user_id)
    try:
        try:
            raw_bytes = base64.b64decode(body.content_base64, validate=False)
        except Exception as exc:
            raise ValueError("Invalid base64 file payload") from exc
        if len(raw_bytes) > 15 * 1024 * 1024:
            raise ValueError("File exceeds 15MB import limit")
        res = import_flashcard_file(
            conn,
            user_id=user_id,
            filename=body.filename,
            raw_bytes=raw_bytes,
            deck_id=body.deck_id,
        )
        return {
            **res,
            "decks": list_decks(conn, user_id),
            "wordbooks": list_wordbooks(conn, user_id),
        }
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    finally:
        conn.close()


@app.get("/api/flashcards/stats")
def flashcards_stats(user_id: str = Depends(get_user_id)) -> Dict[str, Any]:
    conn = _user_conn(user_id)
    try:
        return get_flashcard_stats(conn, user_id)
    finally:
        conn.close()


@app.post("/api/flashcards/fun-pack")
def flashcards_fun_pack(
    body: FlashcardFunPackRequest,
    user_id: str = Depends(get_user_id),
) -> Dict[str, Any]:
    _ = user_id
    return generate_fun_word_pack(body.topic, count=body.count)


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


@app.get("/api/chat/quota")
def chat_quota(user_id: str = Depends(get_user_id)) -> Dict[str, Any]:
    conn = _user_conn(user_id)
    try:
        return get_ai_coach_quota(conn, user_id)
    finally:
        conn.close()


@app.post("/api/chat/message")
def chat_message(body: ChatMessageRequest, user_id: str = Depends(get_user_id)) -> Dict[str, Any]:
    conn = _user_conn(user_id)
    try:
        quota = get_ai_coach_quota(conn, user_id)
        if quota["exceeded"]:
            raise HTTPException(
                status_code=402,
                detail="Daily 15-minute Free AI Coach limit reached. Upgrade to Pro in Billing for unlimited AI Coach.",
            )
        result = handle_chat_message(
            conn=conn,
            message=body.message,
            context=body.context,
            voice_mode=body.voice_mode,
            user_id=user_id,
        )
        updated_quota = record_ai_coach_usage(conn, user_id)
        result["quota"] = updated_quota
        return result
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


# ---- Auth, 3rd-Party OAuth (WeChat/Google/GitHub), Account & RBAC ----


@app.get("/api/auth/providers")
def auth_providers() -> Dict[str, Any]:
    return {"providers": list_oauth_providers(), "roles": ROLE_PERMISSIONS}


@app.get("/api/auth/me")
def auth_me(auth: Dict[str, Any] = Depends(get_auth_context)) -> Dict[str, Any]:
    conn = _user_conn(auth["user_id"])
    try:
        return {"user": serialize_auth_user(conn, auth["user_id"], authenticated=auth["authenticated"])}
    finally:
        conn.close()


@app.post("/api/auth/register")
def auth_register(
    body: RegisterRequest,
    x_session_id: Optional[str] = Header(default=None, alias="X-Session-Id"),
) -> Dict[str, Any]:
    guest_id = x_session_id.strip() if x_session_id and SESSION_ID_RE.match(x_session_id.strip()) else None
    conn = get_conn()
    try:
        return register_local_user(
            conn,
            username=body.username,
            password=body.password,
            display_name=body.display_name,
            email=body.email,
            guest_user_id=guest_id,
            claim_guest_data=body.claim_guest_data,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    finally:
        conn.close()


@app.post("/api/auth/login")
def auth_login(body: LoginRequest) -> Dict[str, Any]:
    conn = get_conn()
    try:
        return login_local_user(conn, identifier=body.identifier, password=body.password)
    except ValueError as exc:
        raise HTTPException(status_code=401, detail=str(exc))
    except PermissionError as exc:
        raise HTTPException(status_code=403, detail=str(exc))
    finally:
        conn.close()


@app.post("/api/auth/logout")
def auth_logout(
    authorization: Optional[str] = Header(default=None, alias="Authorization"),
) -> Dict[str, Any]:
    token = _extract_bearer(authorization)
    if token:
        conn = get_conn()
        try:
            revoke_session_token(conn, token)
        finally:
            conn.close()
    return {"status": "logged_out"}


@app.patch("/api/auth/profile")
def auth_update_profile(
    body: AccountProfileUpdate,
    auth: Dict[str, Any] = Depends(require_permission("account:manage")),
) -> Dict[str, Any]:
    conn = _user_conn(auth["user_id"])
    try:
        user = update_account_profile(
            conn,
            user_id=auth["user_id"],
            name=body.name,
            email=body.email,
            target_score=body.target_score,
            exam_date=body.exam_date,
            avg_daily_minutes=body.avg_daily_minutes,
            chat_retention_days=body.chat_retention_days,
        )
        return {"user": user}
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    finally:
        conn.close()


@app.post("/api/auth/change-password")
def auth_change_password(
    body: ChangePasswordRequest,
    auth: Dict[str, Any] = Depends(require_permission("account:manage")),
) -> Dict[str, Any]:
    conn = _user_conn(auth["user_id"])
    try:
        change_user_password(conn, auth["user_id"], body.current_password, body.new_password)
        return {"status": "password_updated"}
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    finally:
        conn.close()


@app.delete("/api/auth/account")
def auth_delete_account(
    body: DeleteAccountRequest,
    auth: Dict[str, Any] = Depends(require_permission("account:manage")),
) -> Dict[str, Any]:
    conn = _user_conn(auth["user_id"])
    try:
        delete_user_account(conn, auth["user_id"], password=body.password)
        return {"status": "account_deleted"}
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    finally:
        conn.close()


@app.get("/api/auth/oauth/{provider}/start")
def auth_oauth_start(
    provider: str,
    request: Request,
    mode: str = "login",
    redirect_origin: str = "",
    auth: Dict[str, Any] = Depends(get_auth_context),
    x_session_id: Optional[str] = Header(default=None, alias="X-Session-Id"),
) -> Dict[str, Any]:
    if mode == "link":
        if not auth["authenticated"] or not role_has_permission(auth["role"], "oauth:link"):
            raise HTTPException(status_code=403, detail="Sign in to link a 3rd-party provider.")
    guest_id = (
        x_session_id.strip()
        if (not auth["authenticated"]) and x_session_id and SESSION_ID_RE.match(x_session_id.strip())
        else ""
    )
    base_url = str(request.base_url).rstrip("/")
    conn = get_conn()
    try:
        return start_oauth_flow(
            conn,
            provider=provider,
            callback_base_url=base_url,
            mode="link" if mode == "link" else "login",
            guest_user_id=guest_id,
            link_user_id=auth["user_id"] if mode == "link" else "",
            redirect_origin=redirect_origin,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    finally:
        conn.close()


@app.get("/api/auth/oauth/{provider}/callback")
def auth_oauth_callback(
    provider: str,
    request: Request,
    code: str,
    state: str,
):
    callback_url = f"{str(request.base_url).rstrip('/')}/api/auth/oauth/{provider}/callback"
    conn = get_conn()
    try:
        res = complete_oauth_login(conn, provider=provider, state=state, code=code, callback_url=callback_url)
        origin = (res.get("redirect_origin") or "/").rstrip("/")
        if res["mode"] == "link":
            return RedirectResponse(url=f"{origin or '/'}/?oauth_linked={provider}")
        return RedirectResponse(url=f"{origin or '/'}/#oauth_token={res['token']}&provider={provider}")
    except (ValueError, PermissionError) as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    finally:
        conn.close()


@app.post("/api/auth/oauth/{provider}/sandbox-complete")
def auth_oauth_sandbox_complete(
    provider: str,
    body: OAuthSandboxCompleteRequest,
) -> Dict[str, Any]:
    conn = get_conn()
    try:
        return complete_oauth_login(
            conn,
            provider=provider,
            state=body.state,
            sandbox_profile={
                "display_name": body.display_name,
                "provider_user_id": body.provider_user_id,
            },
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    except PermissionError as exc:
        raise HTTPException(status_code=403, detail=str(exc))
    finally:
        conn.close()


@app.delete("/api/auth/oauth/{provider}/unlink")
def auth_oauth_unlink(
    provider: str,
    auth: Dict[str, Any] = Depends(require_permission("oauth:link")),
) -> Dict[str, Any]:
    conn = _user_conn(auth["user_id"])
    try:
        user = unlink_oauth_provider(conn, auth["user_id"], provider)
        return {"user": user}
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    finally:
        conn.close()


@app.get("/api/admin/users")
def admin_list_users(
    _auth: Dict[str, Any] = Depends(require_permission("users:read")),
) -> Dict[str, Any]:
    conn = get_conn()
    try:
        return {"users": list_registered_users(conn), "roles": ROLE_PERMISSIONS}
    finally:
        conn.close()


@app.patch("/api/admin/users/{target_user_id}")
def admin_patch_user(
    target_user_id: str,
    body: AdminUserUpdateRequest,
    auth: Dict[str, Any] = Depends(require_permission("users:manage_roles")),
) -> Dict[str, Any]:
    conn = get_conn()
    try:
        updated = admin_update_user(
            conn,
            actor_user_id=auth["user_id"],
            target_user_id=target_user_id,
            role=body.role,
            is_active=body.is_active,
        )
        return {"user": updated}
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    finally:
        conn.close()


# ---- Saved Answers, Back-Check History & Per-User 100MB Storage Quota ----


@app.get("/api/answers/settings")
def answers_get_settings(user_id: str = Depends(get_user_id)) -> Dict[str, Any]:
    conn = _user_conn(user_id)
    try:
        return get_answer_settings(conn, user_id)
    finally:
        conn.close()


@app.patch("/api/answers/settings")
def answers_patch_settings(
    body: AnswerSettingsUpdateRequest,
    user_id: str = Depends(get_user_id),
) -> Dict[str, Any]:
    conn = _user_conn(user_id)
    try:
        return update_answer_settings(
            conn,
            user_id,
            answer_retention_days=body.answer_retention_days,
            storage_limit_mb=body.storage_limit_mb,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    finally:
        conn.close()


@app.get("/api/answers")
def answers_get(
    scope: str,
    exam_id: str = "cet6-mock-demo-001",
    subsection: str = "",
    user_id: str = Depends(get_user_id),
) -> Dict[str, Any]:
    conn = _user_conn(user_id)
    try:
        record = load_user_answers(conn, user_id, scope=scope, exam_id=exam_id, subsection=subsection)
        return {"saved": record}
    finally:
        conn.close()


@app.put("/api/answers")
def answers_put(
    body: SaveAnswersRequest,
    user_id: str = Depends(get_user_id),
) -> Dict[str, Any]:
    conn = _user_conn(user_id)
    try:
        return save_user_answers(
            conn,
            user_id,
            scope=body.scope,
            exam_id=body.exam_id,
            subsection=body.subsection,
            answers=body.answers,
        )
    finally:
        conn.close()


@app.delete("/api/answers")
def answers_delete(
    scope: Optional[str] = None,
    exam_id: Optional[str] = None,
    subsection: Optional[str] = None,
    user_id: str = Depends(get_user_id),
) -> Dict[str, Any]:
    conn = _user_conn(user_id)
    try:
        deleted = delete_user_answers(conn, user_id, scope=scope, exam_id=exam_id, subsection=subsection)
        return {"deleted": deleted}
    finally:
        conn.close()


# ---- ER / Bug Reports, Auto-Triage & Admin-Configurable Deploy Alerts ----


@app.post("/api/reports")
def reports_create(
    body: IssueReportCreateRequest,
    auth: Dict[str, Any] = Depends(get_auth_context),
) -> Dict[str, Any]:
    conn = _user_conn(auth["user_id"])
    try:
        user_row = conn.execute("SELECT name FROM users WHERE id = ?", (auth["user_id"],)).fetchone()
        reporter_name = user_row["name"] if user_row else "Guest"
        report = create_issue_report(
            conn,
            user_id=auth["user_id"],
            reporter_name=reporter_name,
            reporter_role=auth["role"],
            title=body.title,
            description=body.description,
            type_hint=body.type_hint,
            active_tab=body.active_tab,
            device_class=body.device_class,
            contact_email=body.contact_email,
            contact_info=body.contact_info,
            screenshot_data_url=body.screenshot_data_url,
            context=body.context,
        )
        return {"report": report}
    finally:
        conn.close()


@app.get("/api/reports/mine")
def reports_mine(auth: Dict[str, Any] = Depends(get_auth_context)) -> Dict[str, Any]:
    conn = _user_conn(auth["user_id"])
    try:
        return {"reports": list_issue_reports(conn, user_id=auth["user_id"])}
    finally:
        conn.close()


@app.get("/api/admin/reports")
def admin_reports_list(
    report_type: Optional[str] = None,
    impact: Optional[str] = None,
    priority: Optional[str] = None,
    status: Optional[str] = None,
    _auth: Dict[str, Any] = Depends(require_permission("rbac:manage")),
) -> Dict[str, Any]:
    conn = get_conn()
    try:
        return {
            "reports": list_issue_reports(
                conn,
                report_type=report_type,
                impact=impact,
                priority=priority,
                status=status,
            )
        }
    finally:
        conn.close()


@app.patch("/api/admin/reports/{report_id}")
def admin_reports_patch(
    report_id: str,
    body: AdminIssueReportUpdateRequest,
    auth: Dict[str, Any] = Depends(require_permission("rbac:manage")),
) -> Dict[str, Any]:
    conn = get_conn()
    try:
        actor = conn.execute("SELECT name FROM users WHERE id = ?", (auth["user_id"],)).fetchone()
        actor_name = actor["name"] if actor else auth["user_id"]
        updated = update_issue_report(
            conn,
            report_id=report_id,
            actor_name=actor_name,
            patch=body.model_dump(exclude_none=True),
        )
        return {"report": updated}
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc))
    finally:
        conn.close()


@app.get("/api/admin/notifications/settings")
def admin_notifications_get(
    _auth: Dict[str, Any] = Depends(require_permission("rbac:manage")),
) -> Dict[str, Any]:
    conn = get_conn()
    try:
        return get_notification_settings(conn, mask_secrets=True)
    finally:
        conn.close()


@app.patch("/api/admin/notifications/settings")
def admin_notifications_patch(
    body: NotificationSettingsUpdateRequest,
    _auth: Dict[str, Any] = Depends(require_permission("rbac:manage")),
) -> Dict[str, Any]:
    conn = get_conn()
    try:
        return update_notification_settings(conn, body.model_dump(exclude_none=True))
    finally:
        conn.close()


@app.post("/api/admin/notifications/test")
def admin_notifications_test(
    body: NotificationTestRequest,
    _auth: Dict[str, Any] = Depends(require_permission("rbac:manage")),
) -> Dict[str, Any]:
    conn = get_conn()
    try:
        channels = [body.channel] if body.channel else None
        deliveries = dispatch_alert(
            conn,
            event_type="manual_test",
            title="[Exam4CET6WAI] Test Deploy Alert",
            body="Notification channel test from Admin Backend (auto-deploy disabled; manual approval required).",
            channels_filter=channels,
        )
        return {"deliveries": deliveries}
    finally:
        conn.close()


# ---- WeChat Pay (v3 Native QR) & Alipay (Page/WAP Pay) Payments ----


@app.get("/api/payments/plans")
def payments_plans(user_id: str = Depends(get_user_id)) -> Dict[str, Any]:
    conn = _user_conn(user_id)
    try:
        return {
            "plans": list(PAYMENT_PLANS.values()),
            "providers": get_payment_providers_status(),
            "entitlement": get_user_entitlement(conn, user_id),
        }
    finally:
        conn.close()


@app.post("/api/payments/orders")
def payments_create_order(
    body: PaymentOrderCreateRequest,
    user_id: str = Depends(get_user_id),
) -> Dict[str, Any]:
    conn = _user_conn(user_id)
    try:
        order = create_payment_order(
            conn,
            user_id=user_id,
            provider=body.provider,
            plan_id=body.plan_id,
            return_origin=body.return_origin,
        )
        return {"order": order}
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    finally:
        conn.close()


@app.get("/api/payments/orders")
def payments_list_my_orders(user_id: str = Depends(get_user_id)) -> Dict[str, Any]:
    conn = _user_conn(user_id)
    try:
        return {
            "orders": list_payment_orders(conn, user_id=user_id),
            "entitlement": get_user_entitlement(conn, user_id),
        }
    finally:
        conn.close()


@app.get("/api/payments/orders/{order_id}")
def payments_get_order(order_id: str, user_id: str = Depends(get_user_id)) -> Dict[str, Any]:
    conn = _user_conn(user_id)
    try:
        order = get_payment_order(conn, order_id=order_id, user_id=user_id)
        if not order:
            raise HTTPException(status_code=404, detail="Order not found.")
        return {"order": order, "entitlement": get_user_entitlement(conn, user_id)}
    finally:
        conn.close()


@app.post("/api/payments/orders/{order_id}/sandbox-pay")
def payments_sandbox_pay(order_id: str, user_id: str = Depends(get_user_id)) -> Dict[str, Any]:
    conn = _user_conn(user_id)
    try:
        order = complete_sandbox_order(conn, order_id=order_id, user_id=user_id)
        return {"order": order, "entitlement": get_user_entitlement(conn, user_id)}
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    finally:
        conn.close()


@app.post("/api/payments/webhook/{provider}")
def payments_webhook(
    provider: str,
    body: PaymentWebhookRequest,
    x_payment_signature: Optional[str] = Header(default="", alias="X-Payment-Signature"),
) -> Dict[str, Any]:
    if provider not in ("wechat", "alipay"):
        raise HTTPException(status_code=400, detail="Unsupported payment provider.")
    raw = json.dumps(body.model_dump(), sort_keys=True).encode("utf-8")
    if not verify_webhook_signature(provider, raw, x_payment_signature or ""):
        raise HTTPException(status_code=403, detail="Invalid webhook signature.")
    if body.trade_status.upper() not in ("SUCCESS", "TRADE_SUCCESS", "TRADE_FINISHED"):
        return {"code": "IGNORED", "status": body.trade_status}
    conn = get_conn()
    try:
        order = mark_order_paid(
            conn,
            out_trade_no=body.out_trade_no,
            provider_trade_no=body.provider_trade_no,
        )
        return {"code": "SUCCESS", "order": order}
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc))
    finally:
        conn.close()


@app.get("/api/admin/payments/orders")
def admin_payments_list(
    _auth: Dict[str, Any] = Depends(require_permission("rbac:manage")),
) -> Dict[str, Any]:
    conn = get_conn()
    try:
        orders = list_payment_orders(conn, user_id=None, limit=200)
        total_paid_fen = sum(int(o["amount_fen"]) for o in orders if o["status"] == "paid")
        return {
            "orders": orders,
            "summary": {
                "total_orders": len(orders),
                "paid_orders": sum(1 for o in orders if o["status"] == "paid"),
                "total_revenue_cny": round(total_paid_fen / 100.0, 2),
            },
        }
    finally:
        conn.close()


@app.post("/api/admin/payments/orders/{order_id}/refund")
def admin_payments_refund(
    order_id: str,
    _auth: Dict[str, Any] = Depends(require_permission("rbac:manage")),
) -> Dict[str, Any]:
    conn = get_conn()
    try:
        order = refund_payment_order(conn, order_id=order_id)
        return {"order": order}
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    finally:
        conn.close()


# ---- Admin Console: App Configurations, Editable RBAC & Data Analysis ----

@app.get("/api/admin/config")
def admin_get_config(
    _auth: Dict[str, Any] = Depends(require_permission("rbac:manage")),
) -> Dict[str, Any]:
    conn = get_conn()
    try:
        return {"config": get_app_config(conn)}
    finally:
        conn.close()


@app.patch("/api/admin/config")
def admin_update_config(
    body: AdminAppConfigUpdateRequest,
    auth: Dict[str, Any] = Depends(require_permission("rbac:manage")),
) -> Dict[str, Any]:
    conn = get_conn()
    try:
        actor = conn.execute("SELECT name FROM users WHERE id = ?", (auth["user_id"],)).fetchone()
        actor_name = actor["name"] if actor else "admin"
        patch = {k: v for k, v in body.model_dump().items() if v is not None}
        return {"config": update_app_config(conn, patch, actor_name=actor_name)}
    finally:
        conn.close()


@app.get("/api/admin/rbac/permissions")
def admin_get_rbac_permissions(
    _auth: Dict[str, Any] = Depends(require_permission("rbac:manage")),
) -> Dict[str, Any]:
    conn = get_conn()
    try:
        return {
            "all_permissions": ALL_PERMISSIONS,
            "roles": get_effective_role_permissions(conn),
        }
    finally:
        conn.close()


@app.put("/api/admin/rbac/permissions/{role}")
def admin_update_rbac_role_permissions(
    role: str,
    body: AdminRolePermissionsUpdateRequest,
    auth: Dict[str, Any] = Depends(require_permission("rbac:manage")),
) -> Dict[str, Any]:
    conn = get_conn()
    try:
        actor = conn.execute("SELECT name FROM users WHERE id = ?", (auth["user_id"],)).fetchone()
        actor_name = actor["name"] if actor else "admin"
        roles = update_role_permissions(conn, role, body.permissions, actor_name=actor_name)
        return {"all_permissions": ALL_PERMISSIONS, "roles": roles}
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    finally:
        conn.close()


@app.post("/api/admin/rbac/permissions/reset")
def admin_reset_rbac_permissions(
    _auth: Dict[str, Any] = Depends(require_permission("rbac:manage")),
) -> Dict[str, Any]:
    conn = get_conn()
    try:
        return {"all_permissions": ALL_PERMISSIONS, "roles": reset_role_permissions(conn)}
    finally:
        conn.close()


@app.patch("/api/admin/users/{target_user_id}/plan")
def admin_update_user_plan(
    target_user_id: str,
    body: AdminUserPlanRequest,
    _auth: Dict[str, Any] = Depends(require_permission("rbac:manage")),
) -> Dict[str, Any]:
    conn = get_conn()
    try:
        res = admin_set_user_plan(conn, target_user_id, body.plan_tier, body.duration_days)
        return res
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    finally:
        conn.close()


@app.get("/api/admin/analytics")
def admin_analytics_overview(
    _auth: Dict[str, Any] = Depends(require_permission("rbac:manage")),
) -> Dict[str, Any]:
    conn = get_conn()
    try:
        return get_admin_analytics_overview(conn)
    finally:
        conn.close()


@app.get("/api/admin/logs")
def admin_logs_search(
    q: str = "",
    level: str = "ALL",
    status_min: Optional[int] = None,
    limit: int = 150,
    _auth: Dict[str, Any] = Depends(require_permission("rbac:manage")),
) -> Dict[str, Any]:
    return search_logs(q=q, level=level, status_min=status_min, limit=limit)


@app.get("/api/admin/logs/export")
def admin_logs_export(
    limit: int = 1000,
    _auth: Dict[str, Any] = Depends(require_permission("rbac:manage")),
) -> Response:
    payload = export_logs_jsonl(limit=limit)
    return Response(
        content=payload,
        media_type="application/x-ndjson",
        headers={"Content-Disposition": "attachment; filename=exam4cet6wai-backend.jsonl"},
    )


@app.post("/api/admin/logs/monitor")
def admin_logs_toggle_monitor(
    body: Dict[str, Any],
    _auth: Dict[str, Any] = Depends(require_permission("rbac:manage")),
) -> Dict[str, Any]:
    if "enabled" in body:
        set_auto_monitor_enabled(bool(body["enabled"]))
    return get_auto_monitor_status()


@app.post("/api/admin/logs/create-issue")
def admin_logs_create_issue(
    body: Dict[str, Any],
    auth: Dict[str, Any] = Depends(require_permission("rbac:manage")),
) -> Dict[str, Any]:
    res = create_issue_from_log_entry(
        entry=body,
        force=True,
        reporter_name=str(auth.get("display_name") or auth.get("username") or "Admin"),
        reporter_role=str(auth.get("role") or "admin"),
    )
    if not res:
        raise HTTPException(status_code=500, detail="Could not create issue from log entry")
    return res


@app.post("/api/admin/analytics/query")
def admin_analytics_sql_query(
    body: AdminSqlQueryRequest,
    _auth: Dict[str, Any] = Depends(require_permission("rbac:manage")),
) -> Dict[str, Any]:
    conn = get_conn()
    try:
        return run_readonly_analytics_query(conn, body.sql, max_rows=body.max_rows)
    except (ValueError, sqlite3.Error) as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    finally:
        conn.close()


# ---- Admin Exam Generation Studio & AI Chat ----

@app.get("/api/admin/exams")
def admin_exams_list(
    _auth: Dict[str, Any] = Depends(require_permission("rbac:manage")),
) -> Dict[str, Any]:
    from .services.admin_exam_studio import list_admin_exams

    conn = get_conn()
    try:
        return list_admin_exams(conn)
    finally:
        conn.close()


@app.get("/api/admin/exams/{exam_id}")
def admin_exams_detail(
    exam_id: str,
    _auth: Dict[str, Any] = Depends(require_permission("rbac:manage")),
) -> Dict[str, Any]:
    from .services.admin_exam_studio import get_admin_exam_detail

    conn = get_conn()
    try:
        return get_admin_exam_detail(conn, exam_id)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc))
    finally:
        conn.close()


@app.post("/api/admin/exams/generate")
def admin_exams_generate(
    body: AdminExamGenerateRequest,
    _auth: Dict[str, Any] = Depends(require_permission("rbac:manage")),
) -> Dict[str, Any]:
    from .services.admin_exam_studio import generate_and_save_exam

    conn = get_conn()
    try:
        return generate_and_save_exam(conn, topic=body.topic, mode=body.mode, title=body.title)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    finally:
        conn.close()


@app.post("/api/admin/exams/enhance-skill")
def admin_exams_enhance_skill(
    body: AdminExamEnhanceSkillRequest,
    _auth: Dict[str, Any] = Depends(require_permission("rbac:manage")),
) -> Dict[str, Any]:
    from .services.admin_exam_studio import enhance_skill_for_exams

    conn = get_conn()
    try:
        return enhance_skill_for_exams(conn, exam_ids=body.exam_ids or None, use_llm=body.use_llm)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    finally:
        conn.close()


@app.delete("/api/admin/exams/{exam_id}")
def admin_exams_delete(
    exam_id: str,
    _auth: Dict[str, Any] = Depends(require_permission("rbac:manage")),
) -> Dict[str, Any]:
    from .services.admin_exam_studio import delete_admin_exam

    conn = get_conn()
    try:
        return delete_admin_exam(conn, exam_id)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    finally:
        conn.close()


@app.post("/api/admin/exams/chat")
def admin_exams_chat(
    body: AdminExamChatRequest,
    _auth: Dict[str, Any] = Depends(require_permission("rbac:manage")),
) -> Dict[str, Any]:
    from .services.admin_exam_studio import admin_exam_ai_chat

    conn = get_conn()
    try:
        return admin_exam_ai_chat(
            conn,
            message=body.message,
            exam_id=body.exam_id,
            history=body.history,
        )
    finally:
        conn.close()
