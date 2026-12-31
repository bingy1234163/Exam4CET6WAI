"""SQLite database setup and initial seeding for Exam4CET6WAI."""

from __future__ import annotations

import json
import os
import sqlite3
import threading
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Dict, Optional

REPO_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_DB_PATH = REPO_ROOT / "data" / "exam4cet6wai.db"
SAMPLE_EXAM_PATH = REPO_ROOT / "examples" / "sample_generated_exam.json"

SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS users (
    id TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    username TEXT,
    email TEXT,
    password_hash TEXT,
    role TEXT NOT NULL DEFAULT 'guest',
    is_active INTEGER NOT NULL DEFAULT 1,
    is_guest INTEGER NOT NULL DEFAULT 1,
    avatar_url TEXT NOT NULL DEFAULT '',
    target_score INTEGER NOT NULL DEFAULT 425,
    exam_date TEXT NOT NULL,
    persona_version TEXT NOT NULL DEFAULT 'V1_CRAMMER',
    avg_daily_minutes INTEGER NOT NULL DEFAULT 45,
    weekday_minutes_json TEXT NOT NULL DEFAULT '{}',
    estimated_score INTEGER NOT NULL DEFAULT 392,
    pdca_stage TEXT NOT NULL DEFAULT 'PLAN',
    chat_retention_days INTEGER NOT NULL DEFAULT 30,
    answer_retention_days INTEGER NOT NULL DEFAULT 30,
    storage_limit_mb INTEGER NOT NULL DEFAULT 100,
    plan_tier TEXT NOT NULL DEFAULT 'free',
    plan_expires_at TEXT NOT NULL DEFAULT '',
    default_wordbook TEXT NOT NULL DEFAULT 'cet6_core',
    show_chinese INTEGER NOT NULL DEFAULT 1,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS exams (
    id TEXT PRIMARY KEY,
    title TEXT NOT NULL,
    source TEXT NOT NULL DEFAULT 'generated',
    quality_score REAL NOT NULL DEFAULT 92.73,
    payload_json TEXT NOT NULL,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS attempts (
    id TEXT PRIMARY KEY,
    user_id TEXT NOT NULL,
    exam_id TEXT NOT NULL,
    mode TEXT NOT NULL,
    section TEXT NOT NULL,
    total_score_710 INTEGER NOT NULL,
    section_scores_json TEXT NOT NULL,
    duration_sec INTEGER NOT NULL DEFAULT 0,
    answers_json TEXT NOT NULL DEFAULT '{}',
    feedback_json TEXT NOT NULL DEFAULT '{}',
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS mistakes (
    id TEXT PRIMARY KEY,
    user_id TEXT NOT NULL,
    exam_id TEXT NOT NULL,
    section TEXT NOT NULL,
    subsection TEXT NOT NULL DEFAULT '',
    question_number INTEGER NOT NULL,
    prompt_snippet TEXT NOT NULL,
    user_answer TEXT NOT NULL,
    correct_answer TEXT NOT NULL,
    error_type TEXT NOT NULL,
    explanation TEXT NOT NULL DEFAULT '',
    audio_ref_json TEXT NOT NULL DEFAULT '{}',
    consecutive_correct INTEGER NOT NULL DEFAULT 0,
    mastered INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS vocab_cards (
    id TEXT PRIMARY KEY,
    user_id TEXT NOT NULL,
    word TEXT NOT NULL,
    meaning TEXT NOT NULL,
    source_sentence TEXT NOT NULL,
    section TEXT NOT NULL,
    question_number INTEGER,
    audio_ref_json TEXT NOT NULL DEFAULT '{}',
    interval_days REAL NOT NULL DEFAULT 1.0,
    ease_factor REAL NOT NULL DEFAULT 2.5,
    next_review_at TEXT NOT NULL,
    reviews_count INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS study_plans (
    id TEXT PRIMARY KEY,
    user_id TEXT NOT NULL,
    target_score INTEGER NOT NULL,
    exam_date TEXT NOT NULL,
    days_remaining INTEGER NOT NULL,
    phase TEXT NOT NULL,
    tasks_json TEXT NOT NULL,
    roadmap_json TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS chat_messages (
    id TEXT PRIMARY KEY,
    user_id TEXT NOT NULL,
    role TEXT NOT NULL,
    content TEXT NOT NULL,
    context_json TEXT NOT NULL DEFAULT '{}',
    tool_calls_json TEXT NOT NULL DEFAULT '[]',
    widgets_json TEXT NOT NULL DEFAULT '[]',
    audio_clip_json TEXT NOT NULL DEFAULT '{}',
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS seen_practice_items (
    id TEXT PRIMARY KEY,
    user_id TEXT NOT NULL,
    item_id TEXT NOT NULL,
    subsection TEXT NOT NULL,
    seen_at TEXT NOT NULL,
    UNIQUE(user_id, item_id)
);

CREATE TABLE IF NOT EXISTS auth_sessions (
    token_hash TEXT PRIMARY KEY,
    user_id TEXT NOT NULL,
    expires_at TEXT NOT NULL,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS oauth_identities (
    id TEXT PRIMARY KEY,
    provider TEXT NOT NULL,
    provider_user_id TEXT NOT NULL,
    union_id TEXT NOT NULL DEFAULT '',
    user_id TEXT NOT NULL,
    display_name TEXT NOT NULL DEFAULT '',
    avatar_url TEXT NOT NULL DEFAULT '',
    profile_json TEXT NOT NULL DEFAULT '{}',
    linked_at TEXT NOT NULL,
    UNIQUE(provider, provider_user_id)
);

CREATE TABLE IF NOT EXISTS oauth_states (
    state TEXT PRIMARY KEY,
    provider TEXT NOT NULL,
    mode TEXT NOT NULL DEFAULT 'login',
    guest_user_id TEXT NOT NULL DEFAULT '',
    link_user_id TEXT NOT NULL DEFAULT '',
    redirect_origin TEXT NOT NULL DEFAULT '',
    expires_at TEXT NOT NULL,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS saved_answers (
    id TEXT PRIMARY KEY,
    user_id TEXT NOT NULL,
    scope TEXT NOT NULL,
    exam_id TEXT NOT NULL,
    subsection TEXT NOT NULL DEFAULT '',
    answers_json TEXT NOT NULL DEFAULT '{}',
    byte_size INTEGER NOT NULL DEFAULT 0,
    updated_at TEXT NOT NULL,
    expires_at TEXT NOT NULL,
    UNIQUE(user_id, scope, exam_id, subsection)
);

CREATE TABLE IF NOT EXISTS issue_reports (
    id TEXT PRIMARY KEY,
    user_id TEXT NOT NULL,
    reporter_name TEXT NOT NULL DEFAULT 'Guest',
    reporter_role TEXT NOT NULL DEFAULT 'guest',
    title TEXT NOT NULL,
    description TEXT NOT NULL DEFAULT '',
    report_type TEXT NOT NULL DEFAULT 'bug',
    impact TEXT NOT NULL DEFAULT 'medium',
    priority TEXT NOT NULL DEFAULT 'P2',
    status TEXT NOT NULL DEFAULT 'triaged',
    active_tab TEXT NOT NULL DEFAULT '',
    device_class TEXT NOT NULL DEFAULT 'pc',
    context_json TEXT NOT NULL DEFAULT '{}',
    contact_email TEXT NOT NULL DEFAULT '',
    contact_info TEXT NOT NULL DEFAULT '',
    screenshot_data_url TEXT NOT NULL DEFAULT '',
    triage_reason TEXT NOT NULL DEFAULT '',
    pr_url TEXT NOT NULL DEFAULT '',
    deploy_approved_by TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS notification_settings (
    id TEXT PRIMARY KEY,
    slack_enabled INTEGER NOT NULL DEFAULT 0,
    slack_webhook_url TEXT NOT NULL DEFAULT '',
    wechat_enabled INTEGER NOT NULL DEFAULT 0,
    wechat_webhook_url TEXT NOT NULL DEFAULT '',
    email_enabled INTEGER NOT NULL DEFAULT 0,
    email_recipients TEXT NOT NULL DEFAULT '',
    smtp_host TEXT NOT NULL DEFAULT '',
    smtp_port INTEGER NOT NULL DEFAULT 587,
    smtp_user TEXT NOT NULL DEFAULT '',
    smtp_password TEXT NOT NULL DEFAULT '',
    smtp_from TEXT NOT NULL DEFAULT '',
    mobile_enabled INTEGER NOT NULL DEFAULT 0,
    mobile_webhook_url TEXT NOT NULL DEFAULT '',
    notify_on_p0_p1 INTEGER NOT NULL DEFAULT 1,
    notify_on_pr_ready INTEGER NOT NULL DEFAULT 1,
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS notification_logs (
    id TEXT PRIMARY KEY,
    report_id TEXT NOT NULL DEFAULT '',
    event_type TEXT NOT NULL,
    channel TEXT NOT NULL,
    status TEXT NOT NULL,
    detail TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS payment_orders (
    id TEXT PRIMARY KEY,
    out_trade_no TEXT UNIQUE NOT NULL,
    user_id TEXT NOT NULL,
    provider TEXT NOT NULL,
    plan_id TEXT NOT NULL,
    amount_fen INTEGER NOT NULL,
    currency TEXT NOT NULL DEFAULT 'CNY',
    status TEXT NOT NULL DEFAULT 'pending',
    mode TEXT NOT NULL DEFAULT 'sandbox',
    qr_code_url TEXT NOT NULL DEFAULT '',
    checkout_url TEXT NOT NULL DEFAULT '',
    provider_trade_no TEXT NOT NULL DEFAULT '',
    paid_at TEXT NOT NULL DEFAULT '',
    expires_at TEXT NOT NULL,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS chat_daily_usage (
    user_id TEXT NOT NULL,
    usage_date TEXT NOT NULL,
    used_seconds INTEGER NOT NULL DEFAULT 0,
    last_active_at TEXT NOT NULL DEFAULT '',
    PRIMARY KEY (user_id, usage_date)
);

CREATE TABLE IF NOT EXISTS app_config (
    key TEXT PRIMARY KEY,
    value_json TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    updated_by TEXT NOT NULL DEFAULT ''
);

CREATE TABLE IF NOT EXISTS role_permissions (
    role TEXT PRIMARY KEY,
    permissions_json TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    updated_by TEXT NOT NULL DEFAULT ''
);

CREATE TABLE IF NOT EXISTS self_scores (
    id TEXT PRIMARY KEY,
    user_id TEXT NOT NULL,
    label TEXT NOT NULL,
    listening_a INTEGER NOT NULL DEFAULT 0,
    listening_b INTEGER NOT NULL DEFAULT 0,
    listening_c INTEGER NOT NULL DEFAULT 0,
    reading_a INTEGER NOT NULL DEFAULT 0,
    reading_b INTEGER NOT NULL DEFAULT 0,
    reading_c INTEGER NOT NULL DEFAULT 0,
    writing_raw REAL NOT NULL DEFAULT 0,
    translation_raw REAL NOT NULL DEFAULT 0,
    listening_score REAL NOT NULL DEFAULT 0,
    reading_score REAL NOT NULL DEFAULT 0,
    writing_score REAL NOT NULL DEFAULT 0,
    translation_score REAL NOT NULL DEFAULT 0,
    total_score_710 INTEGER NOT NULL DEFAULT 0,
    note TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS mp_rooms (
    code TEXT PRIMARY KEY,
    mode TEXT NOT NULL,
    topic TEXT NOT NULL,
    host_user_id TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'waiting',
    questions_json TEXT NOT NULL,
    round_seconds INTEGER NOT NULL DEFAULT 15,
    created_at TEXT NOT NULL,
    started_at TEXT NOT NULL DEFAULT ''
);

CREATE TABLE IF NOT EXISTS mp_room_players (
    room_code TEXT NOT NULL,
    user_id TEXT NOT NULL,
    display_name TEXT NOT NULL,
    is_bot INTEGER NOT NULL DEFAULT 0,
    score INTEGER NOT NULL DEFAULT 0,
    correct_count INTEGER NOT NULL DEFAULT 0,
    answered_count INTEGER NOT NULL DEFAULT 0,
    streak INTEGER NOT NULL DEFAULT 0,
    answers_json TEXT NOT NULL DEFAULT '{}',
    finished INTEGER NOT NULL DEFAULT 0,
    joined_at TEXT NOT NULL,
    PRIMARY KEY (room_code, user_id)
);

CREATE TABLE IF NOT EXISTS mp_challenges (
    code TEXT PRIMARY KEY,
    creator_user_id TEXT NOT NULL,
    creator_name TEXT NOT NULL,
    mode TEXT NOT NULL,
    topic TEXT NOT NULL,
    questions_json TEXT NOT NULL,
    creator_score INTEGER NOT NULL DEFAULT 0,
    creator_accuracy INTEGER NOT NULL DEFAULT 0,
    attempts_json TEXT NOT NULL DEFAULT '[]',
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS mp_squads (
    code TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    owner_user_id TEXT NOT NULL,
    weekly_goal_points INTEGER NOT NULL DEFAULT 1000,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS mp_squad_members (
    squad_code TEXT NOT NULL,
    user_id TEXT NOT NULL,
    display_name TEXT NOT NULL,
    joined_at TEXT NOT NULL,
    PRIMARY KEY (squad_code, user_id)
);

CREATE TABLE IF NOT EXISTS society_wallets (
    user_id TEXT PRIMARY KEY,
    bonus_coins INTEGER NOT NULL DEFAULT 200,
    spent_coins INTEGER NOT NULL DEFAULT 0,
    earned_coins INTEGER NOT NULL DEFAULT 0,
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS society_ledger (
    id TEXT PRIMARY KEY,
    user_id TEXT NOT NULL,
    delta_coins INTEGER NOT NULL DEFAULT 0,
    currency TEXT NOT NULL DEFAULT 'WAI',
    cash_amount REAL NOT NULL DEFAULT 0,
    reason TEXT NOT NULL,
    ref_id TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS society_listings (
    id TEXT PRIMARY KEY,
    seller_user_id TEXT NOT NULL,
    seller_name TEXT NOT NULL,
    app_scope TEXT NOT NULL DEFAULT 'all',
    category TEXT NOT NULL,
    trade_mode TEXT NOT NULL,
    title TEXT NOT NULL,
    description TEXT NOT NULL,
    price_coins INTEGER NOT NULL DEFAULT 0,
    price_cash REAL NOT NULL DEFAULT 0,
    cash_currency TEXT NOT NULL DEFAULT 'CNY',
    exchange_want TEXT NOT NULL DEFAULT '',
    payload_note TEXT NOT NULL DEFAULT '',
    claims_count INTEGER NOT NULL DEFAULT 0,
    status TEXT NOT NULL DEFAULT 'active',
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS society_inventory (
    id TEXT PRIMARY KEY,
    user_id TEXT NOT NULL,
    listing_id TEXT NOT NULL,
    title TEXT NOT NULL,
    category TEXT NOT NULL,
    trade_mode TEXT NOT NULL,
    seller_name TEXT NOT NULL,
    payload_note TEXT NOT NULL DEFAULT '',
    exchange_offer TEXT NOT NULL DEFAULT '',
    acquired_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS society_chat_messages (
    id TEXT PRIMARY KEY,
    channel TEXT NOT NULL,
    user_id TEXT NOT NULL,
    display_name TEXT NOT NULL,
    content TEXT NOT NULL,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS society_posts (
    id TEXT PRIMARY KEY,
    user_id TEXT NOT NULL,
    display_name TEXT NOT NULL,
    tag TEXT NOT NULL DEFAULT 'general',
    title TEXT NOT NULL,
    body TEXT NOT NULL,
    likes INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL
);
"""


def get_db_path() -> Path:
    env_path = os.environ.get("EXAM4CET6WAI_DB_PATH")
    if env_path:
        return Path(env_path)
    return DEFAULT_DB_PATH


_SEED_LOCK = threading.Lock()


def get_conn(db_path: Optional[Path] = None) -> sqlite3.Connection:
    path = db_path or get_db_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(path), timeout=30.0, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA busy_timeout=15000")
    return conn


def init_db(db_path: Optional[Path] = None) -> None:
    conn = get_conn(db_path)
    try:
        conn.executescript(SCHEMA_SQL)
        # Safe additive migrations for existing SQLite databases
        cols = {row["name"] for row in conn.execute("PRAGMA table_info(users)").fetchall()}
        migrations = [
            ("chat_retention_days", "ALTER TABLE users ADD COLUMN chat_retention_days INTEGER NOT NULL DEFAULT 30"),
            ("default_wordbook", "ALTER TABLE users ADD COLUMN default_wordbook TEXT NOT NULL DEFAULT 'cet6_core'"),
            ("show_chinese", "ALTER TABLE users ADD COLUMN show_chinese INTEGER NOT NULL DEFAULT 1"),
            ("username", "ALTER TABLE users ADD COLUMN username TEXT"),
            ("email", "ALTER TABLE users ADD COLUMN email TEXT"),
            ("password_hash", "ALTER TABLE users ADD COLUMN password_hash TEXT"),
            ("role", "ALTER TABLE users ADD COLUMN role TEXT NOT NULL DEFAULT 'guest'"),
            ("is_active", "ALTER TABLE users ADD COLUMN is_active INTEGER NOT NULL DEFAULT 1"),
            ("is_guest", "ALTER TABLE users ADD COLUMN is_guest INTEGER NOT NULL DEFAULT 1"),
            ("avatar_url", "ALTER TABLE users ADD COLUMN avatar_url TEXT NOT NULL DEFAULT ''"),
            ("answer_retention_days", "ALTER TABLE users ADD COLUMN answer_retention_days INTEGER NOT NULL DEFAULT 30"),
            ("storage_limit_mb", "ALTER TABLE users ADD COLUMN storage_limit_mb INTEGER NOT NULL DEFAULT 100"),
            ("plan_tier", "ALTER TABLE users ADD COLUMN plan_tier TEXT NOT NULL DEFAULT 'free'"),
            ("plan_expires_at", "ALTER TABLE users ADD COLUMN plan_expires_at TEXT NOT NULL DEFAULT ''"),
        ]
        for col_name, ddl in migrations:
            if col_name not in cols:
                conn.execute(ddl)
        conn.execute(
            "CREATE UNIQUE INDEX IF NOT EXISTS idx_users_username_unique "
            "ON users(LOWER(username)) WHERE username IS NOT NULL AND username != ''"
        )
        conn.execute(
            "CREATE UNIQUE INDEX IF NOT EXISTS idx_users_email_unique "
            "ON users(LOWER(email)) WHERE email IS NOT NULL AND email != ''"
        )
        # Safe additive migrations for issue_reports (contact + screenshot)
        rep_cols = {row["name"] for row in conn.execute("PRAGMA table_info(issue_reports)").fetchall()}
        for col_name, ddl in [
            ("contact_email", "ALTER TABLE issue_reports ADD COLUMN contact_email TEXT NOT NULL DEFAULT ''"),
            ("contact_info", "ALTER TABLE issue_reports ADD COLUMN contact_info TEXT NOT NULL DEFAULT ''"),
            ("screenshot_data_url", "ALTER TABLE issue_reports ADD COLUMN screenshot_data_url TEXT NOT NULL DEFAULT ''"),
        ]:
            if col_name not in rep_cols:
                conn.execute(ddl)
        # Safe additive migrations for vocab_cards (WordRememberWAI FSRS + rich flashcard fields)
        vc_cols = {row["name"] for row in conn.execute("PRAGMA table_info(vocab_cards)").fetchall()}
        for col_name, ddl in [
            ("deck_id", "ALTER TABLE vocab_cards ADD COLUMN deck_id TEXT NOT NULL DEFAULT 'context'"),
            ("phonetic", "ALTER TABLE vocab_cards ADD COLUMN phonetic TEXT NOT NULL DEFAULT ''"),
            ("pos", "ALTER TABLE vocab_cards ADD COLUMN pos TEXT NOT NULL DEFAULT ''"),
            ("meaning_en", "ALTER TABLE vocab_cards ADD COLUMN meaning_en TEXT NOT NULL DEFAULT ''"),
            ("collocations", "ALTER TABLE vocab_cards ADD COLUMN collocations TEXT NOT NULL DEFAULT ''"),
            ("roots_affixes", "ALTER TABLE vocab_cards ADD COLUMN roots_affixes TEXT NOT NULL DEFAULT ''"),
            ("confusable_words", "ALTER TABLE vocab_cards ADD COLUMN confusable_words TEXT NOT NULL DEFAULT ''"),
            ("mnemonic", "ALTER TABLE vocab_cards ADD COLUMN mnemonic TEXT NOT NULL DEFAULT ''"),
            ("state", "ALTER TABLE vocab_cards ADD COLUMN state TEXT NOT NULL DEFAULT 'new'"),
            ("stability", "ALTER TABLE vocab_cards ADD COLUMN stability REAL NOT NULL DEFAULT 0.0"),
            ("difficulty", "ALTER TABLE vocab_cards ADD COLUMN difficulty REAL NOT NULL DEFAULT 5.0"),
            ("lapses", "ALTER TABLE vocab_cards ADD COLUMN lapses INTEGER NOT NULL DEFAULT 0"),
            ("last_review_at", "ALTER TABLE vocab_cards ADD COLUMN last_review_at TEXT NOT NULL DEFAULT ''"),
        ]:
            if col_name not in vc_cols:
                conn.execute(ddl)
        # Deduplicate any pre-existing repeated vocab_cards per (user_id, LOWER(TRIM(word)))
        # Keep the card with highest reviews_count, richest phonetic/meaning, and earliest rowid
        conn.execute(
            """
            DELETE FROM vocab_cards
            WHERE id NOT IN (
                SELECT id FROM (
                    SELECT
                        id,
                        ROW_NUMBER() OVER (
                            PARTITION BY user_id, LOWER(TRIM(word))
                            ORDER BY
                                reviews_count DESC,
                                CASE WHEN phonetic != '' THEN 1 ELSE 0 END DESC,
                                LENGTH(meaning) DESC,
                                created_at ASC,
                                id ASC
                        ) AS rn
                    FROM vocab_cards
                )
                WHERE rn = 1
            )
            """
        )
        mistake_cols = {row["name"] for row in conn.execute("PRAGMA table_info(mistakes)").fetchall()}
        for col_name, ddl in [
            ("next_review_at", "ALTER TABLE mistakes ADD COLUMN next_review_at TEXT NOT NULL DEFAULT ''"),
            ("last_reviewed_at", "ALTER TABLE mistakes ADD COLUMN last_reviewed_at TEXT NOT NULL DEFAULT ''"),
            ("resolved", "ALTER TABLE mistakes ADD COLUMN resolved INTEGER NOT NULL DEFAULT 0"),
            ("resolved_at", "ALTER TABLE mistakes ADD COLUMN resolved_at TEXT NOT NULL DEFAULT ''"),
        ]:
            if col_name not in mistake_cols:
                conn.execute(ddl)
        notif_cols = {row["name"] for row in conn.execute("PRAGMA table_info(notification_settings)").fetchall()}
        for col_name, ddl in [
            ("notify_on_auto_log", "ALTER TABLE notification_settings ADD COLUMN notify_on_auto_log INTEGER NOT NULL DEFAULT 1"),
            ("auto_log_slack", "ALTER TABLE notification_settings ADD COLUMN auto_log_slack INTEGER NOT NULL DEFAULT 1"),
            ("auto_log_email", "ALTER TABLE notification_settings ADD COLUMN auto_log_email INTEGER NOT NULL DEFAULT 1"),
            ("auto_log_mobile", "ALTER TABLE notification_settings ADD COLUMN auto_log_mobile INTEGER NOT NULL DEFAULT 0"),
            ("auto_log_wechat", "ALTER TABLE notification_settings ADD COLUMN auto_log_wechat INTEGER NOT NULL DEFAULT 0"),
            ("notify_on_manual_report", "ALTER TABLE notification_settings ADD COLUMN notify_on_manual_report INTEGER NOT NULL DEFAULT 1"),
            ("manual_report_slack", "ALTER TABLE notification_settings ADD COLUMN manual_report_slack INTEGER NOT NULL DEFAULT 1"),
            ("manual_report_email", "ALTER TABLE notification_settings ADD COLUMN manual_report_email INTEGER NOT NULL DEFAULT 1"),
            ("manual_report_mobile", "ALTER TABLE notification_settings ADD COLUMN manual_report_mobile INTEGER NOT NULL DEFAULT 0"),
            ("manual_report_wechat", "ALTER TABLE notification_settings ADD COLUMN manual_report_wechat INTEGER NOT NULL DEFAULT 0"),
        ]:
            if col_name not in notif_cols:
                conn.execute(ddl)
        _seed_if_empty(conn)
        conn.commit()
    finally:
        conn.close()


def _utc_now(days_offset: int = 0) -> str:
    return (datetime.now(timezone.utc) + timedelta(days=days_offset)).isoformat()


def _seed_if_empty(conn: sqlite3.Connection) -> None:
    # Seed sample generated CET-6 mock exam (shared across all testers)
    exam_count = conn.execute("SELECT COUNT(*) AS c FROM exams").fetchone()["c"]
    exam_id = "cet6-mock-demo-001"
    if exam_count == 0 and SAMPLE_EXAM_PATH.exists():
        payload: Dict[str, Any] = json.loads(SAMPLE_EXAM_PATH.read_text(encoding="utf-8"))
        exam_id = payload.get("id", exam_id)
        conn.execute(
            """
            INSERT INTO exams (id, title, source, quality_score, payload_json, created_at)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (
                exam_id,
                payload.get("title", "CET-6 Original Mock Exam #1"),
                "generated",
                92.73,
                json.dumps(payload, ensure_ascii=False),
                _utc_now(-10),
            ),
        )

    ensure_user_seeded(conn, "default-user")


def ensure_user_seeded(conn: sqlite3.Connection, user_id: str) -> None:
    """Create an isolated, pre-seeded workspace for a new tester session if not present."""
    user = conn.execute("SELECT id FROM users WHERE id = ?", (user_id,)).fetchone()
    if user:
        return

    with _SEED_LOCK:
        user = conn.execute("SELECT id FROM users WHERE id = ?", (user_id,)).fetchone()
        if user:
            return
        _seed_user_locked(conn, user_id)


def _seed_user_locked(conn: sqlite3.Connection, user_id: str) -> None:

    exam_row = conn.execute("SELECT id FROM exams LIMIT 1").fetchone()
    exam_id = exam_row["id"] if exam_row else "cet6-mock-demo-001"
    id_suffix = "seed" if user_id == "default-user" else user_id

    exam_date = (datetime.now(timezone.utc) + timedelta(days=35)).date().isoformat()
    weekday_defaults = {
        "Mon": 40,
        "Tue": 40,
        "Wed": 45,
        "Thu": 40,
        "Fri": 45,
        "Sat": 75,
        "Sun": 75,
    }
    conn.execute(
        """
        INSERT INTO users (
            id, name, target_score, exam_date, persona_version,
            avg_daily_minutes, weekday_minutes_json, estimated_score, pdca_stage, created_at
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            user_id,
            "Alex Chen" if user_id == "default-user" else "CET-6 Student",
            425,
            exam_date,
            "V1_CRAMMER",
            45,
            json.dumps(weekday_defaults),
            398,
            "PLAN",
            _utc_now(-14),
        ),
    )

    # Seed historical attempts for Score History, Comparison, Analysis & Drill-Down
    att_count = conn.execute("SELECT COUNT(*) AS c FROM attempts WHERE user_id = ?", (user_id,)).fetchone()["c"]
    if att_count == 0:
        seed_attempts = [
            (
                f"att-{id_suffix}-1",
                user_id,
                exam_id,
                "diagnostic",
                "all",
                368,
                {
                    "writing": 56.0,
                    "listening": 118.0,
                    "reading": 134.0,
                    "translation": 60.0,
                    "subsections": {
                        "listening.long_conversations": 0.63,
                        "listening.passages": 0.57,
                        "listening.lectures": 0.30,
                        "reading_a_banked_cloze": 0.50,
                        "reading_b_matching": 0.60,
                        "reading_c_careful": 0.50,
                    },
                    "error_tags": {
                        "signpost": 4,
                        "inference": 3,
                        "vocab": 3,
                        "pacing": 2,
                        "grammar": 2,
                    },
                    "avg_sec_per_q": {"listening": 13.0, "reading": 94.0},
                },
                900,
                _utc_now(-12),
            ),
            (
                f"att-{id_suffix}-2",
                user_id,
                exam_id,
                "section_drill",
                "all",
                384,
                {
                    "writing": 62.0,
                    "listening": 124.0,
                    "reading": 136.0,
                    "translation": 62.0,
                    "subsections": {
                        "listening.long_conversations": 0.75,
                        "listening.passages": 0.57,
                        "listening.lectures": 0.40,
                        "reading_a_banked_cloze": 0.50,
                        "reading_b_matching": 0.70,
                        "reading_c_careful": 0.60,
                    },
                    "error_tags": {
                        "signpost": 3,
                        "inference": 3,
                        "vocab": 2,
                        "pacing": 2,
                        "grammar": 1,
                    },
                    "avg_sec_per_q": {"listening": 13.0, "reading": 86.0},
                },
                1680,
                _utc_now(-6),
            ),
            (
                f"att-{id_suffix}-3",
                user_id,
                exam_id,
                "section_drill",
                "all",
                398,
                {
                    "writing": 65.0,
                    "listening": 129.0,
                    "reading": 140.0,
                    "translation": 64.0,
                    "subsections": {
                        "listening.long_conversations": 0.75,
                        "listening.passages": 0.71,
                        "listening.lectures": 0.40,
                        "reading_a_banked_cloze": 0.60,
                        "reading_b_matching": 0.70,
                        "reading_c_careful": 0.60,
                    },
                    "error_tags": {
                        "signpost": 3,
                        "inference": 2,
                        "vocab": 2,
                        "pacing": 1,
                        "grammar": 1,
                    },
                    "avg_sec_per_q": {"listening": 13.0, "reading": 82.0},
                },
                1800,
                _utc_now(-2),
            ),
        ]
        for row in seed_attempts:
            conn.execute(
                """
                INSERT INTO attempts (
                    id, user_id, exam_id, mode, section, total_score_710,
                    section_scores_json, duration_sec, answers_json, feedback_json, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, '{}', '{}', ?)
                """,
                (
                    row[0],
                    row[1],
                    row[2],
                    row[3],
                    row[4],
                    row[5],
                    json.dumps(row[6]),
                    row[7],
                    row[8],
                ),
            )

    # Seed mistakes for drill-down & Mistake Book
    mistake_count = conn.execute("SELECT COUNT(*) AS c FROM mistakes WHERE user_id = ?", (user_id,)).fetchone()["c"]
    if mistake_count == 0:
        seed_mistakes = [
            (
                f"mk-{id_suffix}-1",
                user_id,
                exam_id,
                "listening",
                "listening.lectures",
                16,
                "What main limitation do researchers note when evaluating urban heat-island sensors?",
                "C",
                "A",
                "signpost",
                "Listen for the contrast signpost 'however' where the lecturer points out sparse rooftop sensor calibration.",
                {"item_id": "lec-1", "focus_line_index": 3, "speed": 1.0},
                0,
                0,
                _utc_now(-2),
            ),
            (
                f"mk-{id_suffix}-2",
                user_id,
                exam_id,
                "reading",
                "reading_c_careful",
                46,
                "How have metropolitan transport authorities recently reframed fare policy?",
                "A",
                "B",
                "inference",
                "Paragraph 1 contrasts legacy accounting views with viewing fares as a behavioral lever for congestion and emissions.",
                {},
                1,
                0,
                _utc_now(-2),
            ),
            (
                f"mk-{id_suffix}-3",
                user_id,
                exam_id,
                "reading",
                "reading_a_banked_cloze",
                27,
                "Banked Cloze #27: selecting the verb matching 'researchers tried to ___ public concerns'.",
                "D",
                "A",
                "vocab",
                "'allayed' collocates with 'concerns' (to diminish or put fears to rest).",
                {},
                0,
                0,
                _utc_now(-4),
            ),
        ]
        for mk in seed_mistakes:
            conn.execute(
                """
                INSERT INTO mistakes (
                    id, user_id, exam_id, section, subsection, question_number,
                    prompt_snippet, user_answer, correct_answer, error_type,
                    explanation, audio_ref_json, consecutive_correct, mastered, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    mk[0],
                    mk[1],
                    mk[2],
                    mk[3],
                    mk[4],
                    mk[5],
                    mk[6],
                    mk[7],
                    mk[8],
                    mk[9],
                    mk[10],
                    json.dumps(mk[11]),
                    mk[12],
                    mk[13],
                    mk[14],
                ),
            )

    # Seed context-linked SRS vocabulary cards
    vocab_count = conn.execute("SELECT COUNT(*) AS c FROM vocab_cards WHERE user_id = ?", (user_id,)).fetchone()["c"]
    if vocab_count == 0:
        seed_vocab = [
            (
                f"vc-{id_suffix}-1",
                user_id,
                "allayed",
                "v. 减轻，平息（担忧/恐惧）",
                "Transparent emissions reports allayed public concerns about the new transit pricing model.",
                "reading",
                27,
                {},
                1.0,
                2.5,
                _utc_now(0),
                1,
                _utc_now(-3),
            ),
            (
                f"vc-{id_suffix}-2",
                user_id,
                "behavioral lever",
                "n. 行为杠杆，引导行为的调节手段",
                "Metropolitan authorities now view fare structures as a behavioral lever to influence congestion.",
                "reading",
                46,
                {},
                2.0,
                2.5,
                _utc_now(0),
                2,
                _utc_now(-2),
            ),
            (
                f"vc-{id_suffix}-3",
                user_id,
                "tangible bottleneck",
                "n. 切实的瓶颈，具体制约环节",
                "Pairing rider wait-time logs with battery efficiency addresses a tangible bottleneck.",
                "listening",
                1,
                {"item_id": "lc-1", "focus_line_index": 2},
                1.0,
                2.5,
                _utc_now(0),
                1,
                _utc_now(-2),
            ),
        ]
        for vc in seed_vocab:
            conn.execute(
                """
                INSERT INTO vocab_cards (
                    id, user_id, word, meaning, source_sentence, section,
                    question_number, audio_ref_json, interval_days, ease_factor,
                    next_review_at, reviews_count, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    vc[0],
                    vc[1],
                    vc[2],
                    vc[3],
                    vc[4],
                    vc[5],
                    vc[6],
                    json.dumps(vc[7]),
                    vc[8],
                    vc[9],
                    vc[10],
                    vc[11],
                    vc[12],
                ),
            )
    conn.commit()
