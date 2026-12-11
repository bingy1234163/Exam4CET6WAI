"use client";

import React, { useState } from "react";
import { AlertTriangle, BarChart3, Clock, MessageSquare, TrendingUp } from "lucide-react";
import { api } from "@/lib/api";
import type { MistakeItem, ScoreAnalytics } from "@/lib/types";

interface Props {
  analytics: ScoreAnalytics;
  onDrillToChat: (prompt: string, slice: Record<string, unknown>) => void;
}

export function AnalyticsPanel({ analytics, onDrillToChat }: Props) {
  const [drillFilter, setDrillFilter] = useState<{ section?: string; error_type?: string } | null>(null);
  const [drillItems, setDrillItems] = useState<MistakeItem[]>([]);
  const [suggestedPrompt, setSuggestedPrompt] = useState<string>("");
  const [loadingDrill, setLoadingDrill] = useState(false);

  const runDrilldown = async (filter: { section?: string; error_type?: string }) => {
    setDrillFilter(filter);
    setLoadingDrill(true);
    try {
      const res = await api.getDrilldown(filter);
      setDrillItems(res.mistakes);
      setSuggestedPrompt(res.suggested_chat_prompt);
    } finally {
      setLoadingDrill(false);
    }
  };

  const { summary, timeline, section_comparison, error_tags, pacing } = analytics;
  const maxTimeline = Math.max(550, ...timeline.map((t) => t.total_score));

  return (
    <div className="space-y-6">
      {/* Top KPI Comparison Row */}
      <div className="grid grid-cols-2 lg:grid-cols-4 gap-4">
        <div className="rounded-xl border border-slate-200 bg-white p-4 shadow-sm">
          <div className="text-xs font-medium text-slate-500">Latest Estimated Score</div>
          <div className="mt-1 flex items-baseline gap-2">
            <span className="text-2xl font-bold text-slate-900">{summary.latest_total}</span>
            <span
              className={`text-xs font-semibold ${
                summary.delta_vs_previous >= 0 ? "text-emerald-600" : "text-rose-600"
              }`}
            >
              {summary.delta_vs_previous >= 0 ? "+" : ""}
              {summary.delta_vs_previous} vs prev
            </span>
          </div>
        </div>
        <div className="rounded-xl border border-slate-200 bg-white p-4 shadow-sm">
          <div className="text-xs font-medium text-slate-500">Next Level Target</div>
          <div className="mt-1 flex items-baseline gap-2">
            <span className="text-2xl font-bold text-indigo-700">{summary.next_level_target}</span>
            <span className="text-xs text-slate-500">-{summary.gap_to_next_target} pts gap</span>
          </div>
        </div>
        <div className="rounded-xl border border-slate-200 bg-white p-4 shadow-sm">
          <div className="text-xs font-medium text-slate-500">Final Exam Goal</div>
          <div className="mt-1 text-2xl font-bold text-slate-900">{summary.final_target}</div>
        </div>
        <div className="rounded-xl border border-slate-200 bg-white p-4 shadow-sm">
          <div className="text-xs font-medium text-slate-500">Recorded Attempts</div>
          <div className="mt-1 text-2xl font-bold text-slate-900">{summary.attempts_count}</div>
        </div>
      </div>

      {/* Score History Chart */}
      <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
        <div className="flex items-center justify-between mb-4">
          <h2 className="text-sm font-bold uppercase tracking-wide text-slate-800 flex items-center gap-2">
            <TrendingUp className="h-4 w-4 text-indigo-600" />
            Score History Timeline (710 Scale)
          </h2>
          <span className="text-xs text-slate-500">Click any section below to drill down</span>
        </div>
        <div className="flex items-end gap-4 h-44 pt-4 border-b border-slate-200">
          {timeline.map((pt) => {
            const pct = Math.max(15, Math.round((pt.total_score / maxTimeline) * 100));
            return (
              <div key={pt.attempt_id} className="flex-1 flex flex-col items-center gap-1.5">
                <span className="text-xs font-bold text-indigo-700">{pt.total_score}</span>
                <div
                  className="w-full max-w-[64px] rounded-t-md bg-indigo-500 hover:bg-indigo-600 transition-colors"
                  style={{ height: `${pct}%` }}
                  title={`${pt.date} (${pt.mode}): ${pt.total_score}`}
                />
                <span className="text-[11px] text-slate-500">{pt.date.slice(5)}</span>
                <span className="text-[10px] uppercase text-slate-400">{pt.mode.replace("_", " ")}</span>
              </div>
            );
          })}
        </div>
      </div>

      {/* Section Comparison + Error Tags & Pacing */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-5">
        <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
          <h2 className="text-sm font-bold uppercase tracking-wide text-slate-800 flex items-center gap-2 mb-3">
            <BarChart3 className="h-4 w-4 text-indigo-600" />
            Section Comparison (Current vs Target)
          </h2>
          <div className="space-y-3">
            {section_comparison.map((sec) => {
              const curPct = Math.min(100, Math.round((sec.current / sec.max_score) * 100));
              const tgtPct = Math.min(100, Math.round((sec.target / sec.max_score) * 100));
              return (
                <button
                  key={sec.section}
                  onClick={() => runDrilldown({ section: sec.section })}
                  className="w-full text-left rounded-lg border border-slate-200 p-3 hover:border-indigo-400 transition-colors"
                >
                  <div className="flex items-center justify-between text-xs">
                    <span className="font-bold capitalize text-slate-900">{sec.section}</span>
                    <span className="text-slate-600">
                      <strong>{sec.current}</strong> / target {sec.target} (
                      <span className={sec.delta_vs_previous >= 0 ? "text-emerald-600" : "text-rose-600"}>
                        {sec.delta_vs_previous >= 0 ? "+" : ""}
                        {sec.delta_vs_previous}
                      </span>
                      )
                    </span>
                  </div>
                  <div className="mt-2 relative h-2.5 w-full rounded-full bg-slate-100">
                    <div
                      className="h-full rounded-full bg-indigo-500"
                      style={{ width: `${curPct}%` }}
                    />
                    <div
                      className="absolute top-0 h-2.5 w-0.5 bg-emerald-600"
                      style={{ left: `${tgtPct}%` }}
                      title={`Target: ${sec.target}`}
                    />
                  </div>
                  <div className="mt-1 text-[11px] text-slate-500">
                    Gap to next milestone: {sec.gap_to_target} pts · Click to drill down
                  </div>
                </button>
              );
            })}
          </div>
        </div>

        <div className="space-y-5">
          {/* Error Tag Attribution */}
          <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
            <h2 className="text-sm font-bold uppercase tracking-wide text-slate-800 flex items-center gap-2 mb-3">
              <AlertTriangle className="h-4 w-4 text-amber-500" />
              Top Error Causes (Click to Drill Down)
            </h2>
            <div className="flex flex-wrap gap-2">
              {error_tags.map((et) => (
                <button
                  key={et.error_type}
                  onClick={() => runDrilldown({ error_type: et.error_type })}
                  className="rounded-full border border-amber-300 bg-amber-50 px-3 py-1.5 text-xs font-semibold text-amber-900 hover:bg-amber-100"
                >
                  {et.error_type} · {et.count}
                </button>
              ))}
            </div>
          </div>

          {/* Pacing vs CET-6 Budget */}
          <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
            <h2 className="text-sm font-bold uppercase tracking-wide text-slate-800 flex items-center gap-2 mb-3">
              <Clock className="h-4 w-4 text-indigo-600" />
              Pacing vs CET-6 Budget
            </h2>
            <div className="space-y-2.5">
              {pacing.map((p) => (
                <div
                  key={p.section}
                  className="flex items-center justify-between rounded-lg border border-slate-200 px-3 py-2 text-xs"
                >
                  <span className="font-semibold capitalize text-slate-800">{p.section}</span>
                  <span>
                    Actual <strong>{p.actual_sec_per_q}s/Q</strong> vs Budget {p.budget_sec_per_q}s/Q
                  </span>
                  <span
                    className={`rounded-full px-2 py-0.5 font-semibold ${
                      p.status === "on_pace"
                        ? "bg-emerald-100 text-emerald-800"
                        : "bg-rose-100 text-rose-800"
                    }`}
                  >
                    {p.status === "on_pace" ? "On Pace" : "Over Budget"}
                  </span>
                </div>
              ))}
            </div>
          </div>
        </div>
      </div>

      {/* Interactive Drill-Down Drawer */}
      {drillFilter && (
        <div className="rounded-xl border-2 border-indigo-200 bg-indigo-50/40 p-5">
          <div className="flex flex-wrap items-center justify-between gap-2 mb-3">
            <h3 className="text-sm font-bold text-indigo-950">
              Drill-Down Results{" "}
              {drillFilter.section ? `· Section: ${drillFilter.section}` : ""}
              {drillFilter.error_type ? `· Error Tag: ${drillFilter.error_type}` : ""}
            </h3>
            <button
              onClick={() =>
                onDrillToChat(
                  suggestedPrompt || "Drill down on my recent mistakes and give me a 3-min micro-drill.",
                  drillFilter
                )
              }
              className="inline-flex items-center gap-1.5 rounded-lg bg-indigo-600 px-3 py-1.5 text-xs font-semibold text-white hover:bg-indigo-700"
            >
              <MessageSquare className="h-3.5 w-3.5" />
              Drill Down in Context Chat
            </button>
          </div>
          {loadingDrill ? (
            <p className="text-xs text-slate-500">Loading missed items...</p>
          ) : drillItems.length === 0 ? (
            <p className="text-xs text-slate-600">No active mistakes for this filter.</p>
          ) : (
            <div className="space-y-2">
              {drillItems.map((m) => (
                <div key={m.id} className="rounded-lg border border-slate-200 bg-white p-3 text-xs">
                  <div className="flex items-center justify-between">
                    <span className="font-bold text-slate-900">
                      Q{m.question_number} ({m.subsection}) · Tag: {m.error_type}
                    </span>
                    <span className="text-rose-600 font-semibold">
                      Your: {m.user_answer} → Correct: {m.correct_answer}
                    </span>
                  </div>
                  <p className="mt-1 text-slate-700">{m.prompt_snippet}</p>
                  <p className="mt-1 text-slate-500">{m.explanation}</p>
                </div>
              ))}
            </div>
          )}
        </div>
      )}
    </div>
  );
}
