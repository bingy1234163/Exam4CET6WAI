"use client";

import React, { useEffect, useMemo, useState } from "react";
import {
  BookOpen,
  CheckCircle2,
  ClipboardCheck,
  Headphones,
  Layers,
  Loader2,
  PenTool,
  Sparkles,
  Wand2,
} from "lucide-react";
import { api } from "@/lib/api";
import type { MainTab, WordbookCatalogItem } from "@/lib/types";

export interface ExamCatalogItem {
  id: string;
  title: string;
  source: string;
  category?: "oob" | "custom";
  quality_score: number;
  created_at?: string;
}

interface Props {
  exams: ExamCatalogItem[];
  selectedExamId: string;
  defaultWordbook?: string;
  wordbooks?: WordbookCatalogItem[];
  onSelectAndLaunch: (examId: string, targetTab: MainTab) => void;
  onExamGenerated: (newExamId: string) => Promise<void> | void;
}

const REQUEST_PRESETS = [
  {
    label: "AI & Future Work",
    prompt: "Artificial intelligence transforming university education and future careers",
  },
  {
    label: "Green Tech & Climate",
    prompt: "Renewable energy, carbon neutrality, and sustainable urban living",
  },
  {
    label: "Global Economy",
    prompt: "Cross-border e-commerce, digital finance, and supply chain resilience",
  },
  {
    label: "Health & Psychology",
    prompt: "Sleep science, campus mental health, and preventive digital healthcare",
  },
  {
    label: "Chinese Culture",
    prompt: "Traditional Chinese craftsmanship, intangible heritage, and modern innovation",
  },
  {
    label: "Space & Science",
    prompt: "Deep-space exploration, satellite communications, and scientific ethics",
  },
];

function classifyExam(exam: ExamCatalogItem): "oob" | "custom" {
  if (exam.category === "custom" || exam.category === "oob") return exam.category;
  const src = (exam.source || "").toLowerCase();
  return src.startsWith("user_custom") || src.startsWith("generated_") ? "custom" : "oob";
}

