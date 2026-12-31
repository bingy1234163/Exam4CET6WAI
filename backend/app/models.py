"""Pydantic schemas for Exam4CET6WAI REST API and typed chat widgets."""

from __future__ import annotations

from typing import Any, Dict, List, Literal, Optional
from pydantic import BaseModel, Field


class ProfileUpdate(BaseModel):
    name: Optional[str] = None
    target_score: Optional[int] = Field(default=None, ge=300, le=710)
    exam_date: Optional[str] = None
    persona_version: Optional[Literal["V1_CRAMMER", "V2_HIGH_SCORE", "V3_FOUNDATION"]] = None
    avg_daily_minutes: Optional[int] = Field(default=None, ge=15, le=240)
    weekday_minutes_map: Optional[Dict[str, int]] = None
    chat_retention_days: Optional[int] = Field(default=None, ge=1, le=365)
    default_wordbook: Optional[str] = Field(default=None, max_length=60)
    show_chinese: Optional[bool] = None


class DiagnosticSubmission(BaseModel):
    exam_id: str = "cet6-mock-demo-001"
    answers: Dict[str, str]
    duration_sec: int = 600


class PlanGenerateRequest(BaseModel):
    target_score: Optional[int] = Field(default=None, ge=300, le=710)
    exam_date: Optional[str] = None
    avg_daily_minutes: Optional[int] = Field(default=None, ge=15, le=240)
    weekday_minutes_map: Optional[Dict[str, int]] = None


class TaskStatusUpdate(BaseModel):
    completed: bool


class McqSubmission(BaseModel):
    exam_id: str = "cet6-mock-demo-001"
    section: Literal["listening", "reading"]
    subsection: str = ""
    answers: Dict[str, str]
    duration_sec: int = 300


class WritingGradeRequest(BaseModel):
    exam_id: str = "cet6-mock-demo-001"
    prompt: str
    essay_text: str
    target_band: int = Field(default=425, ge=425, le=600)


class TranslationGradeRequest(BaseModel):
    exam_id: str = "cet6-mock-demo-001"
    source_chinese: str
    translation_text: str
    reference_english: str = ""
    target_band: int = Field(default=425, ge=425, le=600)


class MockExamSubmission(BaseModel):
    exam_id: str = "cet6-mock-demo-001"
    mcq_answers: Dict[str, str] = Field(default_factory=dict)
    essay_text: str = ""
    translation_text: str = ""
    duration_sec: int = 7800
    mode: Literal["timed", "flexible"] = "timed"


class SimilarPracticeRequest(BaseModel):
    section: Literal["listening", "reading", "writing", "translation"]
    subsection: str = ""
    difficulty_mode: Literal["same", "step_up", "target_error"] = "same"
    current_item_id: Optional[str] = None
    exclude_ids: List[str] = Field(default_factory=list)


class MistakeRedrillRequest(BaseModel):
    selected_answer: str


class MistakeResolveRequest(BaseModel):
    resolved: bool = True


class VocabCreateRequest(BaseModel):
    word: str
    meaning: str = ""
    source_sentence: str = ""
    section: str = "reading"
    question_number: Optional[int] = None
    audio_ref: Dict[str, Any] = Field(default_factory=dict)
    deck_id: str = "context"
    phonetic: str = ""
    pos: str = ""
    meaning_en: str = ""
    collocations: str = ""
    roots_affixes: str = ""
    confusable_words: str = ""
    mnemonic: str = ""


class VocabReviewRequest(BaseModel):
    rating: Literal["again", "hard", "good", "easy"]


class FlashcardCsvImportRequest(BaseModel):
    csv_text: str = Field(min_length=1, max_length=200_000)
    deck_id: str = Field(default="custom", max_length=64)


class FlashcardFunPackRequest(BaseModel):
    topic: str = Field(default="AI & Tech", max_length=100)
    count: int = Field(default=8, ge=5, le=10)


class ChatContext(BaseModel):
    active_tab: str = "dashboard"
    exam_id: str = "cet6-mock-demo-001"
    section: Optional[str] = None
    subsection: Optional[str] = None
    question_number: Optional[int] = None
    selected_text: Optional[str] = None
    audio_item_id: Optional[str] = None
    audio_title: Optional[str] = None
    audio_script: Optional[str] = None
    focus_line_index: Optional[int] = None
    analytics_slice: Optional[Dict[str, Any]] = None


