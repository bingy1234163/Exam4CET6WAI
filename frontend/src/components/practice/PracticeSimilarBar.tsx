"use client";

import React, { useState } from "react";
import { Loader2, RotateCcw, Shuffle } from "lucide-react";
import { api } from "@/lib/api";
import type { SimilarDifficultyMode, SimilarPracticeResponse } from "@/lib/types";

interface Props {
  section: "listening" | "reading" | "writing" | "translation";
  subsection: string;
  activeSimilar: SimilarPracticeResponse | null;
  onLoaded: (item: SimilarPracticeResponse) => void;
  onResetToMain: () => void;
  highlightPrompt?: boolean;
}

const MODES: { id: SimilarDifficultyMode; label: string }[] = [
  { id: "same", label: "Same (425+)" },
  { id: "step_up", label: "Step Up (500+)" },
  { id: "target_error", label: "Target My Error" },
];

export function PracticeSimilarBar({
  section,
  subsection,
  activeSimilar,
  onLoaded,
  onResetToMain,
  highlightPrompt = false,
}: Props) {
  const [mode, setMode] = useState<SimilarDifficultyMode>("same");
  const [loading, setLoading] = useState(false);
  const [err, setErr] = useState<string | null>(null);

  const handleLoadSimilar = async () => {
    setLoading(true);
    setErr(null);
    try {
      const res = await api.getSimilarPractice({
        section,
        subsection,
        difficulty_mode: mode,
        current_item_id: activeSimilar?.item_id || null,
      });
      onLoaded(res);
    } catch (e) {
      setErr(e instanceof Error ? e.message : "Could not load similar drill.");
    } finally {
      setLoading(false);
    }
  };

  return (
    <div
      className={`rounded-xl border px-3.5 py-2.5 space-y-2 ${
        highlightPrompt
          ? "border-indigo-300 bg-indigo-50/70"
          : activeSimilar
          ? "border-emerald-200 bg-emerald-50/60"
          : "border-slate-200 bg-slate-50/70"
      }`}
    >
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex flex-wrap items-center gap-1.5">
          <span className="text-[11px] font-semibold text-slate-700">
            {highlightPrompt ? "Want another one like this?" : "Practice Similar:"}
          </span>
          {MODES.map((m) => (
            <button
              key={m.id}
              type="button"
              onClick={() => setMode(m.id)}
              className={`rounded-full px-2 py-0.5 text-[11px] font-medium transition ${
                mode === m.id
                  ? "bg-indigo-600 text-white"
                  : "bg-white border border-slate-200 text-slate-600 hover:bg-slate-100"
              }`}
            >
              {m.label}
            </button>
          ))}
        </div>

        <div className="flex items-center gap-1.5">
          {activeSimilar && (
            <button
              type="button"
              onClick={onResetToMain}
              className="inline-flex items-center gap-1 rounded-lg border border-slate-300 bg-white px-2.5 py-1 text-xs font-medium text-slate-700 hover:bg-slate-100"
            >
              <RotateCcw className="h-3 w-3" /> Main Exam
            </button>
          )}
          <button
            type="button"
            disabled={loading}
            onClick={() => void handleLoadSimilar()}
            className="inline-flex items-center gap-1.5 rounded-lg bg-indigo-600 px-3 py-1 text-xs font-semibold text-white hover:bg-indigo-700 disabled:opacity-50"
          >
            {loading ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : <Shuffle className="h-3.5 w-3.5" />}
            {activeSimilar ? "Next Similar" : "Practice Similar"}
          </button>
        </div>
      </div>

      {activeSimilar && (
        <div className="flex flex-wrap items-center gap-1.5 text-[11px] text-emerald-900">
          <span className="rounded-full bg-emerald-600 px-2 py-0.5 font-semibold text-white">
            Similar Drill · {activeSimilar.difficulty}+
          </span>
          <span className="font-medium">{activeSimilar.title}</span>
          {activeSimilar.error_tags.map((tag) => (
            <span
              key={tag}
              className="rounded-full bg-white border border-emerald-200 px-2 py-0.5 text-[10px] text-emerald-700"
            >
              {tag.replace(/_/g, " ")}
            </span>
          ))}
          <span className="text-[10px] text-emerald-700">
            · {activeSimilar.pool_cycled ? "Pool cycled" : `${activeSimilar.unseen_remaining} unseen left`}
          </span>
        </div>
      )}

      {err && <div className="text-[11px] text-rose-600">{err}</div>}
    </div>
  );
}