export function CustomExamPanel({
  exams,
  selectedExamId,
  defaultWordbook = "cet6_core",
  wordbooks = [],
  onSelectAndLaunch,
  onExamGenerated,
}: Props) {
  const [prompt, setPrompt] = useState("");
  const [title, setTitle] = useState("");
  const [wordbookId, setWordbookId] = useState<string>(defaultWordbook || "cet6_core");
  const [wordbookOverridden, setWordbookOverridden] = useState(false);

  useEffect(() => {
    if (!wordbookOverridden && defaultWordbook) {
      setWordbookId(defaultWordbook);
    }
  }, [defaultWordbook, wordbookOverridden]);
  const [focusSection, setFocusSection] = useState<
    "full" | "listening" | "reading" | "writing" | "translation"
  >("full");
  const [difficulty, setDifficulty] = useState<"foundation" | "standard" | "challenging">(
    "standard"
  );
  const [generating, setGenerating] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [lastCreated, setLastCreated] = useState<{
    id: string;
    title: string;
    quality_score: number;
    used_mode: string;
    fallback_note?: string;
  } | null>(null);
  const [libraryFilter, setLibraryFilter] = useState<"all" | "oob" | "custom">("all");

  const oobExams = useMemo(() => exams.filter((e) => classifyExam(e) === "oob"), [exams]);
  const customExams = useMemo(() => exams.filter((e) => classifyExam(e) === "custom"), [exams]);
  const visibleExams = useMemo(() => {
    if (libraryFilter === "oob") return oobExams;
    if (libraryFilter === "custom") return customExams;
    return exams;
  }, [exams, oobExams, customExams, libraryFilter]);

  const handleGenerate = async (e: React.FormEvent) => {
    e.preventDefault();
    const cleanPrompt = prompt.trim();
    if (cleanPrompt.length < 2) {
      setError("Please describe the topic or request for your custom CET-6 exam.");
      return;
    }
    setGenerating(true);
    setError(null);
    try {
      const res = await api.generateCustomExam({
        prompt: cleanPrompt,
        title: title.trim() || undefined,
        focus_section: focusSection,
        difficulty,
        mode: "auto",
        wordbook_id: wordbookId || undefined,
      });
      setLastCreated({
        id: res.exam.id,
        title: res.exam.title,
        quality_score: res.exam.quality_score,
        used_mode: res.used_mode,
        fallback_note: res.fallback_note,
      });
      await onExamGenerated(res.exam.id);
      setLibraryFilter("all");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to generate custom exam.");
    } finally {
      setGenerating(false);
    }
  };

  return (
    <div className="space-y-5">
      {/* Custom Exam Generator Form */}
      <div className="rounded-2xl border border-indigo-200 bg-gradient-to-br from-indigo-50/70 via-white to-sky-50/60 p-5 shadow-sm space-y-4">
        <div className="flex flex-wrap items-start justify-between gap-2">
          <div>
            <div className="inline-flex items-center gap-1.5 rounded-full bg-indigo-100 px-2.5 py-0.5 text-[11px] font-bold text-indigo-700">
              <Sparkles className="h-3.5 w-3.5" /> Exam Extension · Custom + OOB Library
            </div>
            <h2 className="mt-1.5 text-lg font-extrabold text-slate-900">
              Generate a Custom CET-6 Exam from Your Request
            </h2>
            <p className="text-xs text-slate-600">
              Describe any topic, interest area, or focus skill to build a full 710-point CET-6 exam,
              or launch any Out-of-the-Box (OOB) exam below.
            </p>
          </div>
          <div className="flex items-center gap-2 text-xs font-semibold">
            <span className="rounded-lg border border-slate-200 bg-white px-2.5 py-1 text-slate-700">
              OOB Exams: <strong>{oobExams.length}</strong>
            </span>
            <span className="rounded-lg border border-indigo-200 bg-indigo-50 px-2.5 py-1 text-indigo-800">
              Custom Exams: <strong>{customExams.length}</strong>
            </span>
          </div>
        </div>

        {/* Quick Topic Presets */}
        <div className="flex flex-wrap items-center gap-1.5">
          <span className="text-[11px] font-semibold text-slate-500 mr-1">Quick Requests:</span>
          {REQUEST_PRESETS.map((p) => (
            <button
              key={p.label}
              type="button"
              onClick={() => setPrompt(p.prompt)}
              className="rounded-full border border-indigo-200 bg-white px-2.5 py-1 text-[11px] font-semibold text-indigo-700 hover:bg-indigo-50"
            >
              {p.label}
            </button>
          ))}
        </div>

        <form onSubmit={handleGenerate} className="space-y-3">
          <div>
            <label className="block text-xs font-bold text-slate-700 mb-1">
              Your Exam Request / Topic &amp; Instructions
            </label>
            <textarea
              rows={3}
              value={prompt}
              onChange={(e) => setPrompt(e.target.value)}
              placeholder="e.g., Generate a CET-6 exam about AI healthcare and green cities, with challenging Reading C inference passages and formal essay writing..."
              className="w-full rounded-xl border border-slate-300 bg-white px-3.5 py-2.5 text-sm text-slate-900 focus:border-indigo-500 focus:outline-none"
            />
          </div>

          <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
            <div>
              <label className="block text-[11px] font-bold text-slate-600 mb-1">
                Wordbook Scope {wordbookOverridden ? "(Local Override)" : "(From Setup)"}
              </label>
              <select
                value={wordbookId}
                onChange={(e) => {
                  setWordbookId(e.target.value);
                  setWordbookOverridden(true);
                }}
                className="w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-xs text-slate-900"
              >
                <option value="">None (Topic Only)</option>
                {wordbooks.length > 0 ? (
                  wordbooks.map((wb) => (
                    <option key={wb.id} value={wb.id}>
                      {wb.name} ({wb.total_words})
                    </option>
                  ))
                ) : (
                  <option value="cet6_core">CET-6 Official Syllabus Core (50)</option>
                )}
              </select>
            </div>

            <div>
              <label className="block text-[11px] font-bold text-slate-600 mb-1">
                Custom Exam Title (Optional)
              </label>
              <input
                type="text"
                value={title}
                onChange={(e) => setTitle(e.target.value)}
                placeholder="Auto-generated if left blank"
                className="w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-xs text-slate-900"
              />
            </div>

            <div>
              <label className="block text-[11px] font-bold text-slate-600 mb-1">
                Focus Area
              </label>
              <select
                value={focusSection}
                onChange={(e) =>
                  setFocusSection(
                    e.target.value as "full" | "listening" | "reading" | "writing" | "translation"
                  )
                }
                className="w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-xs text-slate-900"
              >
                <option value="full">Full CET-6 Balanced (All Sections)</option>
                <option value="listening">Listening Emphasis</option>
                <option value="reading">Reading A/B/C Emphasis</option>
                <option value="writing">Academic Writing Emphasis</option>
                <option value="translation">Chinese-to-English Translation Emphasis</option>
              </select>
            </div>

            <div>
              <label className="block text-[11px] font-bold text-slate-600 mb-1">
                Difficulty Level
              </label>
              <select
                value={difficulty}
                onChange={(e) =>
                  setDifficulty(e.target.value as "foundation" | "standard" | "challenging")
                }
                className="w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-xs text-slate-900"
              >
                <option value="foundation">Foundation (Target 425–460)</option>
                <option value="standard">Standard Authentic CET-6 (Target 500–550)</option>
                <option value="challenging">Challenging High-Score (Target 600+)</option>
              </select>
            </div>
          </div>

          {error && (
            <div className="rounded-lg border border-rose-200 bg-rose-50 px-3 py-2 text-xs font-semibold text-rose-700">
              {error}
            </div>
          )}

          <div className="flex flex-wrap items-center justify-between gap-2 pt-1">
            <span className="text-[11px] text-slate-500">
              Uses AI Exam Engine (with calibrated CET-6 offline fallback) and runs 5D quality checks.
            </span>
            <button
              type="submit"
              disabled={generating}
              className="inline-flex items-center gap-2 rounded-xl bg-indigo-600 px-5 py-2.5 text-xs font-bold text-white shadow-sm hover:bg-indigo-700 disabled:opacity-50"
            >
              {generating ? (
                <>
                  <Loader2 className="h-4 w-4 animate-spin" /> Generating CET-6 Exam...
                </>
              ) : (
                <>
                  <Wand2 className="h-4 w-4" /> Generate Custom Exam
                </>
              )}
            </button>
          </div>
        </form>

        {lastCreated && (
          <div className="rounded-xl border border-emerald-200 bg-emerald-50/80 p-3.5 text-xs space-y-2">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div className="flex items-center gap-2 font-bold text-emerald-900">
                <CheckCircle2 className="h-4 w-4 text-emerald-600 shrink-0" />
                <span>Ready: {lastCreated.title}</span>
              </div>
              <span className="rounded-full bg-white px-2.5 py-0.5 font-bold text-emerald-800 border border-emerald-200">
                Quality {lastCreated.quality_score.toFixed(1)}/100 · {lastCreated.used_mode.toUpperCase()}
              </span>
            </div>
            {lastCreated.fallback_note && (
              <div className="text-[11px] text-emerald-800">{lastCreated.fallback_note}</div>
            )}
            <div className="flex flex-wrap gap-2 pt-1">
              <button
                type="button"
                onClick={() => onSelectAndLaunch(lastCreated.id, "mock")}
                className="inline-flex items-center gap-1 rounded-lg bg-emerald-700 px-3 py-1.5 font-bold text-white hover:bg-emerald-800"
              >
                <ClipboardCheck className="h-3.5 w-3.5" /> Start Simulate Exam
              </button>
              <button
                type="button"
                onClick={() => onSelectAndLaunch(lastCreated.id, "reading")}
                className="inline-flex items-center gap-1 rounded-lg border border-emerald-300 bg-white px-3 py-1.5 font-semibold text-emerald-900 hover:bg-emerald-50"
              >
                <BookOpen className="h-3.5 w-3.5" /> Practice Reading
              </button>
              <button
                type="button"
                onClick={() => onSelectAndLaunch(lastCreated.id, "listening")}
                className="inline-flex items-center gap-1 rounded-lg border border-emerald-300 bg-white px-3 py-1.5 font-semibold text-emerald-900 hover:bg-emerald-50"
              >
                <Headphones className="h-3.5 w-3.5" /> Practice Listening
              </button>
              <button
                type="button"
                onClick={() => onSelectAndLaunch(lastCreated.id, "writing")}
                className="inline-flex items-center gap-1 rounded-lg border border-emerald-300 bg-white px-3 py-1.5 font-semibold text-emerald-900 hover:bg-emerald-50"
              >
                <PenTool className="h-3.5 w-3.5" /> Writing &amp; Trans.
              </button>
            </div>
          </div>
        )}
      </div>

      {/* Unified Library: OOB Exams + Custom Generated Exams */}
      <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div className="flex items-center gap-2">
            <Layers className="h-4 w-4 text-slate-700" />
            <h3 className="text-sm font-bold text-slate-900">
              Exam Library (Out-of-the-Box + Custom Generated)
            </h3>
          </div>
          <div className="flex items-center gap-1 rounded-lg border border-slate-200 bg-slate-50 p-0.5 text-xs">
            {(
              [
                ["all", `All (${exams.length})`],
                ["oob", `OOB Exams (${oobExams.length})`],
                ["custom", `Custom (${customExams.length})`],
              ] as const
            ).map(([k, label]) => (
              <button
                key={k}
                type="button"
                onClick={() => setLibraryFilter(k)}
                className={`rounded-md px-2.5 py-1 font-semibold ${
                  libraryFilter === k
                    ? "bg-slate-900 text-white"
                    : "text-slate-600 hover:bg-slate-200/70"
                }`}
              >
                {label}
              </button>
            ))}
          </div>
        </div>

        {visibleExams.length === 0 ? (
          <div className="rounded-xl border border-dashed border-slate-200 p-6 text-center text-xs text-slate-500">
            No exams in this category yet. Enter a request above to generate your first custom CET-6 exam!
          </div>
        ) : (
          <div className="grid gap-3 md:grid-cols-2">
            {visibleExams.map((ex) => {
              const cat = classifyExam(ex);
              const isSelected = ex.id === selectedExamId;
              return (
                <div
                  key={ex.id}
                  className={`rounded-xl border p-3.5 transition-all space-y-2.5 ${
                    isSelected
                      ? "border-indigo-400 bg-indigo-50/40 ring-1 ring-indigo-200"
                      : "border-slate-200 bg-white hover:border-slate-300"
                  }`}
                >
                  <div className="flex items-start justify-between gap-2">
                    <div className="min-w-0">
                      <div className="flex flex-wrap items-center gap-1.5 mb-1">
                        <span
                          className={`rounded-full px-2 py-0.5 text-[10px] font-bold uppercase ${
                            cat === "oob"
                              ? "bg-sky-100 text-sky-800"
                              : "bg-indigo-100 text-indigo-800"
                          }`}
                        >
                          {cat === "oob" ? "OOB Exam" : "Custom Generated"}
                        </span>
                        {isSelected && (
                          <span className="rounded-full bg-emerald-100 px-2 py-0.5 text-[10px] font-bold text-emerald-800">
                            Active
                          </span>
                        )}
                      </div>
                      <div className="text-sm font-bold text-slate-900 truncate" title={ex.title}>
                        {ex.title}
                      </div>
                    </div>
                    <span className="shrink-0 rounded-lg border border-slate-200 bg-slate-50 px-2 py-0.5 text-[11px] font-bold text-slate-700">
                      Q {Number(ex.quality_score || 0).toFixed(0)}
                    </span>
                  </div>

                  <div className="flex flex-wrap gap-1.5 text-[11px]">
                    <button
                      type="button"
                      onClick={() => onSelectAndLaunch(ex.id, "mock")}
                      className="inline-flex items-center gap-1 rounded-lg bg-slate-900 px-2.5 py-1 font-semibold text-white hover:bg-slate-800"
                    >
                      <ClipboardCheck className="h-3 w-3" /> Simulate
                    </button>
                    <button
                      type="button"
                      onClick={() => onSelectAndLaunch(ex.id, "listening")}
                      className="inline-flex items-center gap-1 rounded-lg border border-slate-200 bg-white px-2.5 py-1 font-semibold text-slate-700 hover:bg-slate-50"
                    >
                      <Headphones className="h-3 w-3" /> Listening
                    </button>
                    <button
                      type="button"
                      onClick={() => onSelectAndLaunch(ex.id, "reading")}
                      className="inline-flex items-center gap-1 rounded-lg border border-slate-200 bg-white px-2.5 py-1 font-semibold text-slate-700 hover:bg-slate-50"
                    >
                      <BookOpen className="h-3 w-3" /> Reading
                    </button>
                    <button
                      type="button"
                      onClick={() => onSelectAndLaunch(ex.id, "writing")}
                      className="inline-flex items-center gap-1 rounded-lg border border-slate-200 bg-white px-2.5 py-1 font-semibold text-slate-700 hover:bg-slate-50"
                    >
                      <PenTool className="h-3 w-3" /> Writing
                    </button>
                  </div>
                </div>
              );
            })}
          </div>
        )}
      </div>
    </div>
  );
}
