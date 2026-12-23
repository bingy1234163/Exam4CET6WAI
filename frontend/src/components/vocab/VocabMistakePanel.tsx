"use client";

import React, { useState } from "react";
import { CheckCircle2, MessageSquare, RotateCcw, Shuffle } from "lucide-react";
import { FlashcardStudio } from "@/components/vocab/FlashcardStudio";
import { api } from "@/lib/api";
import type { MistakeItem, VocabCard } from "@/lib/types";

interface Props {
  mistakes: MistakeItem[];
  vocab: VocabCard[];
  onRefresh: () => void;
  onAskChat: (prompt: string, extra?: { section?: string; question_number?: number }) => void;
  onPracticeSimilar?: (section: string, subsection: string) => void;
}

export function VocabMistakePanel({ mistakes, vocab, onRefresh, onAskChat, onPracticeSimilar }: Props) {
  const [subTab, setSubTab] = useState<"mistakes" | "vocab">("vocab");
  const [redrillAnswer, setRedrillAnswer] = useState<Record<string, string>>({});
  const [redrillFeedback, setRedrillFeedback] = useState<Record<string, string>>({});

  const submitRedrill = async (m: MistakeItem) => {
    const ans = redrillAnswer[m.id];
    if (!ans) return;
    const res = await api.redrillMistake(m.id, ans);
    setRedrillFeedback((prev) => ({
      ...prev,
      [m.id]: res.mastered
        ? "Mastered! (2 consecutive correct)"
        : res.is_correct
        ? `Correct! (${res.consecutive_correct}/2 toward mastery)`
        : `Not quite — correct answer is ${res.correct_answer}. ${res.explanation}`,
    }));
    onRefresh();
  };

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center gap-2">
        <button
          onClick={() => setSubTab("vocab")}
          className={`rounded-lg px-4 py-2 text-sm font-semibold ${
            subTab === "vocab"
              ? "bg-indigo-600 text-white"
              : "bg-white border border-slate-200 text-slate-700 hover:bg-slate-50"
          }`}
        >
          Flashcards · FSRS Studio ({vocab.length})
        </button>
        <button
          onClick={() => setSubTab("mistakes")}
          className={`rounded-lg px-4 py-2 text-sm font-semibold ${
            subTab === "mistakes"
              ? "bg-indigo-600 text-white"
              : "bg-white border border-slate-200 text-slate-700 hover:bg-slate-50"
          }`}
        >
          Auto Mistake Book ({mistakes.filter((m) => !m.mastered).length} active)
        </button>
      </div>

      {subTab === "mistakes" ? (
        <div className="space-y-3">
          {mistakes.map((m) => (
            <div
              key={m.id}
              className={`rounded-xl border bg-white p-4 shadow-sm ${
                m.mastered ? "border-emerald-200 opacity-75" : "border-slate-200"
              }`}
            >
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div className="flex items-center gap-2">
                  <span className="rounded bg-indigo-50 px-2 py-0.5 text-xs font-bold text-indigo-700">
                    Q{m.question_number} · {m.section}
                  </span>
                  <span className="rounded bg-amber-50 px-2 py-0.5 text-xs font-semibold text-amber-800">
                    {m.error_type}
                  </span>
                  {m.mastered ? (
                    <span className="inline-flex items-center gap-1 text-xs font-semibold text-emerald-700">
                      <CheckCircle2 className="h-3.5 w-3.5" /> Mastered
                    </span>
                  ) : (
                    <span className="text-xs text-slate-500">
                      Streak: {m.consecutive_correct}/2
                    </span>
                  )}
                </div>
                <div className="flex items-center gap-3">
                  {onPracticeSimilar && (
                    <button
                      onClick={() => onPracticeSimilar(m.section, m.subsection)}
                      className="inline-flex items-center gap-1 rounded-md border border-indigo-200 bg-indigo-50 px-2 py-0.5 text-xs font-semibold text-indigo-700 hover:bg-indigo-100"
                    >
                      <Shuffle className="h-3 w-3" /> Practice Similar
                    </button>
                  )}
                  <button
                    onClick={() =>
                      onAskChat(`Explain why I missed Q${m.question_number} (${m.error_type}) and replay evidence`, {
                        section: m.section,
                        question_number: m.question_number,
                      })
                    }
                    className="inline-flex items-center gap-1 text-xs font-medium text-indigo-600 hover:underline"
                  >
                    <MessageSquare className="h-3.5 w-3.5" /> Explain in Chat
                  </button>
                </div>
              </div>
              <p className="mt-2 text-sm text-slate-800">{m.prompt_snippet}</p>
              {!m.mastered && (
                <div className="mt-3 flex flex-wrap items-center gap-2">
                  {["A", "B", "C", "D"].map((opt) => (
                    <button
                      key={opt}
                      onClick={() => setRedrillAnswer((p) => ({ ...p, [m.id]: opt }))}
                      className={`rounded-md px-3 py-1 text-xs font-semibold border ${
                        redrillAnswer[m.id] === opt
                          ? "border-indigo-600 bg-indigo-600 text-white"
                          : "border-slate-300 text-slate-700 hover:bg-slate-50"
                      }`}
                    >
                      {opt}
                    </button>
                  ))}
                  <button
                    onClick={() => submitRedrill(m)}
                    className="ml-2 inline-flex items-center gap-1 rounded-md bg-slate-900 px-3 py-1 text-xs font-semibold text-white hover:bg-slate-800"
                  >
                    <RotateCcw className="h-3.5 w-3.5" /> Check Re-Drill
                  </button>
                </div>
              )}
              {redrillFeedback[m.id] && (
                <p className="mt-2 rounded bg-slate-50 p-2 text-xs text-slate-700">
                  {redrillFeedback[m.id]}
                </p>
              )}
            </div>
          ))}
        </div>
      ) : (
        <FlashcardStudio onRefreshParent={onRefresh} onAskChat={onAskChat} />
      )}
    </div>
  );
}
