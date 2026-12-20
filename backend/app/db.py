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
    target_score INTEGER NOT NULL DEFAULT 425,
    exam_date TEXT NOT NULL,
    persona_version TEXT NOT NULL DEFAULT 'V1_CRAMMER',
    avg_daily_minutes INTEGER NOT NULL DEFAULT 45,
    weekday_minutes_json TEXT NOT NULL DEFAULT '{}',
    estimated_score INTEGER NOT NULL DEFAULT 392,
    pdca_stage TEXT NOT NULL DEFAULT 'PLAN',
    chat_retention_days INTEGER NOT NULL DEFAULT 30,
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
        # Safe additive migration for existing SQLite databases
        cols = {row["name"] for row in conn.execute("PRAGMA table_info(users)").fetchall()}
        if "chat_retention_days" not in cols:
            conn.execute("ALTER TABLE users ADD COLUMN chat_retention_days INTEGER NOT NULL DEFAULT 30")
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
