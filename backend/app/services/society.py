from __future__ import annotations

import sqlite3
import uuid
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from .scoring import get_scoring_overview

SOCIETY_CHANNELS = [
    {"id": "plaza", "label": "#plaza", "desc": "General hangout across all WAI apps"},
    {"id": "cet6-study", "label": "#cet6-study", "desc": "CET-6 tips, essays, and exam debriefs"},
    {"id": "trade-floor", "label": "#trade-floor", "desc": "Negotiate exchanges, decks, and bounties"},
    {"id": "arena-lfg", "label": "#arena-lfg", "desc": "Share 6-char room & squad codes"},
    {"id": "utilities", "label": "#utilities", "desc": "Share study tools, scripts, and templates"},
]

SEED_LISTINGS = [
    (
        "seed-deck-highfreq",
        "system-wai",
        "WAI Curators",
        "cet6",
        "flashcard_deck",
        "free",
        "CET-6 High-Frequency Academic Verbs (50 Cards)",
        "Curated pack of 50 must-know CET-6 Reading C & Writing verbs with collocations.",
        0,
        0.0,
        "CNY",
        "",
        "Deck tag: cet6-academic-verbs-50",
    ),
    (
        "seed-util-essay",
        "system-wai",
        "WAI Curators",
        "cet6",
        "utility",
        "coins",
        "CET-6 Band-14 Essay & Translation Template Kit",
        "Reusable 3-paragraph argumentation skeleton + 25 Chinese-to-English cultural transition phrases.",
        60,
        0.0,
        "CNY",
        "",
        "Template kit unlocked: Band-14 Essay + Cultural Translation Cheatsheet",
    ),
    (
        "seed-game-boost",
        "system-wai",
        "Arena Guild",
        "all",
        "gaming_item",
        "coins",
        "Golden Scholar Badge + Arena 2x Streak Flair",
        "Show off a Golden Scholar badge on the Society Plaza and Arena scoreboard.",
        120,
        0.0,
        "CNY",
        "",
        "Unlocked Badge: Golden Scholar",
    ),
    (
        "seed-exchange-notes",
        "system-wai",
        "Campus Top 5%",
        "cet6",
        "custom_exam",
        "exchange",
        "AI & Green Energy Custom CET-6 Mock + Listening Notes",
        "Full custom mock exam with highlighted Listening C transition cues. Open to barter!",
        0,
        0.0,
        "CNY",
        "Any Finance/Tech FlashCard deck or Translation phrase sheet",
        "Mock pack ID: cet6-ai-green-notes",
    ),
    (
        "seed-cash-coaching",
        "system-wai",
        "Pro Mentor Studio",
        "cet6",
        "score_bounty",
        "cash",
        "1-on-1 Writing & Translation Score Review Voucher",
        "Detailed line-by-line CET-6 rubric critique with targeted +25pt improvement plan.",
        0,
        19.9,
        "CNY",
        "",
        "Voucher code: WAI-MENTOR-REVIEW",
    ),
]


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _ensure_seeded(conn: sqlite3.Connection) -> None:
    cnt = conn.execute("SELECT COUNT(*) AS c FROM society_listings").fetchone()["c"]
    if cnt == 0:
        now = _now_iso()
        for row in SEED_LISTINGS:
            conn.execute(
                """
                INSERT OR IGNORE INTO society_listings (
                    id, seller_user_id, seller_name, app_scope, category, trade_mode,
                    title, description, price_coins, price_cash, cash_currency,
                    exchange_want, payload_note, claims_count, status, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 0, 'active', ?)
                """,
                (*row, now),
            )
    msg_cnt = conn.execute("SELECT COUNT(*) AS c FROM society_chat_messages").fetchone()["c"]
    if msg_cnt == 0:
        now = _now_iso()
        conn.execute(
            """
            INSERT INTO society_chat_messages (id, channel, user_id, display_name, content, created_at)
            VALUES (?, 'plaza', 'system-wai', 'WAI Host', ?, ?)
            """,
            (
                f"smsg-{uuid.uuid4().hex[:8]}",
                "Welcome to WAI Society! Share FlashCard decks, trade utilities, sell custom exams, or find Arena teammates here.",
                now,
            ),
        )
    post_cnt = conn.execute("SELECT COUNT(*) AS c FROM society_posts").fetchone()["c"]
    if post_cnt == 0:
        now = _now_iso()
        conn.execute(
            """
            INSERT INTO society_posts (id, user_id, display_name, tag, title, body, likes, created_at)
            VALUES (?, 'system-wai', 'WAI Host', 'announcement', ?, ?, 5, ?)
            """,
            (
                f"spost-{uuid.uuid4().hex[:8]}",
                "Welcome to the WAI Ecosystem & Society Hub",
                "Your Action Points and Arena wins automatically fuel your WAI Coins wallet. List your custom exams, word decks, study utilities, or score bounties in the Marketplace!",
                now,
            ),
        )
    conn.commit()


