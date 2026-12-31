"""Authentication, 3rd-party OAuth (WeChat/Google/GitHub), and RBAC permissions service."""

from __future__ import annotations

import hashlib
import hmac
import json
import os
import re
import secrets
import sqlite3
import urllib.parse
import urllib.request
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional, Tuple

from ..db import ensure_user_seeded

# ---------------------------------------------------------------------------
# RBAC Roles & Permissions Matrix
# ---------------------------------------------------------------------------

ROLE_PERMISSIONS: Dict[str, List[str]] = {
    "guest": [
        "practice:read",
        "practice:submit",
        "mock:submit",
        "chat:use",
        "analytics:read",
    ],
    "student": [
        "practice:read",
        "practice:submit",
        "mock:submit",
        "chat:use",
        "analytics:read",
        "account:manage",
        "oauth:link",
        "history:persist_cloud",
    ],
    "teacher": [
        "practice:read",
        "practice:submit",
        "mock:submit",
        "chat:use",
        "analytics:read",
        "account:manage",
        "oauth:link",
        "history:persist_cloud",
        "content:manage",
        "analytics:view_students",
    ],
    "admin": [
        "practice:read",
        "practice:submit",
        "mock:submit",
        "chat:use",
        "analytics:read",
        "account:manage",
        "oauth:link",
        "history:persist_cloud",
        "content:manage",
        "analytics:view_students",
        "users:read",
        "users:manage_roles",
        "users:toggle_active",
        "rbac:manage",
    ],
}

VALID_ROLES = ("guest", "student", "teacher", "admin")

USERNAME_RE = re.compile(r"^[A-Za-z0-9_.-]{3,32}$")
EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
SESSION_TTL_DAYS = 30
OAUTH_STATE_TTL_MINUTES = 10


def get_permissions_for_role(role: str) -> List[str]:
    return list(ROLE_PERMISSIONS.get(role, ROLE_PERMISSIONS["guest"]))


def role_has_permission(role: str, permission: str) -> bool:
    return permission in ROLE_PERMISSIONS.get(role, ROLE_PERMISSIONS["guest"])


# ---------------------------------------------------------------------------
# Password & Token Crypto Helpers (stdlib scrypt + SHA-256 session hashing)
# ---------------------------------------------------------------------------

def _utc_now(days: int = 0, minutes: int = 0) -> str:
    return (datetime.now(timezone.utc) + timedelta(days=days, minutes=minutes)).isoformat()


PBKDF2_ITERATIONS = 260_000


def hash_password(password: str) -> str:
    salt = secrets.token_hex(16)
    dk = hashlib.pbkdf2_hmac(
        "sha256",
        password.encode("utf-8"),
        salt.encode("utf-8"),
        PBKDF2_ITERATIONS,
        dklen=32,
    )
    return f"pbkdf2_sha256${PBKDF2_ITERATIONS}${salt}${dk.hex()}"


def verify_password(password: str, stored_hash: Optional[str]) -> bool:
    if not stored_hash:
        return False
    parts = stored_hash.split("$")
    try:
        if parts[0] == "pbkdf2_sha256" and len(parts) == 4:
            iterations = int(parts[1])
            salt, expected_hex = parts[2], parts[3]
            dk = hashlib.pbkdf2_hmac(
                "sha256",
                password.encode("utf-8"),
                salt.encode("utf-8"),
                iterations,
                dklen=32,
            )
            return hmac.compare_digest(dk.hex(), expected_hex)
        if parts[0] == "scrypt" and len(parts) == 3 and hasattr(hashlib, "scrypt"):
            _, salt, expected_hex = parts
            dk = hashlib.scrypt(
                password.encode("utf-8"),
                salt=salt.encode("utf-8"),
                n=2**14,
                r=8,
                p=1,
                dklen=32,
            )
            return hmac.compare_digest(dk.hex(), expected_hex)
    except Exception:
        return False
    return False


def _hash_token(raw_token: str) -> str:
    return hashlib.sha256(raw_token.encode("utf-8")).hexdigest()


