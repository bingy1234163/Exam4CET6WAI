"""ER / Bug Reporting, Auto-Triage (Type/Impact/Priority), and Admin-Configurable Alerts.

Supports:
- In-app ER & Bug submissions with automatic context capture.
- Deterministic auto-triage into Type, Impact, and Priority (P0-P3) with repeat-report escalation.
- Strict manual-deploy lifecycle (never auto-deploys; `pr_ready` fires deploy alerts only).
- Admin-configurable notification channels: Slack, WeChat (WeChat Work / ServerChan), Email (SMTP), and Mobile Push.
"""

from __future__ import annotations

import json
import smtplib
import sqlite3
import urllib.error
import urllib.request
import uuid
from datetime import datetime, timezone
from email.message import EmailMessage
from typing import Any, Dict, List, Optional, Tuple


VALID_TYPES = ("bug", "er", "ux", "content", "performance", "security")
VALID_IMPACTS = ("critical", "high", "medium", "low")
VALID_PRIORITIES = ("P0", "P1", "P2", "P3")
VALID_STATUSES = (
    "new",
    "triaged",
    "fixing",
    "pr_ready",
    "approved_deploy",
    "deployed",
    "rejected",
)


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def triage_issue_report(
    title: str,
    description: str,
    type_hint: Optional[str] = None,
    has_error_context: bool = False,
    similar_open_count: int = 0,
) -> Tuple[str, str, str, str]:
    """Classify an incoming report into (report_type, impact, priority, reason)."""
    blob = f"{title} {description}".lower()
    reasons: List[str] = []

    # 1. Type classification
    if type_hint in VALID_TYPES:
        report_type = type_hint
        reasons.append(f"user selected type={type_hint}")
    elif any(k in blob for k in ("xss", "csrf", "sql injection", "password leak", "token leak", "security", "unauthorized", "bypass")):
        report_type = "security"
        reasons.append("matched security keywords")
    elif any(k in blob for k in ("slow", "timeout", "lag", "freeze", "loading long", "memory", "cpu", "performance")):
        report_type = "performance"
        reasons.append("matched performance keywords")
    elif any(k in blob for k in ("typo", "wrong answer", "passage missing", "audio wrong", "translation error", "question text")):
        report_type = "content"
        reasons.append("matched exam content keywords")
    elif any(k in blob for k in ("feature", "enhancement", "propose", "idea", "add ", "support ", "would be nice", "request")):
        report_type = "er"
        reasons.append("matched enhancement request keywords")
    elif any(k in blob for k in ("font", "layout", "scroll", "mobile", "sidebar", "button", "ui", "ux", "dark mode")):
        report_type = "ux"
        reasons.append("matched UI/UX keywords")
    else:
        report_type = "bug"
        reasons.append("defaulted to bug report")

    # 2. Impact classification
    if report_type == "security" or any(
        k in blob
        for k in ("crash", "500", "502", "503", "cannot login", "can't login", "data loss", "blank page", "blocker", "down")
    ):
        impact = "critical"
        reasons.append("critical outage/auth/security signal")
    elif has_error_context or any(
        k in blob
        for k in ("fail", "broken", "not working", "error", "missing", "unable to", "doesn't work", "can't submit")
    ):
        impact = "high"
        reasons.append("functional failure signal")
    elif report_type in ("performance", "content", "bug"):
        impact = "medium"
        reasons.append("standard functional/content impact")
    else:
        impact = "low"
        reasons.append("enhancement or polish impact")

    # Escalate impact if multiple similar open reports exist in the same area
    if similar_open_count >= 2 and impact in ("low", "medium"):
        impact = "high"
        reasons.append(f"escalated due to {similar_open_count} similar open reports")

    # 3. Priority mapping
    if impact == "critical":
        priority = "P0"
    elif impact == "high":
        priority = "P1"
    elif impact == "medium":
        priority = "P2"
    else:
        priority = "P3"

    return report_type, impact, priority, "; ".join(reasons)


def _ensure_notification_settings(conn: sqlite3.Connection) -> sqlite3.Row:
    row = conn.execute("SELECT * FROM notification_settings WHERE id = 'default'").fetchone()
    if row is None:
        conn.execute(
            "INSERT INTO notification_settings (id, updated_at) VALUES ('default', ?)",
            (_now_iso(),),
        )
        conn.commit()
        row = conn.execute("SELECT * FROM notification_settings WHERE id = 'default'").fetchone()
    return row


