"""Admin Console backend: centralized App Configurations, editable RBAC Permissions, and Data Analysis Engine."""

from __future__ import annotations

import json
import re
import sqlite3
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional

from .auth import ROLE_PERMISSIONS

ALL_PERMISSIONS: List[str] = [
    "practice:read",
    "practice:submit",
    "chat:use",
    "account:manage",
    "oauth:link",
    "content:manage",
    "users:read",
    "users:manage_roles",
    "users:toggle_active",
    "rbac:manage",
    "analytics:read",
    "config:manage",
]

DEFAULT_APP_CONFIG: Dict[str, Any] = {
    "free_ai_coach_daily_minutes": 15,
    "default_answer_retention_days": 30,
    "default_storage_limit_mb": 100,
    "allow_guest_mode": True,
    "oauth_allow_sandbox": True,
    "payments_allow_sandbox": True,
    "plan_price_pro_monthly_cny": 19,
    "plan_price_pro_season_cny": 49,
    "plan_price_pro_yearly_cny": 129,
    "app_banner_notice": "",
}

ADMIN_PRESET_QUERIES: List[Dict[str, str]] = [
    {
        "id": "top_students",
        "title": "Top Scoring Users & Plans",
        "description": "Users ranked by estimated CET-6 score with role, plan tier, and attempt count",
        "sql": (
            "SELECT u.id, u.name, u.role, u.plan_tier, u.estimated_score, u.target_score, "
            "COUNT(a.id) AS attempts "
            "FROM users u LEFT JOIN attempts a ON a.user_id = u.id "
            "GROUP BY u.id ORDER BY u.estimated_score DESC LIMIT 50"
        ),
    },
    {
        "id": "section_accuracy",
        "title": "Section Performance Breakdown",
        "description": "Attempt volume and average 710-scale score per CET-6 section",
        "sql": (
            "SELECT section, COUNT(*) AS attempts, "
            "ROUND(AVG(total_score_710), 1) AS avg_score_710, "
            "ROUND(AVG(duration_sec) / 60.0, 1) AS avg_minutes "
            "FROM attempts GROUP BY section ORDER BY attempts DESC"
        ),
    },
    {
        "id": "top_mistakes",
        "title": "Most Frequent Mistake Types",
        "description": "Top CET-6 error patterns across all students",
        "sql": (
            "SELECT section, error_type, COUNT(*) AS count "
            "FROM mistakes GROUP BY section, error_type ORDER BY count DESC LIMIT 30"
        ),
    },
    {
        "id": "revenue_by_provider",
        "title": "Payment Orders & Revenue by Provider",
        "description": "WeChat Pay vs Alipay order counts and paid revenue (CNY)",
        "sql": (
            "SELECT provider, status, COUNT(*) AS orders, "
            "ROUND(SUM(amount_fen) / 100.0, 2) AS total_cny "
            "FROM payment_orders GROUP BY provider, status ORDER BY total_cny DESC"
        ),
    },
    {
        "id": "ai_coach_usage",
        "title": "Daily AI Coach Usage by User",
        "description": "Recent daily AI Coach usage minutes per user",
        "sql": (
            "SELECT c.usage_date, c.user_id, u.name, u.plan_tier, "
            "ROUND(c.used_seconds / 60.0, 1) AS used_minutes "
            "FROM chat_daily_usage c LEFT JOIN users u ON u.id = c.user_id "
            "ORDER BY c.usage_date DESC, c.used_seconds DESC LIMIT 50"
        ),
    },
    {
        "id": "storage_by_user",
        "title": "Answer Storage Usage by User",
        "description": "Saved answer counts and estimated KB per user",
        "sql": (
            "SELECT user_id, COUNT(*) AS saved_items, "
            "ROUND(SUM(LENGTH(answers_json)) / 1024.0, 2) AS saved_kb "
            "FROM saved_answers GROUP BY user_id ORDER BY saved_kb DESC LIMIT 50"
        ),
    },
]


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


# ---------------------------------------------------------------------------
# App Configurations
# ---------------------------------------------------------------------------

