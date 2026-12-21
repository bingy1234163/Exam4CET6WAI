"use client";

import React, { useEffect, useState } from "react";
import {
  ChevronDown,
  ChevronUp,
  Compass,
  Lightbulb,
  RefreshCw,
  Sparkles,
  Target,
} from "lucide-react";
import { api } from "@/lib/api";
import type { AreaPdcaSummary } from "@/lib/types";

interface Props {
  area: "listening" | "reading" | "writing";
  refreshKey?: number;
  onFocusSubsection?: (subsection: string) => void;
  onAskChat?: (prompt: string) => void;
}

export function AreaPdcaBar({ area, refreshKey = 0, onFocusSubsection, onAskChat }: Props) {
  const [data, setData] = useState<AreaPdcaSummary | null>(null);
  const [expanded, setExpanded] = useState(false);

  useEffect(() => {
    let active = true;
    api
      .getAreaPdca(area)
      .then((res) => {
        if (active) setData(res);
      })
      .catch(() => {});
    return () => {
      active = false;
    };
  }, [area, refreshKey]);

  if (!data) return null;

  const methodology = data.priority_subsection?.methodology;

  const handleAreaPdcaClick = (stage: string) => {
    const s = stage.toUpperCase();
    if (s === "PLAN") {
      onFocusSubsection?.(data.priority_subsection.subsection);
    } else if (s === "DO") {
      onFocusSubsection?.(data.priority_subsection.subsection);
      setExpanded(false);
    } else if (s === "CHECK") {
      onAskChat?.(
        `Check my latest ${data.label} score (${data.current_score}/${data.max_score}, target ${data.target_score}) and pinpoint my top error pattern.`
      );
    } else {
      onAskChat?.(
        `Give me a 3-minute remedial micro-drill for ${data.priority_subsection.label} using "${methodology?.title || "targeted review"}".`
      );
    }
  };

  const stageActionLabel = (stage: string) => {
    const s = stage.toUpperCase();
    if (s === "PLAN") return "Focus Priority →";
    if (s === "DO") return "Start Drill →";
    if (s === "CHECK") return "Review Score in Chat →";
    return "Launch Micro-Drill →";
  };

  return (
    <div className="rounded-xl border border-indigo-200/80 bg-gradient-to-r from-indigo-50/70 via-white to-emerald-50/60 shadow-sm">
      {/* Compact Header Strip */}
      <div className="flex flex-wrap items-center justify-between gap-2 px-4 py-2.5">
        <div className="flex flex-wrap items-center gap-2 text-xs">
          <span className="inline-flex items-center gap-1 rounded-md bg-indigo-600 px-2 py-0.5 text-[11px] font-bold text-white">
            <RefreshCw className="h-3 w-3" />
            {data.label} PDCA
          </span>
          <span className="text-slate-700">
            Score:{" "}
            <strong>
              {data.current_score} / {data.max_score}
            </strong>
            <span
              className={`ml-1 font-semibold ${
                data.delta_vs_previous >= 0 ? "text-emerald-700" : "text-rose-600"
              }`}
            >
              ({data.delta_vs_previous >= 0 ? "+" : ""}
              {data.delta_vs_previous})
            </span>
          </span>
          <span className="text-slate-400">·</span>
          <span className="inline-flex items-center gap-1 text-slate-700">
            <Target className="h-3.5 w-3.5 text-indigo-600" />
            Target: <strong>{data.target_score}</strong>
          </span>
          <span className="hidden sm:inline text-slate-400">·</span>
          <span className="hidden sm:inline text-slate-600">
            Priority: <strong className="text-indigo-700">{data.priority_subsection.label}</strong>{" "}
            (+{data.priority_subsection.expected_gain_pts} pts)
          </span>
        </div>

        <button
          type="button"
          onClick={() => setExpanded((v) => !v)}
          className="inline-flex items-center gap-1 rounded-lg border border-indigo-200 bg-white px-2.5 py-1 text-[11px] font-semibold text-indigo-700 hover:bg-indigo-50"
        >
          {expanded ? "Hide Micro-PDCA" : "Methodology & Micro-PDCA"}
          {expanded ? <ChevronUp className="h-3.5 w-3.5" /> : <ChevronDown className="h-3.5 w-3.5" />}
        </button>
      </div>

      {/* Expanded Micro-PDCA + Methodology */}
      {expanded && (
        <div className="border-t border-indigo-100 p-4 space-y-4 select-text">
          {/* 4-Step Area PDCA */}
          <div className="grid gap-2.5 sm:grid-cols-2 lg:grid-cols-4">
            {data.pdca_steps.map((step) => (
              <button
                key={step.stage}
                type="button"
                onClick={() => handleAreaPdcaClick(step.stage)}
                className="flex flex-col justify-between text-left rounded-lg border border-slate-200 bg-white p-2.5 text-xs space-y-1.5 hover:border-indigo-400 hover:bg-indigo-50/40 transition cursor-pointer"
              >
                <div className="space-y-1">
                  <div className="font-bold uppercase tracking-wide text-indigo-700">
                    {step.title}
                  </div>
                  <p className="text-slate-600 leading-relaxed">{step.summary}</p>
                </div>
                <span className="text-[11px] font-semibold text-indigo-600">
                  {stageActionLabel(step.stage)}
                </span>
              </button>
            ))}
          </div>

          {/* Priority Subsection Methodology + Subsection Breakdown */}
          <div className="grid gap-3 lg:grid-cols-5">
            {methodology && (
              <div className="lg:col-span-3 rounded-lg border border-amber-200 bg-amber-50/50 p-3 space-y-2 text-xs">
                <div className="flex items-center gap-1.5 font-bold text-amber-950">
                  <Lightbulb className="h-3.5 w-3.5 text-amber-600" />
                  <span>
                    Methodology ({data.priority_subsection.label}): {methodology.title}
                  </span>
                </div>
                <ol className="list-decimal space-y-1 pl-4 text-slate-700">
                  {methodology.steps.map((st, idx) => (
                    <li key={idx}>{st}</li>
                  ))}
                </ol>
                <div className="rounded-md bg-white/80 border border-amber-200/70 px-2.5 py-1.5 text-[11px] font-medium text-amber-900">
                  Exam Rule: {methodology.exam_rule}
                </div>
              </div>
            )}

            <div className="lg:col-span-2 rounded-lg border border-slate-200 bg-white p-3 space-y-2 text-xs">
              <div className="flex items-center justify-between font-bold text-slate-800">
                <span className="inline-flex items-center gap-1">
                  <Compass className="h-3.5 w-3.5 text-indigo-600" />
                  Subsection Priority
                </span>
                <span className="text-[11px] font-medium text-slate-500">
                  Goal: {data.target_accuracy_pct}%
                </span>
              </div>
              <div className="space-y-1.5">
                {data.subsections.map((sub) => (
                  <div
                    key={sub.key}
                    className="flex items-center justify-between gap-2 rounded-md border border-slate-100 bg-slate-50 px-2.5 py-1.5"
                  >
                    <div className="min-w-0">
                      <div className="truncate font-semibold text-slate-800">{sub.label}</div>
                      <div className="text-[11px] text-slate-500">
                        {sub.current_accuracy_pct}% acc · +{sub.expected_gain_pts} pts ROI
                      </div>
                    </div>
                    {onFocusSubsection && (
                      <button
                        type="button"
                        onClick={() => onFocusSubsection(sub.subsection)}
                        className="shrink-0 rounded-md bg-indigo-600 px-2 py-1 text-[11px] font-semibold text-white hover:bg-indigo-700"
                      >
                        Drill
                      </button>
                    )}
                  </div>
                ))}
              </div>
              {onAskChat && (
                <button
                  type="button"
                  onClick={() =>
                    onAskChat(
                      `Coach me on ${data.priority_subsection.label} using the "${methodology?.title || "targeted drill"}" method to reach ${data.target_score}/${data.max_score}.`
                    )
                  }
                  className="flex w-full items-center justify-center gap-1.5 rounded-lg border border-indigo-200 bg-indigo-50 px-3 py-1.5 text-xs font-semibold text-indigo-700 hover:bg-indigo-100"
                >
                  <Sparkles className="h-3.5 w-3.5" />
                  Ask AI Coach for Micro-Drill
                </button>
              )}
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
