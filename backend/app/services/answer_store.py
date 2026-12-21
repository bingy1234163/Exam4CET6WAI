"""Per-user answer & exam history persistence with configurable retention and FIFO storage quota."""

from __future__ import annotations

import json
import os
import secrets
import sqlite3
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional

ALLOWED_RETENTION_DAYS = (7, 30, 180, 365)  # 1 week, 1 month, 6 months, 1 year
DEFAULT_STORAGE_LIMIT_MB = int(os.environ.get("USER_STORAGE_LIMIT_MB", "100"))


def _utc_now(days: int = 0) -> str:
    return (datetime.now(timezone.utc) + timedelta(days=days)).isoformat()


def get_user_storage_config(conn: sqlite3.Connection, user_id: str) -> Dict[str, int]:
    row = conn.execute(
        "SELECT answer_retention_days, storage_limit_mb FROM users WHERE id = ?",
        (user_id,),
    ).fetchone()
    retention_days = int(row["answer_retention_days"]) if row and row["answer_retention_days"] else 30
    limit_mb = int(row["storage_limit_mb"]) if row and row["storage_limit_mb"] else DEFAULT_STORAGE_LIMIT_MB
    return {
        "answer_retention_days": retention_days,
        "storage_limit_mb": max(1, limit_mb),
    }


def estimate_user_storage_bytes(conn: sqlite3.Connection, user_id: str) -> int:
    """Estimate total stored answer + exam history bytes for a single user."""
    saved_bytes = conn.execute(
        "SELECT COALESCE(SUM(byte_size), 0) AS b FROM saved_answers WHERE user_id = ?",
        (user_id,),
    ).fetchone()["b"]
    attempt_bytes = conn.execute(
        """
        SELECT COALESCE(SUM(LENGTH(CAST(answers_json AS BLOB)) + LENGTH(CAST(feedback_json AS BLOB))), 0) AS b
        FROM attempts
        WHERE user_id = ?
        """,
        (user_id,),
    ).fetchone()["b"]
    return int(saved_bytes or 0) + int(attempt_bytes or 0)


def prune_expired_answers(conn: sqlite3.Connection, user_id: str) -> int:
    """Remove saved answers past their expiration timestamp (answers stay for back-check until expired)."""
    now_iso = _utc_now()
    cur = conn.execute(
        "DELETE FROM saved_answers WHERE user_id = ? AND expires_at <= ?",
        (user_id, now_iso),
    )
    return cur.rowcount


def enforce_user_storage_quota(
    conn: sqlite3.Connection,
    user_id: str,
    limit_bytes_override: Optional[int] = None,
) -> Dict[str, int]:
    """Remove oldest saved answers / exam history records if user storage exceeds the configured limit."""
    cfg = get_user_storage_config(conn, user_id)
    limit_bytes = (
        int(limit_bytes_override)
        if limit_bytes_override is not None
        else cfg["storage_limit_mb"] * 1024 * 1024
    )
    evicted = 0
    total_bytes = estimate_user_storage_bytes(conn, user_id)

    while total_bytes > limit_bytes:
        # Pick the oldest record across saved_answers and attempts
        oldest_saved = conn.execute(
            "SELECT id, updated_at AS ts, byte_size FROM saved_answers WHERE user_id = ? ORDER BY updated_at ASC LIMIT 1",
            (user_id,),
        ).fetchone()
        oldest_attempt = conn.execute(
            """
            SELECT id, created_at AS ts,
                   (LENGTH(CAST(answers_json AS BLOB)) + LENGTH(CAST(feedback_json AS BLOB))) AS byte_size
            FROM attempts
            WHERE user_id = ?
            ORDER BY created_at ASC
            LIMIT 1
            """,
            (user_id,),
        ).fetchone()

        if not oldest_saved and not oldest_attempt:
            break

        evict_saved = False
        if oldest_saved and oldest_attempt:
            evict_saved = oldest_saved["ts"] <= oldest_attempt["ts"]
        elif oldest_saved:
            evict_saved = True

        if evict_saved and oldest_saved:
            conn.execute("DELETE FROM saved_answers WHERE id = ?", (oldest_saved["id"],))
            total_bytes = max(0, total_bytes - int(oldest_saved["byte_size"] or 0))
            evicted += 1
        elif oldest_attempt:
            conn.execute("DELETE FROM attempts WHERE id = ?", (oldest_attempt["id"],))
            total_bytes = max(0, total_bytes - int(oldest_attempt["byte_size"] or 0))
            evicted += 1
        else:
            break

    return {
        "evicted_count": evicted,
        "estimated_bytes": estimate_user_storage_bytes(conn, user_id),
        "limit_bytes": limit_bytes,
    }


def get_answer_settings(conn: sqlite3.Connection, user_id: str) -> Dict[str, Any]:
    prune_expired_answers(conn, user_id)
    conn.commit()
    cfg = get_user_storage_config(conn, user_id)
    used_bytes = estimate_user_storage_bytes(conn, user_id)
    saved_count = conn.execute(
        "SELECT COUNT(*) AS c FROM saved_answers WHERE user_id = ?",
        (user_id,),
    ).fetchone()["c"]
    return {
        "answer_retention_days": cfg["answer_retention_days"],
        "allowed_retention_days": list(ALLOWED_RETENTION_DAYS),
        "storage_limit_mb": cfg["storage_limit_mb"],
        "estimated_bytes": used_bytes,
        "saved_count": int(saved_count or 0),
    }