def get_app_config(conn: sqlite3.Connection) -> Dict[str, Any]:
    cfg = dict(DEFAULT_APP_CONFIG)
    rows = conn.execute("SELECT key, value_json FROM app_config").fetchall()
    for r in rows:
        if r["key"] in cfg:
            try:
                cfg[r["key"]] = json.loads(r["value_json"])
            except Exception:
                pass
    return cfg


def update_app_config(
    conn: sqlite3.Connection,
    patch: Dict[str, Any],
    actor_name: str = "admin",
) -> Dict[str, Any]:
    now = _now_iso()
    for key, val in patch.items():
        if key not in DEFAULT_APP_CONFIG:
            continue
        if key == "free_ai_coach_daily_minutes":
            val = max(1, min(1440, int(val)))
        elif key == "default_answer_retention_days":
            val = int(val) if int(val) in (7, 30, 180, 365) else 30
        elif key == "default_storage_limit_mb":
            val = max(1, min(10240, int(val)))
        elif key in ("allow_guest_mode", "oauth_allow_sandbox", "payments_allow_sandbox"):
            val = bool(val)
        elif key.startswith("plan_price_"):
            val = max(1, min(9999, int(val)))
        elif key == "app_banner_notice":
            val = str(val or "").strip()[:240]

        conn.execute(
            """
            INSERT INTO app_config (key, value_json, updated_at, updated_by)
            VALUES (?, ?, ?, ?)
            ON CONFLICT(key) DO UPDATE SET
                value_json = excluded.value_json,
                updated_at = excluded.updated_at,
                updated_by = excluded.updated_by
            """,
            (key, json.dumps(val), now, actor_name),
        )
    conn.commit()
    return get_app_config(conn)


# ---------------------------------------------------------------------------
# Editable RBAC Role-Permission Matrix
# ---------------------------------------------------------------------------

def get_effective_role_permissions(conn: sqlite3.Connection) -> Dict[str, List[str]]:
    matrix: Dict[str, List[str]] = {
        role: list(perms) for role, perms in ROLE_PERMISSIONS.items()
    }
    # Ensure admin includes analytics:read and config:manage by default
    for extra in ("analytics:read", "config:manage"):
        if extra not in matrix["admin"]:
            matrix["admin"].append(extra)

    rows = conn.execute("SELECT role, permissions_json FROM role_permissions").fetchall()
    for r in rows:
        role = r["role"]
        if role in matrix:
            try:
                loaded = json.loads(r["permissions_json"])
                if isinstance(loaded, list):
                    valid = [p for p in loaded if p in ALL_PERMISSIONS]
                    if role == "admin":
                        for required in ("rbac:manage", "users:read", "users:manage_roles", "config:manage"):
                            if required not in valid:
                                valid.append(required)
                    matrix[role] = valid
            except Exception:
                pass
    return matrix


def update_role_permissions(
    conn: sqlite3.Connection,
    role: str,
    permissions: List[str],
    actor_name: str = "admin",
) -> Dict[str, List[str]]:
    if role not in ROLE_PERMISSIONS:
        raise ValueError(f"Unknown role: {role}")
    cleaned = []
    for p in permissions:
        if p in ALL_PERMISSIONS and p not in cleaned:
            cleaned.append(p)
    if role == "admin":
        for required in ("rbac:manage", "users:read", "users:manage_roles", "config:manage", "analytics:read"):
            if required not in cleaned:
                cleaned.append(required)

    conn.execute(
        """
        INSERT INTO role_permissions (role, permissions_json, updated_at, updated_by)
        VALUES (?, ?, ?, ?)
        ON CONFLICT(role) DO UPDATE SET
            permissions_json = excluded.permissions_json,
            updated_at = excluded.updated_at,
            updated_by = excluded.updated_by
        """,
        (role, json.dumps(cleaned), _now_iso(), actor_name),
    )
    conn.commit()
    return get_effective_role_permissions(conn)


def reset_role_permissions(conn: sqlite3.Connection) -> Dict[str, List[str]]:
    conn.execute("DELETE FROM role_permissions")
    conn.commit()
    return get_effective_role_permissions(conn)