def _ensure_wallet(conn: sqlite3.Connection, user_id: str) -> sqlite3.Row:
    row = conn.execute("SELECT * FROM society_wallets WHERE user_id = ?", (user_id,)).fetchone()
    if not row:
        now = _now_iso()
        conn.execute(
            """
            INSERT INTO society_wallets (user_id, bonus_coins, spent_coins, earned_coins, updated_at)
            VALUES (?, 200, 0, 0, ?)
            """,
            (user_id, now),
        )
        conn.commit()
        row = conn.execute("SELECT * FROM society_wallets WHERE user_id = ?", (user_id,)).fetchone()
    return row


def get_wallet_summary(conn: sqlite3.Connection, user_id: str) -> Dict[str, Any]:
    _ensure_seeded(conn)
    w = _ensure_wallet(conn, user_id)
    ov = get_scoring_overview(conn, user_id)
    action_points = int(ov["summary"]["total_points"])
    arena_row = conn.execute(
        "SELECT COALESCE(SUM(score), 0) AS s FROM mp_room_players WHERE user_id = ? AND is_bot = 0",
        (user_id,),
    ).fetchone()
    arena_coins = int((arena_row["s"] or 0) // 10) if arena_row else 0
    balance = max(
        0,
        int(w["bonus_coins"]) + action_points + arena_coins + int(w["earned_coins"]) - int(w["spent_coins"]),
    )
    ledger_rows = conn.execute(
        "SELECT * FROM society_ledger WHERE user_id = ? ORDER BY created_at DESC LIMIT 20",
        (user_id,),
    ).fetchall()
    inv_rows = conn.execute(
        "SELECT * FROM society_inventory WHERE user_id = ? ORDER BY acquired_at DESC LIMIT 40",
        (user_id,),
    ).fetchall()
    return {
        "balance_coins": balance,
        "welcome_bonus": int(w["bonus_coins"]),
        "action_points_coins": action_points,
        "arena_coins": arena_coins,
        "marketplace_earned": int(w["earned_coins"]),
        "marketplace_spent": int(w["spent_coins"]),
        "ledger": [dict(r) for r in ledger_rows],
        "inventory": [dict(r) for r in inv_rows],
    }


def list_marketplace(
    conn: sqlite3.Connection,
    category: str = "all",
    trade_mode: str = "all",
    q: str = "",
) -> List[Dict[str, Any]]:
    _ensure_seeded(conn)
    clauses = ["status = 'active'"]
    params: List[Any] = []
    if category and category != "all":
        clauses.append("category = ?")
        params.append(category)
    if trade_mode and trade_mode != "all":
        clauses.append("trade_mode = ?")
        params.append(trade_mode)
    if q.strip():
        like = f"%{q.strip()}%"
        clauses.append("(title LIKE ? OR description LIKE ? OR seller_name LIKE ?)")
        params.extend([like, like, like])
    rows = conn.execute(
        f"SELECT * FROM society_listings WHERE {' AND '.join(clauses)} ORDER BY created_at DESC LIMIT 80",
        params,
    ).fetchall()
    return [dict(r) for r in rows]


def create_listing(
    conn: sqlite3.Connection,
    user_id: str,
    seller_name: str,
    app_scope: str,
    category: str,
    trade_mode: str,
    title: str,
    description: str,
    price_coins: int = 0,
    price_cash: float = 0.0,
    cash_currency: str = "CNY",
    exchange_want: str = "",
    payload_note: str = "",
) -> Dict[str, Any]:
    _ensure_seeded(conn)
    _ensure_wallet(conn, user_id)
    listing_id = f"item-{uuid.uuid4().hex[:10]}"
    now = _now_iso()
    conn.execute(
        """
        INSERT INTO society_listings (
            id, seller_user_id, seller_name, app_scope, category, trade_mode,
            title, description, price_coins, price_cash, cash_currency,
            exchange_want, payload_note, claims_count, status, created_at
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 0, 'active', ?)
        """,
        (
            listing_id,
            user_id,
            (seller_name or "Member").strip()[:40],
            (app_scope or "all").strip()[:30],
            category,
            trade_mode,
            title.strip()[:120],
            description.strip()[:600],
            max(0, int(price_coins)) if trade_mode == "coins" else 0,
            max(0.0, float(price_cash)) if trade_mode == "cash" else 0.0,
            cash_currency if cash_currency in ("CNY", "USD") else "CNY",
            (exchange_want or "").strip()[:200],
            (payload_note or "").strip()[:300],
            now,
        ),
    )
    conn.commit()
    row = conn.execute("SELECT * FROM society_listings WHERE id = ?", (listing_id,)).fetchone()
    return dict(row)


def acquire_listing(
    conn: sqlite3.Connection,
    user_id: str,
    buyer_name: str,
    listing_id: str,
    exchange_offer: str = "",
    payment_method: str = "coins",
) -> Dict[str, Any]:
    _ensure_seeded(conn)
    row = conn.execute("SELECT * FROM society_listings WHERE id = ? AND status = 'active'", (listing_id,)).fetchone()
    if not row:
        raise ValueError("Listing not found")

    mode = row["trade_mode"]
    wallet = get_wallet_summary(conn, user_id)
    now = _now_iso()

    if mode == "coins":
        cost = int(row["price_coins"] or 0)
        if wallet["balance_coins"] < cost:
            raise ValueError(f"Insufficient WAI Coins (need {cost}, have {wallet['balance_coins']})")
        conn.execute(
            "UPDATE society_wallets SET spent_coins = spent_coins + ?, updated_at = ? WHERE user_id = ?",
            (cost, now, user_id),
        )
        conn.execute(
            """
            INSERT INTO society_ledger (id, user_id, delta_coins, currency, cash_amount, reason, ref_id, created_at)
            VALUES (?, ?, ?, 'WAI', 0, ?, ?, ?)
            """,
            (f"led-{uuid.uuid4().hex[:8]}", user_id, -cost, f"Bought: {row['title']}", listing_id, now),
        )
        if row["seller_user_id"] != user_id and row["seller_user_id"] != "system-wai":
            _ensure_wallet(conn, row["seller_user_id"])
            conn.execute(
                "UPDATE society_wallets SET earned_coins = earned_coins + ?, updated_at = ? WHERE user_id = ?",
                (cost, now, row["seller_user_id"]),
            )
            conn.execute(
                """
                INSERT INTO society_ledger (id, user_id, delta_coins, currency, cash_amount, reason, ref_id, created_at)
                VALUES (?, ?, ?, 'WAI', 0, ?, ?, ?)
                """,
                (
                    f"led-{uuid.uuid4().hex[:8]}",
                    row["seller_user_id"],
                    cost,
                    f"Sold to {buyer_name}: {row['title']}",
                    listing_id,
                    now,
                ),
            )
    elif mode == "cash":
        cash_amt = float(row["price_cash"] or 0.0)
        curr = str(row["cash_currency"] or "CNY")
        conn.execute(
            """
            INSERT INTO society_ledger (id, user_id, delta_coins, currency, cash_amount, reason, ref_id, created_at)
            VALUES (?, ?, 0, ?, ?, ?, ?, ?)
            """,
            (
                f"led-{uuid.uuid4().hex[:8]}",
                user_id,
                curr,
                -cash_amt,
                f"Cash Checkout ({payment_method}): {row['title']}",
                listing_id,
                now,
            ),
        )
    elif mode == "exchange":
        if not (exchange_offer or "").strip():
            raise ValueError("Please enter your exchange/barter offer note")
        conn.execute(
            """
            INSERT INTO society_ledger (id, user_id, delta_coins, currency, cash_amount, reason, ref_id, created_at)
            VALUES (?, ?, 0, 'EXCHANGE', 0, ?, ?, ?)
            """,
            (
                f"led-{uuid.uuid4().hex[:8]}",
                user_id,
                f"Exchanged for {row['title']} (Offer: {exchange_offer.strip()[:80]})",
                listing_id,
                now,
            ),
        )
    else:
        conn.execute(
            """
            INSERT INTO society_ledger (id, user_id, delta_coins, currency, cash_amount, reason, ref_id, created_at)
            VALUES (?, ?, 0, 'FREE', 0, ?, ?, ?)
            """,
            (f"led-{uuid.uuid4().hex[:8]}", user_id, f"Claimed Free Share: {row['title']}", listing_id, now),
        )

    inv_id = f"inv-{uuid.uuid4().hex[:10]}"
    conn.execute(
        """
        INSERT INTO society_inventory (
            id, user_id, listing_id, title, category, trade_mode, seller_name, payload_note, exchange_offer, acquired_at
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            inv_id,
            user_id,
            listing_id,
            row["title"],
            row["category"],
            mode,
            row["seller_name"],
            row["payload_note"] or "Unlocked in your WAI Society inventory",
            (exchange_offer or "").strip()[:200],
            now,
        ),
    )
    conn.execute("UPDATE society_listings SET claims_count = claims_count + 1 WHERE id = ?", (listing_id,))
    conn.commit()
    return {
        "inventory_id": inv_id,
        "wallet": get_wallet_summary(conn, user_id),
        "listings": list_marketplace(conn),
    }


def list_chat_messages(conn: sqlite3.Connection, channel: str = "plaza", limit: int = 60) -> Dict[str, Any]:
    _ensure_seeded(conn)
    clean_ch = channel if any(c["id"] == channel for c in SOCIETY_CHANNELS) else "plaza"
    rows = conn.execute(
        """
        SELECT * FROM society_chat_messages
        WHERE channel = ?
        ORDER BY created_at DESC
        LIMIT ?
        """,
        (clean_ch, limit),
    ).fetchall()
    msgs = [dict(r) for r in reversed(rows)]
    return {"channel": clean_ch, "channels": SOCIETY_CHANNELS, "messages": msgs}


def post_chat_message(
    conn: sqlite3.Connection,
    channel: str,
    user_id: str,
    display_name: str,
    content: str,
) -> Dict[str, Any]:
    _ensure_seeded(conn)
    clean_ch = channel if any(c["id"] == channel for c in SOCIETY_CHANNELS) else "plaza"
    clean_msg = (content or "").strip()[:800]
    if not clean_msg:
        raise ValueError("Message cannot be empty")
    now = _now_iso()
    conn.execute(
        """
        INSERT INTO society_chat_messages (id, channel, user_id, display_name, content, created_at)
        VALUES (?, ?, ?, ?, ?, ?)
        """,
        (f"smsg-{uuid.uuid4().hex[:10]}", clean_ch, user_id, (display_name or "Member").strip()[:40], clean_msg, now),
    )
    conn.commit()
    return list_chat_messages(conn, clean_ch)


def list_plaza_posts(conn: sqlite3.Connection, limit: int = 40) -> List[Dict[str, Any]]:
    _ensure_seeded(conn)
    rows = conn.execute("SELECT * FROM society_posts ORDER BY created_at DESC LIMIT ?", (limit,)).fetchall()
    return [dict(r) for r in rows]


def create_plaza_post(
    conn: sqlite3.Connection,
    user_id: str,
    display_name: str,
    tag: str,
    title: str,
    body: str,
) -> List[Dict[str, Any]]:
    _ensure_seeded(conn)
    now = _now_iso()
    conn.execute(
        """
        INSERT INTO society_posts (id, user_id, display_name, tag, title, body, likes, created_at)
        VALUES (?, ?, ?, ?, ?, ?, 0, ?)
        """,
        (
            f"spost-{uuid.uuid4().hex[:10]}",
            user_id,
            (display_name or "Member").strip()[:40],
            (tag or "general").strip()[:30],
            title.strip()[:120],
            body.strip()[:1200],
            now,
        ),
    )
    conn.commit()
    return list_plaza_posts(conn)


def like_plaza_post(conn: sqlite3.Connection, post_id: str) -> List[Dict[str, Any]]:
    conn.execute("UPDATE society_posts SET likes = likes + 1 WHERE id = ?", (post_id,))
    conn.commit()
    return list_plaza_posts(conn)