def update_answer_settings(
    conn: sqlite3.Connection,
    user_id: str,
    answer_retention_days: Optional[int] = None,
    storage_limit_mb: Optional[int] = None,
) -> Dict[str, Any]:
    if answer_retention_days is not None:
        if answer_retention_days not in ALLOWED_RETENTION_DAYS:
            raise ValueError(f"Retention must be one of {ALLOWED_RETENTION_DAYS} days (1w, 1m, 6m, 1y).")
        conn.execute(
            "UPDATE users SET answer_retention_days = ? WHERE id = ?",
            (answer_retention_days, user_id),
        )
        # Recompute expires_at for existing saved records from their updated_at timestamp
        rows = conn.execute(
            "SELECT id, updated_at FROM saved_answers WHERE user_id = ?",
            (user_id,),
        ).fetchall()
        for r in rows:
            try:
                base_dt = datetime.fromisoformat(r["updated_at"].replace("Z", "+00:00"))
            except Exception:
                base_dt = datetime.now(timezone.utc)
            new_exp = (base_dt + timedelta(days=answer_retention_days)).isoformat()
            conn.execute("UPDATE saved_answers SET expires_at = ? WHERE id = ?", (new_exp, r["id"]))

    if storage_limit_mb is not None:
        clamped_mb = max(1, min(10240, int(storage_limit_mb)))
        conn.execute("UPDATE users SET storage_limit_mb = ? WHERE id = ?", (clamped_mb, user_id))

    prune_expired_answers(conn, user_id)
    enforce_user_storage_quota(conn, user_id)
    conn.commit()
    return get_answer_settings(conn, user_id)


def save_user_answers(
    conn: sqlite3.Connection,
    user_id: str,
    scope: str,
    exam_id: str,
    answers: Dict[str, Any],
    subsection: str = "",
    limit_bytes_override: Optional[int] = None,
) -> Dict[str, Any]:
    prune_expired_answers(conn, user_id)
    cfg = get_user_storage_config(conn, user_id)
    now_iso = _utc_now()
    expires_at = _utc_now(days=cfg["answer_retention_days"])
    serialized = json.dumps(answers, ensure_ascii=False)
    byte_size = len(serialized.encode("utf-8"))

    existing = conn.execute(
        """
        SELECT id FROM saved_answers
        WHERE user_id = ? AND scope = ? AND exam_id = ? AND subsection = ?
        """,
        (user_id, scope, exam_id, subsection),
    ).fetchone()
    if existing:
        conn.execute(
            """
            UPDATE saved_answers
            SET answers_json = ?, byte_size = ?, updated_at = ?, expires_at = ?
            WHERE id = ?
            """,
            (serialized, byte_size, now_iso, expires_at, existing["id"]),
        )
    else:
        conn.execute(
            """
            INSERT INTO saved_answers (id, user_id, scope, exam_id, subsection, answers_json, byte_size, updated_at, expires_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                f"ans-{secrets.token_hex(8)}",
                user_id,
                scope,
                exam_id,
                subsection,
                serialized,
                byte_size,
                now_iso,
                expires_at,
            ),
        )

    quota = enforce_user_storage_quota(conn, user_id, limit_bytes_override=limit_bytes_override)
    conn.commit()
    return {
        "scope": scope,
        "exam_id": exam_id,
        "subsection": subsection,
        "byte_size": byte_size,
        "updated_at": now_iso,
        "expires_at": expires_at,
        "retention_days": cfg["answer_retention_days"],
        "estimated_bytes": quota["estimated_bytes"],
        "evicted_count": quota["evicted_count"],
    }


def load_user_answers(
    conn: sqlite3.Connection,
    user_id: str,
    scope: str,
    exam_id: str,
    subsection: str = "",
) -> Optional[Dict[str, Any]]:
    prune_expired_answers(conn, user_id)
    conn.commit()
    row = conn.execute(
        """
        SELECT answers_json, byte_size, updated_at, expires_at
        FROM saved_answers
        WHERE user_id = ? AND scope = ? AND exam_id = ? AND subsection = ?
        """,
        (user_id, scope, exam_id, subsection),
    ).fetchone()
    if not row:
        return None
    return {
        "scope": scope,
        "exam_id": exam_id,
        "subsection": subsection,
        "answers": json.loads(row["answers_json"] or "{}"),
        "byte_size": int(row["byte_size"] or 0),
        "updated_at": row["updated_at"],
        "expires_at": row["expires_at"],
    }


def delete_user_answers(
    conn: sqlite3.Connection,
    user_id: str,
    scope: Optional[str] = None,
    exam_id: Optional[str] = None,
    subsection: Optional[str] = None,
) -> int:
    sql = "DELETE FROM saved_answers WHERE user_id = ?"
    params: List[Any] = [user_id]
    if scope:
        sql += " AND scope = ?"
        params.append(scope)
    if exam_id:
        sql += " AND exam_id = ?"
        params.append(exam_id)
    if subsection is not None:
        sql += " AND subsection = ?"
        params.append(subsection)
    cur = conn.execute(sql, params)
    conn.commit()
    return cur.rowcount
