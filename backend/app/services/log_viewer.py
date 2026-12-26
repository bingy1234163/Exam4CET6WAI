"""Structured in-memory + rotating JSONL log capture, search, and Auto-Issue Monitor for /admin and Tencent CLS."""
from __future__ import annotations

import json
import logging
import os
import threading
import time
import traceback
from collections import deque
from datetime import datetime, timezone
from logging.handlers import RotatingFileHandler
from pathlib import Path
from typing import Any, Deque, Dict, List, Optional

from ..db import get_conn
from .issue_tracker import create_issue_report

_MAX_MEMORY_ENTRIES = 2000
_DEDUPE_COOLDOWN_SEC = 1800  # 30 minutes per unique (method, path, error_type)
_LOCK = threading.Lock()
_BUFFER: Deque[Dict[str, Any]] = deque(maxlen=_MAX_MEMORY_ENTRIES)
_FILE_HANDLER: Optional[RotatingFileHandler] = None
_LOG_FILE_PATH: Optional[Path] = None

_AUTO_MONITOR_ENABLED: bool = os.getenv("EXAM4CET6WAI_AUTO_LOG_MONITOR", "1") != "0"
_FINGERPRINT_CACHE: Dict[str, Dict[str, Any]] = {}
_AUTO_ISSUES_CREATED: int = 0


def set_auto_monitor_enabled(enabled: bool) -> bool:
    global _AUTO_MONITOR_ENABLED
    with _LOCK:
        _AUTO_MONITOR_ENABLED = bool(enabled)
        return _AUTO_MONITOR_ENABLED


def get_auto_monitor_status() -> Dict[str, Any]:
    with _LOCK:
        return {
            "enabled": _AUTO_MONITOR_ENABLED,
            "auto_issues_created": _AUTO_ISSUES_CREATED,
            "cooldown_seconds": _DEDUPE_COOLDOWN_SEC,
            "tracked_fingerprints": len(_FINGERPRINT_CACHE),
        }


def _resolve_log_path() -> Path:
    db_path = os.getenv("EXAM4CET6WAI_DB_PATH")
    if db_path:
        base = Path(db_path).resolve().parent
    else:
        base = Path(__file__).resolve().parents[3] / "data"
    log_dir = base / "logs"
    log_dir.mkdir(parents=True, exist_ok=True)
    return log_dir / "backend.jsonl"


def _ensure_file_handler() -> Optional[RotatingFileHandler]:
    global _FILE_HANDLER, _LOG_FILE_PATH
    if _FILE_HANDLER is not None:
        return _FILE_HANDLER
    try:
        path = _resolve_log_path()
        _LOG_FILE_PATH = path
        handler = RotatingFileHandler(
            str(path),
            maxBytes=5 * 1024 * 1024,
            backupCount=5,
            encoding="utf-8",
        )
        _FILE_HANDLER = handler
        if path.exists():
            lines = path.read_text(encoding="utf-8", errors="replace").splitlines()[-500:]
            for line in lines:
                try:
                    entry = json.loads(line)
                    if isinstance(entry, dict):
                        _BUFFER.append(entry)
                except Exception:
                    continue
        return handler
    except Exception:
        return None


def _compute_fingerprint(entry: Dict[str, Any]) -> str:
    method = str(entry.get("method") or "REQ").upper()
    path = str(entry.get("path") or "/unknown")
    err = str(entry.get("error") or entry.get("message") or "500")
    err_type = err.split(":", 1)[0].strip()[:80]
    return f"{method}:{path}:{err_type}"


def _recent_context_lines(limit: int = 5) -> str:
    with _LOCK:
        tail = list(_BUFFER)[-limit:]
    lines = []
    for e in tail:
        lines.append(
            f"[{e.get('timestamp', '')[:19]}] {e.get('level', 'INFO')} "
            f"{e.get('status_code') or '-'} {e.get('message', '')}"
        )
    return "\n".join(lines)