def admin_set_user_plan(
    conn: sqlite3.Connection,
    user_id: str,
    plan_tier: str,
    duration_days: int = 30,
) -> Dict[str, Any]:
    if plan_tier not in ("free", "pro_monthly", "pro_season", "pro_yearly"):
        raise ValueError("Invalid plan tier.")
    if plan_tier == "free":
        expires_at = ""
    else:
        days = max(1, min(3650, int(duration_days)))
        expires_at = (datetime.now(timezone.utc) + timedelta(days=days)).isoformat()
    conn.execute(
        "UPDATE users SET plan_tier = ?, plan_expires_at = ? WHERE id = ?",
        (plan_tier, expires_at, user_id),
    )
    conn.commit()
    return {"user_id": user_id, "plan_tier": plan_tier, "plan_expires_at": expires_at}


# ---------------------------------------------------------------------------
# Admin Data Analysis Engine
# ---------------------------------------------------------------------------

def get_admin_analytics_overview(conn: sqlite3.Connection) -> Dict[str, Any]:
    now = datetime.now(timezone.utc)
    now_iso = now.isoformat()

    total_users = conn.execute("SELECT COUNT(*) FROM users").fetchone()[0]
    registered_users = conn.execute(
        "SELECT COUNT(*) FROM users WHERE username != '' OR role != 'guest'"
    ).fetchone()[0]
    pro_users = conn.execute(
        "SELECT COUNT(*) FROM users WHERE plan_tier != 'free' AND plan_expires_at > ?",
        (now_iso,),
    ).fetchone()[0]

    total_attempts = conn.execute("SELECT COUNT(*) FROM attempts").fetchone()[0]
    full_mocks = conn.execute(
        "SELECT COUNT(*) FROM attempts WHERE mode = 'full_mock'"
    ).fetchone()[0]
    avg_score_row = conn.execute("SELECT AVG(estimated_score) FROM users").fetchone()
    avg_estimated_score = round(float(avg_score_row[0] or 0.0), 1)

    rev_row = conn.execute(
        "SELECT COUNT(*), COALESCE(SUM(amount_fen), 0) FROM payment_orders WHERE status = 'paid'"
    ).fetchone()
    paid_orders = int(rev_row[0] or 0)
    total_revenue_cny = round(int(rev_row[1] or 0) / 100.0, 2)

    open_p0_p1 = conn.execute(
        "SELECT COUNT(*) FROM issue_reports WHERE priority IN ('P0', 'P1') AND status NOT IN ('deployed', 'rejected')"
    ).fetchone()[0]
    total_reports = conn.execute("SELECT COUNT(*) FROM issue_reports").fetchone()[0]

    storage_bytes = conn.execute(
        "SELECT COALESCE(SUM(LENGTH(answers_json)), 0) FROM saved_answers"
    ).fetchone()[0]

    # Role distribution
    role_rows = conn.execute(
        "SELECT role, COUNT(*) AS cnt FROM users GROUP BY role ORDER BY cnt DESC"
    ).fetchall()
    role_breakdown = [{"role": r["role"], "count": r["cnt"]} for r in role_rows]

    # Score distribution buckets
    score_buckets = [
        {"bucket": "<380", "count": 0},
        {"bucket": "380-424", "count": 0},
        {"bucket": "425-499", "count": 0},
        {"bucket": "500-549", "count": 0},
        {"bucket": "550+", "count": 0},
    ]
    for u in conn.execute("SELECT estimated_score FROM users").fetchall():
        sc = float(u["estimated_score"] or 0)
        if sc < 380:
            score_buckets[0]["count"] += 1
        elif sc < 425:
            score_buckets[1]["count"] += 1
        elif sc < 500:
            score_buckets[2]["count"] += 1
        elif sc < 550:
            score_buckets[3]["count"] += 1
        else:
            score_buckets[4]["count"] += 1

    # Section performance
    sec_rows = conn.execute(
        """
        SELECT section, COUNT(*) AS attempts,
               ROUND(AVG(total_score_710), 1) AS avg_scaled_score,
               ROUND(AVG(total_score_710) * 100.0 / 710.0, 1) AS avg_pct
        FROM attempts
        GROUP BY section
        ORDER BY attempts DESC
        """
    ).fetchall()
    section_performance = [dict(r) for r in sec_rows]

    # Top mistake error types
    mk_rows = conn.execute(
        """
        SELECT section, error_type AS error_tag, COUNT(*) AS count
        FROM mistakes
        GROUP BY section, error_type
        ORDER BY count DESC
        LIMIT 10
        """
    ).fetchall()
    top_mistakes = [dict(r) for r in mk_rows]

    # Daily attempts trend (last 14 days)
    trend_rows = conn.execute(
        """
        SELECT substr(created_at, 1, 10) AS day, COUNT(*) AS attempts,
               ROUND(AVG(total_score_710), 1) AS avg_score
        FROM attempts
        GROUP BY substr(created_at, 1, 10)
        ORDER BY day DESC
        LIMIT 14
        """
    ).fetchall()
    daily_trend = list(reversed([dict(r) for r in trend_rows]))

    # Revenue by provider
    prov_rows = conn.execute(
        """
        SELECT provider, COUNT(*) AS orders,
               ROUND(COALESCE(SUM(amount_fen), 0) / 100.0, 2) AS revenue_cny
        FROM payment_orders
        WHERE status = 'paid'
        GROUP BY provider
        """
    ).fetchall()
    revenue_by_provider = [dict(r) for r in prov_rows]

    # AI Coach usage today
    today = now.strftime("%Y-%m-%d")
    coach_row = conn.execute(
        "SELECT COUNT(*), COALESCE(SUM(used_seconds), 0) FROM chat_daily_usage WHERE usage_date = ?",
        (today,),
    ).fetchone()

    return {
        "kpis": {
            "total_users": total_users,
            "registered_users": registered_users,
            "pro_users": pro_users,
            "pro_conversion_pct": round((pro_users / total_users) * 100.0, 1) if total_users else 0.0,
            "total_attempts": total_attempts,
            "full_mocks": full_mocks,
            "avg_estimated_score": avg_estimated_score,
            "paid_orders": paid_orders,
            "total_revenue_cny": total_revenue_cny,
            "open_p0_p1_issues": open_p0_p1,
            "total_issues": total_reports,
            "saved_answers_kb": round(int(storage_bytes) / 1024.0, 2),
            "ai_coach_active_users_today": int(coach_row[0] or 0),
            "ai_coach_minutes_today": round(int(coach_row[1] or 0) / 60.0, 1),
        },
        "role_breakdown": role_breakdown,
        "score_distribution": score_buckets,
        "section_performance": section_performance,
        "top_mistakes": top_mistakes,
        "daily_trend": daily_trend,
        "revenue_by_provider": revenue_by_provider,
        "preset_queries": ADMIN_PRESET_QUERIES,
    }