def create_session_token(conn: sqlite3.Connection, user_id: str) -> Tuple[str, str]:
    raw_token = secrets.token_urlsafe(32)
    token_hash = _hash_token(raw_token)
    expires_at = _utc_now(days=SESSION_TTL_DAYS)
    conn.execute(
        "INSERT INTO auth_sessions (token_hash, user_id, expires_at, created_at) VALUES (?, ?, ?, ?)",
        (token_hash, user_id, expires_at, _utc_now()),
    )
    return raw_token, expires_at


def resolve_session_user(conn: sqlite3.Connection, bearer_token: Optional[str]) -> Optional[Dict[str, Any]]:
    if not bearer_token:
        return None
    token_hash = _hash_token(bearer_token.strip())
    row = conn.execute(
        """
        SELECT s.user_id, s.expires_at, u.role, u.is_active, u.is_guest
        FROM auth_sessions s
        JOIN users u ON u.id = s.user_id
        WHERE s.token_hash = ?
        """,
        (token_hash,),
    ).fetchone()
    if not row:
        return None
    now_iso = _utc_now()
    if row["expires_at"] <= now_iso:
        conn.execute("DELETE FROM auth_sessions WHERE token_hash = ?", (token_hash,))
        conn.commit()
        return None
    if not row["is_active"]:
        return None
    return {
        "user_id": row["user_id"],
        "role": row["role"] or "student",
        "is_guest": bool(row["is_guest"]),
        "authenticated": True,
    }


def revoke_session_token(conn: sqlite3.Connection, bearer_token: Optional[str]) -> None:
    if not bearer_token:
        return
    conn.execute("DELETE FROM auth_sessions WHERE token_hash = ?", (_hash_token(bearer_token.strip()),))
    conn.commit()


# ---------------------------------------------------------------------------
# User Serialization & Guest-to-Account Data Claim
# ---------------------------------------------------------------------------

def get_oauth_identities(conn: sqlite3.Connection, user_id: str) -> List[Dict[str, Any]]:
    rows = conn.execute(
        """
        SELECT id, provider, provider_user_id, union_id, display_name, avatar_url, linked_at
        FROM oauth_identities
        WHERE user_id = ?
        ORDER BY linked_at ASC
        """,
        (user_id,),
    ).fetchall()
    return [
        {
            "id": r["id"],
            "provider": r["provider"],
            "provider_user_id": r["provider_user_id"],
            "display_name": r["display_name"],
            "avatar_url": r["avatar_url"],
            "linked_at": r["linked_at"],
        }
        for r in rows
    ]


def serialize_auth_user(conn: sqlite3.Connection, user_id: str, authenticated: bool) -> Dict[str, Any]:
    ensure_user_seeded(conn, user_id)
    row = conn.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()
    role = row["role"] if row and row["role"] in ROLE_PERMISSIONS else ("student" if authenticated else "guest")
    if not authenticated and row and row["is_guest"]:
        role = "guest"
    return {
        "id": row["id"],
        "name": row["name"],
        "username": row["username"] or "",
        "email": row["email"] or "",
        "role": role,
        "permissions": get_permissions_for_role(role),
        "is_active": bool(row["is_active"]),
        "is_guest": not authenticated or bool(row["is_guest"]),
        "authenticated": authenticated,
        "has_password": bool(row["password_hash"]),
        "avatar_url": row["avatar_url"] or "",
        "target_score": int(row["target_score"]),
        "exam_date": row["exam_date"],
        "avg_daily_minutes": int(row["avg_daily_minutes"]),
        "estimated_score": int(row["estimated_score"]),
        "chat_retention_days": int(row["chat_retention_days"]),
        "connected_providers": get_oauth_identities(conn, user_id) if authenticated else [],
        "created_at": row["created_at"],
    }