def create_issue_from_log_entry(
    entry: Dict[str, Any],
    *,
    force: bool = False,
    reporter_name: str = "Auto Log Monitor",
    reporter_role: str = "system",
) -> Optional[Dict[str, Any]]:
    """Create (or deduplicate into an existing open) issue_report with error log & stack trace."""
    global _AUTO_ISSUES_CREATED
    fp = _compute_fingerprint(entry)
    now_ts = time.time()

    if not force:
        with _LOCK:
            cached = _FINGERPRINT_CACHE.get(fp)
            if cached and (now_ts - float(cached.get("ts", 0))) < _DEDUPE_COOLDOWN_SEC:
                issue_id = str(cached.get("issue_id") or "")
                cached["count"] = int(cached.get("count", 1)) + 1
                cached["ts"] = now_ts
                if issue_id:
                    entry["issue_id"] = issue_id
                    # Update occurrence count on existing open issue in DB best-effort
                    try:
                        conn = get_conn()
                        try:
                            row = conn.execute(
                                "SELECT context_json FROM issue_reports WHERE id = ? AND status NOT IN ('deployed', 'rejected')",
                                (issue_id,),
                            ).fetchone()
                            if row:
                                ctx = json.loads(row["context_json"] or "{}")
                                ctx["occurrences"] = int(ctx.get("occurrences", 1)) + 1
                                ctx["last_seen_at"] = entry.get("timestamp")
                                conn.execute(
                                    "UPDATE issue_reports SET context_json = ?, updated_at = ? WHERE id = ?",
                                    (
                                        json.dumps(ctx, ensure_ascii=False),
                                        datetime.now(timezone.utc).isoformat(),
                                        issue_id,
                                    ),
                                )
                                conn.commit()
                                return {"id": issue_id, "deduplicated": True, "occurrences": ctx["occurrences"]}
                        finally:
                            conn.close()
                    except Exception:
                        return {"id": issue_id, "deduplicated": True}

    method = str(entry.get("method") or "HTTP")
    path = str(entry.get("path") or "/")
    status_code = entry.get("status_code") or 500
    error_text = str(entry.get("error") or entry.get("message") or "Internal Server Error")
    tb_text = str(entry.get("traceback") or "").strip()
    recent_ctx = _recent_context_lines(5)

    title = f"[Auto-Monitor] {status_code} {method} {path}: {error_text[:70]}"[:160]
    desc_parts = [
        f"Automatically detected backend error on `{method} {path}` (HTTP {status_code}).",
        f"- Timestamp (UTC): {entry.get('timestamp', '')}",
        f"- Duration: {entry.get('duration_ms', '-')} ms",
        f"- Error: {error_text}",
    ]
    if tb_text:
        desc_parts.append(f"\n### Stack Trace\n```python\n{tb_text[-3500:]}\n```")
    if recent_ctx:
        desc_parts.append(f"\n### Recent Log Context\n```\n{recent_ctx}\n```")
    description = "\n".join(desc_parts)

    try:
        conn = get_conn()
        try:
            res = create_issue_report(
                conn=conn,
                user_id="system-log-monitor",
                reporter_name=reporter_name,
                reporter_role=reporter_role,
                title=title,
                description=description,
                type_hint="bug",
                active_tab="backend-monitor",
                device_class="server",
                context={
                    "source": "auto_log_monitor" if not force else "admin_log_viewer",
                    "fingerprint": fp,
                    "method": method,
                    "path": path,
                    "status_code": status_code,
                    "last_error": error_text,
                    "traceback": tb_text[-3500:],
                    "occurrences": 1,
                    "first_seen_at": entry.get("timestamp"),
                    "last_seen_at": entry.get("timestamp"),
                },
            )
            issue_id = str(res["id"])
            entry["issue_id"] = issue_id
            with _LOCK:
                _FINGERPRINT_CACHE[fp] = {"issue_id": issue_id, "ts": now_ts, "count": 1}
                if not force:
                    _AUTO_ISSUES_CREATED += 1
            return {"id": issue_id, "deduplicated": False, "report": res, "alerts": res.get("alerts_dispatched", [])}
        finally:
            conn.close()
    except Exception:
        return None


