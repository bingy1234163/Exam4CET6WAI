"use client";

import React, { useEffect, useState } from "react";
import {
  ArrowRight,
  Calendar,
  CheckCircle2,
  Circle,
  Compass,
  PlayCircle,
  RefreshCw,
  Sparkles,
  Target,
  TrendingUp,
  X,
} from "lucide-react";
import type { MainTab, PdcaRoiResponse, StudyPlan, UserProfile } from "@/lib/types";

interface Props {
  profile: UserProfile;
  roi: PdcaRoiResponse;
  plan: StudyPlan;
  onNavigate: (tab: MainTab, subsection?: string) => void;
  onToggleTask: (taskId: string, completed: boolean) => void;
  onUpdateGoal: (targetScore: number, examDate: string) => Promise<void>;
  onAskChat: (prompt: string) => void;
  onOpenDemoAssist: () => void;
}

const DEMO_BANNER_DISMISSED_KEY = "exam4cet6wai_demo_banner_dismissed_v1";

export function DashboardPanel({
  profile,
  roi,
  plan,
  onNavigate,
  onToggleTask,
  onUpdateGoal,
  onAskChat,
  onOpenDemoAssist,
}: Props) {
  const [editingGoal, setEditingGoal] = useState(false);
  const [targetScore, setTargetScore] = useState(profile.target_score);
  const [examDate, setExamDate] = useState(profile.exam_date);
  const [saving, setSaving] = useState(false);
  const [showDemoBanner, setShowDemoBanner] = useState(true);

  useEffect(() => {
    try {
      if (window.localStorage.getItem(DEMO_BANNER_DISMISSED_KEY) === "1") {
        setShowDemoBanner(false);
      }
    } catch {
      // Ignore storage errors
    }
  }, []);

  const dismissDemoBanner = () => {
    setShowDemoBanner(false);
    try {
      window.localStorage.setItem(DEMO_BANNER_DISMISSED_KEY, "1");
    } catch {
      // Ignore storage errors
    }
  };

  const handleSaveGoal = async () => {
    setSaving(true);
    try {
      await onUpdateGoal(targetScore, examDate);
      setEditingGoal(false);
    } finally {
      setSaving(false);
    }
  };

  const handlePdcaStepClick = (stage: string) => {
    const s = stage.toUpperCase();
    if (s === "PLAN") {
      document.getElementById("daily-study-plan")?.scrollIntoView({ behavior: "smooth", block: "start" });
    } else if (s === "DO") {
      const top = roi.roi_rankings?.[0];
      if (top) onNavigate(top.tab as MainTab, top.subsection);
      else onNavigate("mock");
    } else if (s === "CHECK") {
      onNavigate("analytics");
    } else {
      onNavigate("vocab");
    }
  };

  const pdcaActionLabel = (stage: string) => {
    const s = stage.toUpperCase();
    if (s === "PLAN") return "View Daily Plan →";
    if (s === "DO") return `Start ${roi.roi_rankings?.[0]?.label || "Top Drill"} →`;
    if (s === "CHECK") return "Open Score Analytics →";
    return "Open Mistakes & SRS →";
  };

  return (
    <div className="space-y-6">
      {/* Dismissible First-Visit Demo & Best Practices Banner */}
      {showDemoBanner && (
        <div className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-emerald-200 bg-emerald-50/70 px-4 py-3 text-xs text-emerald-950">
          <div className="flex items-center gap-2.5">
            <Compass className="h-4 w-4 shrink-0 text-emerald-600" />
            <span>
              <strong>New here?</strong> Watch the 2-min scenario demos &amp; best practices before
              practicing — or open <strong>Demo &amp; Assist</strong> inside any tab.
            </span>
          </div>
          <div className="flex items-center gap-2">
            <button
              type="button"
              onClick={onOpenDemoAssist}
              className="inline-flex items-center gap-1 rounded-lg bg-emerald-600 px-3 py-1.5 font-semibold text-white hover:bg-emerald-700"
            >
              <PlayCircle className="h-3.5 w-3.5" />
              Open Demo &amp; Assist
            </button>
            <button
              type="button"
              onClick={() => onNavigate("demo")}
              className="rounded-lg border border-emerald-300 bg-white px-2.5 py-1.5 font-semibold text-emerald-800 hover:bg-emerald-100/60"
            >
              Full Demo Hub
            </button>
            <button
              type="button"
              onClick={dismissDemoBanner}
              className="rounded-md p-1 text-emerald-700/70 hover:bg-emerald-100 hover:text-emerald-900"
              aria-label="Dismiss demo banner"
              title="Dismiss"
            >
              <X className="h-3.5 w-3.5" />
            </button>
          </div>
        </div>
      )}

      {/* Congratulations Banner when Final Target is Already Achieved */}
      {(roi.milestone.goal_reached || roi.milestone.current_score >= profile.target_score) && (
        <div className="rounded-xl border border-emerald-300 bg-emerald-50 p-4 shadow-sm flex flex-wrap items-center justify-between gap-3">
          <div>
            <h2 className="text-sm font-bold text-emerald-950">
              Congratulations! You achieved your Final Target of {profile.target_score} (Latest Score: {roi.milestone.current_score})!
            </h2>
            <p className="text-xs text-emerald-800 mt-0.5">
              Update your Final Goal to {roi.milestone.next_level_target} to unlock the next CET-6 study plan tier.
            </p>
          </div>
          <div className="flex items-center gap-2">
            <button
              type="button"
              disabled={saving}
              onClick={async () => {
                setSaving(true);
                try {
                  await onUpdateGoal(roi.milestone.next_level_target, examDate);
                  setTargetScore(roi.milestone.next_level_target);
                } finally {
                  setSaving(false);
                }
              }}
              className="rounded-lg bg-emerald-600 px-3.5 py-1.5 text-xs font-semibold text-white hover:bg-emerald-700 disabled:opacity-50"
            >
              {saving ? "Updating..." : `Update Final Target to ${roi.milestone.next_level_target}`}
            </button>
            <button
              type="button"
              onClick={() => setEditingGoal(true)}
              className="rounded-lg border border-emerald-300 bg-white px-3 py-1.5 text-xs font-semibold text-emerald-800 hover:bg-emerald-100"
            >
              Custom Goal
            </button>
          </div>
        </div>
      )}

      {/* Top Goal & Milestone Header */}
      <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
        <div className="flex flex-wrap items-start justify-between gap-4">
          <div>
            <div className="flex items-center gap-2 text-xs font-semibold uppercase tracking-wide text-indigo-600">
              <Target className="h-4 w-4" />
              <span>Iter 1 · Pass-Focused Crammer (V1)</span>
            </div>
            <h1 className="mt-1 text-xl font-bold text-slate-900">
              Next Level Target: {roi.milestone.current_score} → {roi.milestone.next_level_target}
              <span className="ml-2 text-sm font-medium text-slate-500">
                {roi.milestone.current_score >= profile.target_score
                  ? `(Goal ${profile.target_score} Reached · Stretch Target)`
                  : `(Final Goal: ${profile.target_score})`}
              </span>
            </h1>
            <p className="mt-1 text-sm text-slate-600">
              {plan.days_remaining} days to exam ({plan.exam_date}) ·{" "}
              <span className="font-medium text-indigo-700">{plan.phase} Phase</span> ·{" "}
              {roi.milestone.score_gap} pts to next milestone
            </p>
          </div>
          <button
            onClick={() => setEditingGoal((v) => !v)}
            className="rounded-lg border border-slate-300 px-3 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-50"
          >
            {editingGoal ? "Cancel" : "Edit Goal / Date"}
          </button>
        </div>

        {/* Milestone Progress Bar */}
        <div className="mt-4">
          <div className="flex justify-between text-xs text-slate-500 mb-1">
            <span>Estimated: {roi.milestone.current_score}</span>
            <span>{roi.milestone.progress_pct}% to {roi.milestone.next_level_target}</span>
          </div>
          <div className="h-2.5 w-full rounded-full bg-slate-100 overflow-hidden">
            <div
              className="h-full rounded-full bg-indigo-600 transition-all"
              style={{ width: `${Math.max(6, roi.milestone.progress_pct)}%` }}
            />
          </div>
        </div>

        {editingGoal && (
          <div className="mt-4 flex flex-wrap items-end gap-3 rounded-lg bg-slate-50 p-3 border border-slate-200">
            <div>
              <label className="block text-xs font-medium text-slate-600">Target Score</label>
              <select
                value={targetScore}
                onChange={(e) => setTargetScore(Number(e.target.value))}
                className="mt-1 rounded-md border border-slate-300 bg-white px-2.5 py-1.5 text-sm"
              >
                <option value={425}>425 (Pass)</option>
                <option value={460}>460 (Solid Pass)</option>
                <option value={500}>500 (High Score)</option>
                <option value={550}>550+ (Top Band)</option>
              </select>
            </div>
            <div>
              <label className="block text-xs font-medium text-slate-600">Target Exam Date</label>
              <input
                type="date"
                value={examDate}
                onChange={(e) => setExamDate(e.target.value)}
                className="mt-1 rounded-md border border-slate-300 bg-white px-2.5 py-1.5 text-sm"
              />
            </div>
            <button
              disabled={saving}
              onClick={handleSaveGoal}
              className="rounded-md bg-indigo-600 px-4 py-1.5 text-sm font-medium text-white hover:bg-indigo-700 disabled:opacity-50"
            >
              {saving ? "Updating..." : "Save & Recalculate Plan"}
            </button>
          </div>
        )}
      </div>

      {/* Closed-Loop PDCA Stepper */}
      <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
        <div className="flex items-center justify-between mb-3">
          <h2 className="text-sm font-bold uppercase tracking-wide text-slate-800 flex items-center gap-2">
            <RefreshCw className="h-4 w-4 text-indigo-600" />
            Closed-Loop PDCA Engine
          </h2>
          <span className="rounded-full bg-indigo-50 px-2.5 py-0.5 text-xs font-semibold text-indigo-700">
            Current Stage: {roi.pdca_stage}
          </span>
        </div>
        <div className="grid grid-cols-1 sm:grid-cols-4 gap-3">
          {roi.pdca_steps.map((step, i) => (
            <button
              key={step.stage}
              type="button"
              onClick={() => handlePdcaStepClick(step.stage)}
              className={`flex flex-col justify-between text-left rounded-lg border p-3 transition hover:border-indigo-500 hover:shadow-sm cursor-pointer ${
                step.active
                  ? "border-indigo-500 bg-indigo-50/70"
                  : "border-slate-200 bg-slate-50/50 hover:bg-indigo-50/30"
              }`}
            >
              <div>
                <div className="flex items-center justify-between">
                  <span className="text-xs font-bold text-indigo-700">
                    {i + 1}. {step.title}
                  </span>
                  {step.active && (
                    <span className="h-2 w-2 rounded-full bg-indigo-600" />
                  )}
                </div>
                <p className="mt-1 text-xs text-slate-600 leading-relaxed">{step.summary}</p>
              </div>
              <span className="mt-2 inline-flex items-center text-[11px] font-semibold text-indigo-600">
                {pdcaActionLabel(step.stage)}
              </span>
            </button>
          ))}
        </div>
      </div>

      {/* ROI Recommendation Engine: Next Focus + Selected Materials */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-5">
        <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
          <div className="flex items-center justify-between">
            <h2 className="text-sm font-bold uppercase tracking-wide text-slate-800 flex items-center gap-2">
              <TrendingUp className="h-4 w-4 text-emerald-600" />
              ROI Next Focus Ranking
            </h2>
            <button
              onClick={() => onAskChat("Explain my highest ROI focus area and next level target")}
              className="text-xs font-medium text-indigo-600 hover:underline flex items-center gap-1"
            >
              <Sparkles className="h-3.5 w-3.5" /> Ask Chat
            </button>
          </div>
          <div className="mt-3 space-y-2.5">
            {roi.roi_rankings.slice(0, 4).map((item, idx) => (
              <div
                key={item.key}
                className={`rounded-lg border p-3 flex items-center justify-between gap-2 ${
                  idx === 0 ? "border-emerald-300 bg-emerald-50/60" : "border-slate-200"
                }`}
              >
                <div>
                  <div className="flex items-center gap-2">
                    <span className="text-xs font-bold text-slate-900">
                      #{idx + 1} {item.label}
                    </span>
                    <span className="rounded bg-emerald-100 px-1.5 py-0.5 text-[11px] font-semibold text-emerald-800">
                      +{item.expected_gain_pts} pts
                    </span>
                  </div>
                  <p className="mt-0.5 text-xs text-slate-600">{item.rationale}</p>
                </div>
                <button
                  onClick={() => onNavigate(item.tab, item.subsection)}
                  className="shrink-0 rounded-md bg-slate-900 px-2.5 py-1 text-xs font-medium text-white hover:bg-slate-800"
                >
                  Practice
                </button>
              </div>
            ))}
          </div>
        </div>

        {/* Selected Materials for Next Level Target */}
        <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
          <h2 className="text-sm font-bold uppercase tracking-wide text-slate-800">
            Selected Material for {roi.milestone.next_level_target}+ Target
          </h2>
          <p className="mt-1 text-xs text-slate-500">
            Auto-curated drills calibrated to your highest-ROI weak tags.
          </p>
          <div className="mt-3 space-y-2.5">
            {roi.selected_materials.map((mat) => (
              <div
                key={mat.material_id}
                className="rounded-lg border border-slate-200 p-3 hover:border-indigo-300 transition-colors"
              >
                <div className="flex items-start justify-between gap-2">
                  <div>
                    <div className="text-sm font-semibold text-slate-900">{mat.title}</div>
                    <div className="mt-0.5 text-xs text-slate-600">{mat.reason}</div>
                    <div className="mt-1.5 flex items-center gap-2 text-[11px] text-slate-500">
                      <span className="rounded bg-slate-100 px-1.5 py-0.5">Target {mat.target_level}</span>
                      <span>~{mat.estimated_minutes} min</span>
                    </div>
                  </div>
                  <button
                    onClick={() => onNavigate(mat.tab, mat.subsection)}
                    className="shrink-0 inline-flex items-center gap-1 rounded-lg bg-indigo-600 px-3 py-1.5 text-xs font-medium text-white hover:bg-indigo-700"
                  >
                    Start <ArrowRight className="h-3.5 w-3.5" />
                  </button>
                </div>
              </div>
            ))}
          </div>
        </div>
      </div>

      {/* Daily Plan + Target-Date Roadmap */}
      <div id="daily-study-plan" className="grid grid-cols-1 lg:grid-cols-3 gap-5 scroll-mt-4">
        <div className="lg:col-span-2 rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
          <div className="flex items-center justify-between mb-3">
            <h2 className="text-sm font-bold uppercase tracking-wide text-slate-800 flex items-center gap-2">
              <Calendar className="h-4 w-4 text-indigo-600" />
              Today&apos;s Daily Plan ({plan.completed_count}/{plan.total_tasks} done)
            </h2>
            <span className="text-xs text-slate-500">
              Budget: ~{plan.avg_daily_minutes} min/day
            </span>
          </div>
          <div className="space-y-2">
            {plan.tasks.map((task) => (
              <div
                key={task.id}
                className={`flex items-center justify-between gap-3 rounded-lg border p-3 ${
                  task.completed ? "border-emerald-200 bg-emerald-50/40" : "border-slate-200"
                }`}
              >
                <div className="flex items-start gap-3">
                  <button
                    onClick={() => onToggleTask(task.id, !task.completed)}
                    className="mt-0.5 text-indigo-600 hover:text-indigo-800"
                    aria-label={`Toggle ${task.title}`}
                  >
                    {task.completed ? (
                      <CheckCircle2 className="h-5 w-5 text-emerald-600" />
                    ) : (
                      <Circle className="h-5 w-5 text-slate-400" />
                    )}
                  </button>
                  <div>
                    <div
                      className={`text-sm font-semibold ${
                        task.completed ? "line-through text-slate-400" : "text-slate-900"
                      }`}
                    >
                      {task.title}
                    </div>
                    <div className="text-xs text-slate-500">
                      [{task.pdca_stage}] {task.reason} · {task.estimated_minutes} min
                    </div>
                  </div>
                </div>
                <button
                  onClick={() => onNavigate(task.section, task.subsection)}
                  className="shrink-0 rounded-md border border-slate-300 px-2.5 py-1 text-xs font-medium text-slate-700 hover:bg-slate-50"
                >
                  Open
                </button>
              </div>
            ))}
          </div>
        </div>

        {/* Plan to Target Date Roadmap */}
        <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
          <h2 className="text-sm font-bold uppercase tracking-wide text-slate-800 mb-3">
            Plan to Target Date
          </h2>
          <div className="space-y-3">
            {plan.roadmap.map((r) => (
              <div
                key={r.phase}
                className={`rounded-lg border p-3 ${
                  r.active ? "border-indigo-400 bg-indigo-50/60" : "border-slate-200"
                }`}
              >
                <div className="flex items-center justify-between">
                  <span className="text-xs font-bold text-slate-900">{r.phase}</span>
                  <span className="text-[11px] font-medium text-indigo-700">
                    Target {r.target_score}
                  </span>
                </div>
                <div className="text-[11px] text-slate-500 mt-0.5">{r.window}</div>
                <p className="text-xs text-slate-600 mt-1">{r.focus}</p>
              </div>
            ))}
          </div>
        </div>
      </div>
    </div>
  );
}