def get_notification_settings(conn: sqlite3.Connection, mask_secrets: bool = True) -> Dict[str, Any]:
    row = _ensure_notification_settings(conn)
    logs = conn.execute(
        "SELECT * FROM notification_logs ORDER BY created_at DESC LIMIT 15"
    ).fetchall()
    return {
        "slack_enabled": bool(row["slack_enabled"]),
        "slack_webhook_url": row["slack_webhook_url"],
        "wechat_enabled": bool(row["wechat_enabled"]),
        "wechat_webhook_url": row["wechat_webhook_url"],
        "email_enabled": bool(row["email_enabled"]),
        "email_recipients": row["email_recipients"],
        "smtp_host": row["smtp_host"],
        "smtp_port": int(row["smtp_port"] or 587),
        "smtp_user": row["smtp_user"],
        "smtp_password": "********" if (mask_secrets and row["smtp_password"]) else row["smtp_password"],
        "has_smtp_password": bool(row["smtp_password"]),
        "smtp_from": row["smtp_from"],
        "mobile_enabled": bool(row["mobile_enabled"]),
        "mobile_webhook_url": row["mobile_webhook_url"],
        "notify_on_p0_p1": bool(row["notify_on_p0_p1"]),
        "notify_on_pr_ready": bool(row["notify_on_pr_ready"]),
        "notify_on_auto_log": bool(row["notify_on_auto_log"]) if "notify_on_auto_log" in row.keys() else True,
        "auto_log_slack": bool(row["auto_log_slack"]) if "auto_log_slack" in row.keys() else True,
        "auto_log_email": bool(row["auto_log_email"]) if "auto_log_email" in row.keys() else True,
        "auto_log_mobile": bool(row["auto_log_mobile"]) if "auto_log_mobile" in row.keys() else False,
        "auto_log_wechat": bool(row["auto_log_wechat"]) if "auto_log_wechat" in row.keys() else False,
        "notify_on_manual_report": bool(row["notify_on_manual_report"]) if "notify_on_manual_report" in row.keys() else True,
        "manual_report_slack": bool(row["manual_report_slack"]) if "manual_report_slack" in row.keys() else True,
        "manual_report_email": bool(row["manual_report_email"]) if "manual_report_email" in row.keys() else True,
        "manual_report_mobile": bool(row["manual_report_mobile"]) if "manual_report_mobile" in row.keys() else False,
        "manual_report_wechat": bool(row["manual_report_wechat"]) if "manual_report_wechat" in row.keys() else False,
        "updated_at": row["updated_at"],
        "recent_logs": [dict(r) for r in logs],
    }


def update_notification_settings(conn: sqlite3.Connection, patch: Dict[str, Any]) -> Dict[str, Any]:
    row = _ensure_notification_settings(conn)
    current = dict(row)
    allowed_fields = {
        "slack_enabled",
        "slack_webhook_url",
        "wechat_enabled",
        "wechat_webhook_url",
        "email_enabled",
        "email_recipients",
        "smtp_host",
        "smtp_port",
        "smtp_user",
        "smtp_password",
        "smtp_from",
        "mobile_enabled",
        "mobile_webhook_url",
        "notify_on_p0_p1",
        "notify_on_pr_ready",
        "notify_on_auto_log",
        "auto_log_slack",
        "auto_log_email",
        "auto_log_mobile",
        "auto_log_wechat",
        "notify_on_manual_report",
        "manual_report_slack",
        "manual_report_email",
        "manual_report_mobile",
        "manual_report_wechat",
    }
    updates: Dict[str, Any] = {}
    for k, v in patch.items():
        if k not in allowed_fields or v is None:
            continue
        if k == "smtp_password" and v == "********":
            continue
        if isinstance(v, bool):
            updates[k] = 1 if v else 0
        else:
            updates[k] = v

    if updates:
        updates["updated_at"] = _now_iso()
        cols = ", ".join(f"{k} = ?" for k in updates.keys())
        vals = list(updates.values()) + ["default"]
        conn.execute(f"UPDATE notification_settings SET {cols} WHERE id = ?", vals)
        conn.commit()
    return get_notification_settings(conn, mask_secrets=True)


