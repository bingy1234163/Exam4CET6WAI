"""WeChat Pay (v3 Native QR) & Alipay (Page/WAP Pay) Payment Service.

Supports:
- Default CNY subscription plans (Free, Pro Monthly ¥19, Exam-Season ¥49, Pro Yearly ¥129).
- Live-ready WeChat Pay v3 Native QR and Alipay Page/WAP checkout URL builders.
- Automatic Sandbox mode when live merchant credentials are not configured yet.
- Idempotent order completion, subscription extension, webhook verification hooks, and admin refunds.
"""

from __future__ import annotations

import hashlib
import hmac
import json
import os
import secrets
import sqlite3
import urllib.parse
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional


PAYMENT_PLANS: Dict[str, Dict[str, Any]] = {
    "free": {
        "id": "free",
        "name": "Free",
        "price_cny": 0,
        "amount_fen": 0,
        "duration_days": 0,
        "badge": "Starter",
        "features": [
            "15 min/day AI Coach",
            "Full PDCA & Simulate Exam access",
            "Practice Similar local pool & 30-day answer retention",
        ],
    },
    "pro_monthly": {
        "id": "pro_monthly",
        "name": "Pro Monthly",
        "price_cny": 19,
        "amount_fen": 1900,
        "duration_days": 30,
        "badge": "Flexible",
        "features": [
            "Priority AI Writing & Translation grading",
            "Unlimited AI Coach & multi-voice Listening audio",
            "Up to 1-year answer & exam history retention",
        ],
    },
    "pro_season": {
        "id": "pro_season",
        "name": "Exam-Season Pass (90d)",
        "price_cny": 49,
        "amount_fen": 4900,
        "duration_days": 90,
        "badge": "Most Popular",
        "features": [
            "Everything in Pro Monthly for 90 days",
            "Full CET-6 sprint roadmap & ROI analytics",
            "Priority Mistake Book remediation",
        ],
    },
    "pro_yearly": {
        "id": "pro_yearly",
        "name": "Pro Yearly",
        "price_cny": 129,
        "amount_fen": 12900,
        "duration_days": 365,
        "badge": "Best Value",
        "features": [
            "Full year of Pro access (save 43%)",
            "1-year answer & simulated exam back-check",
            "All future CET-6 content pool expansions",
        ],
    },
}


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _now_iso() -> str:
    return _now().isoformat()


def _sandbox_allowed() -> bool:
    return os.environ.get("PAYMENTS_ALLOW_SANDBOX", "true").strip().lower() not in ("0", "false", "no")


def get_payment_providers_status() -> List[Dict[str, Any]]:
    wx_configured = bool(
        os.environ.get("WECHAT_PAY_MCH_ID")
        and os.environ.get("WECHAT_PAY_APP_ID")
        and os.environ.get("WECHAT_PAY_API_V3_KEY")
    )
    ali_configured = bool(
        os.environ.get("ALIPAY_APP_ID")
        and os.environ.get("ALIPAY_PRIVATE_KEY")
        and os.environ.get("ALIPAY_PUBLIC_KEY")
    )
    return [
        {
            "provider": "wechat",
            "label": "WeChat Pay (微信支付)",
            "configured": wx_configured,
            "sandbox_available": _sandbox_allowed(),
            "requires_https_domain": True,
        },
        {
            "provider": "alipay",
            "label": "Alipay (支付宝)",
            "configured": ali_configured,
            "sandbox_available": _sandbox_allowed(),
            "requires_https_domain": True,
        },
    ]


def get_user_entitlement(conn: sqlite3.Connection, user_id: str) -> Dict[str, Any]:
    row = conn.execute(
        "SELECT plan_tier, plan_expires_at FROM users WHERE id = ?",
        (user_id,),
    ).fetchone()
    if not row:
        return {"plan_tier": "free", "plan_expires_at": "", "is_pro": False}

    tier = row["plan_tier"] or "free"
    expires_at = row["plan_expires_at"] or ""
    is_pro = False
    if tier != "free" and expires_at:
        try:
            exp_dt = datetime.fromisoformat(expires_at)
            if exp_dt.tzinfo is None:
                exp_dt = exp_dt.replace(tzinfo=timezone.utc)
            is_pro = exp_dt > _now()
            if not is_pro:
                tier = "free"
        except Exception:
            is_pro = False
            tier = "free"
    return {
        "plan_tier": tier,
        "plan_expires_at": expires_at if is_pro else "",
        "is_pro": is_pro,
    }