def record_log_entry(
    *,
    level: str = "INFO",
    service: str = "backend",
    message: str = "",
    method: str = "",
    path: str = "",
    status_code: Optional[int] = None,
    duration_ms: Optional[float] = None,
    user_id: str = "",
    error: str = "",
    tb: str = "",
    auto_monitor: bool = True,
) -> Dict[str, Any]:
    entry: Dict[str, Any] = {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "level": level.upper(),
        "service": service,
        "message": message,
        "method": method,
        "path": path,
        "status_code": status_code,
        "duration_ms": round(duration_ms, 1) if duration_ms is not None else None,
        "user_id": user_id,
        "error": error,
        "traceback": tb,
        "issue_id": "",
    }

    should_trigger_issue = (
        auto_monitor
        and _AUTO_MONITOR_ENABLED
        and ((status_code is not None and status_code >= 500) or (level.upper() == "ERROR" and bool(tb)))
    )
    if should_trigger_issue:
        create_issue_from_log_entry(entry, force=False)

    line = json.dumps(entry, ensure_ascii=False)
    with _LOCK:
        _BUFFER.append(entry)
        fh = _ensure_file_handler()
        if fh is not None:
            try:
                rec = logging.LogRecord(
                    name="exam4cet6wai.jsonl",
                    level=logging.ERROR if level.upper() == "ERROR" else logging.INFO,
                    pathname="",
                    lineno=0,
                    msg=line,
                    args=(),
                    exc_info=None,
                )
                fh.emit(rec)
            except Exception:
                pass
    return entry


def record_exception(
    *,
    method: str,
    path: str,
    exc: BaseException,
    duration_ms: float,
    user_id: str = "",
) -> Dict[str, Any]:
    tb_text = "".join(traceback.format_exception(type(exc), exc, exc.__traceback__))
    return record_log_entry(
        level="ERROR",
        service="backend",
        message=f"{method} {path} -> 500 ({type(exc).__name__}: {exc})",
        method=method,
        path=path,
        status_code=500,
        duration_ms=duration_ms,
        user_id=user_id,
        error=f"{type(exc).__name__}: {exc}",
        tb=tb_text[-4000:],
        auto_monitor=True,
    )


def search_logs(
    *,
    q: str = "",
    level: str = "ALL",
    status_min: Optional[int] = None,
    limit: int = 150,
) -> Dict[str, Any]:
    safe_limit = max(1, min(500, int(limit or 150)))
    query = (q or "").strip().lower()
    lvl = (level or "ALL").strip().upper()

    with _LOCK:
        _ensure_file_handler()
        snapshot = list(_BUFFER)
        monitor_enabled = _AUTO_MONITOR_ENABLED
        auto_issues_created = _AUTO_ISSUES_CREATED

    total_buffered = len(snapshot)
    error_count = sum(1 for e in snapshot if e.get("level") == "ERROR" or (e.get("status_code") or 0) >= 500)
    warn_count = sum(1 for e in snapshot if e.get("level") in ("WARN", "WARNING") or 400 <= (e.get("status_code") or 0) < 500)

    filtered: List[Dict[str, Any]] = []
    for entry in reversed(snapshot):
        if lvl not in ("", "ALL"):
            e_lvl = str(entry.get("level") or "").upper()
            if lvl == "WARN" and e_lvl not in ("WARN", "WARNING"):
                continue
            if lvl != "WARN" and e_lvl != lvl:
                continue
        if status_min is not None:
            sc = entry.get("status_code")
            if sc is None or int(sc) < status_min:
                continue
        if query:
            haystack = " ".join(
                str(entry.get(k) or "")
                for k in ("message", "path", "method", "error", "traceback", "user_id", "level", "status_code", "issue_id")
            ).lower()
            if query not in haystack:
                continue
        filtered.append(entry)
        if len(filtered) >= safe_limit:
            break

    return {
        "entries": filtered,
        "summary": {
            "total_buffered": total_buffered,
            "matched": len(filtered),
            "error_count": error_count,
            "warn_count": warn_count,
            "log_file_path": str(_LOG_FILE_PATH or _resolve_log_path()),
            "auto_monitor_enabled": monitor_enabled,
            "auto_issues_created": auto_issues_created,
        },
    }


def export_logs_jsonl(limit: int = 1000) -> str:
    with _LOCK:
        _ensure_file_handler()
        items = list(_BUFFER)[-max(1, min(2000, limit)) :]
    return "\n".join(json.dumps(item, ensure_ascii=False) for item in items) + ("\n" if items else "")
