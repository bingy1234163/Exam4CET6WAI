"use client";

import React, { useCallback, useEffect, useState } from "react";
import {
  AlertTriangle,
  Bell,
  Bug,
  ChevronDown,
  ChevronRight,
  Cloud,
  Download,
  RefreshCw,
  Save,
  Search,
  ShieldCheck,
  Terminal,
} from "lucide-react";
import { api } from "@/lib/api";
import type { AdminLogEntry, AdminLogsResponse, NotificationSettings } from "@/lib/types";

export function AdminLogsTab() {
  const [data, setData] = useState<AdminLogsResponse | null>(null);
  const [q, setQ] = useState("");
  const [level, setLevel] = useState<"ALL" | "ERROR" | "WARN" | "INFO">("ALL");
  const [only5xx, setOnly5xx] = useState(false);
  const [autoRefresh, setAutoRefresh] = useState(false);
  const [loading, setLoading] = useState(false);
  const [expanded, setExpanded] = useState<Record<number, boolean>>({});
  const [showClsGuide, setShowClsGuide] = useState(false);
  const [showAlertConfig, setShowAlertConfig] = useState(false);
  const [notifSettings, setNotifSettings] = useState<NotificationSettings | null>(null);
  const [savingNotif, setSavingNotif] = useState(false);
  const [notifMsg, setNotifMsg] = useState<string | null>(null);
  const [creatingIdx, setCreatingIdx] = useState<number | null>(null);
  const [createdMap, setCreatedMap] = useState<Record<number, string>>({});
  const [monitorBusy, setMonitorBusy] = useState(false);

  const loadLogs = useCallback(async () => {
    setLoading(true);
    try {
      const res = await api.adminSearchLogs({
        q: q.trim() || undefined,
        level,
        status_min: only5xx ? 500 : undefined,
        limit: 200,
      });
      setData(res);
    } finally {
      setLoading(false);
    }
  }, [q, level, only5xx]);

  useEffect(() => {
    void loadLogs();
  }, [loadLogs]);

  useEffect(() => {
    api
      .adminGetNotificationSettings()
      .then((s) => setNotifSettings(s))
      .catch(() => {});
  }, []);

  const handleSaveNotif = async () => {
    if (!notifSettings) return;
    setSavingNotif(true);
    setNotifMsg(null);
    try {
      const updated = await api.adminUpdateNotificationSettings({
        notify_on_auto_log: notifSettings.notify_on_auto_log ?? true,
        auto_log_slack: notifSettings.auto_log_slack ?? true,
        auto_log_email: notifSettings.auto_log_email ?? true,
        auto_log_mobile: notifSettings.auto_log_mobile ?? false,
        auto_log_wechat: notifSettings.auto_log_wechat ?? false,
        slack_enabled: notifSettings.slack_enabled,
        slack_webhook_url: notifSettings.slack_webhook_url,
        email_enabled: notifSettings.email_enabled,
        email_recipients: notifSettings.email_recipients,
        mobile_enabled: notifSettings.mobile_enabled,
        mobile_webhook_url: notifSettings.mobile_webhook_url,
        wechat_enabled: notifSettings.wechat_enabled,
        wechat_webhook_url: notifSettings.wechat_webhook_url,
      });
      setNotifSettings(updated);
      setNotifMsg("Auto-log notification settings saved.");
    } finally {
      setSavingNotif(false);
    }
  };

  useEffect(() => {
    if (!autoRefresh) return;
    const id = window.setInterval(() => {
      void loadLogs();
    }, 5000);
    return () => window.clearInterval(id);
  }, [autoRefresh, loadLogs]);

  const handleExportJsonl = () => {
    if (!data?.entries.length) return;
    const content = data.entries.map((e) => JSON.stringify(e)).join("\n") + "\n";
    const blob = new Blob([content], { type: "application/x-ndjson;charset=utf-8;" });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = `exam4cet6wai-logs-${new Date().toISOString().slice(0, 19).replace(/[:T]/g, "-")}.jsonl`;
    a.click();
    URL.revokeObjectURL(url);
  };

  const handleToggleMonitor = async () => {
    const next = !(data?.summary.auto_monitor_enabled ?? true);
    setMonitorBusy(true);
    try {
      await api.adminToggleLogMonitor(next);
      await loadLogs();
    } finally {
      setMonitorBusy(false);
    }
  };

  const handleCreateIssue = async (entry: AdminLogEntry, idx: number) => {
    setCreatingIdx(idx);
    try {
      const res = await api.adminCreateIssueFromLog(entry);
      setCreatedMap((prev) => ({ ...prev, [idx]: res.id }));
    } finally {
      setCreatingIdx(null);
    }
  };

  const entries: AdminLogEntry[] = data?.entries || [];
  const monitorOn = data?.summary.auto_monitor_enabled ?? true;

  return (
    <div className="space-y-4">
      {/* KPI Summary Strip */}
      <div className="grid grid-cols-2 lg:grid-cols-5 gap-3">
        <div className="rounded-xl border border-slate-200 bg-white p-4 shadow-2xs">
          <div className="text-[11px] font-semibold uppercase text-slate-400">Buffered Events</div>
          <div className="mt-1 text-2xl font-extrabold text-slate-900">
            {data?.summary.total_buffered ?? 0}
          </div>
        </div>
        <div className="rounded-xl border border-slate-200 bg-white p-4 shadow-2xs">
          <div className="text-[11px] font-semibold uppercase text-slate-400">Matched Results</div>
          <div className="mt-1 text-2xl font-extrabold text-indigo-700">
            {data?.summary.matched ?? 0}
          </div>
        </div>
        <div className="rounded-xl border border-rose-200 bg-rose-50/60 p-4 shadow-2xs">
          <div className="text-[11px] font-semibold uppercase text-rose-600">Errors / 5xx</div>
          <div className="mt-1 text-2xl font-extrabold text-rose-700">
            {data?.summary.error_count ?? 0}
          </div>
        </div>
        <div className="rounded-xl border border-amber-200 bg-amber-50/60 p-4 shadow-2xs">
          <div className="text-[11px] font-semibold uppercase text-amber-700">Warnings / 4xx</div>
          <div className="mt-1 text-2xl font-extrabold text-amber-800">
            {data?.summary.warn_count ?? 0}
          </div>
        </div>
        <div className="rounded-xl border border-emerald-200 bg-emerald-50/60 p-4 shadow-2xs flex flex-col justify-between">
          <div className="flex items-center justify-between gap-1">
            <span className="text-[11px] font-semibold uppercase text-emerald-700">Auto-Monitor</span>
            <button
              type="button"
              disabled={monitorBusy}
              onClick={() => void handleToggleMonitor()}
              className={`rounded-full px-2 py-0.5 text-[10px] font-bold ${
                monitorOn ? "bg-emerald-600 text-white" : "bg-slate-300 text-slate-700"
              }`}
            >
              {monitorOn ? "ON" : "OFF"}
            </button>
          </div>
          <div className="mt-1 flex items-baseline gap-1.5">
            <span className="text-2xl font-extrabold text-emerald-800">
              {data?.summary.auto_issues_created ?? 0}
            </span>
            <span className="text-[11px] text-emerald-700">auto issues</span>
          </div>
        </div>
      </div>

      {/* Search & Filter Toolbar */}
      <div className="rounded-xl border border-slate-200 bg-white p-4 shadow-2xs space-y-3">
        <div className="flex flex-wrap items-center gap-2">
          <div className="relative flex-1 min-w-[220px]">
            <Search className="pointer-events-none absolute left-3 top-2.5 h-3.5 w-3.5 text-slate-400" />
            <input
              type="text"
              value={q}
              onChange={(e) => setQ(e.target.value)}
              onKeyDown={(e) => {
                if (e.key === "Enter") void loadLogs();
              }}
              placeholder="Search path, status (500), error, traceback..."
              className="w-full rounded-lg border border-slate-300 bg-white pl-8 pr-3 py-1.5 text-xs text-slate-900 focus:border-indigo-500 focus:outline-none"
            />
          </div>

          <div className="inline-flex rounded-lg border border-slate-200 bg-slate-50 p-0.5 text-xs">
            {(["ALL", "ERROR", "WARN", "INFO"] as const).map((lvl) => (
              <button
                key={lvl}
                type="button"
                onClick={() => setLevel(lvl)}
                className={`rounded-md px-2.5 py-1 font-semibold ${
                  level === lvl
                    ? lvl === "ERROR"
                      ? "bg-rose-600 text-white"
                      : lvl === "WARN"
                      ? "bg-amber-600 text-white"
                      : "bg-slate-900 text-white"
                    : "text-slate-600 hover:bg-white"
                }`}
              >
                {lvl}
              </button>
            ))}
          </div>

          <label className="inline-flex items-center gap-1.5 rounded-lg border border-slate-200 bg-white px-2.5 py-1.5 text-xs font-semibold text-slate-700 cursor-pointer">
            <input
              type="checkbox"
              checked={only5xx}
              onChange={(e) => setOnly5xx(e.target.checked)}
              className="rounded border-slate-300"
            />
            5xx Only
          </label>

          <label className="inline-flex items-center gap-1.5 rounded-lg border border-slate-200 bg-white px-2.5 py-1.5 text-xs font-semibold text-slate-700 cursor-pointer">
            <input
              type="checkbox"
              checked={autoRefresh}
              onChange={(e) => setAutoRefresh(e.target.checked)}
              className="rounded border-slate-300"
            />
            Auto 5s
          </label>

          <button
            type="button"
            onClick={() => void loadLogs()}
            disabled={loading}
            className="inline-flex items-center gap-1 rounded-lg bg-indigo-600 px-3 py-1.5 text-xs font-semibold text-white hover:bg-indigo-700 disabled:opacity-50"
          >
            <RefreshCw className={`h-3.5 w-3.5 ${loading ? "animate-spin" : ""}`} />
            Search
          </button>

          <button
            type="button"
            onClick={handleExportJsonl}
            className="inline-flex items-center gap-1 rounded-lg border border-slate-200 bg-white px-2.5 py-1.5 text-xs font-semibold text-slate-700 hover:bg-slate-50"
          >
            <Download className="h-3.5 w-3.5" /> Export JSONL
          </button>

          <button
            type="button"
            onClick={() => setShowAlertConfig((v) => !v)}
            className="inline-flex items-center gap-1 rounded-lg border border-indigo-200 bg-indigo-50 px-2.5 py-1.5 text-xs font-semibold text-indigo-800 hover:bg-indigo-100"
          >
            <Bell className="h-3.5 w-3.5" /> Alert Config
          </button>

          <button
            type="button"
            onClick={() => setShowClsGuide((v) => !v)}
            className="inline-flex items-center gap-1 rounded-lg border border-sky-200 bg-sky-50 px-2.5 py-1.5 text-xs font-semibold text-sky-800 hover:bg-sky-100"
          >
            <Cloud className="h-3.5 w-3.5" /> Tencent CLS
          </button>
        </div>

        {showAlertConfig && notifSettings && (
          <div className="rounded-xl border border-indigo-200 bg-indigo-50/50 p-4 text-xs space-y-3">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div>
                <div className="font-bold text-indigo-950">Auto Log Notification Channels</div>
                <div className="text-[11px] text-indigo-800">
                  Defaults to Slack &amp; Email on backend 5xx errors; Mobile &amp; WeChat are optional.
                </div>
              </div>
              <label className="inline-flex items-center gap-1.5 font-bold text-indigo-900 cursor-pointer">
                <input
                  type="checkbox"
                  checked={notifSettings.notify_on_auto_log ?? true}
                  onChange={(e) =>
                    setNotifSettings({ ...notifSettings, notify_on_auto_log: e.target.checked })
                  }
                />
                Enable Auto Log Alerts
              </label>
            </div>

            <div className="grid gap-2 sm:grid-cols-2 lg:grid-cols-4">
              {(
                [
                  ["auto_log_slack", "slack_enabled", "Slack", "Default"],
                  ["auto_log_email", "email_enabled", "Email", "Default"],
                  ["auto_log_mobile", "mobile_enabled", "Mobile", "Optional"],
                  ["auto_log_wechat", "wechat_enabled", "WeChat", "Optional"],
                ] as const
              ).map(([autoKey, chKey, label, tag]) => {
                const checked = Boolean(notifSettings[autoKey]);
                return (
                  <label
                    key={autoKey}
                    className={`flex items-center justify-between rounded-lg border px-3 py-2 cursor-pointer ${
                      checked ? "border-indigo-400 bg-white" : "border-slate-200 bg-white/60"
                    }`}
                  >
                    <span className="inline-flex items-center gap-2 font-semibold text-slate-800">
                      <input
                        type="checkbox"
                        checked={checked}
                        onChange={(e) =>
                          setNotifSettings({
                            ...notifSettings,
                            [autoKey]: e.target.checked,
                            [chKey]: e.target.checked ? true : notifSettings[chKey],
                          })
                        }
                      />
                      {label}
                    </span>
                    <span
                      className={`rounded-full px-1.5 py-0.5 text-[10px] font-semibold ${
                        tag === "Default"
                          ? "bg-indigo-100 text-indigo-700"
                          : "bg-slate-100 text-slate-500"
                      }`}
                    >
                      {tag}
                    </span>
                  </label>
                );
              })}
            </div>

            <div className="grid gap-2 sm:grid-cols-2">
              <input
                type="text"
                value={notifSettings.slack_webhook_url || ""}
                onChange={(e) =>
                  setNotifSettings({ ...notifSettings, slack_webhook_url: e.target.value })
                }
                placeholder="Slack Webhook URL (https://hooks.slack.com/...)"
                className="rounded-lg border border-slate-300 bg-white px-2.5 py-1.5 text-xs"
              />
              <input
                type="text"
                value={notifSettings.email_recipients || ""}
                onChange={(e) =>
                  setNotifSettings({ ...notifSettings, email_recipients: e.target.value })
                }
                placeholder="Email recipients (comma-separated)"
                className="rounded-lg border border-slate-300 bg-white px-2.5 py-1.5 text-xs"
              />
              <input
                type="text"
                value={notifSettings.mobile_webhook_url || ""}
                onChange={(e) =>
                  setNotifSettings({ ...notifSettings, mobile_webhook_url: e.target.value })
                }
                placeholder="Mobile Push Webhook URL (optional, e.g. Bark)"
                className="rounded-lg border border-slate-300 bg-white px-2.5 py-1.5 text-xs"
              />
              <input
                type="text"
                value={notifSettings.wechat_webhook_url || ""}
                onChange={(e) =>
                  setNotifSettings({ ...notifSettings, wechat_webhook_url: e.target.value })
                }
                placeholder="WeChat Work / ServerChan Webhook URL (optional)"
                className="rounded-lg border border-slate-300 bg-white px-2.5 py-1.5 text-xs"
              />
            </div>

            <div className="flex flex-wrap items-center justify-between gap-2">
              <span className="text-[11px] text-emerald-700 font-semibold">{notifMsg || ""}</span>
              <div className="flex items-center gap-2">
                <button
                  type="button"
                  onClick={async () => {
                    const res = await api.adminTestNotification();
                    setNotifMsg(`Test sent across ${res.deliveries.length} configured channel(s).`);
                  }}
                  className="rounded-lg border border-indigo-200 bg-white px-3 py-1.5 text-xs font-semibold text-indigo-800 hover:bg-indigo-50"
                >
                  Send Test Alert
                </button>
                <button
                  type="button"
                  disabled={savingNotif}
                  onClick={() => void handleSaveNotif()}
                  className="inline-flex items-center gap-1 rounded-lg bg-indigo-600 px-3 py-1.5 text-xs font-semibold text-white hover:bg-indigo-700 disabled:opacity-50"
                >
                  <Save className="h-3.5 w-3.5" />
                  {savingNotif ? "Saving..." : "Save Alert Config"}
                </button>
              </div>
            </div>
          </div>
        )}

        {showClsGuide && (
          <div className="rounded-lg border border-sky-200 bg-sky-50/70 p-3 text-xs text-sky-950 space-y-1.5">
            <div className="font-bold">Tencent Cloud CLS Integration (Region: ap-beijing)</div>
            <p className="text-sky-900">
              Backend logs are also written as structured JSONL to{" "}
              <code className="rounded bg-white px-1.5 py-0.5 font-mono text-[11px]">
                {data?.summary.log_file_path || "/app/data/logs/backend.jsonl"}
              </code>{" "}
              (host path:{" "}
              <code className="rounded bg-white px-1.5 py-0.5 font-mono text-[11px]">
                /home/ubuntu/Exam4CET6WAI/data/logs/backend.jsonl
              </code>
              ).
            </p>
            <p className="text-sky-900">
              Run{" "}
              <code className="rounded bg-white px-1.5 py-0.5 font-mono text-[11px]">
                CLS_SECRET_ID=... CLS_SECRET_KEY=... bash deploy/setup_tencent_cls.sh
              </code>{" "}
              on the VM to connect LogListener to Tencent Cloud CLS.
            </p>
          </div>
        )}
      </div>

      {/* Log Stream Table */}
      <div className="rounded-xl border border-slate-200 bg-white shadow-2xs overflow-hidden">
        <div className="border-b border-slate-200 bg-slate-50 px-4 py-2.5 flex items-center justify-between text-xs font-bold text-slate-700">
          <span className="inline-flex items-center gap-1.5">
            <Terminal className="h-3.5 w-3.5 text-indigo-600" />
            Live Backend Log Stream (Newest First)
          </span>
          <span className="text-[11px] font-normal text-slate-500">{entries.length} shown</span>
        </div>

        {entries.length === 0 ? (
          <div className="p-8 text-center text-xs text-slate-500">
            No log entries match your current filter.
          </div>
        ) : (
          <div className="divide-y divide-slate-100 max-h-[560px] overflow-y-auto font-mono text-xs">
            {entries.map((entry, idx) => {
              const isErr = entry.level === "ERROR" || (entry.status_code ?? 0) >= 500;
              const isWarn = !isErr && (entry.level === "WARN" || (entry.status_code ?? 0) >= 400);
              const hasTb = Boolean(entry.traceback || entry.error);
              const isOpen = Boolean(expanded[idx]);

              return (
                <div key={`${entry.timestamp}-${idx}`} className={isErr ? "bg-rose-50/40" : ""}>
                  <div
                    onClick={() => {
                      if (hasTb) setExpanded((prev) => ({ ...prev, [idx]: !prev[idx] }));
                    }}
                    className={`flex flex-wrap items-center gap-2 px-4 py-2 ${
                      hasTb ? "cursor-pointer hover:bg-slate-50" : ""
                    }`}
                  >
                    {hasTb ? (
                      isOpen ? (
                        <ChevronDown className="h-3.5 w-3.5 text-slate-400 shrink-0" />
                      ) : (
                        <ChevronRight className="h-3.5 w-3.5 text-slate-400 shrink-0" />
                      )
                    ) : (
                      <span className="w-3.5 shrink-0" />
                    )}

                    <span className="text-[11px] text-slate-400 shrink-0">
                      {entry.timestamp.replace("T", " ").slice(0, 19)}
                    </span>

                    <span
                      className={`rounded px-1.5 py-0.5 text-[10px] font-bold shrink-0 ${
                        isErr
                          ? "bg-rose-600 text-white"
                          : isWarn
                          ? "bg-amber-500 text-white"
                          : "bg-slate-200 text-slate-700"
                      }`}
                    >
                      {entry.level}
                    </span>

                    {entry.status_code !== null && (
                      <span
                        className={`rounded px-1.5 py-0.5 text-[10px] font-bold shrink-0 ${
                          entry.status_code >= 500
                            ? "bg-rose-100 text-rose-800"
                            : entry.status_code >= 400
                            ? "bg-amber-100 text-amber-800"
                            : "bg-emerald-100 text-emerald-800"
                        }`}
                      >
                        {entry.status_code}
                      </span>
                    )}

                    <span className="text-slate-800 break-all flex-1">{entry.message}</span>

                    {(entry.issue_id || createdMap[idx]) ? (
                      <span className="inline-flex items-center gap-1 rounded-full bg-emerald-100 px-2 py-0.5 text-[10px] font-bold text-emerald-800 shrink-0">
                        <ShieldCheck className="h-3 w-3" />
                        {entry.issue_id || createdMap[idx]}
                      </span>
                    ) : (isErr || isWarn) ? (
                      <button
                        type="button"
                        disabled={creatingIdx === idx}
                        onClick={(e) => {
                          e.stopPropagation();
                          void handleCreateIssue(entry, idx);
                        }}
                        className="inline-flex items-center gap-1 rounded-md border border-rose-200 bg-white px-2 py-0.5 text-[10px] font-bold text-rose-700 hover:bg-rose-50 shrink-0 disabled:opacity-50"
                      >
                        <Bug className="h-3 w-3" />
                        {creatingIdx === idx ? "Creating..." : "Create Issue"}
                      </button>
                    ) : null}

                    {entry.duration_ms !== null && (
                      <span className="text-[11px] text-slate-400 shrink-0">
                        {entry.duration_ms}ms
                      </span>
                    )}
                  </div>

                  {hasTb && isOpen && (
                    <div className="border-t border-rose-200/70 bg-slate-950 px-4 py-3 text-[11px] text-rose-200 overflow-x-auto">
                      {entry.error && (
                        <div className="mb-1.5 flex items-center gap-1.5 font-bold text-rose-300">
                          <AlertTriangle className="h-3.5 w-3.5 shrink-0" />
                          {entry.error}
                        </div>
                      )}
                      {entry.traceback && <pre className="whitespace-pre-wrap">{entry.traceback}</pre>}
                    </div>
                  )}
                </div>
              );
            })}
          </div>
        )}
      </div>
    </div>
  );
}