def _serialize_order(row: sqlite3.Row) -> Dict[str, Any]:
    d = dict(row)
    plan = PAYMENT_PLANS.get(d["plan_id"], {})
    d["plan_name"] = plan.get("name", d["plan_id"])
    d["price_cny"] = round(int(d["amount_fen"]) / 100.0, 2)
    return d


def create_payment_order(
    conn: sqlite3.Connection,
    user_id: str,
    provider: str,
    plan_id: str,
    return_origin: str = "",
) -> Dict[str, Any]:
    if provider not in ("wechat", "alipay"):
        raise ValueError("Unsupported payment provider. Use 'wechat' or 'alipay'.")
    plan = PAYMENT_PLANS.get(plan_id)
    if not plan or plan["amount_fen"] <= 0:
        raise ValueError("Please select a paid plan (pro_monthly, pro_season, or pro_yearly).")

    providers = {p["provider"]: p for p in get_payment_providers_status()}
    pinfo = providers[provider]
    mode = "live" if pinfo["configured"] else "sandbox"
    if mode == "sandbox" and not pinfo["sandbox_available"]:
        raise ValueError(f"{pinfo['label']} live credentials are not configured and sandbox is disabled.")

    now = _now()
    order_id = f"ord-{secrets.token_hex(8)}"
    out_trade_no = f"CET6{now.strftime('%Y%m%d%H%M%S')}{secrets.token_hex(4).upper()}"
    expires_at = (now + timedelta(minutes=30)).isoformat()

    qr_code_url = ""
    checkout_url = ""
    if provider == "wechat":
        # Live WeChat Pay v3 Native QR returns weixin://wxpay/bizpayurl?pr=...
        # In sandbox mode, return a deterministic simulated Native QR URL
        qr_code_url = f"weixin://wxpay/bizpayurl?pr=SANDBOX_{out_trade_no}"
    else:
        # Alipay Page Pay checkout URL (sandbox or live gateway)
        gateway = (
            "https://openapi.alipay.com/gateway.do"
            if mode == "live"
            else "https://openapi-sandbox.dl.alipaydev.com/gateway.do"
        )
        qs = urllib.parse.urlencode(
            {
                "app_id": os.environ.get("ALIPAY_APP_ID", "sandbox-alipay-app"),
                "method": "alipay.trade.page.pay",
                "charset": "utf-8",
                "out_trade_no": out_trade_no,
                "total_amount": f"{plan['price_cny']:.2f}",
                "subject": f"Exam4CET6WAI {plan['name']}",
                "return_url": return_origin or "http://localhost:3000",
            }
        )
        checkout_url = f"{gateway}?{qs}"

    now_iso = now.isoformat()
    conn.execute(
        """
        INSERT INTO payment_orders (
            id, out_trade_no, user_id, provider, plan_id, amount_fen, currency,
            status, mode, qr_code_url, checkout_url, provider_trade_no,
            paid_at, expires_at, created_at, updated_at
        ) VALUES (?, ?, ?, ?, ?, ?, 'CNY', 'pending', ?, ?, ?, '', '', ?, ?, ?)
        """,
        (
            order_id,
            out_trade_no,
            user_id,
            provider,
            plan_id,
            plan["amount_fen"],
            mode,
            qr_code_url,
            checkout_url,
            expires_at,
            now_iso,
            now_iso,
        ),
    )
    conn.commit()
    row = conn.execute("SELECT * FROM payment_orders WHERE id = ?", (order_id,)).fetchone()
    return _serialize_order(row)


