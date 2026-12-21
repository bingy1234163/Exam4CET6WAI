"use client";

import React, { useEffect, useMemo, useRef, useState } from "react";
import {
  CheckCircle2,
  ClipboardCheck,
  Clock,
  Headphones,
  Loader2,
  Pause,
  Play,
  Square,
} from "lucide-react";
import { WholeExamFeedbackReport } from "@/components/pdca/WholeExamFeedbackReport";
import { api } from "@/lib/api";
import { useAudioCoordinator } from "@/lib/audio";
import type { MainTab, MockExamReport, MockHistoryItem } from "@/lib/types";

type ExamSectionKey = "writing" | "listening" | "reading" | "translation";

const SECTION_STEPS: {
  key: ExamSectionKey;
  order: number;
  label: string;
  minutes: number;
  weight: string;
}[] = [
  { key: "writing", order: 1, label: "Writing", minutes: 30, weight: "15% · 106.5 pts" },
  { key: "listening", order: 2, label: "Listening", minutes: 30, weight: "35% · 248.5 pts" },
  { key: "reading", order: 3, label: "Reading", minutes: 40, weight: "35% · 248.5 pts" },
  { key: "translation", order: 4, label: "Translation", minutes: 30, weight: "15% · 106.5 pts" },
];

const AUDIO_LOAD_THRESHOLD_MS = 1500;
const LAST_AUDIO_LOAD_STORAGE_KEY = "cet6_mock_audio_last_load_ms";

function formatClock(totalSec: number): string {
  const safe = Math.max(0, Math.floor(totalSec));
  const hrs = Math.floor(safe / 3600);
  const mins = Math.floor((safe % 3600) / 60);
  const secs = safe % 60;
  if (hrs > 0) {
    return `${hrs}:${String(mins).padStart(2, "0")}:${String(secs).padStart(2, "0")}`;
  }
  return `${String(mins).padStart(2, "0")}:${String(secs).padStart(2, "0")}`;
}

interface Props {
  examId: string;
  examTitle: string;
  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  sections: any;
  onNavigate: (tab: MainTab, subsection?: string) => void;
  onAskChat: (prompt: string) => void;
  onSubmitted: () => void;
}