def _claim_guest_workspace(conn: sqlite3.Connection, guest_user_id: str, target_user_id: str) -> bool:
    """Migrate a guest user's attempts, mistakes, vocab, plans, and chat into a registered account."""
    if not guest_user_id or guest_user_id == target_user_id or guest_user_id == "default-user":
        return False
    guest = conn.execute("SELECT * FROM users WHERE id = ?", (guest_user_id,)).fetchone()
    if not guest or not guest["is_guest"]:
        return False

    # Avoid duplicating vocab_cards (e.g. demo-seeded words) when merging guest into account
    conn.execute(
        """
        DELETE FROM vocab_cards
        WHERE user_id = ?
          AND LOWER(TRIM(word)) IN (
              SELECT LOWER(TRIM(word)) FROM vocab_cards WHERE user_id = ?
          )
        """,
        (guest_user_id, target_user_id),
    )

    for table in ("attempts", "mistakes", "vocab_cards", "chat_messages", "saved_answers"):
        conn.execute(f"UPDATE {table} SET user_id = ? WHERE user_id = ?", (target_user_id, guest_user_id))

    # Avoid unique constraint collision on seen_practice_items
    conn.execute(
        """
        INSERT OR IGNORE INTO seen_practice_items (id, user_id, item_id, subsection, seen_at)
        SELECT id || '-m', ?, item_id, subsection, seen_at FROM seen_practice_items WHERE user_id = ?
        """,
        (target_user_id, guest_user_id),
    )
    conn.execute("DELETE FROM seen_practice_items WHERE user_id = ?", (guest_user_id,))

    # Move study plan and carry forward guest's goals/estimated score
    conn.execute("DELETE FROM study_plans WHERE user_id = ?", (target_user_id,))
    conn.execute("UPDATE study_plans SET user_id = ? WHERE user_id = ?", (target_user_id, guest_user_id))
    conn.execute(
        """
        UPDATE users
        SET target_score = ?, exam_date = ?, avg_daily_minutes = ?,
            weekday_minutes_json = ?, estimated_score = ?, pdca_stage = ?,
            chat_retention_days = ?
        WHERE id = ?
        """,
        (
            guest["target_score"],
            guest["exam_date"],
            guest["avg_daily_minutes"],
            guest["weekday_minutes_json"],
            guest["estimated_score"],
            guest["pdca_stage"],
            guest["chat_retention_days"],
            target_user_id,
        ),
    )
    conn.execute("DELETE FROM users WHERE id = ?", (guest_user_id,))
    return True


def _pick_initial_role(conn: sqlite3.Connection, username: str) -> str:
    """First registered account or configured ADMIN_USERNAME gets admin role; others get student."""
    admin_env = os.environ.get("ADMIN_USERNAME", "").strip().lower()
    if admin_env and username.lower() == admin_env:
        return "admin"
    existing_admins = conn.execute(
        "SELECT COUNT(*) AS c FROM users WHERE is_guest = 0 AND role = 'admin'"
    ).fetchone()["c"]
    if existing_admins == 0:
        return "admin"
    return "student"


# ---------------------------------------------------------------------------
# Local Registration, Login, Profile, Password, Account Deletion
# ---------------------------------------------------------------------------

def register_local_user(
    conn: sqlite3.Connection,
    username: str,
    password: str,
    display_name: Optional[str] = None,
    email: Optional[str] = None,
    guest_user_id: Optional[str] = None,
    claim_guest_data: bool = True,
) -> Dict[str, Any]:
    clean_username = username.strip()
    if not USERNAME_RE.match(clean_username):
        raise ValueError("Username must be 3–32 characters (letters, numbers, _, ., -).")
    if len(password) < 6:
        raise ValueError("Password must be at least 6 characters.")

    clean_email = (email or "").strip().lower() or None
    if clean_email and not EMAIL_RE.match(clean_email):
        raise ValueError("Please enter a valid email address.")

    dup_user = conn.execute(
        "SELECT id FROM users WHERE LOWER(username) = LOWER(?)", (clean_username,)
    ).fetchone()
    if dup_user:
        raise ValueError("Username is already taken.")

    if clean_email:
        dup_email = conn.execute(
            "SELECT id FROM users WHERE LOWER(email) = LOWER(?)", (clean_email,)
        ).fetchone()
        if dup_email:
            raise ValueError("Email is already registered.")

    role = _pick_initial_role(conn, clean_username)
    pw_hash = hash_password(password)
    name = (display_name or "").strip() or clean_username

    # Create or promote account
    new_user_id = f"acct-{secrets.token_hex(8)}"
    ensure_user_seeded(conn, new_user_id)
    conn.execute(
        """
        UPDATE users
        SET name = ?, username = ?, email = ?, password_hash = ?, role = ?, is_guest = 0, is_active = 1
        WHERE id = ?
        """,
        (name, clean_username, clean_email, pw_hash, role, new_user_id),
    )

    claimed = False
    if claim_guest_data and guest_user_id:
        claimed = _claim_guest_workspace(conn, guest_user_id, new_user_id)

    token, expires_at = create_session_token(conn, new_user_id)
    conn.commit()
    return {
        "token": token,
        "expires_at": expires_at,
        "claimed_guest_data": claimed,
        "user": serialize_auth_user(conn, new_user_id, authenticated=True),
    }


