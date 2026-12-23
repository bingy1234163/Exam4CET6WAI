"use client";

import React, { useCallback, useEffect, useState } from "react";
import { Bug, Camera, CheckCircle2, Clock, ExternalLink, RefreshCw, Upload, X } from "lucide-react";
import { api } from "@/lib/api";
import type { IssueReport, IssueReportType, IssueStatus } from "@/lib/types";

interface Props {
  open: boolean;
  onClose: () => void;
  activeTab: string;
  deviceClass: string;
  initialTitle?: string;
  initialDescription?: string;
  initialScreenshot?: string;
  lastError?: string;
}

const PROGRESS_STAGES: { key: IssueStatus; label: string }[] = [
  { key: "triaged", label: "Triaged" },
  { key: "fixing", label: "Fixing" },
  { key: "pr_ready", label: "PR Ready" },
  { key: "approved_deploy", label: "Approved" },
  { key: "deployed", label: "Deployed" },
];

function stageIndex(status: IssueStatus): number {
  if (status === "new") return 0;
  const idx = PROGRESS_STAGES.findIndex((s) => s.key === status);
  return idx >= 0 ? idx : 0;
}

/**
 * Best-effort client-side viewport screenshot capture (zero external CDN deps).
 * Renders a compressed PNG/JPEG snapshot via SVG foreignObject -> canvas,
 * falling back to a clean diagnostic visual card snapshot if cross-origin CSS taints canvas.
 */
export async function captureViewportScreenshot(): Promise<string> {
  if (typeof window === "undefined" || typeof document === "undefined") return "";
  const w = Math.min(window.innerWidth || 1280, 1440);
  const h = Math.min(window.innerHeight || 800, 900);
  const scale = Math.min(1, 960 / w);
  const cw = Math.round(w * scale);
  const ch = Math.round(h * scale);

  // Attempt 1: SVG foreignObject snapshot of current DOM
  try {
    const clone = document.documentElement.cloneNode(true) as HTMLElement;
    clone.querySelectorAll("[data-report-overlay='true']").forEach((el) => el.remove());
    const xml = new XMLSerializer().serializeToString(clone);
    const svg = `<svg xmlns="http://www.w3.org/2000/svg" width="${w}" height="${h}"><foreignObject width="100%" height="100%">${xml}</foreignObject></svg>`;
    const svgUrl = `data:image/svg+xml;charset=utf-8,${encodeURIComponent(svg)}`;
    const dataUrl = await new Promise<string>((resolve, reject) => {
      const img = new Image();
      img.onload = () => {
        try {
          const canvas = document.createElement("canvas");
          canvas.width = cw;
          canvas.height = ch;
          const ctx = canvas.getContext("2d");
          if (!ctx) return reject(new Error("no ctx"));
          ctx.fillStyle = "#f8fafc";
          ctx.fillRect(0, 0, cw, ch);
          ctx.drawImage(img, 0, 0, cw, ch);
          resolve(canvas.toDataURL("image/jpeg", 0.72));
        } catch (err) {
          reject(err);
        }
      };
      img.onerror = () => reject(new Error("svg image load failed"));
      img.src = svgUrl;
    });
    if (dataUrl.startsWith("data:image/")) return dataUrl;
  } catch {
    // Fall back to clean visual viewport diagnostic capture
  }

  // Fallback: Visual diagnostic capture of page URL, headings, visible text & timestamp
  try {
    const canvas = document.createElement("canvas");
    canvas.width = 960;
    canvas.height = 540;
    const ctx = canvas.getContext("2d");
    if (!ctx) return "";
    ctx.fillStyle = "#0f172a";
    ctx.fillRect(0, 0, 960, 56);
    ctx.fillStyle = "#f8fafc";
    ctx.fillRect(0, 56, 960, 484);

    ctx.fillStyle = "#ffffff";
    ctx.font = "bold 18px system-ui, sans-serif";
    ctx.fillText("Exam4CET6WAI — Captured Screen Snapshot", 20, 35);

    ctx.fillStyle = "#334155";
    ctx.font = "14px monospace";
    ctx.fillText(`URL: ${window.location.href}`, 20, 90);
    ctx.fillText(`Viewport: ${window.innerWidth}x${window.innerHeight}  |  Time: ${new Date().toISOString()}`, 20, 114);

    const visibleText = (document.body?.innerText || "")
      .replace(/\s+/g, " ")
      .trim()
      .slice(0, 1100);
    ctx.fillStyle = "#0f172a";
    ctx.font = "13px system-ui, sans-serif";
    let y = 152;
    for (let i = 0; i < visibleText.length && y < 515; i += 95) {
      ctx.fillText(visibleText.slice(i, i + 95), 20, y);
      y += 22;
    }
    return canvas.toDataURL("image/jpeg", 0.78);
  } catch {
    return "";
  }
}