export function SimulateExamStudio({
  examId,
  examTitle,
  sections,
  onNavigate,
  onAskChat,
  onSubmitted,
}: Props) {
  const audio = useAudioCoordinator();
  const [phase, setPhase] = useState<"setup" | "running" | "report">("setup");
  const [mode, setMode] = useState<"timed" | "flexible">("flexible");
  const [step, setStep] = useState<ExamSectionKey>("writing");
  const [elapsedSec, setElapsedSec] = useState(0);
  const [sectionRemainingSec, setSectionRemainingSec] = useState(30 * 60);

  const [essay, setEssay] = useState("");
  const [translation, setTranslation] = useState("");
  const [mcqAnswers, setMcqAnswers] = useState<Record<string, string>>({});
  const [submitting, setSubmitting] = useState(false);
  const [report, setReport] = useState<MockExamReport | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [pastMocks, setPastMocks] = useState<MockHistoryItem[]>([]);
  const [loadingPastId, setLoadingPastId] = useState<string | null>(null);
  const [answersHydrated, setAnswersHydrated] = useState(false);
  const [retentionDays, setRetentionDays] = useState<7 | 30 | 180 | 365>(30);
  const [storageInfo, setStorageInfo] = useState<{ usedBytes: number; limitMb: number }>({
    usedBytes: 0,
    limitMb: 100,
  });

  const checkpointStorageKey = `exam4cet6wai_mock_checkpoint_${examId}`;

  // Restore saved mock exam answers + reentry checkpoint (phase, mode, section, timer)
  useEffect(() => {
    let active = true;
    try {
      const localRaw = window.localStorage.getItem(checkpointStorageKey);
      if (localRaw) {
        const cp = JSON.parse(localRaw) as {
          phase?: "setup" | "running" | "report";
          mode?: "timed" | "flexible";
          step?: ExamSectionKey;
          elapsedSec?: number;
          sectionRemainingSec?: number;
        };
        if (cp.mode === "timed" || cp.mode === "flexible") setMode(cp.mode);
        if (cp.step && SECTION_STEPS.some((s) => s.key === cp.step)) setStep(cp.step);
        if (typeof cp.elapsedSec === "number" && cp.elapsedSec >= 0) setElapsedSec(cp.elapsedSec);
        if (typeof cp.sectionRemainingSec === "number" && cp.sectionRemainingSec > 0) {
          setSectionRemainingSec(cp.sectionRemainingSec);
        }
        if (cp.phase === "running") setPhase("running");
      }
    } catch {
      // ignore local storage errors
    }
    api
      .getAnswerSettings()
      .then((s) => {
        if (!active) return;
        setRetentionDays(s.answer_retention_days);
        setStorageInfo({ usedBytes: s.estimated_bytes, limitMb: s.storage_limit_mb });
      })
      .catch(() => {});
    api
      .getSavedAnswers("mock", examId, "")
      .then((res) => {
        if (!active) return;
        const saved = res.saved?.answers;
        if (saved) {
          if (saved.mcqAnswers && typeof saved.mcqAnswers === "object") setMcqAnswers(saved.mcqAnswers);
          if (typeof saved.essay === "string") setEssay(saved.essay);
          if (typeof saved.translation === "string") setTranslation(saved.translation);
          const cp = saved._checkpoint;
          if (cp && typeof cp === "object") {
            if (cp.mode === "timed" || cp.mode === "flexible") setMode(cp.mode);
            if (cp.step && SECTION_STEPS.some((s) => s.key === cp.step)) setStep(cp.step);
            if (typeof cp.elapsedSec === "number" && cp.elapsedSec >= 0) setElapsedSec(cp.elapsedSec);
            if (typeof cp.sectionRemainingSec === "number" && cp.sectionRemainingSec > 0) {
              setSectionRemainingSec(cp.sectionRemainingSec);
            }
            if (cp.phase === "running") setPhase("running");
          }
        }
        setAnswersHydrated(true);
      })
      .catch(() => {
        if (active) setAnswersHydrated(true);
      });
    return () => {
      active = false;
    };
  }, [examId, checkpointStorageKey]);

  // Persist local reentry checkpoint immediately on phase/mode/step/timer changes
  useEffect(() => {
    if (!answersHydrated) return;
    try {
      window.localStorage.setItem(
        checkpointStorageKey,
        JSON.stringify({
          phase: phase === "report" ? "setup" : phase,
          mode,
          step,
          elapsedSec,
          sectionRemainingSec,
        })
      );
    } catch {
      // ignore storage errors
    }
  }, [answersHydrated, checkpointStorageKey, phase, mode, step, elapsedSec, sectionRemainingSec]);

  // Debounced auto-save mock answers + checkpoint to backend (kept until expired; never auto-cleared on submit)
  useEffect(() => {
    if (!answersHydrated) return;
    if (phase !== "running" && Object.keys(mcqAnswers).length === 0 && !essay.trim() && !translation.trim()) {
      return;
    }
    const id = window.setTimeout(() => {
      api
        .saveAnswers({
          scope: "mock",
          exam_id: examId,
          subsection: "",
          answers: {
            mcqAnswers,
            essay,
            translation,
            _checkpoint: {
              phase: phase === "report" ? "setup" : phase,
              mode,
              step,
              elapsedSec,
              sectionRemainingSec,
            },
          },
        })
        .then((res) => {
          setStorageInfo((prev) => ({ ...prev, usedBytes: res.estimated_bytes }));
        })
        .catch(() => {});
    }, 600);
    return () => window.clearTimeout(id);
  }, [answersHydrated, examId, mcqAnswers, essay, translation, phase, mode, step, elapsedSec, sectionRemainingSec]);

  const handleRetentionChange = async (days: 7 | 30 | 180 | 365) => {
    setRetentionDays(days);
    try {
      const updated = await api.updateAnswerSettings({ answer_retention_days: days });
      setStorageInfo({ usedBytes: updated.estimated_bytes, limitMb: updated.storage_limit_mb });
    } catch {
      // ignore
    }
  };

  // Adaptive audio loading progress indicator (default off; enabled only when last measured load >= threshold)
  const [lastAudioLoadMs, setLastAudioLoadMs] = useState<number>(0);
  const [showAudioProgress, setShowAudioProgress] = useState<boolean>(false);
  const [audioLoadElapsedMs, setAudioLoadElapsedMs] = useState<number>(0);
  const audioLoadStartRef = useRef<number | null>(null);

  useEffect(() => {
    try {
      const saved = Number(window.localStorage.getItem(LAST_AUDIO_LOAD_STORAGE_KEY) || "0");
      if (Number.isFinite(saved) && saved > 0) {
        setLastAudioLoadMs(saved);
        setShowAudioProgress(saved >= AUDIO_LOAD_THRESHOLD_MS);
      }
    } catch {
      // ignore storage errors
    }
  }, []);

  const isMockAudioLoading =
    audio.isLoading && Boolean(audio.activeSource?.startsWith("mock-listen-"));

  useEffect(() => {
    if (isMockAudioLoading) {
      if (audioLoadStartRef.current === null) {
        audioLoadStartRef.current = performance.now();
        setAudioLoadElapsedMs(0);
      }
      const timer = window.setInterval(() => {
        if (audioLoadStartRef.current !== null) {
          setAudioLoadElapsedMs(Math.round(performance.now() - audioLoadStartRef.current));
        }
      }, 100);
      return () => window.clearInterval(timer);
    }

    if (audioLoadStartRef.current !== null) {
      const elapsed = Math.round(performance.now() - audioLoadStartRef.current);
      audioLoadStartRef.current = null;
      setAudioLoadElapsedMs(0);
      setLastAudioLoadMs(elapsed);
      setShowAudioProgress(elapsed >= AUDIO_LOAD_THRESHOLD_MS);
      try {
        window.localStorage.setItem(LAST_AUDIO_LOAD_STORAGE_KEY, String(elapsed));
      } catch {
        // ignore storage errors
      }
    }
  }, [isMockAudioLoading]);

  useEffect(() => {
    let active = true;
    api
      .getMockHistory()
      .then((res) => {
        if (active) setPastMocks(res.attempts || []);
      })
      .catch(() => {});
    return () => {
      active = false;
    };
  }, [phase]);

  const openPastReport = async (attemptId: string) => {
    setLoadingPastId(attemptId);
    setError(null);
    try {
      const detail = await api.getAttemptDetail(attemptId);
      if (detail.report) {
        setReport(detail.report);
        setPhase("report");
      }
    } catch (e) {
      setError(e instanceof Error ? e.message : "Could not load past simulated exam report.");
    } finally {
      setLoadingPastId(null);
    }
  };

  const listeningItems = useMemo(() => {
    const l = sections?.listening || {};
    // eslint-disable-next-line @typescript-eslint/no-explicit-any
    const out: { subLabel: string; isDialogue: boolean; item: any }[] = [];
    for (const item of l.long_conversations || []) {
      out.push({ subLabel: "Long Conversation", isDialogue: true, item });
    }
    for (const item of l.passages || []) {
      out.push({ subLabel: "Listening Passage", isDialogue: false, item });
    }
    for (const item of l.lectures || []) {
      out.push({ subLabel: "Lecture / Talk", isDialogue: false, item });
    }
    return out;
  }, [sections]);

  const totalMcqCount = useMemo(() => {
    let n = 0;
    for (const li of listeningItems) n += (li.item.questions || []).length;
    n += (sections?.reading_a_banked_cloze?.questions || []).length;
    n += (sections?.reading_b_matching?.questions || []).length;
    for (const p of sections?.reading_c_careful?.passages || []) {
      n += (p.questions || []).length;
    }
    return n;
  }, [listeningItems, sections]);

  const answeredMcqCount = Object.values(mcqAnswers).filter(Boolean).length;
  const essayWordCount = essay.trim().split(/\s+/).filter(Boolean).length;
  const transWordCount = translation.trim().split(/\s+/).filter(Boolean).length;

  useEffect(() => {
    if (phase !== "running") return;
    const id = window.setInterval(() => {
      setElapsedSec((s) => s + 1);
      if (mode === "timed") {
        setSectionRemainingSec((rem) => Math.max(0, rem - 1));
      }
    }, 1000);
    return () => window.clearInterval(id);
  }, [phase, mode]);

  const switchSection = (next: ExamSectionKey) => {
    audio.stop();
    setStep(next);
    const cfg = SECTION_STEPS.find((s) => s.key === next);
    if (cfg && mode === "timed") {
      setSectionRemainingSec(cfg.minutes * 60);
    }
  };

  const startExam = () => {
    setElapsedSec(0);
    setStep("writing");
    setSectionRemainingSec(30 * 60);
    setError(null);
    setReport(null);
    setPhase("running");
  };

  const handleFinish = async () => {
    audio.stop();
    setSubmitting(true);
    setError(null);
    try {
      const res = await api.submitMockExam({
        exam_id: examId,
        mcq_answers: mcqAnswers,
        essay_text: essay,
        translation_text: translation,
        duration_sec: Math.max(60, elapsedSec),
        mode,
      });
      setReport(res);
      setPhase("report");
      onSubmitted();
    } catch (e) {
      setError(e instanceof Error ? e.message : "Failed to grade simulated exam");
    } finally {
      setSubmitting(false);
    }
  };

  if (phase === "report" && report) {
    return (
      <WholeExamFeedbackReport
        report={report}
        onNavigate={onNavigate}
        onAskChat={onAskChat}
        onRetake={() => {
          setEssay("");
          setTranslation("");
          setMcqAnswers({});
          setPhase("setup");
        }}
      />
    );
  }

  if (phase === "setup") {
    return (
      <div className="space-y-6 select-text">
        <div className="rounded-xl border border-slate-200 bg-white p-6 shadow-sm space-y-4">
          <div className="flex items-center gap-2 text-xs font-bold uppercase tracking-wide text-indigo-600">
            <ClipboardCheck className="h-4 w-4" />
            <span>Whole-Exam Level PDCA · Simulated CET-6</span>
          </div>
          <h1 className="text-xl font-bold text-slate-900">{examTitle}</h1>
          <p className="text-sm text-slate-600">
            Complete a full 4-section CET-6 simulation to generate a unified{" "}
            <strong>Whole-Exam PDCA Feedback Report</strong> (710-scale Analysis, ROI Priority,
            Suggested Training Material, Study Methodology, and Next Milestone Target).
          </p>

          <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
            {SECTION_STEPS.map((s) => (
              <div
                key={s.key}
                className="rounded-lg border border-slate-200 bg-slate-50 p-3 text-xs space-y-1"
              >
                <div className="font-bold text-slate-900">
                  {s.order}. {s.label}
                </div>
                <div className="text-slate-600">{s.minutes} min · {s.weight}</div>
              </div>
            ))}
          </div>

          <div className="grid gap-3 sm:grid-cols-2 pt-2">
            <button
              type="button"
              onClick={() => setMode("timed")}
              className={`rounded-xl border p-4 text-left transition-all ${
                mode === "timed"
                  ? "border-indigo-500 bg-indigo-50/70 ring-1 ring-indigo-500"
                  : "border-slate-200 bg-white hover:bg-slate-50"
              }`}
            >
              <div className="flex items-center gap-2 text-sm font-bold text-slate-900">
                <Clock className="h-4 w-4 text-indigo-600" />
                Timed Exam Mode (130 min)
              </div>
              <p className="mt-1 text-xs text-slate-600">
                Official CET-6 section countdowns (30m → 30m → 40m → 30m) to test real exam pacing.
              </p>
            </button>

            <button
              type="button"
              onClick={() => setMode("flexible")}
              className={`rounded-xl border p-4 text-left transition-all ${
                mode === "flexible"
                  ? "border-indigo-500 bg-indigo-50/70 ring-1 ring-indigo-500"
                  : "border-slate-200 bg-white hover:bg-slate-50"
              }`}
            >
              <div className="flex items-center gap-2 text-sm font-bold text-slate-900">
                <CheckCircle2 className="h-4 w-4 text-emerald-600" />
                Flexible / Quick Diagnostic Mode
              </div>
              <p className="mt-1 text-xs text-slate-600">
                Jump freely between all 4 sections without time pressure and submit whenever ready.
              </p>
            </button>
          </div>

          <div className="flex flex-wrap items-center justify-between gap-3 pt-2">
            <div className="flex flex-wrap items-center gap-2 text-xs text-slate-600">
              <span className="font-semibold text-slate-700">Answer Retention:</span>
              <select
                value={retentionDays}
                onChange={(e) => void handleRetentionChange(Number(e.target.value) as 7 | 30 | 180 | 365)}
                className="rounded-md border border-slate-300 bg-white px-2 py-1 text-xs font-medium text-slate-800"
              >
                <option value={7}>1 Week</option>
                <option value={30}>1 Month</option>
                <option value={180}>6 Months</option>
                <option value={365}>1 Year</option>
              </select>
              <span className="text-[11px] text-slate-500">
                Kept for back-check until expired · {(storageInfo.usedBytes / 1024).toFixed(1)} KB /{" "}
                {storageInfo.limitMb} MB
              </span>
            </div>
            <button
              type="button"
              onClick={startExam}
              className="inline-flex items-center gap-2 rounded-lg bg-indigo-600 px-5 py-2.5 text-sm font-bold text-white hover:bg-indigo-700"
            >
              <Play className="h-4 w-4" />
              Start Simulated Exam ({mode === "timed" ? "130-Min Timed" : "Flexible"})
            </button>
          </div>
        </div>

        {pastMocks.length > 0 && (
          <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm space-y-3">
            <div className="flex items-center justify-between">
              <h2 className="text-sm font-bold text-slate-900">
                Past Simulated Exams ({pastMocks.length})
              </h2>
              <span className="text-xs text-slate-500">
                Click any result to reopen its full 5-part PDCA report
              </span>
            </div>
            <div className="space-y-2">
              {pastMocks.map((m) => (
                <button
                  key={m.attempt_id}
                  type="button"
                  disabled={loadingPastId === m.attempt_id}
                  onClick={() => void openPastReport(m.attempt_id)}
                  className="w-full flex flex-wrap items-center justify-between gap-2 rounded-lg border border-slate-200 px-3.5 py-2.5 text-left text-xs hover:border-indigo-400 hover:bg-indigo-50/30 transition disabled:opacity-50"
                >
                  <div className="flex items-center gap-2">
                    <span className="rounded-md bg-emerald-600 px-2 py-0.5 font-bold text-white">
                      {m.total_score}/710
                    </span>
                    <span className="font-semibold text-slate-800">{m.date}</span>
                    <span className="rounded bg-slate-100 px-1.5 py-0.5 uppercase text-[10px] text-slate-600">
                      {m.sim_mode}
                    </span>
                  </div>
                  <div className="flex items-center gap-3 text-slate-600">
                    <span>W {m.writing}</span>
                    <span>L {m.listening}</span>
                    <span>R {m.reading}</span>
                    <span>T {m.translation}</span>
                    <span className="font-semibold text-indigo-600">
                      {loadingPastId === m.attempt_id ? "Loading..." : "Open Report →"}
                    </span>
                  </div>
                </button>
              ))}
            </div>
            {error && <div className="text-xs text-rose-600">{error}</div>}
          </div>
        )}
      </div>
    );
  }

  // Running phase
  const readingA = sections?.reading_a_banked_cloze;
  const readingB = sections?.reading_b_matching;
  const carefulPassages = sections?.reading_c_careful?.passages || [];

  return (
    <div className="space-y-5 select-text">
      {/* Sticky Exam Runner Header */}
      <div className="sticky top-0 z-10 rounded-xl border border-slate-200 bg-white/95 backdrop-blur p-3.5 shadow-sm space-y-3">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div className="flex flex-wrap items-center gap-2 text-xs">
            <span className="rounded-md bg-indigo-600 px-2 py-0.5 font-bold text-white">
              {mode === "timed" ? "TIMED MOCK" : "FLEXIBLE MOCK"}
            </span>
            <span className="inline-flex items-center gap-1 font-mono font-bold text-slate-800">
              <Clock className="h-3.5 w-3.5 text-indigo-600" />
              {mode === "timed"
                ? `Section left: ${formatClock(sectionRemainingSec)}`
                : `Elapsed: ${formatClock(elapsedSec)}`}
            </span>
            <span className="text-slate-500">
              MCQs: <strong>{answeredMcqCount}</strong>/{totalMcqCount} · Essay:{" "}
              <strong>{essayWordCount}w</strong> · Trans: <strong>{transWordCount}w</strong>
            </span>
          </div>
          <button
            type="button"
            disabled={submitting}
            onClick={() => void handleFinish()}
            className="inline-flex items-center gap-1.5 rounded-lg bg-emerald-600 px-4 py-1.5 text-xs font-bold text-white hover:bg-emerald-700 disabled:opacity-50"
          >
            {submitting ? (
              <>
                <Loader2 className="h-3.5 w-3.5 animate-spin" /> Grading Full Exam...
              </>
            ) : (
              <>
                <CheckCircle2 className="h-3.5 w-3.5" /> Finish &amp; Generate PDCA Report
              </>
            )}
          </button>
        </div>

        <div className="grid grid-cols-2 sm:grid-cols-4 gap-1.5">
          {SECTION_STEPS.map((s) => (
            <button
              key={s.key}
              type="button"
              onClick={() => switchSection(s.key)}
              className={`rounded-lg px-3 py-1.5 text-left text-xs font-semibold transition-colors ${
                step === s.key
                  ? "bg-indigo-600 text-white"
                  : "bg-slate-100 text-slate-700 hover:bg-slate-200"
              }`}
            >
              {s.order}. {s.label} ({s.minutes}m)
            </button>
          ))}
        </div>

        {error && (
          <div className="rounded-lg border border-rose-200 bg-rose-50 px-3 py-2 text-xs text-rose-700">
            {error}
          </div>
        )}
      </div>

      {/* Section 1: Writing */}
      {step === "writing" && (
        <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm space-y-4">
          <div className="rounded-lg border border-slate-200 bg-slate-50 p-4 text-sm text-slate-800">
            <div className="text-xs font-bold uppercase text-indigo-700 mb-1">
              Part I · Writing (30 min · 150–200 words)
            </div>
            {sections?.writing?.prompt}
          </div>
          <textarea
            rows={10}
            value={essay}
            onChange={(e) => setEssay(e.target.value)}
            onClick={(e) => {
              if (e.detail === 3) {
                e.preventDefault();
                const el = e.currentTarget;
                el.select();
                requestAnimationFrame(() => el.select());
              }
            }}
            placeholder="Write your CET-6 essay here (150–200 words)..."
            className="w-full rounded-lg border border-slate-300 p-3 text-sm leading-relaxed focus:border-indigo-500 focus:outline-none"
          />
          <div className="flex items-center justify-between text-xs text-slate-500">
            <span>
              Word count: <strong>{essayWordCount}</strong> (target: 150–200 words)
            </span>
            <button
              type="button"
              onClick={() => switchSection("listening")}
              className="rounded-lg bg-indigo-600 px-4 py-1.5 font-semibold text-white hover:bg-indigo-700"
            >
              Next: Listening →
            </button>
          </div>
        </div>
      )}

      {/* Section 2: Listening */}
      {step === "listening" && (
        <div className="space-y-4">
          {listeningItems.map(({ subLabel, isDialogue, item }, idx) => {
            const trackId = `mock-listen-${item.id || idx}`;
            const isThisActive =
              audio.activeSource === trackId && (audio.isPlaying || audio.isPaused || audio.isLoading);
            return (
              <div
                key={trackId}
                className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm space-y-4"
              >
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div>
                    <div className="flex items-center gap-1.5 text-xs font-bold text-indigo-600">
                      <Headphones className="h-3.5 w-3.5" />
                      <span>
                        {subLabel} · {item.title}
                      </span>
                    </div>
                  </div>
                  <div className="flex items-center gap-1.5">
                    {isThisActive ? (
                      <>
                        {!audio.isLoading && (
                          <button
                            type="button"
                            onClick={audio.togglePause}
                            className="inline-flex items-center gap-1 rounded-lg bg-amber-500 px-3 py-1.5 text-xs font-semibold text-white"
                          >
                            {audio.isPaused ? <Play className="h-3 w-3" /> : <Pause className="h-3 w-3" />}
                            {audio.isPaused ? "Resume" : "Pause"}
                          </button>
                        )}
                        <button
                          type="button"
                          onClick={audio.stop}
                          className="inline-flex items-center gap-1 rounded-lg bg-rose-600 px-3 py-1.5 text-xs font-semibold text-white"
                        >
                          <Square className="h-3 w-3" /> Stop
                        </button>
                      </>
                    ) : (
                      <button
                        type="button"
                        onClick={() =>
                          audio.speak(trackId, item.script || "", {
                            rate: 1.0,
                            dialogueMode: isDialogue,
                          })
                        }
                        className="inline-flex items-center gap-1.5 rounded-lg bg-indigo-600 px-3 py-1.5 text-xs font-semibold text-white hover:bg-indigo-700"
                      >
                        <Play className="h-3.5 w-3.5" /> Play Audio
                      </button>
                    )}
                  </div>
                </div>

                {audio.activeSource === trackId &&
                  audio.isLoading &&
                  (showAudioProgress || audioLoadElapsedMs >= AUDIO_LOAD_THRESHOLD_MS) && (
                    <div className="rounded-lg border border-indigo-200 bg-indigo-50/70 px-3 py-2 space-y-1.5">
                      <div className="flex items-center justify-between text-[11px] font-medium text-indigo-800">
                        <span className="inline-flex items-center gap-1.5">
                          <Loader2 className="h-3.5 w-3.5 animate-spin text-indigo-600" />
                          Loading listening audio…
                        </span>
                        <span className="tabular-nums text-indigo-600">
                          {(audioLoadElapsedMs / 1000).toFixed(1)}s
                        </span>
                      </div>
                      <div className="h-1.5 w-full overflow-hidden rounded-full bg-indigo-100">
                        <div
                          className="h-full rounded-full bg-indigo-600 transition-all duration-150"
                          style={{
                            width: `${Math.min(
                              92,
                              Math.max(
                                10,
                                Math.round(
                                  (audioLoadElapsedMs /
                                    Math.max(lastAudioLoadMs, AUDIO_LOAD_THRESHOLD_MS * 3)) *
                                    100
                                )
                              )
                            )}%`,
                          }}
                        />
                      </div>
                    </div>
                  )}

                <div className="space-y-3">
                  {/* eslint-disable-next-line @typescript-eslint/no-explicit-any */}
                  {(item.questions || []).map((q: any) => {
                    const qKey = String(q.number);
                    return (
                      <div key={qKey} className="rounded-lg border border-slate-100 bg-slate-50/70 p-3 space-y-2">
                        <div className="text-xs font-bold text-slate-900">
                          Q{q.number}. {q.stem}
                        </div>
                        <div className="grid gap-1.5 sm:grid-cols-2">
                          {Object.entries(q.options || {}).map(([letter, text]) => (
                            <label
                              key={letter}
                              className={`flex cursor-pointer items-start gap-2 rounded-md border px-2.5 py-1.5 text-xs ${
                                mcqAnswers[qKey] === letter
                                  ? "border-indigo-500 bg-indigo-50 text-indigo-900 font-semibold"
                                  : "border-slate-200 bg-white text-slate-700 hover:bg-slate-50"
                              }`}
                            >
                              <input
                                type="radio"
                                name={`mock-q-${qKey}`}
                                checked={mcqAnswers[qKey] === letter}
                                onChange={() => setMcqAnswers((prev) => ({ ...prev, [qKey]: letter }))}
                                className="mt-0.5"
                              />
                              <span>
                                <strong>{letter}.</strong> {String(text)}
                              </span>
                            </label>
                          ))}
                        </div>
                      </div>
                    );
                  })}
                </div>
              </div>
            );
          })}
          <div className="flex justify-end">
            <button
              type="button"
              onClick={() => switchSection("reading")}
              className="rounded-lg bg-indigo-600 px-4 py-2 text-xs font-semibold text-white hover:bg-indigo-700"
            >
              Next: Reading →
            </button>
          </div>
        </div>
      )}

      {/* Section 3: Reading */}
      {step === "reading" && (
        <div className="space-y-5">
          {/* Reading A: Banked Cloze */}
          {readingA && (
            <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm space-y-3">
              <div className="text-xs font-bold uppercase text-indigo-700">
                Section A · Banked Cloze (5%)
              </div>
              <p className="text-sm leading-relaxed text-slate-800 whitespace-pre-line">
                {readingA.passage}
              </p>
              <div className="flex flex-wrap gap-1.5 rounded-lg bg-slate-50 border border-slate-200 p-2.5 text-xs">
                {Object.entries(readingA.word_bank || {}).map(([k, v]) => (
                  <span key={k} className="rounded bg-white border border-slate-200 px-2 py-0.5">
                    <strong>{k}</strong> {String(v)}
                  </span>
                ))}
              </div>
              <div className="grid gap-2 sm:grid-cols-2 lg:grid-cols-5">
                {/* eslint-disable-next-line @typescript-eslint/no-explicit-any */}
                {(readingA.questions || []).map((q: any) => {
                  const qKey = String(q.number);
                  return (
                    <label key={qKey} className="flex items-center gap-1.5 text-xs">
                      <span className="font-bold text-slate-700">Q{q.number}:</span>
                      <select
                        value={mcqAnswers[qKey] || ""}
                        onChange={(e) => setMcqAnswers((prev) => ({ ...prev, [qKey]: e.target.value }))}
                        className="flex-1 rounded border border-slate-300 bg-white px-2 py-1 text-xs"
                      >
                        <option value="">--</option>
                        {Object.entries(readingA.word_bank || {}).map(([k, v]) => (
                          <option key={k} value={k}>
                            {k} ({String(v)})
                          </option>
                        ))}
                      </select>
                    </label>
                  );
                })}
              </div>
            </div>
          )}

          {/* Reading B: Paragraph Matching */}
          {readingB && (
            <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm space-y-3">
              <div className="text-xs font-bold uppercase text-indigo-700">
                Section B · Paragraph Matching (10%) — {readingB.title}
              </div>
              <div className="max-h-72 overflow-y-auto space-y-2 rounded-lg border border-slate-200 bg-slate-50 p-3 text-xs leading-relaxed text-slate-800">
                {/* eslint-disable-next-line @typescript-eslint/no-explicit-any */}
                {(readingB.paragraphs || []).map((p: any) => (
                  <p key={p.label}>
                    <strong className="text-indigo-700">[{p.label}]</strong> {p.text}
                  </p>
                ))}
              </div>
              <div className="flex items-center justify-between text-[11px] text-slate-500 pt-1">
                <span className="font-semibold text-slate-700">
                  Matching Questions ({(readingB.questions || []).length})
                </span>
                <span>Scroll questions independently</span>
              </div>
              <div className="max-h-72 overflow-y-auto pr-1 space-y-2 rounded-lg border border-slate-200 p-2">
                {/* eslint-disable-next-line @typescript-eslint/no-explicit-any */}
                {(readingB.questions || []).map((q: any) => {
                  const qKey = String(q.number);
                  return (
                    <div key={qKey} className="flex items-center justify-between gap-3 rounded-md border border-slate-100 bg-slate-50/70 px-3 py-2 text-xs">
                      <span>
                        <strong>Q{q.number}.</strong> {q.statement}
                      </span>
                      <select
                        value={mcqAnswers[qKey] || ""}
                        onChange={(e) => setMcqAnswers((prev) => ({ ...prev, [qKey]: e.target.value }))}
                        className="shrink-0 rounded border border-slate-300 bg-white px-2 py-1 text-xs font-semibold"
                      >
                        <option value="">Para</option>
                        {/* eslint-disable-next-line @typescript-eslint/no-explicit-any */}
                        {(readingB.paragraphs || []).map((p: any) => (
                          <option key={p.label} value={p.label}>
                            {p.label}
                          </option>
                        ))}
                      </select>
                    </div>
                  );
                })}
              </div>
            </div>
          )}

          {/* Reading C: Careful Reading */}
          {/* eslint-disable-next-line @typescript-eslint/no-explicit-any */}
          {carefulPassages.map((passage: any, pIdx: number) => (
            <div key={passage.id || pIdx} className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm space-y-4">
              <div className="text-xs font-bold uppercase text-indigo-700">
                Section C · Careful Reading Passage {pIdx + 1} — {passage.title}
              </div>
              <div className="text-sm leading-relaxed text-slate-800 whitespace-pre-line">
                {passage.text || passage.passage}
              </div>
              <div className="space-y-3">
                {/* eslint-disable-next-line @typescript-eslint/no-explicit-any */}
                {(passage.questions || []).map((q: any) => {
                  const qKey = String(q.number);
                  return (
                    <div key={qKey} className="rounded-lg border border-slate-100 bg-slate-50/70 p-3 space-y-2">
                      <div className="text-xs font-bold text-slate-900">
                        Q{q.number}. {q.stem}
                      </div>
                      <div className="grid gap-1.5 sm:grid-cols-2">
                        {Object.entries(q.options || {}).map(([letter, text]) => (
                          <label
                            key={letter}
                            className={`flex cursor-pointer items-start gap-2 rounded-md border px-2.5 py-1.5 text-xs ${
                              mcqAnswers[qKey] === letter
                                ? "border-indigo-500 bg-indigo-50 text-indigo-900 font-semibold"
                                : "border-slate-200 bg-white text-slate-700 hover:bg-slate-50"
                            }`}
                          >
                            <input
                              type="radio"
                              name={`mock-q-${qKey}`}
                              checked={mcqAnswers[qKey] === letter}
                              onChange={() => setMcqAnswers((prev) => ({ ...prev, [qKey]: letter }))}
                              className="mt-0.5"
                            />
                            <span>
                              <strong>{letter}.</strong> {String(text)}
                            </span>
                          </label>
                        ))}
                      </div>
                    </div>
                  );
                })}
              </div>
            </div>
          ))}

          <div className="flex justify-end">
            <button
              type="button"
              onClick={() => switchSection("translation")}
              className="rounded-lg bg-indigo-600 px-4 py-2 text-xs font-semibold text-white hover:bg-indigo-700"
            >
              Next: Translation →
            </button>
          </div>
        </div>
      )}

      {/* Section 4: Translation */}
      {step === "translation" && (
        <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm space-y-4">
          <div className="rounded-lg border border-slate-200 bg-slate-50 p-4 text-sm leading-relaxed text-slate-800">
            <div className="text-xs font-bold uppercase text-indigo-700 mb-1">
              Part IV · Translation ZH→EN (30 min · 106.5 pts)
            </div>
            {sections?.translation?.source_chinese}
          </div>
          <textarea
            rows={8}
            value={translation}
            onChange={(e) => setTranslation(e.target.value)}
            onClick={(e) => {
              if (e.detail === 3) {
                e.preventDefault();
                const el = e.currentTarget;
                el.select();
                requestAnimationFrame(() => el.select());
              }
            }}
            placeholder="Write your English translation here..."
            className="w-full rounded-lg border border-slate-300 p-3 text-sm leading-relaxed focus:border-indigo-500 focus:outline-none"
          />
          <div className="flex items-center justify-between text-xs text-slate-500">
            <span>
              Word count: <strong>{transWordCount}</strong> words
            </span>
            <button
              type="button"
              disabled={submitting}
              onClick={() => void handleFinish()}
              className="inline-flex items-center gap-1.5 rounded-lg bg-emerald-600 px-5 py-2 text-sm font-bold text-white hover:bg-emerald-700 disabled:opacity-50"
            >
              {submitting ? (
                <>
                  <Loader2 className="h-4 w-4 animate-spin" /> Grading Full Exam...
                </>
              ) : (
                <>
                  <CheckCircle2 className="h-4 w-4" /> Submit Full Exam &amp; View PDCA Report
                </>
              )}
            </button>
          </div>
        </div>
      )}
    </div>
  );
}
