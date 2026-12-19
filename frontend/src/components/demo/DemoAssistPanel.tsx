"use client";

import React from "react";
import {
  CheckCircle2,
  Compass,
  ExternalLink,
  HelpCircle,
  Lightbulb,
  Minimize2,
  PlayCircle,
  Sparkles,
  XCircle,
} from "lucide-react";
import { getAreaAssistConfig } from "@/lib/demoContent";
import type { MainTab } from "@/lib/types";

interface Props {
  activeTab: MainTab;
  canMinimize: boolean;
  onMinimize: () => void;
  onOpenFullDemo: () => void;
  onAskChat: (prompt: string) => void;
}

export function DemoAssistPanel({
  activeTab,
  canMinimize,
  onMinimize,
  onOpenFullDemo,
  onAskChat,
}: Props) {
  const { areaLabel, scenario, extraChecklist } = getAreaAssistConfig(activeTab);

  return (
    <aside className="flex h-full flex-col border-l border-slate-200 bg-white">
      {/* Header */}
      <div className="border-b border-slate-200 p-3.5 space-y-2">
        <div className="flex items-center justify-between gap-2">
          <div className="flex items-center gap-2 min-w-0">
            <Compass className="h-4 w-4 shrink-0 text-emerald-600" />
            <span className="truncate text-sm font-bold text-slate-900">Demo &amp; Assist</span>
          </div>
          <div className="flex items-center gap-1 shrink-0">
            {activeTab !== "demo" && (
              <button
                type="button"
                onClick={onOpenFullDemo}
                className="inline-flex items-center gap-1 rounded-md border border-slate-200 bg-slate-50 px-2 py-1 text-[11px] font-medium text-slate-600 hover:bg-slate-100 hover:text-slate-900"
                title="Open full Demo & Guide hub"
              >
                Full Hub <ExternalLink className="h-3 w-3" />
              </button>
            )}
            <button
              type="button"
              onClick={onMinimize}
              disabled={!canMinimize}
              className="rounded-md p-1.5 text-slate-400 hover:bg-slate-100 hover:text-slate-700 disabled:cursor-not-allowed disabled:opacity-40"
              title={canMinimize ? "Minimize Demo & Assist panel" : "Keep at least one panel open"}
              aria-label="Minimize Demo & Assist panel"
            >
              <Minimize2 className="h-3.5 w-3.5" />
            </button>
          </div>
        </div>
        <div className="flex flex-wrap items-center gap-1.5 text-[11px]">
          <span className="rounded-full border border-emerald-200 bg-emerald-50 px-2 py-0.5 font-medium text-emerald-700">
            Area: {areaLabel}
          </span>
          <span className="rounded-full border border-slate-200 bg-slate-50 px-2 py-0.5 text-slate-600">
            {scenario.code} · {scenario.duration}
          </span>
        </div>
      </div>

      {/* Scrollable Body */}
      <div className="flex-1 overflow-y-auto p-3.5 space-y-4 select-text">
        {/* Contextual Demo Video */}
        <section className="space-y-2">
          <div className="flex items-center gap-1.5 text-xs font-bold text-slate-800">
            <PlayCircle className="h-3.5 w-3.5 text-indigo-600" />
            <span>{scenario.title}</span>
          </div>
          <div className="overflow-hidden rounded-lg border border-slate-200 bg-slate-950 shadow-sm">
            <video
              key={scenario.videoUrl}
              src={scenario.videoUrl}
              controls
              preload="metadata"
              playsInline
              className="aspect-video w-full"
            />
          </div>
          <p className="text-xs leading-relaxed text-slate-600">{scenario.summary}</p>
        </section>

        {/* Best Practices */}
        <section className="space-y-2">
          <div className="flex items-center gap-1.5 text-xs font-bold text-slate-800">
            <CheckCircle2 className="h-3.5 w-3.5 text-emerald-600" />
            <span>Best Practices</span>
          </div>
          <div className="space-y-2">
            {scenario.bestPractices.map((item, idx) => (
              <div
                key={idx}
                className="rounded-lg border border-slate-200 bg-slate-50/70 p-2.5 text-xs space-y-1.5"
              >
                <div className="flex items-start gap-1.5 text-slate-800">
                  <CheckCircle2 className="mt-0.5 h-3.5 w-3.5 shrink-0 text-emerald-600" />
                  <span>{item.doText}</span>
                </div>
                <div className="flex items-start gap-1.5 text-slate-500">
                  <XCircle className="mt-0.5 h-3.5 w-3.5 shrink-0 text-rose-500" />
                  <span>{item.avoidText}</span>
                </div>
              </div>
            ))}
            {extraChecklist?.map((tip, idx) => (
              <div
                key={`extra-${idx}`}
                className="flex items-start gap-1.5 rounded-lg border border-emerald-100 bg-emerald-50/50 p-2.5 text-xs text-emerald-900"
              >
                <CheckCircle2 className="mt-0.5 h-3.5 w-3.5 shrink-0 text-emerald-600" />
                <span>{tip}</span>
              </div>
            ))}
          </div>
        </section>

        {/* Quick Tips */}
        <section className="space-y-2">
          <div className="flex items-center gap-1.5 text-xs font-bold text-slate-800">
            <Lightbulb className="h-3.5 w-3.5 text-amber-500" />
            <span>Quick Tips</span>
          </div>
          <ul className="space-y-1.5 text-xs text-slate-600">
            {scenario.quickTips.map((tip, idx) => (
              <li
                key={idx}
                className="rounded-md border border-amber-100 bg-amber-50/50 px-2.5 py-2 leading-relaxed"
              >
                {tip}
              </li>
            ))}
          </ul>
        </section>

        {/* Guided Assistance (Extensible) */}
        <section className="space-y-2 rounded-lg border border-indigo-100 bg-indigo-50/50 p-3">
          <div className="flex items-center gap-1.5 text-xs font-bold text-indigo-900">
            <HelpCircle className="h-3.5 w-3.5 text-indigo-600" />
            <span>Ask AI Coach for Assistance</span>
          </div>
          <p className="text-[11px] text-indigo-800/80">
            Click a starter prompt below to open AI Coach with context from this area.
          </p>
          <div className="space-y-1.5">
            {scenario.coachPrompts.map((prompt, idx) => (
              <button
                key={idx}
                type="button"
                onClick={() => onAskChat(prompt)}
                className="flex w-full items-start gap-1.5 rounded-md border border-indigo-200 bg-white px-2.5 py-2 text-left text-xs font-medium text-indigo-700 hover:bg-indigo-50 transition-colors"
              >
                <Sparkles className="mt-0.5 h-3.5 w-3.5 shrink-0 text-indigo-500" />
                <span>{prompt}</span>
              </button>
            ))}
          </div>
        </section>
      </div>
    </aside>
  );
}