_FORBIDDEN_SQL_RE = re.compile(
    r"\b(INSERT|UPDATE|DELETE|DROP|ALTER|CREATE|REPLACE|TRUNCATE|ATTACH|DETACH|PRAGMA|VACUUM|REINDEX)\b",
    re.IGNORECASE,
)


def run_readonly_analytics_query(
    conn: sqlite3.Connection,
    sql: str,
    max_rows: int = 200,
) -> Dict[str, Any]:
    cleaned = (sql or "").strip().rstrip(";").strip()
    if not cleaned:
        raise ValueError("SQL query cannot be empty.")
    if ";" in cleaned:
        raise ValueError("Only a single read-only SELECT statement is allowed.")
    upper_start = cleaned.lstrip("(").upper()
    if not (upper_start.startswith("SELECT") or upper_start.startswith("WITH")):
        raise ValueError("Only read-only SELECT queries are permitted in the Data Analysis tool.")
    if _FORBIDDEN_SQL_RE.search(cleaned):
        raise ValueError("Write or schema-modifying SQL keywords are blocked.")

    cur = conn.execute(cleaned)
    columns = [desc[0] for desc in (cur.description or [])]
    fetched = cur.fetchmany(max_rows + 1)
    truncated = len(fetched) > max_rows
    rows = [[row[i] for i in range(len(columns))] for row in fetched[:max_rows]]
    return {
        "columns": columns,
        "rows": rows,
        "row_count": len(rows),
        "truncated": truncated,
    }