class ChatMessageRequest(BaseModel):
    message: str
    context: ChatContext = Field(default_factory=ChatContext)
    voice_mode: bool = False


class TtsRequest(BaseModel):
    text: str = Field(..., min_length=1, max_length=6000)
    base_wpm: int = Field(160, ge=90, le=260)
    voice_preset: str = Field("helen", max_length=32)
    dialogue_mode: bool = True
    speaker_voices: Optional[Dict[str, str]] = None


class RegisterRequest(BaseModel):
    username: str = Field(..., min_length=3, max_length=32)
    password: str = Field(..., min_length=6, max_length=128)
    display_name: Optional[str] = Field(default=None, max_length=64)
    email: Optional[str] = Field(default=None, max_length=120)
    claim_guest_data: bool = True


class LoginRequest(BaseModel):
    identifier: str = Field(..., min_length=1, max_length=120)
    password: str = Field(..., min_length=1, max_length=128)


class AccountProfileUpdate(BaseModel):
    name: Optional[str] = Field(default=None, max_length=64)
    email: Optional[str] = Field(default=None, max_length=120)
    target_score: Optional[int] = Field(default=None, ge=300, le=710)
    exam_date: Optional[str] = None
    avg_daily_minutes: Optional[int] = Field(default=None, ge=10, le=360)
    chat_retention_days: Optional[int] = Field(default=None, ge=1, le=365)


class ChangePasswordRequest(BaseModel):
    current_password: str = ""
    new_password: str = Field(..., min_length=6, max_length=128)


class DeleteAccountRequest(BaseModel):
    password: str = ""


class OAuthSandboxCompleteRequest(BaseModel):
    state: str
    display_name: str = Field(default="WeChat Student", max_length=64)
    provider_user_id: Optional[str] = Field(default=None, max_length=64)


class AdminUserUpdateRequest(BaseModel):
    role: Optional[Literal["student", "teacher", "admin"]] = None
    is_active: Optional[bool] = None


class SaveAnswersRequest(BaseModel):
    scope: Literal["mock", "listening", "reading", "writing", "translation"]
    exam_id: str = "cet6-mock-demo-001"
    subsection: str = ""
    answers: Dict[str, Any] = Field(default_factory=dict)


class AnswerSettingsUpdateRequest(BaseModel):
    answer_retention_days: Optional[Literal[7, 30, 180, 365]] = None
    storage_limit_mb: Optional[int] = Field(default=None, ge=1, le=10240)


class IssueReportCreateRequest(BaseModel):
    title: str = Field(min_length=3, max_length=200)
    description: str = Field(default="", max_length=4000)
    type_hint: Optional[Literal["bug", "er", "ux", "content", "performance", "security"]] = None
    active_tab: str = Field(default="", max_length=64)
    device_class: str = Field(default="pc", max_length=16)
    contact_email: str = Field(default="", max_length=160)
    contact_info: str = Field(default="", max_length=160)
    screenshot_data_url: str = Field(default="", max_length=1_500_000)
    context: Dict[str, Any] = Field(default_factory=dict)


class AdminIssueReportUpdateRequest(BaseModel):
    report_type: Optional[Literal["bug", "er", "ux", "content", "performance", "security"]] = None
    impact: Optional[Literal["critical", "high", "medium", "low"]] = None
    priority: Optional[Literal["P0", "P1", "P2", "P3"]] = None
    status: Optional[
        Literal["new", "triaged", "fixing", "pr_ready", "approved_deploy", "deployed", "rejected"]
    ] = None
    pr_url: Optional[str] = Field(default=None, max_length=500)


