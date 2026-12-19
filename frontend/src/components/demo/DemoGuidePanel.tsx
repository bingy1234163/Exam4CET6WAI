"use client";

import React, { useState } from "react";
import {
  ArrowRight,
  CheckCircle2,
  Compass,
  ExternalLink,
  GitBranch,
  Lightbulb,
  PlayCircle,
  Sparkles,
  XCircle,
} from "lucide-react";
import { DEMO_SCENARIOS, WORKSPACE_QUICK_TIPS } from "@/lib/demoContent";
import type { MainTab } from "@/lib/types";

type DemoSubTab = "scenarios" | "flowchart" | "tips";

interface Props {
  onNavigate: (tab: MainTab, subsection?: string) => void;
  onAskChat: (prompt: string) => void;
}

export function DemoGuidePanel({ onNavigate, onAskChat }: Props) {
  const [subTab, setSubTab] = useState<DemoSubTab>("scenarios");
  const [selectedId, setSelectedId] = useState(DEMO_SCENARIOS[0].id);

  const activeScenario =
    DEMO_SCENARIOS.find((s) => s.id === selectedId) ?? DEMO_SCENARIOS[0];

  return (
    <div className="space-y-6 select-text">
      {/* Header */}
      <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
        <div className="flex flex-wrap items-start justify-between gap-4">
          <div>
            <div className="flex items-center gap-2 text-xs font-semibold uppercase tracking-wide text-emerald-600">
              <Compass className="h-4 w-4" />
              <span>Demo, Best Practices &amp; Assistance Hub</span>
            </div>
            <h1 className="mt-1 text-xl font-bold text-slate-900">
              How to Get the Most Out of Exam4CET6WAI
            </h1>
            <p className="mt-1 text-sm text-slate-600">
              Watch the 4 short scenario walkthroughs, explore the PDCA + ROI loop, or open the
              contextual <strong>Demo &amp; Assist</strong> side panel inside any practice tab.
            </p>
          </div>
          <div className="flex flex-wrap gap-1.5 rounded-lg border border-slate-200 bg-slate-50 p-1">
            <button
              type="button"
              onClick={() => setSubTab("scenarios")}
              className={`inline-flex items-center gap-1.5 rounded-md px-3 py-1.5 text-xs font-semibold transition-colors ${
                subTab === "scenarios"
                  ? "bg-indigo-600 text-white shadow-sm"
                  : "text-slate-600 hover:bg-slate-200/70"
              }`}
            >
              <PlayCircle className="h-3.5 w-3.5" />
              Scenarios &amp; Best Practices
            </button>
            <button
              type="button"
              onClick={() => setSubTab("flowchart")}
              className={`inline-flex items-center gap-1.5 rounded-md px-3 py-1.5 text-xs font-semibold transition-colors ${
                subTab === "flowchart"
                  ? "bg-indigo-600 text-white shadow-sm"
                  : "text-slate-600 hover:bg-slate-200/70"
              }`}
            >
              <GitBranch className="h-3.5 w-3.5" />
              PDCA Flow Chart
            </button>
            <button
              type="button"
              onClick={() => setSubTab("tips")}
              className={`inline-flex items-center gap-1.5 rounded-md px-3 py-1.5 text-xs font-semibold transition-colors ${
                subTab === "tips"
                  ? "bg-indigo-600 text-white shadow-sm"
                  : "text-slate-600 hover:bg-slate-200/70"
              }`}
            >
              <Lightbulb className="h-3.5 w-3.5" />
              Quick Tips &amp; Assistance
            </button>
          </div>
        </div>
      </div>

      {/* Sub-Tab 1: Scenarios & Best Practices */}
      {subTab === "scenarios" && (
        <div className="space-y-4">
          {/* Scenario Selector Cards */}
          <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
            {DEMO_SCENARIOS.map((sc) => {
              const selected = sc.id === activeScenario.id;
              return (
                <button
                  key={sc.id}
                  type="button"
                  onClick={() => setSelectedId(sc.id)}
                  className={`rounded-xl border p-3.5 text-left transition-all ${
                    selected
                      ? "border-indigo-500 bg-indigo-50/70 shadow-sm ring-1 ring-indigo-500"
                      : "border-slate-200 bg-white hover:border-indigo-300 hover:bg-slate-50"
                  }`}
                >
                  <div className="flex items-center justify-between text-xs font-bold">
                    <span className={selected ? "text-indigo-700" : "text-slate-500"}>
                      {sc.code} · {sc.targetLabel}
                    </span>
                    <span className="rounded-full bg-slate-100 px-2 py-0.5 text-[11px] font-semibold text-slate-600">
                      {sc.duration}
                    </span>
                  </div>
                  <div className="mt-1.5 text-sm font-bold text-slate-900">{sc.title}</div>
                </button>
              );
            })}
          </div>

          {/* Active Scenario Player + Best Practice Guide */}
          <div className="grid gap-5 lg:grid-cols-5">
            <div className="lg:col-span-3 rounded-xl border border-slate-200 bg-white p-4 shadow-sm space-y-3">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div>
                  <span className="text-xs font-bold uppercase tracking-wide text-indigo-600">
                    {activeScenario.code} · {activeScenario.duration}
                  </span>
                  <h2 className="text-base font-bold text-slate-900">{activeScenario.title}</h2>
                </div>
                <button
                  type="button"
                  onClick={() => onNavigate(activeScenario.targetTab)}
                  className="inline-flex items-center gap-1.5 rounded-lg bg-indigo-600 px-3 py-1.5 text-xs font-semibold text-white hover:bg-indigo-700"
                >
                  Try This Now ({activeScenario.targetLabel})
                  <ArrowRight className="h-3.5 w-3.5" />
                </button>
              </div>
              <div className="overflow-hidden rounded-lg border border-slate-200 bg-slate-950">
                <video
                  key={activeScenario.videoUrl}
                  src={activeScenario.videoUrl}
                  controls
                  preload="metadata"
                  playsInline
                  className="aspect-video w-full"
                />
              </div>
              <p className="text-xs leading-relaxed text-slate-600">{activeScenario.summary}</p>
            </div>

            <div className="lg:col-span-2 rounded-xl border border-slate-200 bg-white p-4 shadow-sm space-y-4">
              <div className="space-y-2.5">
                <h3 className="flex items-center gap-1.5 text-sm font-bold text-slate-900">
                  <CheckCircle2 className="h-4 w-4 text-emerald-600" />
                  Best Practices for {activeScenario.targetLabel}
                </h3>
                {activeScenario.bestPractices.map((bp, idx) => (
                  <div
                    key={idx}
                    className="rounded-lg border border-slate-200 bg-slate-50/70 p-3 text-xs space-y-1.5"
                  >
                    <div className="flex items-start gap-2 text-slate-800">
                      <CheckCircle2 className="mt-0.5 h-3.5 w-3.5 shrink-0 text-emerald-600" />
                      <span>{bp.doText}</span>
                    </div>
                    <div className="flex items-start gap-2 text-slate-500">
                      <XCircle className="mt-0.5 h-3.5 w-3.5 shrink-0 text-rose-500" />
                      <span>{bp.avoidText}</span>
                    </div>
                  </div>
                ))}
              </div>

              <div className="space-y-2">
                <h4 className="text-xs font-bold uppercase tracking-wide text-slate-500">
                  Ask AI Coach
                </h4>
                {activeScenario.coachPrompts.map((prompt, idx) => (
                  <button
                    key={idx}
                    type="button"
                    onClick={() => onAskChat(prompt)}
                    className="flex w-full items-start gap-2 rounded-lg border border-indigo-200 bg-indigo-50/50 px-3 py-2 text-left text-xs font-medium text-indigo-700 hover:bg-indigo-100/70 transition-colors"
                  >
                    <Sparkles className="mt-0.5 h-3.5 w-3.5 shrink-0 text-indigo-600" />
                    <span>{prompt}</span>
                  </button>
                ))}
              </div>
            </div>
          </div>
        </div>
      )}

      {/* Sub-Tab 2: Interactive PDCA Flow Chart */}
      {subTab === "flowchart" && (
        <div className="rounded-xl border border-slate-200 bg-white p-4 shadow-sm space-y-3">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div>
              <h2 className="text-base font-bold text-slate-900">
                Interactive PDCA &amp; Context-Aware Coach Flow Chart
              </h2>
              <p className="text-xs text-slate-600">
                Filter by scenario (S1–S4), zoom/pan, or click any node to inspect how the loop
                connects practice, AI audio coaching, and ROI planning.
              </p>
            </div>
            <a
              href="/demo/pdca-flowchart.html"
              target="_blank"
              rel="noreferrer"
              className="inline-flex items-center gap-1.5 rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-xs font-semibold text-slate-700 hover:bg-slate-50"
            >
              Open Fullscreen <ExternalLink className="h-3.5 w-3.5" />
            </a>
          </div>
          <div className="overflow-hidden rounded-lg border border-slate-200 bg-slate-50">
            <iframe
              src="/demo/pdca-flowchart.html"
              title="Exam4CET6WAI PDCA Flow Chart"
              className="h-[680px] w-full border-0"
            />
          </div>
        </div>
      )}

      {/* Sub-Tab 3: Quick Tips & Assistance */}
      {subTab === "tips" && (
        <div className="space-y-4">
          <div className="grid gap-4 md:grid-cols-2">
            {WORKSPACE_QUICK_TIPS.map((tip, idx) => (
              <div
                key={idx}
                className="rounded-xl border border-slate-200 bg-white p-4 shadow-sm space-y-1.5"
              >
                <div className="flex items-center gap-2 text-sm font-bold text-slate-900">
                  <Lightbulb className="h-4 w-4 text-amber-500" />
                  <span>{tip.title}</span>
                </div>
                <p className="text-xs leading-relaxed text-slate-600">{tip.detail}</p>
              </div>
            ))}
          </div>

          <div className="rounded-xl border border-indigo-200 bg-indigo-50/60 p-5 space-y-3">
            <div className="flex items-center gap-2 text-sm font-bold text-indigo-950">
              <Sparkles className="h-4 w-4 text-indigo-600" />
              <span>Interactive Study Assistance</span>
            </div>
            <p className="text-xs text-indigo-900/80">
              Not sure where to begin? Ask the AI Coach directly — it already knows your target
              score, exam date, and weak subsections.
            </p>
            <div className="flex flex-wrap gap-2">
              {[
                "Give me a 5-minute onboarding tour based on my current score",
                "How should I use Review Audio in Chat to improve Listening?",
                "How do I build a daily CET-6 routine with 30 minutes on weekdays?",
              ].map((prompt, idx) => (
                <button
                  key={idx}
                  type="button"
                  onClick={() => onAskChat(prompt)}
                  className="inline-flex items-center gap-1.5 rounded-lg border border-indigo-200 bg-white px-3 py-2 text-xs font-semibold text-indigo-700 hover:bg-indigo-100/70"
                >
                  <Sparkles className="h-3.5 w-3.5" />
                  {prompt}
                </button>
              ))}
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