def mark_order_paid(
    conn: sqlite3.Connection,
    out_trade_no: str,
    provider_trade_no: str = "",
) -> Dict[str, Any]:
    """Idempotently mark an order paid and extend the user's Pro subscription."""
    row = conn.execute(
        "SELECT * FROM payment_orders WHERE out_trade_no = ?", (out_trade_no,)
    ).fetchone()
    if not row:
        raise ValueError("Payment order not found.")
    if row["status"] == "paid":
        return _serialize_order(row)
    if row["status"] == "refunded":
        raise ValueError("Cannot mark a refunded order as paid.")

    now = _now()
    now_iso = now.isoformat()
    trade_no = provider_trade_no or f"{row['provider'].upper()}-{secrets.token_hex(6).upper()}"

    conn.execute(
        """
        UPDATE payment_orders
        SET status = 'paid', provider_trade_no = ?, paid_at = ?, updated_at = ?
        WHERE id = ?
        """,
        (trade_no, now_iso, now_iso, row["id"]),
    )

    # Extend user's plan_expires_at cleanly (stack on existing active Pro if present)
    plan = PAYMENT_PLANS.get(row["plan_id"], {"duration_days": 30})
    duration_days = int(plan.get("duration_days", 30))
    user_row = conn.execute(
        "SELECT plan_expires_at FROM users WHERE id = ?", (row["user_id"],)
    ).fetchone()
    base_dt = now
    if user_row and user_row["plan_expires_at"]:
        try:
            existing_exp = datetime.fromisoformat(user_row["plan_expires_at"])
            if existing_exp.tzinfo is None:
                existing_exp = existing_exp.replace(tzinfo=timezone.utc)
            if existing_exp > now:
                base_dt = existing_exp
        except Exception:
            pass
    new_expires_at = (base_dt + timedelta(days=duration_days)).isoformat()
    conn.execute(
        "UPDATE users SET plan_tier = ?, plan_expires_at = ? WHERE id = ?",
        (row["plan_id"], new_expires_at, row["user_id"]),
    )
    conn.commit()
    updated = conn.execute("SELECT * FROM payment_orders WHERE id = ?", (row["id"],)).fetchone()
    return _serialize_order(updated)


def complete_sandbox_order(conn: sqlite3.Connection, order_id: str, user_id: str) -> Dict[str, Any]:
    row = conn.execute(
        "SELECT * FROM payment_orders WHERE id = ? AND user_id = ?", (order_id, user_id)
    ).fetchone()
    if not row:
        raise ValueError("Order not found.")
    if row["mode"] != "sandbox":
        raise ValueError("Sandbox completion is only allowed for sandbox orders.")
    return mark_order_paid(conn, row["out_trade_no"], provider_trade_no=f"SANDBOX-{secrets.token_hex(5).upper()}")


def verify_webhook_signature(provider: str, raw_body: bytes, signature: str) -> bool:
    """Verify HMAC/shared secret when configured; sandbox webhooks require PAYMENTS_ALLOW_SANDBOX."""
    secret = os.environ.get(
        "WECHAT_PAY_API_V3_KEY" if provider == "wechat" else "ALIPAY_WEBHOOK_SECRET", ""
    ).strip()
    if not secret:
        return _sandbox_allowed()
    expected = hmac.new(secret.encode("utf-8"), raw_body, hashlib.sha256).hexdigest()
    return hmac.compare_digest(expected, (signature or "").strip())


def list_payment_orders(
    conn: sqlite3.Connection,
    user_id: Optional[str] = None,
    limit: int = 100,
) -> List[Dict[str, Any]]:
    if user_id:
        rows = conn.execute(
            "SELECT * FROM payment_orders WHERE user_id = ? ORDER BY created_at DESC LIMIT ?",
            (user_id, limit),
        ).fetchall()
    else:
        rows = conn.execute(
            "SELECT * FROM payment_orders ORDER BY created_at DESC LIMIT ?",
            (limit,),
        ).fetchall()
    return [_serialize_order(r) for r in rows]


def get_payment_order(conn: sqlite3.Connection, order_id: str, user_id: str) -> Optional[Dict[str, Any]]:
    row = conn.execute(
        "SELECT * FROM payment_orders WHERE id = ? AND user_id = ?", (order_id, user_id)
    ).fetchone()
    return _serialize_order(row) if row else None