class NotificationSettingsUpdateRequest(BaseModel):
    slack_enabled: Optional[bool] = None
    slack_webhook_url: Optional[str] = Field(default=None, max_length=1000)
    wechat_enabled: Optional[bool] = None
    wechat_webhook_url: Optional[str] = Field(default=None, max_length=1000)
    email_enabled: Optional[bool] = None
    email_recipients: Optional[str] = Field(default=None, max_length=1000)
    smtp_host: Optional[str] = Field(default=None, max_length=255)
    smtp_port: Optional[int] = Field(default=None, ge=1, le=65535)
    smtp_user: Optional[str] = Field(default=None, max_length=255)
    smtp_password: Optional[str] = Field(default=None, max_length=255)
    smtp_from: Optional[str] = Field(default=None, max_length=255)
    mobile_enabled: Optional[bool] = None
    mobile_webhook_url: Optional[str] = Field(default=None, max_length=1000)
    notify_on_p0_p1: Optional[bool] = None
    notify_on_pr_ready: Optional[bool] = None
    notify_on_auto_log: Optional[bool] = None
    auto_log_slack: Optional[bool] = None
    auto_log_email: Optional[bool] = None
    auto_log_mobile: Optional[bool] = None
    auto_log_wechat: Optional[bool] = None
    notify_on_manual_report: Optional[bool] = None
    manual_report_slack: Optional[bool] = None
    manual_report_email: Optional[bool] = None
    manual_report_mobile: Optional[bool] = None
    manual_report_wechat: Optional[bool] = None


class NotificationTestRequest(BaseModel):
    channel: Optional[Literal["slack", "wechat", "email", "mobile"]] = None


class PaymentOrderCreateRequest(BaseModel):
    provider: Literal["wechat", "alipay"]
    plan_id: Literal["pro_monthly", "pro_season", "pro_yearly"]
    return_origin: str = Field(default="", max_length=255)


class PaymentWebhookRequest(BaseModel):
    out_trade_no: str = Field(min_length=4, max_length=128)
    provider_trade_no: str = Field(default="", max_length=128)
    trade_status: str = Field(default="SUCCESS", max_length=64)


class AdminAppConfigUpdateRequest(BaseModel):
    free_ai_coach_daily_minutes: Optional[int] = Field(default=None, ge=1, le=1440)
    default_answer_retention_days: Optional[Literal[7, 30, 180, 365]] = None
    default_storage_limit_mb: Optional[int] = Field(default=None, ge=1, le=10240)
    allow_guest_mode: Optional[bool] = None
    oauth_allow_sandbox: Optional[bool] = None
    payments_allow_sandbox: Optional[bool] = None
    plan_price_pro_monthly_cny: Optional[int] = Field(default=None, ge=1, le=9999)
    plan_price_pro_season_cny: Optional[int] = Field(default=None, ge=1, le=9999)
    plan_price_pro_yearly_cny: Optional[int] = Field(default=None, ge=1, le=9999)
    app_banner_notice: Optional[str] = Field(default=None, max_length=240)


class AdminRolePermissionsUpdateRequest(BaseModel):
    permissions: List[str] = Field(default_factory=list)


class AdminUserPlanRequest(BaseModel):
    plan_tier: Literal["free", "pro_monthly", "pro_season", "pro_yearly"]
    duration_days: int = Field(default=30, ge=1, le=3650)


class AdminSqlQueryRequest(BaseModel):
    sql: str = Field(min_length=6, max_length=4000)
    max_rows: int = Field(default=200, ge=1, le=500)


class AdminExamGenerateRequest(BaseModel):
    topic: str = Field(default="Digital Transformation & Sustainable Urban Living", min_length=2, max_length=200)
    mode: Literal["auto", "llm", "offline"] = "auto"
    title: str = Field(default="", max_length=160)


class AdminExamEnhanceSkillRequest(BaseModel):
    exam_ids: List[str] = Field(default_factory=list)
    use_llm: bool = False


class AdminExamChatRequest(BaseModel):
    message: str = Field(min_length=1, max_length=2000)
    exam_id: Optional[str] = None
    history: List[Dict[str, str]] = Field(default_factory=list)


class CustomExamGenerateRequest(BaseModel):
    prompt: str = Field(min_length=2, max_length=600)
    title: str = Field(default="", max_length=160)
    focus_section: Literal["full", "listening", "reading", "writing", "translation"] = "full"
    difficulty: Literal["foundation", "standard", "challenging"] = "standard"
    mode: Literal["auto", "llm", "offline"] = "auto"
    wordbook_id: Optional[str] = Field(default=None, max_length=60)


