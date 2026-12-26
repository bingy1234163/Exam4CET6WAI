"use client";

import React, { useCallback, useEffect, useState } from "react";
import {
  ArrowDownUp,
  BookOpen,
  Calendar,
  CheckCircle2,
  ChevronDown,
  ChevronUp,
  Clock,
  Compass,
  Lightbulb,
  MessageSquare,
  RotateCcw,
  Shuffle,
  Sparkles,
  Volume2,
} from "lucide-react";
import { api } from "@/lib/api";
import { useAudioCoordinator } from "@/lib/audio";
import type {
  ErrorReplayItem,
  ErrorReplayRelatedArea,
  ErrorReplaySubmitResponse,
  MainTab,
} from "@/lib/types";

interface ErrorReplayPanelProps {
  section?: "listening" | "reading" | "writing" | "all";
  title?: string;
  onRefreshParent?: () => void;
  onAskChat: (prompt: string, extra?: { section?: string; question_number?: number }) => void;
  onPracticeSimilar?: (section: string, subsection: string) => void;
  onNavigateArea?: (tab: MainTab, subHint?: string) => void;
}

const RANGE_OPTIONS = [
  { label: "7 Days", days: 7 },
  { label: "Last 1 Month", days: 30 },
  { label: "3 Months", days: 90 },
  { label: "All Time", days: 0 },
];