def _log_delivery(
    conn: sqlite3.Connection,
    report_id: str,
    event_type: str,
    channel: str,
    status: str,
    detail: str,
) -> Dict[str, Any]:
    entry_id = f"nlog-{uuid.uuid4().hex[:10]}"
    now = _now_iso()
    conn.execute(
        """
        INSERT INTO notification_logs (id, report_id, event_type, channel, status, detail, created_at)
        VALUES (?, ?, ?, ?, ?, ?, ?)
        """,
        (entry_id, report_id, event_type, channel, status, detail[:500], now),
    )
    conn.commit()
    return {
        "id": entry_id,
        "report_id": report_id,
        "event_type": event_type,
        "channel": channel,
        "status": status,
        "detail": detail[:500],
        "created_at": now,
    }


def _post_json(url: str, payload: Dict[str, Any], timeout: int = 6) -> Tuple[bool, str]:
    try:
        req = urllib.request.Request(
            url,
            data=json.dumps(payload).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return True, f"HTTP {resp.status}"
    except Exception as exc:
        return False, str(exc)


def _send_email_smtp(settings: Dict[str, Any], subject: str, body: str) -> Tuple[bool, str]:
    recipients = [r.strip() for r in (settings.get("email_recipients") or "").split(",") if r.strip()]
    host = (settings.get("smtp_host") or "").strip()
    if not host or not recipients:
        return False, "SMTP host or recipients not configured"
    try:
        msg = EmailMessage()
        msg["Subject"] = subject
        msg["From"] = (settings.get("smtp_from") or settings.get("smtp_user") or "noreply@exam4cet6wai.local").strip()
        msg["To"] = ", ".join(recipients)
        msg.set_content(body)
        port = int(settings.get("smtp_port") or 587)
        with smtplib.SMTP(host, port, timeout=8) as server:
            server.starttls()
            if settings.get("smtp_user") and settings.get("smtp_password"):
                server.login(settings["smtp_user"], settings["smtp_password"])
            server.send_message(msg)
        return True, f"Sent to {len(recipients)} recipient(s)"
    except Exception as exc:
        return False, str(exc)


def dispatch_alert(
    conn: sqlite3.Connection,
    event_type: str,
    title: str,
    body: str,
    report_id: str = "",
    channels_filter: Optional[List[str]] = None,
) -> List[Dict[str, Any]]:
    """Send notifications across enabled Slack, WeChat, Email, and Mobile channels."""
    settings = get_notification_settings(conn, mask_secrets=False)
    results: List[Dict[str, Any]] = []

    def _want(ch: str) -> bool:
        return channels_filter is None or ch in channels_filter

    # 1. Slack Webhook
    if _want("slack") and settings["slack_enabled"] and settings["slack_webhook_url"]:
        ok, detail = _post_json(settings["slack_webhook_url"], {"text": f"*{title}*\n{body}"})
        results.append(_log_delivery(conn, report_id, event_type, "slack", "sent" if ok else "failed", detail))

    # 2. WeChat (WeChat Work 企业微信 markdown / ServerChan compatible JSON)
    if _want("wechat") and settings["wechat_enabled"] and settings["wechat_webhook_url"]:
        ok, detail = _post_json(
            settings["wechat_webhook_url"],
            {
                "msgtype": "markdown",
                "markdown": {"content": f"### {title}\n{body}"},
                "title": title,
                "desp": body,
            },
        )
        results.append(_log_delivery(conn, report_id, event_type, "wechat", "sent" if ok else "failed", detail))

    # 3. Email (SMTP)
    if _want("email") and settings["email_enabled"] and settings["email_recipients"]:
        ok, detail = _send_email_smtp(settings, title, body)
        results.append(_log_delivery(conn, report_id, event_type, "email", "sent" if ok else "failed", detail))

    # 4. Mobile Push (Bark / generic webhook)
    if _want("mobile") and settings["mobile_enabled"] and settings["mobile_webhook_url"]:
        ok, detail = _post_json(
            settings["mobile_webhook_url"],
            {"title": title, "body": body, "group": "Exam4CET6WAI", "event": event_type},
        )
        results.append(_log_delivery(conn, report_id, event_type, "mobile", "sent" if ok else "failed", detail))

    if not results and channels_filter:
        for ch in channels_filter:
            results.append(
                _log_delivery(conn, report_id, event_type, ch, "skipped", "Channel disabled or endpoint empty")
            )
    return results


def _serialize_report(row: sqlite3.Row) -> Dict[str, Any]:
    d = dict(row)
    try:
        d["context"] = json.loads(d.pop("context_json") or "{}")
    except Exception:
        d["context"] = {}
    return d


def create_issue_report(
    conn: sqlite3.Connection,
    user_id: str,
    reporter_name: str,
    reporter_role: str,
    title: str,
    description: str,
    type_hint: Optional[str] = None,
    active_tab: str = "",
    device_class: str = "pc",
    contact_email: str = "",
    contact_info: str = "",
    screenshot_data_url: str = "",
    context: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    ctx = context or {}
    safe_screenshot = (
        screenshot_data_url.strip()
        if screenshot_data_url and screenshot_data_url.strip().startswith("data:image/")
        else ""
    )
    similar_open = conn.execute(
        """
        SELECT COUNT(*) AS c FROM issue_reports
        WHERE active_tab = ? AND status NOT IN ('deployed', 'rejected')
        """,
        (active_tab,),
    ).fetchone()["c"]

    report_type, impact, priority, triage_reason = triage_issue_report(
        title=title,
        description=description,
        type_hint=type_hint,
        has_error_context=bool(ctx.get("last_error")),
        similar_open_count=int(similar_open or 0),
    )

    report_id = f"iss-{uuid.uuid4().hex[:10]}"
    now = _now_iso()
    conn.execute(
        """
        INSERT INTO issue_reports (
            id, user_id, reporter_name, reporter_role, title, description,
            report_type, impact, priority, status, active_tab, device_class,
            context_json, contact_email, contact_info, screenshot_data_url,
            triage_reason, pr_url, deploy_approved_by, created_at, updated_at
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 'triaged', ?, ?, ?, ?, ?, ?, ?, '', '', ?, ?)
        """,
        (
            report_id,
            user_id,
            reporter_name or "Guest",
            reporter_role or "guest",
            title.strip(),
            description.strip(),
            report_type,
            impact,
            priority,
            active_tab,
            device_class,
            json.dumps(ctx, ensure_ascii=False),
            (contact_email or "").strip()[:160],
            (contact_info or "").strip()[:160],
            safe_screenshot,
            triage_reason,
            now,
            now,
        ),
    )
    conn.commit()
    row = conn.execute("SELECT * FROM issue_reports WHERE id = ?", (report_id,)).fetchone()
    report = _serialize_report(row)

    settings = get_notification_settings(conn, mask_secrets=False)
    alerts: List[Dict[str, Any]] = []
    is_auto_log = ctx.get("source") == "auto_log_monitor"
    if is_auto_log:
        if settings.get("notify_on_auto_log", True):
            auto_channels = [
                ch
                for ch in ("slack", "email", "mobile", "wechat")
                if settings.get(f"auto_log_{ch}", ch in ("slack", "email"))
            ]
            if auto_channels:
                alerts = dispatch_alert(
                    conn,
                    event_type="auto_log_error",
                    title=f"[AUTO-LOG {priority}] {report['title']}",
                    body=(
                        f"Endpoint: {ctx.get('method', '')} {ctx.get('path', '')} | HTTP {ctx.get('status_code', 500)}\n"
                        f"Error: {ctx.get('last_error', '')}\n{description[:500]}"
                    ),
                    report_id=report_id,
                    channels_filter=auto_channels,
                )
    elif settings.get("notify_on_manual_report", True):
        manual_channels = [
            ch
            for ch in ("slack", "email", "mobile", "wechat")
            if settings.get(f"manual_report_{ch}", ch in ("slack", "email"))
        ]
        if manual_channels:
            contact_line = " | ".join(
                p
                for p in (
                    f"Email: {contact_email}" if contact_email else "",
                    f"Contact: {contact_info}" if contact_info else "",
                )
                if p
            )
            alerts = dispatch_alert(
                conn,
                event_type="manual_issue_report",
                title=f"[MANUAL {priority} {report_type.upper()}] {report['title']}",
                body=(
                    f"Impact: {impact} | Tab: {active_tab or 'general'} | Reporter: {reporter_name}\n"
                    f"{(contact_line + chr(10)) if contact_line else ''}"
                    f"Reason: {triage_reason}\n{description[:400]}"
                ),
                report_id=report_id,
                channels_filter=manual_channels,
            )
    elif settings["notify_on_p0_p1"] and priority in ("P0", "P1"):
        alerts = dispatch_alert(
            conn,
            event_type="p0_p1_report",
            title=f"[{priority} {report_type.upper()}] {report['title']}",
            body=(
                f"Impact: {impact} | Tab: {active_tab or 'general'} | Reporter: {reporter_name}\n"
                f"Reason: {triage_reason}\n{description[:300]}"
            ),
            report_id=report_id,
        )
    report["alerts_dispatched"] = alerts
    return report


def list_issue_reports(
    conn: sqlite3.Connection,
    user_id: Optional[str] = None,
    report_type: Optional[str] = None,
    impact: Optional[str] = None,
    priority: Optional[str] = None,
    status: Optional[str] = None,
    limit: int = 100,
) -> List[Dict[str, Any]]:
    clauses: List[str] = []
    params: List[Any] = []
    if user_id:
        clauses.append("user_id = ?")
        params.append(user_id)
    if report_type:
        clauses.append("report_type = ?")
        params.append(report_type)
    if impact:
        clauses.append("impact = ?")
        params.append(impact)
    if priority:
        clauses.append("priority = ?")
        params.append(priority)
    if status:
        clauses.append("status = ?")
        params.append(status)

    where = f"WHERE {' AND '.join(clauses)}" if clauses else ""
    params.append(limit)
    rows = conn.execute(
        f"""
        SELECT * FROM issue_reports
        {where}
        ORDER BY
            CASE priority WHEN 'P0' THEN 0 WHEN 'P1' THEN 1 WHEN 'P2' THEN 2 ELSE 3 END ASC,
            created_at DESC
        LIMIT ?
        """,
        params,
    ).fetchall()
    return [_serialize_report(r) for r in rows]


def update_issue_report(
    conn: sqlite3.Connection,
    report_id: str,
    actor_name: str,
    patch: Dict[str, Any],
) -> Dict[str, Any]:
    existing = conn.execute("SELECT * FROM issue_reports WHERE id = ?", (report_id,)).fetchone()
    if not existing:
        raise ValueError("Issue report not found.")

    updates: Dict[str, Any] = {}
    if patch.get("report_type") in VALID_TYPES:
        updates["report_type"] = patch["report_type"]
    if patch.get("impact") in VALID_IMPACTS:
        updates["impact"] = patch["impact"]
    if patch.get("priority") in VALID_PRIORITIES:
        updates["priority"] = patch["priority"]
    if patch.get("status") in VALID_STATUSES:
        updates["status"] = patch["status"]
        if patch["status"] == "approved_deploy":
            updates["deploy_approved_by"] = actor_name
    if "pr_url" in patch and patch["pr_url"] is not None:
        updates["pr_url"] = str(patch["pr_url"]).strip()

    if updates:
        updates["updated_at"] = _now_iso()
        cols = ", ".join(f"{k} = ?" for k in updates.keys())
        conn.execute(
            f"UPDATE issue_reports SET {cols} WHERE id = ?",
            list(updates.values()) + [report_id],
        )
        conn.commit()

    row = conn.execute("SELECT * FROM issue_reports WHERE id = ?", (report_id,)).fetchone()
    report = _serialize_report(row)

    # Fire manual-deploy-ready alert when transitioning to `pr_ready` (NEVER auto-deploy)
    alerts: List[Dict[str, Any]] = []
    if updates.get("status") == "pr_ready" and existing["status"] != "pr_ready":
        settings = get_notification_settings(conn, mask_secrets=False)
        if settings["notify_on_pr_ready"]:
            alerts = dispatch_alert(
                conn,
                event_type="pr_ready_manual_deploy",
                title=f"[Ready for Manual Deploy] {report['priority']} {report['title']}",
                body=(
                    f"Auto-fix PR is ready for review & manual deploy (auto-deploy disabled).\n"
                    f"Type: {report['report_type']} | Impact: {report['impact']} | Priority: {report['priority']}\n"
                    f"PR: {report['pr_url'] or 'Pending PR link'}"
                ),
                report_id=report_id,
            )
    report["alerts_dispatched"] = alerts
    return report