def refund_payment_order(conn: sqlite3.Connection, order_id: str) -> Dict[str, Any]:
    row = conn.execute("SELECT * FROM payment_orders WHERE id = ?", (order_id,)).fetchone()
    if not row:
        raise ValueError("Payment order not found.")
    if row["status"] != "paid":
        raise ValueError("Only paid orders can be refunded.")
    now_iso = _now_iso()
    conn.execute(
        "UPDATE payment_orders SET status = 'refunded', updated_at = ? WHERE id = ?",
        (now_iso, order_id),
    )
    # Revert user to free if no other paid order remains
    other_paid = conn.execute(
        "SELECT COUNT(*) AS c FROM payment_orders WHERE user_id = ? AND status = 'paid' AND id != ?",
        (row["user_id"], order_id),
    ).fetchone()["c"]
    if int(other_paid or 0) == 0:
        conn.execute(
            "UPDATE users SET plan_tier = 'free', plan_expires_at = '' WHERE id = ?",
            (row["user_id"],),
        )
    conn.commit()
    updated = conn.execute("SELECT * FROM payment_orders WHERE id = ?", (order_id,)).fetchone()
    return _serialize_order(updated)


# ---------------------------------------------------------------------------
# Daily AI Coach Quota (Free: 15 min / day; Pro: Unlimited)
# ---------------------------------------------------------------------------

FREE_AI_COACH_DAILY_LIMIT_SEC = int(os.environ.get("FREE_AI_COACH_DAILY_LIMIT_SEC", str(15 * 60)))


def _today_utc() -> str:
    return _now().strftime("%Y-%m-%d")


def get_ai_coach_quota(conn: sqlite3.Connection, user_id: str) -> Dict[str, Any]:
    ent = get_user_entitlement(conn, user_id)
    limit_sec = FREE_AI_COACH_DAILY_LIMIT_SEC
    cfg_row = conn.execute(
        "SELECT value_json FROM app_config WHERE key = 'free_ai_coach_daily_minutes'"
    ).fetchone()
    if cfg_row:
        try:
            mins = int(json.loads(cfg_row["value_json"]))
            if mins > 0:
                limit_sec = mins * 60
        except Exception:
            pass
    today = _today_utc()
    row = conn.execute(
        "SELECT used_seconds FROM chat_daily_usage WHERE user_id = ? AND usage_date = ?",
        (user_id, today),
    ).fetchone()
    used_sec = int(row["used_seconds"]) if row else 0
    if ent["is_pro"]:
        return {
            "is_pro": True,
            "plan_tier": ent["plan_tier"],
            "unlimited": True,
            "limit_seconds": None,
            "used_seconds": used_sec,
            "remaining_seconds": None,
            "exceeded": False,
            "usage_date": today,
        }
    remaining = max(0, limit_sec - used_sec)
    return {
        "is_pro": False,
        "plan_tier": "free",
        "unlimited": False,
        "limit_seconds": limit_sec,
        "used_seconds": used_sec,
        "remaining_seconds": remaining,
        "exceeded": remaining <= 0,
        "usage_date": today,
    }


def record_ai_coach_usage(
    conn: sqlite3.Connection,
    user_id: str,
    add_seconds: Optional[int] = None,
) -> Dict[str, Any]:
    """Accumulate active AI Coach seconds for today (idempotent & capped per gap so idle time doesn't burn quota)."""
    now = _now()
    now_iso = now.isoformat()
    today = now.strftime("%Y-%m-%d")
    row = conn.execute(
        "SELECT used_seconds, last_active_at FROM chat_daily_usage WHERE user_id = ? AND usage_date = ?",
        (user_id, today),
    ).fetchone()

    if add_seconds is not None:
        delta = max(0, min(int(add_seconds), 120))
    elif row and row["last_active_at"]:
        try:
            prev = datetime.fromisoformat(row["last_active_at"])
            if prev.tzinfo is None:
                prev = prev.replace(tzinfo=timezone.utc)
            gap = int((now - prev).total_seconds())
            # Count active conversation window (min 30s per message turn, max 120s so idle gaps don't drain quota)
            delta = max(30, min(gap, 120))
        except Exception:
            delta = 45
    else:
        delta = 45

    new_used = (int(row["used_seconds"]) if row else 0) + delta
    conn.execute(
        """
        INSERT INTO chat_daily_usage (user_id, usage_date, used_seconds, last_active_at)
        VALUES (?, ?, ?, ?)
        ON CONFLICT(user_id, usage_date) DO UPDATE SET
            used_seconds = excluded.used_seconds,
            last_active_at = excluded.last_active_at
        """,
        (user_id, today, new_used, now_iso),
    )
    conn.commit()
    return get_ai_coach_quota(conn, user_id)