export function ReportIssueModal({
  open,
  onClose,
  activeTab,
  deviceClass,
  initialTitle = "",
  initialDescription = "",
  initialScreenshot = "",
  lastError = "",
}: Props) {
  const [modalTab, setModalTab] = useState<"submit" | "history">("submit");
  const [title, setTitle] = useState(initialTitle);
  const [description, setDescription] = useState(initialDescription);
  const [typeHint, setTypeHint] = useState<"" | IssueReportType>("");
  const [contactEmail, setContactEmail] = useState("");
  const [contactInfo, setContactInfo] = useState("");
  const [captureScreenshot, setCaptureScreenshot] = useState(true);
  const [screenshotUrl, setScreenshotUrl] = useState(initialScreenshot);
  const [capturing, setCapturing] = useState(false);

  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [created, setCreated] = useState<IssueReport | null>(null);
  const [myReports, setMyReports] = useState<IssueReport[]>([]);

  const loadReports = useCallback(() => {
    api
      .listMyIssueReports()
      .then((res) => setMyReports(res.reports || []))
      .catch(() => {});
  }, []);

  useEffect(() => {
    if (!open) return;
    setError(null);
    setCreated(null);
    setModalTab("submit");
    if (initialTitle) setTitle(initialTitle);
    if (initialDescription) setDescription(initialDescription);
    if (initialScreenshot) {
      setScreenshotUrl(initialScreenshot);
    } else if (captureScreenshot) {
      setCapturing(true);
      captureViewportScreenshot()
        .then((img) => setScreenshotUrl(img))
        .finally(() => setCapturing(false));
    }
    loadReports();
    api
      .getAuthMe()
      .then((res) => {
        if (res.user?.email && !contactEmail) setContactEmail(res.user.email);
        if (res.user?.name && !contactInfo) setContactInfo(res.user.name);
      })
      .catch(() => {});
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [open]);

  if (!open) return null;

  const handleRetakeScreenshot = async () => {
    setCapturing(true);
    try {
      const img = await captureViewportScreenshot();
      setScreenshotUrl(img);
    } finally {
      setCapturing(false);
    }
  };

  const handleUploadImage = (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (!file) return;
    const reader = new FileReader();
    reader.onload = () => {
      if (typeof reader.result === "string") {
        setScreenshotUrl(reader.result);
        setCaptureScreenshot(true);
      }
    };
    reader.readAsDataURL(file);
  };

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setBusy(true);
    setError(null);
    try {
      let finalShot = "";
      if (captureScreenshot) {
        finalShot = screenshotUrl || (await captureViewportScreenshot());
      }
      const res = await api.createIssueReport({
        title,
        description,
        type_hint: typeHint || undefined,
        active_tab: activeTab,
        device_class: deviceClass,
        contact_email: contactEmail,
        contact_info: contactInfo,
        screenshot_data_url: finalShot,
        context: {
          url: typeof window !== "undefined" ? window.location.pathname : "",
          viewport: typeof window !== "undefined" ? `${window.innerWidth}x${window.innerHeight}` : "",
          last_error: lastError || undefined,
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
    <div
      data-report-overlay="true"
      className="fixed inset-0 z-[100] flex items-center justify-center bg-slate-900/55 p-3 backdrop-blur-xs"
    >
      <div className="flex max-h-[90vh] w-full max-w-2xl flex-col overflow-hidden rounded-2xl border border-slate-200 bg-white shadow-2xl">
        {/* Header */}
        <div className="flex items-center justify-between border-b border-slate-200 px-5 py-3.5">
          <div className="flex items-center gap-2">
            <Bug className="h-4 w-4 text-rose-600" />
            <h2 className="text-sm font-bold text-slate-900">Report Issue / Feedback</h2>
            <span className="hidden sm:inline rounded bg-slate-100 px-1.5 py-0.5 font-mono text-[10px] text-slate-500">
              Alt+Shift+R
            </span>
          </div>
          <div className="flex items-center gap-2">
            <div className="flex rounded-lg border border-slate-200 bg-slate-50 p-0.5 text-xs">
              <button
                type="button"
                onClick={() => setModalTab("submit")}
                className={`rounded-md px-2.5 py-1 font-semibold ${
                  modalTab === "submit" ? "bg-white text-indigo-700 shadow-xs" : "text-slate-600"
                }`}
              >
                New Report
              </button>
              <button
                type="button"
                onClick={() => {
                  setModalTab("history");
                  loadReports();
                }}
                className={`rounded-md px-2.5 py-1 font-semibold ${
                  modalTab === "history" ? "bg-white text-indigo-700 shadow-xs" : "text-slate-600"
                }`}
              >
                My Reports ({myReports.length})
              </button>
            </div>
            <button
              type="button"
              onClick={onClose}
              className="rounded-lg p-1 text-slate-400 hover:bg-slate-100 hover:text-slate-700"
            >
              <X className="h-4 w-4" />
            </button>
          </div>
        </div>

        <div className="flex-1 overflow-y-auto p-5 space-y-4">
          {modalTab === "submit" && (
            <>
              {created && (
                <div className="rounded-lg border border-emerald-200 bg-emerald-50 px-3.5 py-2.5 text-xs text-emerald-800 space-y-1">
                  <div className="flex items-center justify-between font-bold">
                    <span className="inline-flex items-center gap-1.5">
                      <CheckCircle2 className="h-3.5 w-3.5" />
                      Report submitted &amp; auto-triaged ({created.id})
                    </span>
                    <button
                      type="button"
                      onClick={() => setModalTab("history")}
                      className="underline text-emerald-900"
                    >
                      Track Progress →
                    </button>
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
                  <label className="block text-xs font-semibold text-slate-700 mb-1">Issue Summary *</label>
                  <input
                    type="text"
                    required
                    minLength={3}
                    value={title}
                    onChange={(e) => setTitle(e.target.value)}
                    placeholder="e.g., Reading Section B scroll jumps / Button unresponsive / Feature request"
                    className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
                  />
                </div>

                <div>
                  <label className="block text-xs font-semibold text-slate-700 mb-1">
                    Description &amp; Steps to Reproduce
                  </label>
                  <textarea
                    rows={3}
                    value={description}
                    onChange={(e) => setDescription(e.target.value)}
                    placeholder="What happened, what did you expect, and any error message you saw..."
                    className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
                  />
                </div>

                <div className="grid gap-3 sm:grid-cols-3">
                  <div>
                    <label className="block text-xs font-semibold text-slate-700 mb-1">Type (Auto)</label>
                    <select
                      value={typeHint}
                      onChange={(e) => setTypeHint(e.target.value as "" | IssueReportType)}
                      className="w-full rounded-lg border border-slate-300 px-2.5 py-1.5 text-xs"
                    >
                      <option value="">Auto-detect</option>
                      <option value="bug">Bug / Crash</option>
                      <option value="ux">UI / Layout</option>
                      <option value="er">Enhancement</option>
                      <option value="content">Exam Content</option>
                      <option value="performance">Performance</option>
                      <option value="security">Security</option>
                    </select>
                  </div>
                  <div>
                    <label className="block text-xs font-semibold text-slate-700 mb-1">Email (optional)</label>
                    <input
                      type="email"
                      value={contactEmail}
                      onChange={(e) => setContactEmail(e.target.value)}
                      placeholder="you@example.com"
                      className="w-full rounded-lg border border-slate-300 px-2.5 py-1.5 text-xs"
                    />
                  </div>
                  <div>
                    <label className="block text-xs font-semibold text-slate-700 mb-1">
                      Contact (WeChat / Phone)
                    </label>
                    <input
                      type="text"
                      value={contactInfo}
                      onChange={(e) => setContactInfo(e.target.value)}
                      placeholder="WeChat ID / Phone / Name"
                      className="w-full rounded-lg border border-slate-300 px-2.5 py-1.5 text-xs"
                    />
                  </div>
                </div>

                {/* Screenshot Capture (default true) */}
                <div className="rounded-xl border border-slate-200 bg-slate-50 p-3 space-y-2">
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <label className="inline-flex items-center gap-2 text-xs font-semibold text-slate-800 cursor-pointer">
                      <input
                        type="checkbox"
                        checked={captureScreenshot}
                        onChange={(e) => setCaptureScreenshot(e.target.checked)}
                      />
                      <Camera className="h-3.5 w-3.5 text-indigo-600" />
                      Capture screenshot of current screen
                    </label>
                    {captureScreenshot && (
                      <div className="flex items-center gap-1.5">
                        <button
                          type="button"
                          onClick={() => void handleRetakeScreenshot()}
                          disabled={capturing}
                          className="inline-flex items-center gap-1 rounded border border-slate-200 bg-white px-2 py-0.5 text-[11px] font-semibold text-slate-700 hover:bg-slate-100"
                        >
                          <RefreshCw className="h-3 w-3" /> {capturing ? "Capturing..." : "Retake"}
                        </button>
                        <label className="inline-flex cursor-pointer items-center gap-1 rounded border border-slate-200 bg-white px-2 py-0.5 text-[11px] font-semibold text-slate-700 hover:bg-slate-100">
                          <Upload className="h-3 w-3" /> Upload
                          <input type="file" accept="image/*" onChange={handleUploadImage} className="hidden" />
                        </label>
                      </div>
                    )}
                  </div>
                  {captureScreenshot && screenshotUrl && (
                    <div className="overflow-hidden rounded-lg border border-slate-200 bg-white">
                      {/* eslint-disable-next-line @next/next/no-img-element */}
                      <img
                        src={screenshotUrl}
                        alt="Captured screen preview"
                        className="max-h-36 w-full object-contain bg-slate-100"
                      />
                    </div>
                  )}
                </div>

                <div className="flex items-center justify-between pt-1">
                  <span className="text-[11px] text-slate-500">
                    Auto-context: <strong>{activeTab || "app"}</strong> · {deviceClass.toUpperCase()}
                    {lastError ? " · Runtime error attached" : ""}
                  </span>
                  <button
                    type="submit"
                    disabled={busy}
                    className="rounded-lg bg-rose-600 px-4 py-2 text-xs font-semibold text-white hover:bg-rose-700 disabled:opacity-50"
                  >
                    {busy ? "Submitting..." : "Submit Report"}
                  </button>
                </div>
              </form>
            </>
          )}

          {modalTab === "history" && (
            <div className="space-y-3">
              <div className="flex items-center justify-between">
                <p className="text-xs text-slate-600">
                  Track status, auto-triage priority, and fix progress for every issue you reported.
                </p>
                <button
                  type="button"
                  onClick={loadReports}
                  className="inline-flex items-center gap-1 rounded border border-slate-200 px-2 py-1 text-[11px] font-semibold text-slate-600 hover:bg-slate-50"
                >
                  <RefreshCw className="h-3 w-3" /> Refresh
                </button>
              </div>

              {myReports.length === 0 ? (
                <div className="rounded-xl border border-dashed border-slate-300 p-6 text-center text-xs text-slate-500">
                  You haven&apos;t submitted any reports yet.
                </div>
              ) : (
                myReports.map((r) => {
                  const idx = stageIndex(r.status);
                  const isRejected = r.status === "rejected";
                  return (
                    <div
                      key={r.id}
                      className="rounded-xl border border-slate-200 bg-white p-3.5 space-y-2.5 shadow-2xs"
                    >
                      <div className="flex flex-wrap items-start justify-between gap-2">
                        <div>
                          <div className="text-xs font-bold text-slate-900">{r.title}</div>
                          <div className="mt-0.5 flex flex-wrap items-center gap-1.5 text-[10px] text-slate-500">
                            <span className="font-mono">{r.id}</span>
                            <span>·</span>
                            <span className="inline-flex items-center gap-0.5">
                              <Clock className="h-3 w-3" /> {new Date(r.created_at).toLocaleString()}
                            </span>
                            {r.contact_email && <span>· {r.contact_email}</span>}
                          </div>
                        </div>
                        <div className="flex items-center gap-1">
                          <span className="rounded bg-slate-100 px-1.5 py-0.5 text-[10px] font-bold uppercase text-slate-700">
                            {r.report_type}
                          </span>
                          <span
                            className={`rounded px-1.5 py-0.5 text-[10px] font-bold ${
                              r.priority === "P0" || r.priority === "P1"
                                ? "bg-rose-100 text-rose-700"
                                : "bg-indigo-100 text-indigo-700"
                            }`}
                          >
                            {r.priority}
                          </span>
                        </div>
                      </div>

                      {r.description && <p className="text-xs text-slate-600">{r.description}</p>}

                      {/* Visual Progress Stepper */}
                      {isRejected ? (
                        <div className="rounded-md bg-slate-100 px-2.5 py-1 text-[11px] font-semibold text-slate-600">
                          Status: Closed / Rejected
                        </div>
                      ) : (
                        <div className="grid grid-cols-5 gap-1 pt-1">
                          {PROGRESS_STAGES.map((st, sIdx) => {
                            const done = sIdx <= idx;
                            return (
                              <div key={st.key} className="space-y-1">
                                <div
                                  className={`h-1.5 rounded-full ${
                                    done ? "bg-indigo-600" : "bg-slate-200"
                                  }`}
                                />
                                <div
                                  className={`text-[10px] font-semibold ${
                                    done ? "text-indigo-700" : "text-slate-400"
                                  }`}
                                >
                                  {st.label}
                                </div>
                              </div>
                            );
                          })}
                        </div>
                      )}

                      <div className="flex flex-wrap items-center justify-between gap-2 text-[11px]">
                        {r.pr_url ? (
                          <a
                            href={r.pr_url}
                            target="_blank"
                            rel="noreferrer"
                            className="inline-flex items-center gap-1 font-semibold text-indigo-600 hover:underline"
                          >
                            Fix PR <ExternalLink className="h-3 w-3" />
                          </a>
                        ) : (
                          <span className="text-slate-500">Triage: {r.triage_reason || r.status}</span>
                        )}
                        {r.screenshot_data_url && (
                          <a
                            href={r.screenshot_data_url}
                            target="_blank"
                            rel="noreferrer"
                            className="inline-flex items-center gap-1 text-indigo-600 hover:underline"
                          >
                            <Camera className="h-3 w-3" /> View Screenshot
                          </a>
                        )}
                      </div>
                    </div>
                  );
                })
              )}
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