def login_local_user(
    conn: sqlite3.Connection,
    identifier: str,
    password: str,
) -> Dict[str, Any]:
    clean_id = identifier.strip()
    if not clean_id or not password:
        raise ValueError("Username/email and password are required.")

    row = conn.execute(
        """
        SELECT * FROM users
        WHERE is_guest = 0 AND (LOWER(username) = LOWER(?) OR LOWER(email) = LOWER(?))
        """,
        (clean_id, clean_id),
    ).fetchone()
    if not row or not verify_password(password, row["password_hash"]):
        raise ValueError("Invalid username/email or password.")
    if not row["is_active"]:
        raise PermissionError("This account has been disabled by an administrator.")

    token, expires_at = create_session_token(conn, row["id"])
    conn.commit()
    return {
        "token": token,
        "expires_at": expires_at,
        "user": serialize_auth_user(conn, row["id"], authenticated=True),
    }


def update_account_profile(
    conn: sqlite3.Connection,
    user_id: str,
    name: Optional[str] = None,
    email: Optional[str] = None,
    target_score: Optional[int] = None,
    exam_date: Optional[str] = None,
    avg_daily_minutes: Optional[int] = None,
    chat_retention_days: Optional[int] = None,
) -> Dict[str, Any]:
    updates: List[str] = []
    params: List[Any] = []

    if name is not None:
        clean_name = name.strip()
        if not clean_name:
            raise ValueError("Display name cannot be empty.")
        updates.append("name = ?")
        params.append(clean_name)

    if email is not None:
        clean_email = email.strip().lower() or None
        if clean_email and not EMAIL_RE.match(clean_email):
            raise ValueError("Invalid email address.")
        if clean_email:
            dup = conn.execute(
                "SELECT id FROM users WHERE LOWER(email) = LOWER(?) AND id != ?",
                (clean_email, user_id),
            ).fetchone()
            if dup:
                raise ValueError("Email is already in use by another account.")
        updates.append("email = ?")
        params.append(clean_email)

    if target_score is not None:
        updates.append("target_score = ?")
        params.append(max(300, min(710, int(target_score))))

    if exam_date is not None and exam_date.strip():
        updates.append("exam_date = ?")
        params.append(exam_date.strip())

    if avg_daily_minutes is not None:
        updates.append("avg_daily_minutes = ?")
        params.append(max(10, min(360, int(avg_daily_minutes))))

    if chat_retention_days is not None:
        updates.append("chat_retention_days = ?")
        params.append(max(1, min(365, int(chat_retention_days))))

    if updates:
        params.append(user_id)
        conn.execute(f"UPDATE users SET {', '.join(updates)} WHERE id = ?", params)
        conn.commit()

    return serialize_auth_user(conn, user_id, authenticated=True)


def change_user_password(
    conn: sqlite3.Connection,
    user_id: str,
    current_password: str,
    new_password: str,
) -> None:
    if len(new_password) < 6:
        raise ValueError("New password must be at least 6 characters.")
    row = conn.execute("SELECT password_hash FROM users WHERE id = ?", (user_id,)).fetchone()
    if not row:
        raise ValueError("Account not found.")
    # Allow setting an initial password for OAuth-only accounts without a password yet
    if row["password_hash"] and not verify_password(current_password, row["password_hash"]):
        raise ValueError("Current password is incorrect.")
    conn.execute("UPDATE users SET password_hash = ? WHERE id = ?", (hash_password(new_password), user_id))
    conn.commit()