export function ErrorReplayPanel({
  section = "all",
  title = "Error Replay",
  onRefreshParent,
  onAskChat,
  onPracticeSimilar,
  onNavigateArea,
}: ErrorReplayPanelProps) {
  const audio = useAudioCoordinator();

  const [activeSection, setActiveSection] = useState<"all" | "listening" | "reading" | "writing">(section);
  const [items, setItems] = useState<ErrorReplayItem[]>([]);
  const [counts, setCounts] = useState({ due: 0, scheduled: 0, resolved: 0, total_in_range: 0 });
  const [loading, setLoading] = useState(true);
  const [order, setOrder] = useState<"desc" | "asc">("desc"); // Reverse chronological by default
  const [rangeDays, setRangeDays] = useState<number>(30); // Last 1 month by default
  const [customFrom, setCustomFrom] = useState("");
  const [customTo, setCustomTo] = useState("");
  const [showCustomDates, setShowCustomDates] = useState(false);
  const [includeScheduled, setIncludeScheduled] = useState(false);
  const [includeResolved, setIncludeResolved] = useState(false);

  const [selectedAnswers, setSelectedAnswers] = useState<Record<string, string>>({});
  const [hintOpen, setHintOpen] = useState<Record<string, boolean>>({});
  const [contextOpen, setContextOpen] = useState<Record<string, boolean>>({});
  const [results, setResults] = useState<Record<string, ErrorReplaySubmitResponse>>({});
  const [submittingId, setSubmittingId] = useState<string | null>(null);
  const [resolvingId, setResolvingId] = useState<string | null>(null);

  const fetchReplay = useCallback(async () => {
    setLoading(true);
    try {
      const res = await api.listErrorReplay({
        section: section === "all" ? activeSection : section,
        order,
        range_days: showCustomDates && customFrom ? undefined : rangeDays,
        date_from: showCustomDates && customFrom ? customFrom : undefined,
        date_to: showCustomDates && customTo ? customTo : undefined,
        include_scheduled: includeScheduled,
        include_resolved: includeResolved,
      });
      setItems(res.items);
      setCounts(res.counts);
    } catch {
      setItems([]);
    } finally {
      setLoading(false);
    }
  }, [section, activeSection, order, rangeDays, showCustomDates, customFrom, customTo, includeScheduled, includeResolved]);

  useEffect(() => {
    void fetchReplay();
  }, [fetchReplay]);

  const handleConfirmAnswer = async (item: ErrorReplayItem) => {
    const ans = selectedAnswers[item.id];
    if (!ans) return;
    setSubmittingId(item.id);
    try {
      const res = await api.redrillMistake(item.id, ans);
      setResults((prev) => ({ ...prev, [item.id]: res }));
      onRefreshParent?.();
    } finally {
      setSubmittingId(null);
    }
  };

  const handleResolve = async (item: ErrorReplayItem, resolved: boolean) => {
    setResolvingId(item.id);
    try {
      await api.resolveMistake(item.id, resolved);
      setResults((prev) => {
        const cur = prev[item.id];
        if (!cur) return prev;
        return { ...prev, [item.id]: { ...cur, resolved, mastered: resolved, can_resolve: false } };
      });
      onRefreshParent?.();
      await fetchReplay();
    } finally {
      setResolvingId(null);
    }
  };

  const handleJumpRelated = (area: ErrorReplayRelatedArea) => {
    if (onNavigateArea) {
      onNavigateArea(area.tab, area.subsection);
    } else if (onPracticeSimilar && (area.section === "reading" || area.section === "listening")) {
      onPracticeSimilar(area.section, area.subsection);
    }
  };

  const formatDate = (iso: string) => {
    if (!iso) return "";
    try {
      return new Date(iso).toLocaleDateString(undefined, { month: "short", day: "numeric", year: "numeric" });
    } catch {
      return iso.slice(0, 10);
    }
  };

  return (
    <div className="space-y-4">
      {/* Header & Filters */}
      <div className="rounded-xl border border-slate-200 bg-white p-4 shadow-sm space-y-3">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div>
            <h3 className="text-sm font-bold text-slate-900 flex items-center gap-2">
              <RotateCcw className="h-4 w-4 text-rose-600" />
              {title}
              <span className="rounded-full bg-rose-50 border border-rose-200 px-2 py-0.5 text-[11px] font-semibold text-rose-700">
                {counts.due} due
              </span>
              {counts.scheduled > 0 && (
                <span className="rounded-full bg-amber-50 border border-amber-200 px-2 py-0.5 text-[11px] font-semibold text-amber-800">
                  {counts.scheduled} in 1-wk recheck
                </span>
              )}
              {counts.resolved > 0 && (
                <span className="rounded-full bg-emerald-50 border border-emerald-200 px-2 py-0.5 text-[11px] font-semibold text-emerald-700">
                  {counts.resolved} resolved
                </span>
              )}
            </h3>
            <p className="text-[11px] text-slate-500 mt-0.5">
              Original exam questions with your previous error highlighted. Correct answers reappear in 1 week unless marked resolved.
            </p>
          </div>

          {/* Sort Order Toggle */}
          <button
            type="button"
            onClick={() => setOrder((prev) => (prev === "desc" ? "asc" : "desc"))}
            className="inline-flex items-center gap-1.5 rounded-lg border border-slate-200 bg-slate-50 px-2.5 py-1.5 text-xs font-semibold text-slate-700 hover:bg-slate-100"
          >
            <ArrowDownUp className="h-3.5 w-3.5 text-indigo-600" />
            {order === "desc" ? "Newest First" : "Oldest First"}
          </button>
        </div>

        {/* Optional Area Filter (when viewing all areas in the dedicated Error Replay menu) */}
        {section === "all" && (
          <div className="flex flex-wrap items-center gap-1.5 border-t border-slate-100 pt-2.5 text-xs">
            <span className="text-[11px] font-semibold text-slate-500 mr-1">Area:</span>
            {(
              [
                { id: "all" as const, label: "All Areas" },
                { id: "listening" as const, label: "Listening" },
                { id: "reading" as const, label: "Reading" },
                { id: "writing" as const, label: "Writing & Translation" },
              ] as const
            ).map((area) => (
              <button
                key={area.id}
                type="button"
                onClick={() => setActiveSection(area.id)}
                className={`rounded-md px-2.5 py-1 text-[11px] font-semibold border transition-colors ${
                  activeSection === area.id
                    ? "border-rose-600 bg-rose-600 text-white"
                    : "border-slate-200 bg-white text-slate-600 hover:bg-slate-50"
                }`}
              >
                {area.label}
              </button>
            ))}
          </div>
        )}

        {/* Date Range & Status Controls */}
        <div className="flex flex-wrap items-center justify-between gap-2 border-t border-slate-100 pt-2.5 text-xs">
          <div className="flex flex-wrap items-center gap-1.5">
            <Calendar className="h-3.5 w-3.5 text-slate-400" />
            {RANGE_OPTIONS.map((opt) => (
              <button
                key={opt.days}
                type="button"
                onClick={() => {
                  setShowCustomDates(false);
                  setRangeDays(opt.days);
                }}
                className={`rounded-md px-2.5 py-1 text-[11px] font-semibold border transition-colors ${
                  !showCustomDates && rangeDays === opt.days
                    ? "border-indigo-600 bg-indigo-600 text-white"
                    : "border-slate-200 bg-white text-slate-600 hover:bg-slate-50"
                }`}
              >
                {opt.label}
              </button>
            ))}
            <button
              type="button"
              onClick={() => setShowCustomDates((v) => !v)}
              className={`rounded-md px-2.5 py-1 text-[11px] font-semibold border transition-colors ${
                showCustomDates
                  ? "border-indigo-600 bg-indigo-50 text-indigo-700"
                  : "border-slate-200 bg-white text-slate-600 hover:bg-slate-50"
              }`}
            >
              Custom Range
            </button>
          </div>

          <div className="flex flex-wrap items-center gap-3 text-[11px] text-slate-600">
            <label className="inline-flex items-center gap-1 cursor-pointer">
              <input
                type="checkbox"
                checked={includeScheduled}
                onChange={(e) => setIncludeScheduled(e.target.checked)}
                className="accent-indigo-600"
              />
              Show 1-wk recheck ({counts.scheduled})
            </label>
            <label className="inline-flex items-center gap-1 cursor-pointer">
              <input
                type="checkbox"
                checked={includeResolved}
                onChange={(e) => setIncludeResolved(e.target.checked)}
                className="accent-emerald-600"
              />
              Show resolved ({counts.resolved})
            </label>
          </div>
        </div>

        {showCustomDates && (
          <div className="flex flex-wrap items-center gap-2 rounded-lg bg-slate-50 p-2 text-xs">
            <span className="text-[11px] font-semibold text-slate-600">From:</span>
            <input
              type="date"
              value={customFrom}
              onChange={(e) => setCustomFrom(e.target.value)}
              className="rounded border border-slate-300 bg-white px-2 py-1 text-xs"
            />
            <span className="text-[11px] font-semibold text-slate-600">To:</span>
            <input
              type="date"
              value={customTo}
              onChange={(e) => setCustomTo(e.target.value)}
              className="rounded border border-slate-300 bg-white px-2 py-1 text-xs"
            />
          </div>
        )}
      </div>

      {/* Items List */}
      {loading ? (
        <div className="rounded-xl border border-slate-200 bg-white p-6 text-center text-xs text-slate-500">
          Loading Error Replay questions...
        </div>
      ) : items.length === 0 ? (
        <div className="rounded-xl border border-dashed border-slate-300 bg-white p-6 text-center space-y-1.5">
          <CheckCircle2 className="h-6 w-6 text-emerald-500 mx-auto" />
          <p className="text-sm font-semibold text-slate-800">No due error questions in this date range</p>
          <p className="text-xs text-slate-500">
            {counts.scheduled > 0
              ? `You have ${counts.scheduled} corrected item(s) scheduled for 1-week recheck. Toggle "Show 1-wk recheck" above to inspect them.`
              : "Any missed exam or practice questions will automatically appear here for Error Replay."}
          </p>
        </div>
      ) : (
        <div className="space-y-4">
          {items.map((item) => {
            const res = results[item.id];
            const optionEntries = Object.entries(item.options || {});
            const fallbackKeys = ["A", "B", "C", "D"];
            const chosen = selectedAnswers[item.id] || "";
            const isHintVisible = Boolean(hintOpen[item.id]);
            const isContextVisible = Boolean(contextOpen[item.id]);
            const audioId = `error-replay:${item.id}`;
            const isReadingAudio = audio.activeSource === audioId && audio.isPlaying;

            return (
              <div
                key={item.id}
                className={`rounded-xl border bg-white p-4 shadow-sm space-y-3 ${
                  item.resolved
                    ? "border-emerald-200"
                    : item.replay_status === "scheduled"
                    ? "border-amber-200"
                    : "border-slate-200"
                }`}
              >
                {/* Top Metadata Row */}
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div className="flex flex-wrap items-center gap-1.5">
                    <span className="rounded bg-indigo-50 px-2 py-0.5 text-xs font-bold text-indigo-700">
                      Q{item.question_number} · {item.section}
                    </span>
                    <span className="rounded bg-rose-50 border border-rose-200 px-2 py-0.5 text-[11px] font-semibold text-rose-700">
                      Prev Error: {item.user_answer || "?"}
                    </span>
                    <span className="rounded bg-amber-50 px-2 py-0.5 text-[11px] font-semibold text-amber-800">
                      {item.error_type}
                    </span>
                    {item.replay_status === "scheduled" && (
                      <span className="inline-flex items-center gap-1 rounded bg-amber-100 px-2 py-0.5 text-[11px] font-semibold text-amber-900">
                        <Clock className="h-3 w-3" /> Recheck in {item.days_until_review}d
                      </span>
                    )}
                    {item.resolved && (
                      <span className="inline-flex items-center gap-1 rounded bg-emerald-50 border border-emerald-200 px-2 py-0.5 text-[11px] font-semibold text-emerald-700">
                        <CheckCircle2 className="h-3 w-3" /> Resolved
                      </span>
                    )}
                    <span className="text-[11px] text-slate-400">
                      {item.exam_title} · {formatDate(item.created_at)}
                    </span>
                  </div>

                  {/* Action Controls */}
                  <div className="flex flex-wrap items-center gap-2">
                    <button
                      type="button"
                      onClick={() => setHintOpen((p) => ({ ...p, [item.id]: !p[item.id] }))}
                      className={`inline-flex items-center gap-1 rounded-md border px-2.5 py-1 text-xs font-semibold transition-colors ${
                        isHintVisible
                          ? "border-amber-400 bg-amber-50 text-amber-900"
                          : "border-amber-200 bg-amber-50/60 text-amber-800 hover:bg-amber-100"
                      }`}
                    >
                      <Lightbulb className="h-3.5 w-3.5" />
                      {isHintVisible ? "Hide Hint" : "Hint"}
                    </button>

                    {item.source_text && (
                      <button
                        type="button"
                        onClick={() => setContextOpen((p) => ({ ...p, [item.id]: !p[item.id] }))}
                        className="inline-flex items-center gap-1 rounded-md border border-slate-200 bg-slate-50 px-2.5 py-1 text-xs font-semibold text-slate-700 hover:bg-slate-100"
                      >
                        <BookOpen className="h-3.5 w-3.5 text-indigo-600" />
                        {isContextVisible ? "Hide Source" : "Original Text"}
                        {isContextVisible ? <ChevronUp className="h-3 w-3" /> : <ChevronDown className="h-3 w-3" />}
                      </button>
                    )}

                    <button
                      type="button"
                      onClick={() =>
                        onAskChat(
                          `Help me review Error Replay Q${item.question_number} (${item.error_type}) from ${item.exam_title}.`,
                          { section: item.section, question_number: item.question_number }
                        )
                      }
                      className="inline-flex items-center gap-1 text-xs font-medium text-indigo-600 hover:underline"
                    >
                      <MessageSquare className="h-3.5 w-3.5" /> AI Coach
                    </button>
                  </div>
                </div>

                {/* Expandable Original Passage / Audio Script */}
                {isContextVisible && item.source_text && (
                  <div className="rounded-lg border border-slate-200 bg-slate-50 p-3 space-y-2">
                    <div className="flex items-center justify-between gap-2">
                      <span className="text-[11px] font-bold uppercase tracking-wide text-slate-600">
                        {item.item_title || (item.section === "listening" ? "Original Audio Script" : "Original Passage")}
                      </span>
                      <button
                        type="button"
                        onClick={() => {
                          if (isReadingAudio) {
                            audio.stop();
                          } else {
                            audio.speak(audioId, item.source_text, {
                              rate: 1.0,
                            });
                          }
                        }}
                        className="inline-flex items-center gap-1 rounded-md border border-indigo-200 bg-white px-2 py-0.5 text-[11px] font-semibold text-indigo-700 hover:bg-indigo-50"
                      >
                        <Volume2 className="h-3 w-3" />
                        {isReadingAudio ? "Stop Audio" : "Play Audio"}
                      </button>
                    </div>
                    <p className="max-h-56 overflow-y-auto whitespace-pre-wrap text-xs leading-relaxed text-slate-700">
                      {item.source_text}
                    </p>
                  </div>
                )}

                {/* Hint Box (Analysis + Skills Hint) */}
                {isHintVisible && (
                  <div className="rounded-lg border border-amber-200 bg-amber-50/80 p-3 space-y-1.5 text-xs">
                    <div className="font-bold text-amber-900 flex items-center gap-1.5">
                      <Lightbulb className="h-3.5 w-3.5 text-amber-600" />
                      Analysis &amp; Skills Hint
                    </div>
                    <p className="text-amber-950">
                      <strong>Error Analysis:</strong> {item.hint.analysis}
                    </p>
                    <p className="text-amber-950">
                      <strong>Skills Hint:</strong> {item.hint.skill_hint}
                    </p>
                  </div>
                )}

                {/* Original Exam Question Stem */}
                <p className="text-sm font-semibold text-slate-900 leading-relaxed">
                  {item.original_stem}
                </p>

                {/* Original Exam Options with Previous Error Highlighted */}
                <div className="space-y-1.5">
                  {optionEntries.length > 0 ? (
                    <div
                      className={
                        optionEntries.length > 6
                          ? "grid grid-cols-2 sm:grid-cols-3 gap-1.5"
                          : "space-y-1.5"
                      }
                    >
                      {optionEntries.map(([key, text]) => {
                        const isPrevError = key === item.user_answer;
                        const isSelected = chosen === key;
                        const isConfirmedCorrect = Boolean(res?.is_correct && key === res.correct_answer);
                        const isConfirmedWrong = Boolean(res && !res.is_correct && key === res.selected_answer);

                        let style = "border-slate-200 bg-white text-slate-800 hover:bg-slate-50";
                        if (isConfirmedCorrect) {
                          style = "border-emerald-500 bg-emerald-50 text-emerald-900 ring-1 ring-emerald-300";
                        } else if (isConfirmedWrong) {
                          style = "border-rose-500 bg-rose-50 text-rose-900 ring-1 ring-rose-300";
                        } else if (isSelected) {
                          style = "border-indigo-600 bg-indigo-50 text-indigo-900 ring-1 ring-indigo-300";
                        } else if (isPrevError) {
                          style = "border-rose-300 bg-rose-50/70 text-rose-900";
                        }

                        return (
                          <button
                            key={key}
                            type="button"
                            onClick={() => setSelectedAnswers((p) => ({ ...p, [item.id]: key }))}
                            className={`w-full flex items-start justify-between gap-2 rounded-lg border px-3 py-2 text-left text-xs transition-colors ${style}`}
                          >
                            <span>
                              <strong className="mr-1.5">{key}.</strong>
                              {text}
                            </span>
                            {isPrevError && (
                              <span className="shrink-0 rounded bg-rose-600 px-1.5 py-0.5 text-[10px] font-bold text-white">
                                Your Error
                              </span>
                            )}
                          </button>
                        );
                      })}
                    </div>
                  ) : (
                    <div className="flex flex-wrap items-center gap-2">
                      {fallbackKeys.map((key) => {
                        const isPrevError = key === item.user_answer;
                        const isSelected = chosen === key;
                        return (
                          <button
                            key={key}
                            type="button"
                            onClick={() => setSelectedAnswers((p) => ({ ...p, [item.id]: key }))}
                            className={`rounded-md px-3 py-1.5 text-xs font-semibold border ${
                              isSelected
                                ? "border-indigo-600 bg-indigo-600 text-white"
                                : isPrevError
                                ? "border-rose-400 bg-rose-50 text-rose-800"
                                : "border-slate-300 text-slate-700 hover:bg-slate-50"
                            }`}
                          >
                            {key} {isPrevError ? "(Your Error)" : ""}
                          </button>
                        );
                      })}
                    </div>
                  )}
                </div>

                {/* Confirm Replay Action Bar */}
                <div className="flex flex-wrap items-center gap-2 pt-1">
                  <button
                    type="button"
                    disabled={!chosen || submittingId === item.id}
                    onClick={() => void handleConfirmAnswer(item)}
                    className="inline-flex items-center gap-1.5 rounded-lg bg-slate-900 px-3.5 py-1.5 text-xs font-semibold text-white hover:bg-slate-800 disabled:opacity-40"
                  >
                    <RotateCcw className="h-3.5 w-3.5" />
                    {submittingId === item.id ? "Checking..." : "Confirm Replay Answer"}
                  </button>

                  {onPracticeSimilar && (
                    <button
                      type="button"
                      onClick={() => onPracticeSimilar(item.section, item.subsection)}
                      className="inline-flex items-center gap-1 rounded-lg border border-indigo-200 bg-indigo-50 px-3 py-1.5 text-xs font-semibold text-indigo-700 hover:bg-indigo-100"
                    >
                      <Shuffle className="h-3.5 w-3.5" /> Practice Similar
                    </button>
                  )}

                  {item.resolved && (
                    <button
                      type="button"
                      disabled={resolvingId === item.id}
                      onClick={() => void handleResolve(item, false)}
                      className="inline-flex items-center gap-1 rounded-lg border border-slate-200 bg-white px-3 py-1.5 text-xs font-semibold text-slate-600 hover:bg-slate-50"
                    >
                      Reopen Error
                    </button>
                  )}
                </div>

                {/* Post-Submit Feedback + Takeaway + Related Areas + Mark Resolved */}
                {res && (
                  <div
                    className={`rounded-xl border p-3.5 space-y-2.5 text-xs ${
                      res.is_correct
                        ? "border-emerald-200 bg-emerald-50/70 text-emerald-950"
                        : "border-rose-200 bg-rose-50/70 text-rose-950"
                    }`}
                  >
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <div className="font-bold flex items-center gap-1.5">
                        {res.is_correct ? (
                          <>
                            <CheckCircle2 className="h-4 w-4 text-emerald-600" />
                            <span>
                              Confirmed Correct ({res.correct_answer}) — scheduled to reappear in 1 week
                            </span>
                          </>
                        ) : (
                          <span>
                            Not quite ({res.selected_answer}). Correct answer is <strong>{res.correct_answer}</strong>.
                          </span>
                        )}
                      </div>

                      {res.is_correct && !res.resolved && (
                        <button
                          type="button"
                          disabled={resolvingId === item.id}
                          onClick={() => void handleResolve(item, true)}
                          className="inline-flex items-center gap-1 rounded-lg bg-emerald-600 px-3 py-1 text-xs font-semibold text-white hover:bg-emerald-700 disabled:opacity-50"
                        >
                          <CheckCircle2 className="h-3.5 w-3.5" />
                          {resolvingId === item.id ? "Saving..." : "Mark Resolved"}
                        </button>
                      )}
                      {res.resolved && (
                        <span className="inline-flex items-center gap-1 rounded-full bg-emerald-600 px-2.5 py-0.5 text-[11px] font-semibold text-white">
                          <CheckCircle2 className="h-3 w-3" /> Marked Resolved
                        </span>
                      )}
                    </div>

                    {res.explanation && (
                      <p className="leading-relaxed">
                        <strong>Explanation:</strong> {res.explanation}
                      </p>
                    )}

                    {res.key_phrase && (
                      <p className="rounded-md bg-white/80 border border-slate-200/80 px-2.5 py-1.5 text-slate-800">
                        <strong className="text-indigo-700">Key Phrase in Text:</strong> {res.key_phrase}
                      </p>
                    )}

                    {res.search_strategy && (
                      <p className="rounded-md bg-white/80 border border-slate-200/80 px-2.5 py-1.5 text-slate-800">
                        <strong className="text-emerald-700">Search Strategy:</strong> {res.search_strategy}
                      </p>
                    )}

                    {/* Post-Correct Takeaway & Related / Expanded Practice Areas */}
                    {res.is_correct && (
                      <div className="space-y-2 border-t border-emerald-200/80 pt-2.5">
                        <div className="rounded-lg bg-white p-2.5 border border-emerald-200/70">
                          <div className="font-bold text-emerald-900 flex items-center gap-1 mb-0.5">
                            <Sparkles className="h-3.5 w-3.5 text-emerald-600" />
                            Key Takeaway
                          </div>
                          <p className="text-slate-700 leading-relaxed">{res.takeaway}</p>
                        </div>

                        {res.related_areas && res.related_areas.length > 0 && (
                          <div className="space-y-1.5">
                            <div className="font-bold text-slate-800 flex items-center gap-1">
                              <Compass className="h-3.5 w-3.5 text-indigo-600" />
                              Continue in Related / Expanded Areas:
                            </div>
                            <div className="flex flex-wrap gap-2">
                              {res.related_areas.map((area, idx) => (
                                <button
                                  key={`${area.tab}-${area.subsection}-${idx}`}
                                  type="button"
                                  onClick={() => handleJumpRelated(area)}
                                  title={area.reason}
                                  className="inline-flex flex-col items-start rounded-lg border border-indigo-200 bg-white px-3 py-1.5 text-left hover:bg-indigo-50 transition-colors"
                                >
                                  <span className="font-semibold text-indigo-700">{area.label}</span>
                                  <span className="text-[10px] text-slate-500">{area.reason}</span>
                                </button>
                              ))}
                              {onPracticeSimilar && (
                                <button
                                  type="button"
                                  onClick={() => onPracticeSimilar(item.section, item.subsection)}
                                  className="inline-flex flex-col items-start rounded-lg border border-emerald-300 bg-emerald-50 px-3 py-1.5 text-left hover:bg-emerald-100 transition-colors"
                                >
                                  <span className="font-semibold text-emerald-800 flex items-center gap-1">
                                    <Shuffle className="h-3 w-3" /> Practice Similar
                                  </span>
                                  <span className="text-[10px] text-emerald-700">
                                    Drill another question of this exact type
                                  </span>
                                </button>
                              )}
                            </div>
                          </div>
                        )}
                      </div>
                    )}
                  </div>
                )}
              </div>
            );
          })}
        </div>
      )}
    </div>
  );
}
