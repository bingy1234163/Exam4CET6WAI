"use client";

import React, { useState } from "react";
import {
  ArrowRight,
  BarChart3,
  BookOpen,
  CheckCircle2,
  Lightbulb,
  Loader2,
  Sparkles,
  Target,
  TrendingUp,
  X,
} from "lucide-react";
import { api } from "@/lib/api";
import type { MainTab, MistakeItem, MockExamReport } from "@/lib/types";

interface Props {
  report: MockExamReport;
  onNavigate: (tab: MainTab, subsection?: string) => void;
  onAskChat: (prompt: string) => void;
  onRetake: () => void;
}

export function WholeExamFeedbackReport({
  report,
  onNavigate,
  onAskChat,
  onRetake,
}: Props) {
  const { analysis, priority, suggested_materials, methodologies, target } = report;
  const minsUsed = Math.max(1, Math.round(report.duration_sec / 60));

  const [selectedSection, setSelectedSection] = useState<string | null>(null);
  const [sectionMistakes, setSectionMistakes] = useState<MistakeItem[]>([]);
  const [loadingSection, setLoadingSection] = useState(false);

  const sectionToTab = (sec: string): { tab: MainTab; sub?: string } => {
    if (sec === "listening") return { tab: "listening", sub: "lectures" };
    if (sec === "reading") return { tab: "reading", sub: "reading_c_careful" };
    if (sec === "translation") return { tab: "writing", sub: "translation" };
    return { tab: "writing", sub: "writing" };
  };

  const handleSelectSection = async (sec: string) => {
    if (selectedSection === sec) {
      setSelectedSection(null);
      return;
    }
    setSelectedSection(sec);
    if (sec === "listening" || sec === "reading") {
      setLoadingSection(true);
      try {
        const res = await api.getDrilldown({ section: sec });
        setSectionMistakes(res.mistakes || []);
      } catch {
        setSectionMistakes([]);
      } finally {
        setLoadingSection(false);
      }
    } else {
      setSectionMistakes([]);
    }
  };

  const activeSecMeta = selectedSection
    ? analysis.section_breakdown.find((s) => s.section === selectedSection) || null
    : null;
  const activeSecSubs = selectedSection
    ? analysis.subsection_breakdown.filter((sub) =>
        selectedSection === "writing"
          ? sub.key === "writing"
          : selectedSection === "translation"
          ? sub.key === "translation"
          : sub.tab === selectedSection
      )
    : [];
  const activeRubric =
    selectedSection === "writing"
      ? analysis.writing_rubric
      : selectedSection === "translation"
      ? analysis.translation_rubric
      : undefined;

  return (
    <div className="space-y-6 select-text">
      {/* Banner Header */}
      <div className="rounded-xl border border-indigo-200 bg-gradient-to-r from-indigo-600 to-indigo-700 p-5 text-white shadow-sm">
        <div className="flex flex-wrap items-start justify-between gap-4">
          <div>
            <div className="text-xs font-semibold uppercase tracking-wide text-indigo-200">
              Whole-Exam PDCA Feedback Report · {report.mode === "timed" ? "130-Min Timed" : "Flexible"} Mode · {minsUsed} min
            </div>
            <h2 className="mt-1 text-2xl font-extrabold">
              Simulated Score: {analysis.total_score} / 710
              <span className="ml-2 rounded-full bg-white/15 px-2.5 py-0.5 text-sm font-semibold">
                {analysis.delta_vs_previous >= 0 ? "+" : ""}
                {analysis.delta_vs_previous} vs. prev ({analysis.previous_total})
              </span>
            </h2>
            <p className="mt-1 text-xs text-indigo-100">
              {report.exam_title} · Answered {analysis.answered_mcq}/{analysis.total_mcq} objective
              items · {analysis.missed_logged} mistake{analysis.missed_logged === 1 ? "" : "s"} logged
              to Mistake Book · Study Plan updated automatically.
            </p>
          </div>
          <div className="flex flex-wrap gap-2">
            <button
              type="button"
              onClick={() =>
                onAskChat(
                  `Review my simulated CET-6 mock score (${analysis.total_score}/710, target ${target.milestone.next_level_target}). Top priority is ${priority[0]?.label}. Give me a concrete 7-day improvement plan.`
                )
              }
              className="inline-flex items-center gap-1.5 rounded-lg bg-white px-3.5 py-2 text-xs font-bold text-indigo-700 hover:bg-indigo-50"
            >
              <Sparkles className="h-3.5 w-3.5" />
              Discuss Report with AI Coach
            </button>
            <button
              type="button"
              onClick={onRetake}
              className="rounded-lg border border-white/30 bg-white/10 px-3 py-2 text-xs font-semibold text-white hover:bg-white/20"
            >
              New Simulation
            </button>
          </div>
        </div>
      </div>

      {/* 1. Analysis */}
      <section className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div className="flex items-center gap-2 text-sm font-bold text-slate-900">
            <BarChart3 className="h-4 w-4 text-indigo-600" />
            <span>1. Score &amp; Gap Analysis</span>
          </div>
          <span className="text-xs text-slate-500">
            Click any area score or subsection below to view details &amp; jump to practice
          </span>
        </div>

        <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
          {analysis.section_breakdown.map((sec) => {
            const isActive = selectedSection === sec.section;
            return (
              <button
                key={sec.section}
                type="button"
                onClick={() => void handleSelectSection(sec.section)}
                className={`text-left rounded-lg border p-3 space-y-1.5 transition cursor-pointer ${
                  isActive
                    ? "border-indigo-500 bg-indigo-50/70 ring-2 ring-indigo-300"
                    : "border-slate-200 bg-slate-50/70 hover:border-indigo-400 hover:bg-indigo-50/30"
                }`}
              >
                <div className="flex items-center justify-between text-xs font-bold text-slate-800">
                  <span>{sec.label}</span>
                  <span>
                    {sec.score} / {sec.max_score}
                  </span>
                </div>
                <div className="h-2 w-full rounded-full bg-slate-200 overflow-hidden">
                  <div
                    className="h-full rounded-full bg-indigo-600"
                    style={{ width: `${Math.min(100, Math.max(4, sec.accuracy_pct))}%` }}
                  />
                </div>
                <div className="flex items-center justify-between text-[11px] text-slate-500">
                  <span>Target: {sec.target}</span>
                  <span className={sec.gap_to_target > 0 ? "text-amber-700 font-semibold" : "text-emerald-700 font-semibold"}>
                    {sec.gap_to_target > 0 ? `-${sec.gap_to_target} gap` : "On target"}
                  </span>
                </div>
                <div className="text-[11px] font-semibold text-indigo-600 pt-0.5">
                  {isActive ? "Hide Area Details ↑" : "Inspect Details & Practice →"}
                </div>
              </button>
            );
          })}
        </div>

        {/* Inline Area Detail & Analysis Panel */}
        {selectedSection && activeSecMeta && (
          <div className="rounded-xl border-2 border-indigo-200 bg-indigo-50/40 p-4 space-y-3">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div className="text-xs font-bold text-indigo-950">
                {activeSecMeta.label} Details &amp; Analysis · {activeSecMeta.score} / {activeSecMeta.max_score} ({activeSecMeta.accuracy_pct}%)
              </div>
              <div className="flex flex-wrap items-center gap-2">
                <button
                  type="button"
                  onClick={() => {
                    const dest = sectionToTab(selectedSection);
                    onNavigate(dest.tab, dest.sub);
                  }}
                  className="inline-flex items-center gap-1 rounded-md bg-indigo-600 px-2.5 py-1 text-xs font-semibold text-white hover:bg-indigo-700"
                >
                  Open {activeSecMeta.label} Studio <ArrowRight className="h-3 w-3" />
                </button>
                <button
                  type="button"
                  onClick={() =>
                    onAskChat(
                      `Analyze my simulated ${activeSecMeta.label} score (${activeSecMeta.score}/${activeSecMeta.max_score}, target ${activeSecMeta.target}) and give me a targeted fix plan.`
                    )
                  }
                  className="inline-flex items-center gap-1 rounded-md border border-indigo-300 bg-white px-2.5 py-1 text-xs font-semibold text-indigo-700 hover:bg-indigo-50"
                >
                  <Sparkles className="h-3 w-3" /> Analyze in AI Coach
                </button>
                <button
                  type="button"
                  onClick={() => setSelectedSection(null)}
                  className="rounded-md p-1 text-slate-500 hover:bg-white hover:text-slate-800"
                  aria-label="Close area details"
                >
                  <X className="h-3.5 w-3.5" />
                </button>
              </div>
            </div>

            {activeSecSubs.length > 0 && (
              <div className="flex flex-wrap gap-2">
                {activeSecSubs.map((sub) => (
                  <button
                    key={sub.key}
                    type="button"
                    onClick={() => onNavigate(sub.tab, sub.subsection)}
                    className="inline-flex items-center gap-1.5 rounded-md border border-indigo-200 bg-white px-2.5 py-1 text-xs font-medium text-slate-800 hover:border-indigo-500 hover:text-indigo-700"
                  >
                    <span>{sub.label}:</span>
                    <strong>
                      {sub.correct !== null && sub.total !== null
                        ? `${sub.correct}/${sub.total}`
                        : `${sub.accuracy_pct}%`}
                    </strong>
                    <ArrowRight className="h-3 w-3 text-indigo-500" />
                  </button>
                ))}
              </div>
            )}

            {activeRubric && (
              <div className="rounded-lg border border-slate-200 bg-white p-3 space-y-2 text-xs">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <span className="font-bold text-slate-900">
                    Rubric Band: {activeRubric.band} · {activeRubric.word_count} words
                  </span>
                  <span className="text-slate-500">{activeRubric.band_note}</span>
                </div>
                <p className="text-slate-700">{activeRubric.summary}</p>
                {activeRubric.diffs?.length > 0 && (
                  <div className="space-y-1.5 pt-1">
                    {activeRubric.diffs.map((d, i) => (
                      <div key={i} className="rounded bg-slate-50 border border-slate-100 p-2">
                        <div className="text-rose-700 line-through">{d.original}</div>
                        <div className="text-emerald-700 font-medium">{d.improved}</div>
                        <div className="text-[11px] text-slate-500">{d.reason}</div>
                      </div>
                    ))}
                  </div>
                )}
              </div>
            )}

            {(selectedSection === "listening" || selectedSection === "reading") && (
              <div className="space-y-1.5">
                {loadingSection ? (
                  <div className="flex items-center gap-1.5 text-xs text-slate-600">
                    <Loader2 className="h-3.5 w-3.5 animate-spin text-indigo-600" /> Loading missed questions...
                  </div>
                ) : sectionMistakes.length === 0 ? (
                  <div className="text-xs text-slate-600">
                    No active mistakes recorded for {activeSecMeta.label}.
                  </div>
                ) : (
                  <div className="max-h-48 overflow-y-auto space-y-1.5 pr-1">
                    {sectionMistakes.slice(0, 10).map((m) => (
                      <div key={m.id} className="rounded-lg border border-slate-200 bg-white p-2.5 text-xs">
                        <div className="flex items-center justify-between gap-2">
                          <span className="font-bold text-slate-900">
                            Q{m.question_number} ({m.subsection}) · {m.error_type}
                          </span>
                          <span className="font-semibold text-rose-600">
                            Your: {m.user_answer} → Correct: {m.correct_answer}
                          </span>
                        </div>
                        <p className="mt-0.5 text-slate-700">{m.prompt_snippet}</p>
                      </div>
                    ))}
                  </div>
                )}
              </div>
            )}
          </div>
        )}

        <div className="grid gap-2 sm:grid-cols-2 lg:grid-cols-4">
          {analysis.subsection_breakdown.map((sub) => (
            <button
              key={sub.key}
              type="button"
              onClick={() => onNavigate(sub.tab, sub.subsection)}
              className="flex items-center justify-between rounded-md border border-slate-200 bg-white px-3 py-2 text-xs hover:border-indigo-400 hover:bg-indigo-50/40 transition cursor-pointer"
              title={`Open ${sub.label}`}
            >
              <span className="truncate text-slate-700">{sub.label}</span>
              <span className="ml-2 shrink-0 inline-flex items-center gap-1 font-bold text-slate-900">
                {sub.correct !== null && sub.total !== null
                  ? `${sub.correct}/${sub.total}`
                  : `${sub.accuracy_pct}%`}
                <ArrowRight className="h-3 w-3 text-indigo-500" />
              </span>
            </button>
          ))}
        </div>

        {analysis.error_tags.length > 0 && (
          <div className="flex flex-wrap items-center gap-2 text-xs">
            <span className="font-semibold text-slate-600">Detected error patterns:</span>
            {analysis.error_tags.map((et) => (
              <button
                key={et.error_type}
                type="button"
                onClick={() =>
                  onAskChat(
                    `Explain my recurring "${et.error_type}" errors (${et.count} in this mock) and give me a targeted 3-minute fix.`
                  )
                }
                className="rounded-full border border-rose-200 bg-rose-50 px-2.5 py-0.5 text-[11px] font-semibold text-rose-700 hover:bg-rose-100 cursor-pointer"
              >
                {et.error_type}: {et.count} →
              </button>
            ))}
          </div>
        )}
      </section>

      {/* 2. Priority (ROI) & 5. Next Target */}
      <div className="grid gap-5 lg:grid-cols-5">
        <section className="lg:col-span-3 rounded-xl border border-slate-200 bg-white p-5 shadow-sm space-y-3">
          <div className="flex items-center gap-2 text-sm font-bold text-slate-900">
            <TrendingUp className="h-4 w-4 text-emerald-600" />
            <span>2. Priority Focus Ranking (Highest Score ROI First)</span>
          </div>
          <div className="space-y-2.5">
            {priority.slice(0, 4).map((item, idx) => (
              <div
                key={item.key}
                className="flex flex-wrap items-center justify-between gap-2 rounded-lg border border-slate-200 bg-slate-50/70 p-3 text-xs"
              >
                <div className="min-w-0">
                  <div className="font-bold text-slate-900">
                    #{idx + 1} · {item.label}
                  </div>
                  <div className="text-slate-600">{item.rationale}</div>
                </div>
                <div className="flex items-center gap-2 shrink-0">
                  <span className="rounded-full bg-emerald-100 px-2 py-0.5 font-bold text-emerald-800">
                    +{item.expected_gain_pts} pts
                  </span>
                  <button
                    type="button"
                    onClick={() => onNavigate(item.tab, item.subsection)}
                    className="inline-flex items-center gap-1 rounded-md bg-indigo-600 px-2.5 py-1 font-semibold text-white hover:bg-indigo-700"
                  >
                    Drill <ArrowRight className="h-3 w-3" />
                  </button>
                </div>
              </div>
            ))}
          </div>
        </section>

        <section className="lg:col-span-2 rounded-xl border border-indigo-200 bg-indigo-50/50 p-5 shadow-sm space-y-3">
          <div className="flex items-center gap-2 text-sm font-bold text-indigo-950">
            <Target className="h-4 w-4 text-indigo-600" />
            <span>5. Next Milestone Target</span>
          </div>
          <div className="rounded-lg bg-white border border-indigo-100 p-3.5 space-y-2">
            <div className="text-lg font-extrabold text-indigo-900">
              {target.milestone.current_score} → {target.milestone.next_level_target}
              <span className="ml-1.5 text-xs font-medium text-slate-500">
                (Final: {target.milestone.final_target})
              </span>
            </div>
            <div className="text-xs text-slate-600">
              Recover <strong>+{target.milestone.score_gap} pts</strong> using the per-section
              targets below:
            </div>
            <div className="grid grid-cols-2 gap-2 pt-1 text-xs">
              {Object.entries(target.section_targets).map(([sec, pts]) => (
                <div
                  key={sec}
                  className="flex items-center justify-between rounded-md bg-slate-50 px-2.5 py-1.5 border border-slate-200/70"
                >
                  <span className="capitalize text-slate-600">{sec}</span>
                  <strong className="text-slate-900">{pts}</strong>
                </div>
              ))}
            </div>
          </div>
          <button
            type="button"
            onClick={() => onNavigate("dashboard")}
            className="flex w-full items-center justify-center gap-1.5 rounded-lg bg-indigo-600 px-3 py-2 text-xs font-semibold text-white hover:bg-indigo-700"
          >
            <CheckCircle2 className="h-3.5 w-3.5" />
            View Updated PDCA Study Plan
          </button>
        </section>
      </div>

      {/* 3. Suggested Training Materials */}
      <section className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm space-y-3">
        <div className="flex items-center gap-2 text-sm font-bold text-slate-900">
          <BookOpen className="h-4 w-4 text-indigo-600" />
          <span>3. Suggested Training Materials (Function-Area Drills)</span>
        </div>
        <div className="grid gap-3 md:grid-cols-3">
          {suggested_materials.map((mat) => (
            <div
              key={mat.material_id}
              className="flex flex-col justify-between rounded-lg border border-slate-200 bg-slate-50/70 p-3.5 text-xs space-y-3"
            >
              <div className="space-y-1">
                <div className="flex items-center justify-between text-[11px] font-semibold text-indigo-700">
                  <span>Target: {mat.target_level}</span>
                  <span>~{mat.estimated_minutes} min</span>
                </div>
                <div className="text-sm font-bold text-slate-900">{mat.title}</div>
                <p className="text-slate-600">{mat.reason}</p>
              </div>
              <button
                type="button"
                onClick={() => onNavigate(mat.tab, mat.subsection)}
                className="inline-flex items-center justify-center gap-1 rounded-lg bg-indigo-600 px-3 py-1.5 font-semibold text-white hover:bg-indigo-700"
              >
                Start Drill <ArrowRight className="h-3.5 w-3.5" />
              </button>
            </div>
          ))}
        </div>
      </section>

      {/* 4. Methodology */}
      <section className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm space-y-3">
        <div className="flex items-center gap-2 text-sm font-bold text-slate-900">
          <Lightbulb className="h-4 w-4 text-amber-500" />
          <span>4. Recommended Study &amp; Exam Methodology</span>
        </div>
        <div className="grid gap-4 md:grid-cols-3">
          {methodologies.map((m) => (
            <div
              key={m.key}
              className="rounded-lg border border-amber-200 bg-amber-50/40 p-3.5 text-xs space-y-2"
            >
              <div className="flex items-center justify-between gap-2">
                <span className="font-bold text-amber-950">{m.label}</span>
                <span className="rounded-full bg-amber-100 px-2 py-0.5 text-[11px] font-bold text-amber-800">
                  +{m.expected_gain_pts} pts
                </span>
              </div>
              <div className="font-semibold text-indigo-800">{m.methodology.title}</div>
              <ol className="list-decimal space-y-1 pl-4 text-slate-700">
                {m.methodology.steps?.map((s, idx) => (
                  <li key={idx}>{s}</li>
                ))}
              </ol>
              <div className="rounded-md bg-white border border-amber-200/80 px-2.5 py-1.5 text-[11px] font-medium text-amber-900">
                Exam Rule: {m.methodology.exam_rule}
              </div>
            </div>
          ))}
        </div>
      </section>
    </div>
  );
}