def delete_user_account(
    conn: sqlite3.Connection,
    user_id: str,
    password: str = "",
) -> None:
    row = conn.execute("SELECT password_hash, is_guest FROM users WHERE id = ?", (user_id,)).fetchone()
    if not row or row["is_guest"]:
        raise ValueError("Cannot delete a guest session.")
    if row["password_hash"] and not verify_password(password, row["password_hash"]):
        raise ValueError("Password confirmation failed.")
    for table in (
        "auth_sessions",
        "oauth_identities",
        "attempts",
        "mistakes",
        "vocab_cards",
        "study_plans",
        "chat_messages",
        "seen_practice_items",
        "saved_answers",
    ):
        conn.execute(f"DELETE FROM {table} WHERE user_id = ?", (user_id,))
    conn.execute("DELETE FROM users WHERE id = ?", (user_id,))
    conn.commit()


# ---------------------------------------------------------------------------
# 3rd-Party OAuth Providers (WeChat Open Platform, Google, GitHub) + Sandbox
# ---------------------------------------------------------------------------

OAUTH_PROVIDERS = ("wechat", "google", "github")


def _provider_config(provider: str) -> Dict[str, Any]:
    p = provider.lower()
    if p == "wechat":
        app_id = os.environ.get("WECHAT_APP_ID", "").strip()
        app_secret = os.environ.get("WECHAT_APP_SECRET", "").strip()
        redirect_uri = os.environ.get("WECHAT_REDIRECT_URI", "").strip()
        return {
            "provider": "wechat",
            "label": "WeChat",
            "configured": bool(app_id and app_secret),
            "client_id": app_id,
            "client_secret": app_secret,
            "redirect_uri": redirect_uri,
            "requires_https_domain": True,
        }
    if p == "google":
        cid = os.environ.get("GOOGLE_CLIENT_ID", "").strip()
        csec = os.environ.get("GOOGLE_CLIENT_SECRET", "").strip()
        redirect_uri = os.environ.get("GOOGLE_REDIRECT_URI", "").strip()
        return {
            "provider": "google",
            "label": "Google",
            "configured": bool(cid and csec),
            "client_id": cid,
            "client_secret": csec,
            "redirect_uri": redirect_uri,
            "requires_https_domain": False,
        }
    if p == "github":
        cid = os.environ.get("GITHUB_CLIENT_ID", "").strip()
        csec = os.environ.get("GITHUB_CLIENT_SECRET", "").strip()
        redirect_uri = os.environ.get("GITHUB_REDIRECT_URI", "").strip()
        return {
            "provider": "github",
            "label": "GitHub",
            "configured": bool(cid and csec),
            "client_id": cid,
            "client_secret": csec,
            "redirect_uri": redirect_uri,
            "requires_https_domain": False,
        }
    raise ValueError(f"Unsupported OAuth provider: {provider}")


def _sandbox_enabled() -> bool:
    return os.environ.get("OAUTH_ALLOW_SANDBOX", "true").strip().lower() not in ("0", "false", "no")


def list_oauth_providers() -> List[Dict[str, Any]]:
    sandbox = _sandbox_enabled()
    items = []
    for p in OAUTH_PROVIDERS:
        cfg = _provider_config(p)
        items.append(
            {
                "provider": cfg["provider"],
                "label": cfg["label"],
                "configured": cfg["configured"],
                "sandbox_available": (not cfg["configured"]) and sandbox,
                "requires_https_domain": cfg["requires_https_domain"],
            }
        )
    return items


