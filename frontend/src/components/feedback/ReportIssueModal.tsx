"use client";

import React, { useEffect, useState } from "react";
import { Bug, CheckCircle2, X } from "lucide-react";
import { api } from "@/lib/api";
import type { IssueReport, IssueReportType } from "@/lib/types";

interface Props {
  open: boolean;
  onClose: () => void;
  activeTab: string;
  deviceClass: string;
}

export function ReportIssueModal({ open, onClose, activeTab, deviceClass }: Props) {
  const [title, setTitle] = useState("");
  const [description, setDescription] = useState("");
  const [typeHint, setTypeHint] = useState<"" | IssueReportType>("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [created, setCreated] = useState<IssueReport | null>(null);
  const [myReports, setMyReports] = useState<IssueReport[]>([]);

  useEffect(() => {
    if (!open) return;
    setError(null);
    setCreated(null);
    api
      .listMyIssueReports()
      .then((res) => setMyReports(res.reports || []))
      .catch(() => {});
  }, [open]);

  if (!open) return null;

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setBusy(true);
    setError(null);
    try {
      const res = await api.createIssueReport({
        title,
        description,
        type_hint: typeHint || undefined,
        active_tab: activeTab,
        device_class: deviceClass,
        context: {
          url: typeof window !== "undefined" ? window.location.pathname : "",
          viewport: typeof window !== "undefined" ? `${window.innerWidth}x${window.innerHeight}` : "",
        },
      });
      setCreated(res.report);
      setMyReports((prev) => [res.report, ...prev]);
      setTitle("");
      setDescription("");
      setTypeHint("");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to submit report.");
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/50 p-3 backdrop-blur-xs">
      <div className="flex max-h-[88vh] w-full max-w-xl flex-col overflow-hidden rounded-2xl border border-slate-200 bg-white shadow-2xl">
        <div className="flex items-center justify-between border-b border-slate-200 px-5 py-3.5">
          <div className="flex items-center gap-2">
            <Bug className="h-4 w-4 text-rose-600" />
            <h2 className="text-sm font-bold text-slate-900">Report Bug / Enhancement Request</h2>
          </div>
          <button
            type="button"
            onClick={onClose}
            className="rounded-lg p-1 text-slate-400 hover:bg-slate-100 hover:text-slate-700"
          >
            <X className="h-4 w-4" />
          </button>
        </div>

        <div className="flex-1 overflow-y-auto p-5 space-y-4">
          {created && (
            <div className="rounded-lg border border-emerald-200 bg-emerald-50 px-3.5 py-2.5 text-xs text-emerald-800 space-y-1">
              <div className="flex items-center gap-1.5 font-bold">
                <CheckCircle2 className="h-3.5 w-3.5" />
                Report tracked &amp; auto-triaged ({created.id})
              </div>
              <div>
                Type: <strong className="uppercase">{created.report_type}</strong> · Impact:{" "}
                <strong className="uppercase">{created.impact}</strong> · Priority:{" "}
                <strong>{created.priority}</strong>
              </div>
            </div>
          )}

          {error && (
            <div className="rounded-lg border border-rose-200 bg-rose-50 px-3 py-2 text-xs text-rose-700">
              {error}
            </div>
          )}

          <form onSubmit={handleSubmit} className="space-y-3">
            <div>
              <label className="block text-xs font-semibold text-slate-700 mb-1">Summary *</label>
              <input
                type="text"
                required
                minLength={3}
                value={title}
                onChange={(e) => setTitle(e.target.value)}
                placeholder="e.g., Reading Section B scroll jumps on mobile / Add dark mode"
                className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
              />
            </div>

            <div className="grid gap-3 sm:grid-cols-2">
              <div>
                <label className="block text-xs font-semibold text-slate-700 mb-1">
                  Type (optional — auto-detected)
                </label>
                <select
                  value={typeHint}
                  onChange={(e) => setTypeHint(e.target.value as "" | IssueReportType)}
                  className="w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm"
                >
                  <option value="">Auto-detect</option>
                  <option value="bug">Bug</option>
                  <option value="er">Enhancement (ER)</option>
                  <option value="ux">UI / UX</option>
                  <option value="content">Exam Content</option>
                  <option value="performance">Performance</option>
                  <option value="security">Security</option>
                </select>
              </div>
              <div className="rounded-lg border border-slate-200 bg-slate-50 px-3 py-2 text-[11px] text-slate-600">
                <div className="font-semibold text-slate-700">Auto-Captured Context</div>
                <div>
                  Area: <strong>{activeTab}</strong> · Device: <strong className="uppercase">{deviceClass}</strong>
                </div>
              </div>
            </div>

            <div>
              <label className="block text-xs font-semibold text-slate-700 mb-1">Details</label>
              <textarea
                rows={4}
                value={description}
                onChange={(e) => setDescription(e.target.value)}
                placeholder="Steps to reproduce or enhancement details..."
                className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
              />
            </div>

            <button
              type="submit"
              disabled={busy}
              className="w-full rounded-lg bg-indigo-600 py-2 text-sm font-semibold text-white hover:bg-indigo-700 disabled:opacity-50"
            >
              {busy ? "Submitting & Auto-Triaging..." : "Submit Report"}
            </button>
          </form>

          {myReports.length > 0 && (
            <div className="space-y-2 border-t border-slate-200 pt-3">
              <div className="text-xs font-bold text-slate-700">
                Your Submitted Reports ({myReports.length})
              </div>
              <div className="space-y-1.5">
                {myReports.slice(0, 6).map((r) => (
                  <div
                    key={r.id}
                    className="rounded-lg border border-slate-200 bg-slate-50 px-3 py-2 text-xs flex flex-wrap items-center justify-between gap-2"
                  >
                    <div className="min-w-0">
                      <div className="font-semibold text-slate-800 truncate">{r.title}</div>
                      <div className="text-[11px] text-slate-500">
                        {r.report_type.toUpperCase()} · Impact {r.impact} · Status {r.status}
                      </div>
                    </div>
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
                  </div>
                ))}
              </div>
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
