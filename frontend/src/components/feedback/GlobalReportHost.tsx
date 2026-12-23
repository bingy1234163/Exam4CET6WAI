"use client";

import React, { useCallback, useEffect, useState } from "react";
import { AlertTriangle, Bug, RotateCcw } from "lucide-react";
import { ReportIssueModal, captureViewportScreenshot } from "@/components/feedback/ReportIssueModal";

interface ErrorBoundaryProps {
  children: React.ReactNode;
  onReportCrash: (errText: string) => void;
}

interface ErrorBoundaryState {
  hasError: boolean;
  errorText: string;
}

class AppErrorBoundary extends React.Component<ErrorBoundaryProps, ErrorBoundaryState> {
  constructor(props: ErrorBoundaryProps) {
    super(props);
    this.state = { hasError: false, errorText: "" };
  }

  static getDerivedStateFromError(error: Error): ErrorBoundaryState {
    return {
      hasError: true,
      errorText: `${error?.name || "Error"}: ${error?.message || "Unexpected UI failure"}\n${error?.stack || ""}`.slice(
        0,
        1500
      ),
    };
  }

  render() {
    if (this.state.hasError) {
      return (
        <div className="flex min-h-screen flex-col items-center justify-center bg-slate-50 p-6 text-center">
          <div className="max-w-lg rounded-2xl border border-rose-200 bg-white p-6 shadow-sm space-y-3">
            <div className="mx-auto flex h-11 w-11 items-center justify-center rounded-full bg-rose-100 text-rose-600">
              <AlertTriangle className="h-5 w-5" />
            </div>
            <h1 className="text-base font-bold text-slate-900">Something went wrong in the UI</h1>
            <p className="text-xs text-slate-600">
              You can report this failure immediately with the error details &amp; screenshot attached, or reload the page.
            </p>
            <pre className="max-h-32 overflow-auto rounded-lg bg-slate-950 p-2.5 text-left font-mono text-[11px] text-rose-300">
              {this.state.errorText}
            </pre>
            <div className="flex flex-wrap justify-center gap-2 pt-1">
              <button
                type="button"
                onClick={() => this.props.onReportCrash(this.state.errorText)}
                className="inline-flex items-center gap-1.5 rounded-lg bg-rose-600 px-4 py-2 text-xs font-semibold text-white hover:bg-rose-700"
              >
                <Bug className="h-3.5 w-3.5" /> Report This Failure
              </button>
              <button
                type="button"
                onClick={() => window.location.reload()}
                className="inline-flex items-center gap-1.5 rounded-lg border border-slate-200 bg-white px-4 py-2 text-xs font-semibold text-slate-700 hover:bg-slate-50"
              >
                <RotateCcw className="h-3.5 w-3.5" /> Reload Page
              </button>
            </div>
          </div>
        </div>
      );
    }
    return this.props.children;
  }
}

export function GlobalReportHost({ children }: { children: React.ReactNode }) {
  const [open, setOpen] = useState(false);
  const [prefillTitle, setPrefillTitle] = useState("");
  const [prefillDesc, setPrefillDesc] = useState("");
  const [prefillShot, setPrefillShot] = useState("");
  const [lastError, setLastError] = useState("");

  const detectDevice = () => {
    if (typeof window === "undefined") return "pc";
    if (window.innerWidth >= 1024) return "pc";
    if (window.innerWidth >= 640) return "tablet";
    return "mobile";
  };

  const triggerReport = useCallback(async (opts?: { title?: string; description?: string; error?: string }) => {
    const shot = await captureViewportScreenshot();
    setPrefillShot(shot);
    setPrefillTitle(opts?.title || "");
    setPrefillDesc(opts?.description || "");
    if (opts?.error) setLastError(opts.error);
    setOpen(true);
  }, []);

  // Global keyboard shortcuts: Alt+Shift+R or Ctrl+Shift+B
  useEffect(() => {
    const onKeyDown = (e: KeyboardEvent) => {
      const key = e.key.toLowerCase();
      if ((e.altKey && e.shiftKey && key === "r") || ((e.ctrlKey || e.metaKey) && e.shiftKey && key === "b")) {
        e.preventDefault();
        void triggerReport();
      }
    };
    const onError = (e: ErrorEvent) => {
      setLastError(`${e.message} (${e.filename}:${e.lineno})`);
    };
    const onRejection = (e: PromiseRejectionEvent) => {
      const reason = e.reason instanceof Error ? e.reason.message : String(e.reason || "Unhandled promise rejection");
      setLastError(reason.slice(0, 500));
    };
    window.addEventListener("keydown", onKeyDown);
    window.addEventListener("error", onError);
    window.addEventListener("unhandledrejection", onRejection);
    return () => {
      window.removeEventListener("keydown", onKeyDown);
      window.removeEventListener("error", onError);
      window.removeEventListener("unhandledrejection", onRejection);
    };
  }, [triggerReport]);

  return (
    <>
      <AppErrorBoundary
        onReportCrash={(errText) =>
          void triggerReport({
            title: "UI Crash / Runtime Failure",
            description: `Automatic crash capture:\n${errText}`,
            error: errText,
          })
        }
      >
        {children}
      </AppErrorBoundary>

      {/* Always-available floating Report trigger (available on every route & failure state) */}
      <button
        type="button"
        data-report-overlay="true"
        onClick={() => void triggerReport()}
        title="Report a Bug, UI Issue, or Feature Request (Shortcut: Alt+Shift+R or Ctrl+Shift+B)"
        className="fixed bottom-3 right-3 z-[90] inline-flex items-center gap-1.5 rounded-full border border-rose-200 bg-white/95 px-3 py-1.5 text-xs font-semibold text-slate-800 shadow-lg backdrop-blur-xs hover:bg-rose-50 hover:text-rose-700"
      >
        <Bug className="h-3.5 w-3.5 text-rose-600" />
        <span>Report</span>
        <span className="hidden sm:inline rounded bg-slate-100 px-1 py-0.2 font-mono text-[10px] text-slate-500">
          Alt+Shift+R
        </span>
      </button>

      <ReportIssueModal
        open={open}
        onClose={() => setOpen(false)}
        activeTab={typeof window !== "undefined" ? window.location.pathname : "/"}
        deviceClass={detectDevice()}
        initialTitle={prefillTitle}
        initialDescription={prefillDesc}
        initialScreenshot={prefillShot}
        lastError={lastError}
      />
    </>
  );
}