def start_oauth_flow(
    conn: sqlite3.Connection,
    provider: str,
    callback_base_url: str,
    mode: str = "login",
    guest_user_id: str = "",
    link_user_id: str = "",
    redirect_origin: str = "",
) -> Dict[str, Any]:
    cfg = _provider_config(provider)
    state = secrets.token_urlsafe(24)
    conn.execute(
        """
        INSERT INTO oauth_states (state, provider, mode, guest_user_id, link_user_id, redirect_origin, expires_at, created_at)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            state,
            cfg["provider"],
            mode,
            guest_user_id,
            link_user_id,
            redirect_origin,
            _utc_now(minutes=OAUTH_STATE_TTL_MINUTES),
            _utc_now(),
        ),
    )
    conn.commit()

    callback_url = cfg["redirect_uri"] or f"{callback_base_url.rstrip('/')}/api/auth/oauth/{cfg['provider']}/callback"

    if not cfg["configured"]:
        if not _sandbox_enabled():
            raise ValueError(f"{cfg['label']} OAuth is not configured on this server.")
        return {
            "provider": cfg["provider"],
            "mode": "sandbox",
            "state": state,
            "authorize_url": None,
            "message": f"{cfg['label']} credentials not configured yet; sandbox test login is ready.",
        }

    if cfg["provider"] == "wechat":
        params = urllib.parse.urlencode(
            {
                "appid": cfg["client_id"],
                "redirect_uri": callback_url,
                "response_type": "code",
                "scope": "snsapi_login",
                "state": state,
            }
        )
        authorize_url = f"https://open.weixin.qq.com/connect/qrconnect?{params}#wechat_redirect"
    elif cfg["provider"] == "google":
        params = urllib.parse.urlencode(
            {
                "client_id": cfg["client_id"],
                "redirect_uri": callback_url,
                "response_type": "code",
                "scope": "openid email profile",
                "state": state,
                "access_type": "online",
            }
        )
        authorize_url = f"https://accounts.google.com/o/oauth2/v2/auth?{params}"
    else:  # github
        params = urllib.parse.urlencode(
            {
                "client_id": cfg["client_id"],
                "redirect_uri": callback_url,
                "scope": "read:user user:email",
                "state": state,
            }
        )
        authorize_url = f"https://github.com/login/oauth/authorize?{params}"

    return {
        "provider": cfg["provider"],
        "mode": "live",
        "state": state,
        "authorize_url": authorize_url,
    }


def _http_json(url: str, data: Optional[Dict[str, str]] = None, headers: Optional[Dict[str, str]] = None) -> Dict[str, Any]:
    req_headers = {"Accept": "application/json", "User-Agent": "Exam4CET6WAI/1.0"}
    if headers:
        req_headers.update(headers)
    encoded = urllib.parse.urlencode(data).encode("utf-8") if data is not None else None
    req = urllib.request.Request(url, data=encoded, headers=req_headers)
    with urllib.request.urlopen(req, timeout=15) as resp:
        return json.loads(resp.read().decode("utf-8"))


def _exchange_provider_code(provider: str, code: str, callback_url: str) -> Dict[str, Any]:
    cfg = _provider_config(provider)
    if provider == "wechat":
        token_url = (
            "https://api.weixin.qq.com/sns/oauth2/access_token?"
            + urllib.parse.urlencode(
                {
                    "appid": cfg["client_id"],
                    "secret": cfg["client_secret"],
                    "code": code,
                    "grant_type": "authorization_code",
                }
            )
        )
        tok = _http_json(token_url)
        if "errcode" in tok and tok.get("errcode") != 0:
            raise ValueError(f"WeChat OAuth error: {tok.get('errmsg', tok.get('errcode'))}")
        access_token = tok["access_token"]
        openid = tok["openid"]
        unionid = tok.get("unionid", "")
        info_url = "https://api.weixin.qq.com/sns/userinfo?" + urllib.parse.urlencode(
            {"access_token": access_token, "openid": openid, "lang": "zh_CN"}
        )
        info = _http_json(info_url)
        return {
            "provider_user_id": openid,
            "union_id": unionid or info.get("unionid", ""),
            "display_name": info.get("nickname") or f"WeChat_{openid[-6:]}",
            "avatar_url": info.get("headimgurl", ""),
            "email": None,
            "raw": info,
        }

    if provider == "google":
        tok = _http_json(
            "https://oauth2.googleapis.com/token",
            data={
                "code": code,
                "client_id": cfg["client_id"],
                "client_secret": cfg["client_secret"],
                "redirect_uri": callback_url,
                "grant_type": "authorization_code",
            },
        )
        access_token = tok.get("access_token", "")
        info = _http_json(
            "https://www.googleapis.com/oauth2/v2/userinfo",
            headers={"Authorization": f"Bearer {access_token}"},
        )
        return {
            "provider_user_id": str(info["id"]),
            "union_id": "",
            "display_name": info.get("name") or info.get("email", "Google User"),
            "avatar_url": info.get("picture", ""),
            "email": info.get("email"),
            "raw": info,
        }

    # github
    tok = _http_json(
        "https://github.com/login/oauth/access_token",
        data={
            "client_id": cfg["client_id"],
            "client_secret": cfg["client_secret"],
            "code": code,
            "redirect_uri": callback_url,
        },
    )
    access_token = tok.get("access_token", "")
    info = _http_json(
        "https://api.github.com/user",
        headers={"Authorization": f"Bearer {access_token}"},
    )
    return {
        "provider_user_id": str(info["id"]),
        "union_id": "",
        "display_name": info.get("name") or info.get("login", "GitHub User"),
        "avatar_url": info.get("avatar_url", ""),
        "email": info.get("email"),
        "raw": info,
    }


def complete_oauth_login(
    conn: sqlite3.Connection,
    provider: str,
    state: str,
    code: Optional[str] = None,
    callback_url: str = "",
    sandbox_profile: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    state_row = conn.execute("SELECT * FROM oauth_states WHERE state = ? AND provider = ?", (state, provider)).fetchone()
    if not state_row:
        raise ValueError("Invalid or expired OAuth state.")
    conn.execute("DELETE FROM oauth_states WHERE state = ?", (state,))
    if state_row["expires_at"] <= _utc_now():
        conn.commit()
        raise ValueError("OAuth state expired. Please retry.")

    if sandbox_profile is not None:
        if not _sandbox_enabled():
            raise PermissionError("OAuth sandbox mode is disabled.")
        ext_id = str(sandbox_profile.get("provider_user_id") or f"sandbox-{provider}-001").strip()
        profile = {
            "provider_user_id": ext_id,
            "union_id": str(sandbox_profile.get("union_id") or f"union-{ext_id}"),
            "display_name": str(sandbox_profile.get("display_name") or f"{provider.title()} Demo User").strip(),
            "avatar_url": str(sandbox_profile.get("avatar_url") or ""),
            "email": sandbox_profile.get("email") or None,
            "raw": {"sandbox": True, **sandbox_profile},
        }
    else:
        if not code:
            raise ValueError("Missing OAuth authorization code.")
        profile = _exchange_provider_code(provider, code, callback_url)

    mode = state_row["mode"]
    link_user_id = state_row["link_user_id"]
    guest_user_id = state_row["guest_user_id"]

    existing_link = conn.execute(
        "SELECT * FROM oauth_identities WHERE provider = ? AND provider_user_id = ?",
        (provider, profile["provider_user_id"]),
    ).fetchone()

    if mode == "link" and link_user_id:
        if existing_link and existing_link["user_id"] != link_user_id:
            raise ValueError(f"This {provider.title()} account is already linked to another user.")
        if not existing_link:
            conn.execute(
                """
                INSERT INTO oauth_identities (id, provider, provider_user_id, union_id, user_id, display_name, avatar_url, profile_json, linked_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    f"oid-{secrets.token_hex(8)}",
                    provider,
                    profile["provider_user_id"],
                    profile["union_id"],
                    link_user_id,
                    profile["display_name"],
                    profile["avatar_url"],
                    json.dumps(profile["raw"], ensure_ascii=False),
                    _utc_now(),
                ),
            )
        conn.commit()
        return {
            "mode": "link",
            "redirect_origin": state_row["redirect_origin"],
            "user": serialize_auth_user(conn, link_user_id, authenticated=True),
        }

    # Login or auto-register via OAuth
    if existing_link:
        target_user_id = existing_link["user_id"]
        user_row = conn.execute("SELECT is_active FROM users WHERE id = ?", (target_user_id,)).fetchone()
        if not user_row or not user_row["is_active"]:
            raise PermissionError("This account has been disabled by an administrator.")
    else:
        target_user_id = f"acct-{secrets.token_hex(8)}"
        ensure_user_seeded(conn, target_user_id)
        safe_base = re.sub(r"[^A-Za-z0-9_]", "", f"{provider}_{profile['provider_user_id'][-6:]}")[:24]
        role = _pick_initial_role(conn, safe_base)
        conn.execute(
            """
            UPDATE users
            SET name = ?, username = ?, email = ?, role = ?, is_guest = 0, is_active = 1, avatar_url = ?
            WHERE id = ?
            """,
            (
                profile["display_name"],
                safe_base,
                profile.get("email"),
                role,
                profile["avatar_url"],
                target_user_id,
            ),
        )
        conn.execute(
            """
            INSERT INTO oauth_identities (id, provider, provider_user_id, union_id, user_id, display_name, avatar_url, profile_json, linked_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                f"oid-{secrets.token_hex(8)}",
                provider,
                profile["provider_user_id"],
                profile["union_id"],
                target_user_id,
                profile["display_name"],
                profile["avatar_url"],
                json.dumps(profile["raw"], ensure_ascii=False),
                _utc_now(),
            ),
        )
        if guest_user_id:
            _claim_guest_workspace(conn, guest_user_id, target_user_id)

    token, expires_at = create_session_token(conn, target_user_id)
    conn.commit()
    return {
        "mode": "login",
        "token": token,
        "expires_at": expires_at,
        "redirect_origin": state_row["redirect_origin"],
        "user": serialize_auth_user(conn, target_user_id, authenticated=True),
    }


def unlink_oauth_provider(conn: sqlite3.Connection, user_id: str, provider: str) -> Dict[str, Any]:
    row = conn.execute("SELECT password_hash FROM users WHERE id = ?", (user_id,)).fetchone()
    identities = get_oauth_identities(conn, user_id)
    if not row["password_hash"] and len(identities) <= 1:
        raise ValueError("Set a password before unlinking your only sign-in provider.")
    conn.execute("DELETE FROM oauth_identities WHERE user_id = ? AND provider = ?", (user_id, provider))
    conn.commit()
    return serialize_auth_user(conn, user_id, authenticated=True)


# ---------------------------------------------------------------------------
# RBAC Admin User Management
# ---------------------------------------------------------------------------

def list_registered_users(conn: sqlite3.Connection) -> List[Dict[str, Any]]:
    rows = conn.execute(
        """
        SELECT id, name, username, email, role, is_active, estimated_score, target_score, created_at
        FROM users
        WHERE is_guest = 0
        ORDER BY created_at DESC
        """
    ).fetchall()
    result = []
    for r in rows:
        providers = [p["provider"] for p in get_oauth_identities(conn, r["id"])]
        result.append(
            {
                "id": r["id"],
                "name": r["name"],
                "username": r["username"] or "",
                "email": r["email"] or "",
                "role": r["role"],
                "permissions": get_permissions_for_role(r["role"]),
                "is_active": bool(r["is_active"]),
                "estimated_score": int(r["estimated_score"]),
                "target_score": int(r["target_score"]),
                "providers": providers,
                "created_at": r["created_at"],
            }
        )
    return result


def admin_update_user(
    conn: sqlite3.Connection,
    actor_user_id: str,
    target_user_id: str,
    role: Optional[str] = None,
    is_active: Optional[bool] = None,
) -> Dict[str, Any]:
    target = conn.execute("SELECT * FROM users WHERE id = ? AND is_guest = 0", (target_user_id,)).fetchone()
    if not target:
        raise ValueError("User not found.")

    if role is not None:
        if role not in ("student", "teacher", "admin"):
            raise ValueError("Role must be one of: student, teacher, admin.")
        if target_user_id == actor_user_id and role != "admin":
            raise ValueError("You cannot demote your own admin role.")
        conn.execute("UPDATE users SET role = ? WHERE id = ?", (role, target_user_id))

    if is_active is not None:
        if target_user_id == actor_user_id and not is_active:
            raise ValueError("You cannot disable your own account.")
        conn.execute("UPDATE users SET is_active = ? WHERE id = ?", (1 if is_active else 0, target_user_id))
        if not is_active:
            conn.execute("DELETE FROM auth_sessions WHERE user_id = ?", (target_user_id,))

    conn.commit()
    return serialize_auth_user(conn, target_user_id, authenticated=True)
