"use client";

import React, { useEffect, useState } from "react";
import { Bell, Bug, CheckCircle2, Send } from "lucide-react";
import { api } from "@/lib/api";
import type { IssueReport, NotificationSettings } from "@/lib/types";

export function AdminIssuesAlertsTab() {
  const [subView, setSubView] = useState<"queue" | "alerts">("queue");
  const [reports, setReports] = useState<IssueReport[]>([]);
  const [filterType, setFilterType] = useState("");
  const [filterPriority, setFilterPriority] = useState("");
  const [filterStatus, setFilterStatus] = useState("");
  const [prDrafts, setPrDrafts] = useState<Record<string, string>>({});

  const [settings, setSettings] = useState<NotificationSettings | null>(null);
  const [busy, setBusy] = useState(false);
  const [notice, setNotice] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  const loadReports = async () => {
    try {
      const res = await api.adminListIssueReports({
        report_type: filterType || undefined,
        priority: filterPriority || undefined,
        status: filterStatus || undefined,
      });
      setReports(res.reports || []);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load issue queue.");
    }
  };

  const loadSettings = async () => {
    try {
      const s = await api.adminGetNotificationSettings();
      setSettings(s);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load notification settings.");
    }
  };

  useEffect(() => {
    void loadReports();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [filterType, filterPriority, filterStatus]);

  useEffect(() => {
    void loadSettings();
  }, []);

  const handleUpdateReport = async (
    reportId: string,
    patch: { status?: string; priority?: string; pr_url?: string }
  ) => {
    setBusy(true);
    setError(null);
    setNotice(null);
    try {
      const res = await api.adminUpdateIssueReport(reportId, patch);
      setReports((prev) => prev.map((r) => (r.id === reportId ? res.report : r)));
      if (patch.status === "pr_ready") {
        setNotice("Marked PR Ready — deploy alert dispatched (auto-deploy disabled; manual deploy required).");
      } else {
        setNotice(`Updated ${reportId} (${res.report.status}).`);
      }
      void loadSettings();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to update report.");
    } finally {
      setBusy(false);
    }
  };

  const handleSaveSettings = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!settings) return;
    setBusy(true);
    setError(null);
    setNotice(null);
    try {
      const updated = await api.adminUpdateNotificationSettings({
        slack_enabled: settings.slack_enabled,
        slack_webhook_url: settings.slack_webhook_url,
        wechat_enabled: settings.wechat_enabled,
        wechat_webhook_url: settings.wechat_webhook_url,
        email_enabled: settings.email_enabled,
        email_recipients: settings.email_recipients,
        smtp_host: settings.smtp_host,
        smtp_port: settings.smtp_port,
        smtp_user: settings.smtp_user,
        smtp_password: settings.smtp_password,
        smtp_from: settings.smtp_from,
        mobile_enabled: settings.mobile_enabled,
        mobile_webhook_url: settings.mobile_webhook_url,
        notify_on_p0_p1: settings.notify_on_p0_p1,
        notify_on_pr_ready: settings.notify_on_pr_ready,
        notify_on_auto_log: settings.notify_on_auto_log ?? true,
        auto_log_slack: settings.auto_log_slack ?? true,
        auto_log_email: settings.auto_log_email ?? true,
        auto_log_mobile: settings.auto_log_mobile ?? false,
        auto_log_wechat: settings.auto_log_wechat ?? false,
        notify_on_manual_report: settings.notify_on_manual_report ?? true,
        manual_report_slack: settings.manual_report_slack ?? true,
        manual_report_email: settings.manual_report_email ?? true,
        manual_report_mobile: settings.manual_report_mobile ?? false,
        manual_report_wechat: settings.manual_report_wechat ?? false,
      });
      setSettings(updated);
      setNotice("Saved notification channel settings.");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to save notification settings.");
    } finally {
      setBusy(false);
    }
  };

  const handleTestChannel = async (channel?: "slack" | "wechat" | "email" | "mobile") => {
    setBusy(true);
    setError(null);
    setNotice(null);
    try {
      const res = await api.adminTestNotification(channel);
      const summary = res.deliveries.map((d) => `${d.channel}: ${d.status}`).join(" · ");
      setNotice(`Test alert result — ${summary || "No channels enabled"}`);
      await loadSettings();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to send test alert.");
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex items-center gap-1 rounded-lg border border-slate-200 bg-slate-50 p-0.5 text-xs">
          <button
            type="button"
            onClick={() => setSubView("queue")}
            className={`inline-flex items-center gap-1 rounded-md px-2.5 py-1 font-semibold ${
              subView === "queue" ? "bg-indigo-600 text-white" : "text-slate-600 hover:bg-slate-200/70"
            }`}
          >
            <Bug className="h-3.5 w-3.5" />
            Issues &amp; Deploy Queue ({reports.length})
          </button>
          <button
            type="button"
            onClick={() => setSubView("alerts")}
            className={`inline-flex items-center gap-1 rounded-md px-2.5 py-1 font-semibold ${
              subView === "alerts" ? "bg-indigo-600 text-white" : "text-slate-600 hover:bg-slate-200/70"
            }`}
          >
            <Bell className="h-3.5 w-3.5" />
            Notification Channels (Slack / WeChat / Email / Mobile)
          </button>
        </div>
        <span className="rounded-full bg-amber-50 border border-amber-200 px-2.5 py-0.5 text-[10px] font-semibold text-amber-800">
          Auto-Deploy Disabled · Manual Approval Required
        </span>
      </div>

      {notice && (
        <div className="flex items-center gap-1.5 rounded-lg border border-emerald-200 bg-emerald-50 px-3 py-2 text-xs text-emerald-800">
          <CheckCircle2 className="h-3.5 w-3.5 shrink-0" />
          <span>{notice}</span>
        </div>
      )}
      {error && (
        <div className="rounded-lg border border-rose-200 bg-rose-50 px-3 py-2 text-xs text-rose-700">
          {error}
        </div>
      )}

      {subView === "queue" ? (
        <div className="space-y-3">
          <div className="flex flex-wrap items-center gap-2 text-xs">
            <select
              value={filterType}
              onChange={(e) => setFilterType(e.target.value)}
              className="rounded-md border border-slate-300 bg-white px-2 py-1"
            >
              <option value="">All Types</option>
              <option value="bug">Bug</option>
              <option value="er">ER</option>
              <option value="ux">UX</option>
              <option value="content">Content</option>
              <option value="performance">Performance</option>
              <option value="security">Security</option>
            </select>
            <select
              value={filterPriority}
              onChange={(e) => setFilterPriority(e.target.value)}
              className="rounded-md border border-slate-300 bg-white px-2 py-1"
            >
              <option value="">All Priorities</option>
              <option value="P0">P0</option>
              <option value="P1">P1</option>
              <option value="P2">P2</option>
              <option value="P3">P3</option>
            </select>
            <select
              value={filterStatus}
              onChange={(e) => setFilterStatus(e.target.value)}
              className="rounded-md border border-slate-300 bg-white px-2 py-1"
            >
              <option value="">All Statuses</option>
              <option value="triaged">Triaged</option>
              <option value="fixing">Fixing</option>
              <option value="pr_ready">PR Ready (Awaiting Deploy)</option>
              <option value="approved_deploy">Approved for Deploy</option>
              <option value="deployed">Deployed</option>
              <option value="rejected">Rejected</option>
            </select>
          </div>

          {reports.length === 0 ? (
            <div className="rounded-lg border border-dashed border-slate-300 p-6 text-center text-xs text-slate-500">
              No ER / Bug reports match the current filter.
            </div>
          ) : (
            <div className="space-y-2.5">
              {reports.map((r) => (
                <div
                  key={r.id}
                  className="rounded-xl border border-slate-200 bg-white p-3.5 text-xs space-y-2"
                >
                  <div className="flex flex-wrap items-start justify-between gap-2">
                    <div className="space-y-0.5">
                      <div className="flex flex-wrap items-center gap-1.5">
                        <span
                          className={`rounded px-1.5 py-0.5 text-[10px] font-bold ${
                            r.priority === "P0"
                              ? "bg-rose-600 text-white"
                              : r.priority === "P1"
                                ? "bg-amber-500 text-white"
                                : "bg-slate-200 text-slate-700"
                          }`}
                        >
                          {r.priority}
                        </span>
                        <span className="rounded bg-indigo-50 px-1.5 py-0.5 text-[10px] font-semibold uppercase text-indigo-700">
                          {r.report_type}
                        </span>
                        <span className="rounded bg-slate-100 px-1.5 py-0.5 text-[10px] font-medium text-slate-600">
                          impact: {r.impact}
                        </span>
                        <span className="font-bold text-slate-900">{r.title}</span>
                      </div>
                      <div className="text-[11px] text-slate-500">
                        {r.id} · By {r.reporter_name} ({r.reporter_role}) · Area: {r.active_tab || "general"} ·{" "}
                        {r.triage_reason}
                      </div>
                    </div>
                    <span className="rounded-full border border-slate-200 bg-slate-50 px-2 py-0.5 text-[10px] font-semibold text-slate-700">
                      {r.status}
                    </span>
                  </div>

                  {r.description && <p className="text-slate-700 whitespace-pre-wrap">{r.description}</p>}

                  <div className="flex flex-wrap items-center gap-2 pt-1">
                    <input
                      type="url"
                      value={prDrafts[r.id] ?? r.pr_url}
                      onChange={(e) => setPrDrafts((prev) => ({ ...prev, [r.id]: e.target.value }))}
                      placeholder="Attach fix PR URL (https://github.com/...)"
                      className="flex-1 min-w-[200px] rounded-md border border-slate-300 px-2.5 py-1 text-xs"
                    />
                    <button
                      type="button"
                      disabled={busy}
                      onClick={() =>
                        void handleUpdateReport(r.id, {
                          status: "pr_ready",
                          pr_url: prDrafts[r.id] ?? r.pr_url,
                        })
                      }
                      className="rounded-md bg-amber-600 px-2.5 py-1 text-[11px] font-semibold text-white hover:bg-amber-700 disabled:opacity-50"
                    >
                      PR Ready (Alert)
                    </button>
                    <button
                      type="button"
                      disabled={busy}
                      onClick={() => void handleUpdateReport(r.id, { status: "approved_deploy" })}
                      className="rounded-md bg-emerald-600 px-2.5 py-1 text-[11px] font-semibold text-white hover:bg-emerald-700 disabled:opacity-50"
                    >
                      Approve Deploy
                    </button>
                    <button
                      type="button"
                      disabled={busy}
                      onClick={() => void handleUpdateReport(r.id, { status: "deployed" })}
                      className="rounded-md border border-slate-300 bg-white px-2.5 py-1 text-[11px] font-semibold text-slate-700 hover:bg-slate-50 disabled:opacity-50"
                    >
                      Mark Deployed
                    </button>
                  </div>
                </div>
              ))}
            </div>
          )}
        </div>
      ) : settings ? (
        <form onSubmit={handleSaveSettings} className="space-y-4 text-xs">
          {/* Trigger Rules */}
          <div className="rounded-xl border border-slate-200 bg-slate-50 p-3 space-y-3">
            <div className="font-bold text-slate-800">Alert Triggers (Manual Deploy Only)</div>
            <label className="flex items-center gap-2">
              <input
                type="checkbox"
                checked={settings.notify_on_manual_report ?? true}
                onChange={(e) =>
                  setSettings({ ...settings, notify_on_manual_report: e.target.checked })
                }
              />
              <span className="font-semibold text-slate-800">
                Notify on Manual Issue Reports (default: Slack &amp; Email; optional: Mobile, WeChat)
              </span>
            </label>
            <div className="flex flex-wrap gap-2 pl-5">
              {(
                [
                  ["manual_report_slack", "slack_enabled", "Slack", "Default"],
                  ["manual_report_email", "email_enabled", "Email", "Default"],
                  ["manual_report_mobile", "mobile_enabled", "Mobile", "Optional"],
                  ["manual_report_wechat", "wechat_enabled", "WeChat", "Optional"],
                ] as const
              ).map(([key, chKey, label, tag]) => (
                <label
                  key={key}
                  className="inline-flex items-center gap-1.5 rounded-lg border border-slate-200 bg-white px-2.5 py-1 text-[11px] font-semibold cursor-pointer"
                >
                  <input
                    type="checkbox"
                    checked={Boolean(settings[key])}
                    onChange={(e) =>
                      setSettings({
                        ...settings,
                        [key]: e.target.checked,
                        [chKey]: e.target.checked ? true : settings[chKey],
                      })
                    }
                  />
                  {label}
                  <span className="text-[10px] font-normal text-slate-500">({tag})</span>
                </label>
              ))}
            </div>

            <label className="flex items-center gap-2">
              <input
                type="checkbox"
                checked={settings.notify_on_auto_log ?? true}
                onChange={(e) =>
                  setSettings({ ...settings, notify_on_auto_log: e.target.checked })
                }
              />
              <span className="font-semibold text-slate-800">
                Notify on Auto Log Monitor 5xx Errors (default: Slack &amp; Email; optional: Mobile, WeChat)
              </span>
            </label>
            <div className="flex flex-wrap gap-2 pl-5">
              {(
                [
                  ["auto_log_slack", "slack_enabled", "Slack", "Default"],
                  ["auto_log_email", "email_enabled", "Email", "Default"],
                  ["auto_log_mobile", "mobile_enabled", "Mobile", "Optional"],
                  ["auto_log_wechat", "wechat_enabled", "WeChat", "Optional"],
                ] as const
              ).map(([key, chKey, label, tag]) => (
                <label
                  key={key}
                  className="inline-flex items-center gap-1.5 rounded-lg border border-slate-200 bg-white px-2.5 py-1 text-[11px] font-semibold cursor-pointer"
                >
                  <input
                    type="checkbox"
                    checked={Boolean(settings[key])}
                    onChange={(e) =>
                      setSettings({
                        ...settings,
                        [key]: e.target.checked,
                        [chKey]: e.target.checked ? true : settings[chKey],
                      })
                    }
                  />
                  {label}
                  <span className="text-[10px] font-normal text-slate-500">({tag})</span>
                </label>
              ))}
            </div>

            <label className="flex items-center gap-2">
              <input
                type="checkbox"
                checked={settings.notify_on_p0_p1}
                onChange={(e) => setSettings({ ...settings, notify_on_p0_p1: e.target.checked })}
              />
              <span>Fallback: Notify immediately on P0 / P1 bug or security report (when Manual Report alerts are off)</span>
            </label>
            <label className="flex items-center gap-2">
              <input
                type="checkbox"
                checked={settings.notify_on_pr_ready}
                onChange={(e) => setSettings({ ...settings, notify_on_pr_ready: e.target.checked })}
              />
              <span>Notify when an Auto-Fix PR is ready for manual deploy review</span>
            </label>
          </div>

          {/* Slack */}
          <div className="rounded-xl border border-slate-200 p-3 space-y-2">
            <div className="flex items-center justify-between">
              <label className="flex items-center gap-2 font-bold text-slate-800">
                <input
                  type="checkbox"
                  checked={settings.slack_enabled}
                  onChange={(e) => setSettings({ ...settings, slack_enabled: e.target.checked })}
                />
                Slack Incoming Webhook
              </label>
              <button
                type="button"
                disabled={busy}
                onClick={() => void handleTestChannel("slack")}
                className="inline-flex items-center gap-1 rounded border border-slate-300 px-2 py-0.5 text-[11px] font-semibold hover:bg-slate-50"
              >
                <Send className="h-3 w-3" /> Test
              </button>
            </div>
            <input
              type="url"
              value={settings.slack_webhook_url}
              onChange={(e) => setSettings({ ...settings, slack_webhook_url: e.target.value })}
              placeholder="https://hooks.slack.com/services/..."
              className="w-full rounded-lg border border-slate-300 px-2.5 py-1.5"
            />
          </div>

          {/* WeChat */}
          <div className="rounded-xl border border-slate-200 p-3 space-y-2">
            <div className="flex items-center justify-between">
              <label className="flex items-center gap-2 font-bold text-slate-800">
                <input
                  type="checkbox"
                  checked={settings.wechat_enabled}
                  onChange={(e) => setSettings({ ...settings, wechat_enabled: e.target.checked })}
                />
                WeChat (WeChat Work 企业微信 / ServerChan Webhook)
              </label>
              <button
                type="button"
                disabled={busy}
                onClick={() => void handleTestChannel("wechat")}
                className="inline-flex items-center gap-1 rounded border border-slate-300 px-2 py-0.5 text-[11px] font-semibold hover:bg-slate-50"
              >
                <Send className="h-3 w-3" /> Test
              </button>
            </div>
            <input
              type="url"
              value={settings.wechat_webhook_url}
              onChange={(e) => setSettings({ ...settings, wechat_webhook_url: e.target.value })}
              placeholder="https://qyapi.weixin.qq.com/cgi-bin/webhook/send?key=... or ServerChan URL"
              className="w-full rounded-lg border border-slate-300 px-2.5 py-1.5"
            />
          </div>

          {/* Email */}
          <div className="rounded-xl border border-slate-200 p-3 space-y-2">
            <div className="flex items-center justify-between">
              <label className="flex items-center gap-2 font-bold text-slate-800">
                <input
                  type="checkbox"
                  checked={settings.email_enabled}
                  onChange={(e) => setSettings({ ...settings, email_enabled: e.target.checked })}
                />
                Email (SMTP)
              </label>
              <button
                type="button"
                disabled={busy}
                onClick={() => void handleTestChannel("email")}
                className="inline-flex items-center gap-1 rounded border border-slate-300 px-2 py-0.5 text-[11px] font-semibold hover:bg-slate-50"
              >
                <Send className="h-3 w-3" /> Test
              </button>
            </div>
            <input
              type="text"
              value={settings.email_recipients}
              onChange={(e) => setSettings({ ...settings, email_recipients: e.target.value })}
              placeholder="Recipients (comma-separated: admin@example.com, ops@example.com)"
              className="w-full rounded-lg border border-slate-300 px-2.5 py-1.5"
            />
            <div className="grid gap-2 sm:grid-cols-3">
              <input
                type="text"
                value={settings.smtp_host}
                onChange={(e) => setSettings({ ...settings, smtp_host: e.target.value })}
                placeholder="SMTP Host (e.g., smtp.163.com)"
                className="rounded-lg border border-slate-300 px-2.5 py-1.5"
              />
              <input
                type="number"
                value={settings.smtp_port}
                onChange={(e) => setSettings({ ...settings, smtp_port: Number(e.target.value) })}
                placeholder="Port (587)"
                className="rounded-lg border border-slate-300 px-2.5 py-1.5"
              />
              <input
                type="text"
                value={settings.smtp_from}
                onChange={(e) => setSettings({ ...settings, smtp_from: e.target.value })}
                placeholder="From address"
                className="rounded-lg border border-slate-300 px-2.5 py-1.5"
              />
              <input
                type="text"
                value={settings.smtp_user}
                onChange={(e) => setSettings({ ...settings, smtp_user: e.target.value })}
                placeholder="SMTP User"
                className="rounded-lg border border-slate-300 px-2.5 py-1.5"
              />
              <input
                type="password"
                value={settings.smtp_password}
                onChange={(e) => setSettings({ ...settings, smtp_password: e.target.value })}
                placeholder="SMTP Password / App Token"
                className="sm:col-span-2 rounded-lg border border-slate-300 px-2.5 py-1.5"
              />
            </div>
          </div>

          {/* Mobile Push */}
          <div className="rounded-xl border border-slate-200 p-3 space-y-2">
            <div className="flex items-center justify-between">
              <label className="flex items-center gap-2 font-bold text-slate-800">
                <input
                  type="checkbox"
                  checked={settings.mobile_enabled}
                  onChange={(e) => setSettings({ ...settings, mobile_enabled: e.target.checked })}
                />
                Mobile Push (Bark / Custom Mobile Webhook)
              </label>
              <button
                type="button"
                disabled={busy}
                onClick={() => void handleTestChannel("mobile")}
                className="inline-flex items-center gap-1 rounded border border-slate-300 px-2 py-0.5 text-[11px] font-semibold hover:bg-slate-50"
              >
                <Send className="h-3 w-3" /> Test
              </button>
            </div>
            <input
              type="url"
              value={settings.mobile_webhook_url}
              onChange={(e) => setSettings({ ...settings, mobile_webhook_url: e.target.value })}
              placeholder="https://api.day.app/<device_key> or mobile push endpoint"
              className="w-full rounded-lg border border-slate-300 px-2.5 py-1.5"
            />
          </div>

          <button
            type="submit"
            disabled={busy}
            className="w-full rounded-lg bg-indigo-600 py-2 text-sm font-semibold text-white hover:bg-indigo-700 disabled:opacity-50"
          >
            {busy ? "Saving..." : "Save Notification Settings"}
          </button>

          {settings.recent_logs.length > 0 && (
            <div className="space-y-1.5 border-t border-slate-200 pt-3">
              <div className="font-bold text-slate-700">Recent Alert Delivery Logs</div>
              <div className="space-y-1">
                {settings.recent_logs.slice(0, 6).map((log) => (
                  <div
                    key={log.id}
                    className="flex items-center justify-between rounded bg-slate-50 px-2.5 py-1 text-[11px]"
                  >
                    <span>
                      <strong className="uppercase">{log.channel}</strong> · {log.event_type} ·{" "}
                      <span className="text-slate-500">{log.detail}</span>
                    </span>
                    <span
                      className={`font-semibold ${
                        log.status === "sent"
                          ? "text-emerald-700"
                          : log.status === "failed"
                            ? "text-rose-700"
                            : "text-slate-500"
                      }`}
                    >
                      {log.status}
                    </span>
                  </div>
                ))}
              </div>
            </div>
          )}
        </form>
      ) : null}
    </div>
  );
}