class SelfScoreCreateRequest(BaseModel):
    label: str = Field(default="CET-6 Self-Assessment", max_length=120)
    listening_a: int = Field(default=5, ge=0, le=8)
    listening_b: int = Field(default=4, ge=0, le=7)
    listening_c: int = Field(default=6, ge=0, le=10)
    reading_a: int = Field(default=6, ge=0, le=10)
    reading_b: int = Field(default=7, ge=0, le=10)
    reading_c: int = Field(default=7, ge=0, le=10)
    writing_raw: float = Field(default=10.0, ge=0.0, le=15.0)
    translation_raw: float = Field(default=10.0, ge=0.0, le=15.0)
    note: str = Field(default="", max_length=400)


class MpRoomCreateRequest(BaseModel):
    mode: Literal["word_battle", "mcq_duel"] = "word_battle"
    topic: str = Field(default="AI & Tech", max_length=100)
    display_name: str = Field(default="Player", max_length=40)
    include_bot: bool = True
    wordbook_id: Optional[str] = Field(default=None, max_length=60)


class MpRoomJoinRequest(BaseModel):
    display_name: str = Field(default="Player", max_length=40)


class MpRoomAnswerRequest(BaseModel):
    question_index: int = Field(ge=0, le=50)
    choice: str = Field(min_length=1, max_length=4)
    elapsed_ms: int = Field(default=5000, ge=0, le=120000)


class MpChallengeCreateRequest(BaseModel):
    mode: Literal["word_battle", "mcq_duel"] = "word_battle"
    topic: str = Field(default="AI & Tech", max_length=100)
    display_name: str = Field(default="Challenger", max_length=40)
    wordbook_id: Optional[str] = Field(default=None, max_length=60)


class MpChallengeSubmitRequest(BaseModel):
    display_name: str = Field(default="Player", max_length=40)
    answers: Dict[str, str] = Field(default_factory=dict)
    duration_sec: int = Field(default=30, ge=1, le=3600)


class MpSquadCreateRequest(BaseModel):
    name: str = Field(min_length=2, max_length=60)
    display_name: str = Field(default="Captain", max_length=40)
    weekly_goal_points: int = Field(default=1000, ge=200, le=50000)


class MpSquadJoinRequest(BaseModel):
    display_name: str = Field(default="Member", max_length=40)


class SocietyListingCreateRequest(BaseModel):
    seller_name: str = Field(default="Member", max_length=40)
    app_scope: str = Field(default="all", max_length=30)
    category: Literal["flashcard_deck", "custom_exam", "utility", "gaming_item", "score_bounty", "other"] = "utility"
    trade_mode: Literal["free", "coins", "exchange", "cash"] = "coins"
    title: str = Field(min_length=2, max_length=120)
    description: str = Field(min_length=2, max_length=600)
    price_coins: int = Field(default=0, ge=0, le=100000)
    price_cash: float = Field(default=0.0, ge=0.0, le=10000.0)
    cash_currency: Literal["CNY", "USD"] = "CNY"
    exchange_want: str = Field(default="", max_length=200)
    payload_note: str = Field(default="", max_length=300)


class SocietyAcquireRequest(BaseModel):
    buyer_name: str = Field(default="Member", max_length=40)
    exchange_offer: str = Field(default="", max_length=200)
    payment_method: Literal["coins", "wechat_sandbox", "alipay_sandbox"] = "coins"


class SocietyChatPostRequest(BaseModel):
    channel: str = Field(default="plaza", max_length=30)
    display_name: str = Field(default="Member", max_length=40)
    content: str = Field(min_length=1, max_length=800)


class SocietyPostCreateRequest(BaseModel):
    display_name: str = Field(default="Member", max_length=40)
    tag: str = Field(default="general", max_length=30)
    title: str = Field(min_length=2, max_length=120)
    body: str = Field(min_length=2, max_length=1200)


class WordbookLoadRequest(BaseModel):
    batch_size: int = Field(default=50, ge=0, le=2000)


class FlashcardFileImportRequest(BaseModel):
    filename: str = Field(default="import.txt", max_length=200)
    content_base64: str = Field(min_length=1)
    deck_id: str = Field(default="custom", max_length=60)


