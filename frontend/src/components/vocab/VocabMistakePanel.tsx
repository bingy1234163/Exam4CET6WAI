"use client";

import React, { useState } from "react";
import { BookMarked, CheckCircle2, MessageSquare, RotateCcw, Shuffle } from "lucide-react";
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
  const [subTab, setSubTab] = useState<"mistakes" | "vocab">("mistakes");
  const [redrillAnswer, setRedrillAnswer] = useState<Record<string, string>>({});
  const [redrillFeedback, setRedrillFeedback] = useState<Record<string, string>>({});
  const [flipped, setFlipped] = useState<Record<string, boolean>>({});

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

  const handleReviewVocab = async (id: string, rating: "again" | "hard" | "good" | "easy") => {
    await api.reviewVocab(id, rating);
    setFlipped((p) => ({ ...p, [id]: false }));
    onRefresh();
  };

  return (
    <div className="space-y-5">
      <div className="flex items-center gap-2">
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
        <button
          onClick={() => setSubTab("vocab")}
          className={`rounded-lg px-4 py-2 text-sm font-semibold ${
            subTab === "vocab"
              ? "bg-indigo-600 text-white"
              : "bg-white border border-slate-200 text-slate-700 hover:bg-slate-50"
          }`}
        >
          Context-Linked SRS Wordbook ({vocab.length})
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
        <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
          {vocab.map((card) => (
            <div key={card.id} className="rounded-xl border border-slate-200 bg-white p-4 shadow-sm">
              <div className="flex items-center justify-between">
                <div className="flex items-center gap-2">
                  <BookMarked className="h-4 w-4 text-indigo-600" />
                  <span className="text-base font-bold text-slate-900">{card.word}</span>
                </div>
                <span className="text-[11px] text-slate-500">
                  Interval: {card.interval_days}d · Reviews: {card.reviews_count}
                </span>
              </div>
              <p className="mt-2 text-xs italic text-slate-600 bg-slate-50 p-2.5 rounded-lg border border-slate-100">
                &ldquo;{card.source_sentence}&rdquo;
              </p>
              {flipped[card.id] ? (
                <div className="mt-3 space-y-2">
                  <div className="text-sm font-medium text-indigo-800">{card.meaning}</div>
                  <div className="grid grid-cols-4 gap-1.5">
                    {(["again", "hard", "good", "easy"] as const).map((rating) => (
                      <button
                        key={rating}
                        onClick={() => handleReviewVocab(card.id, rating)}
                        className="rounded-md border border-slate-300 py-1 text-xs font-semibold capitalize hover:bg-indigo-50 hover:border-indigo-400"
                      >
                        {rating}
                      </button>
                    ))}
                  </div>
                </div>
              ) : (
                <button
                  onClick={() => setFlipped((p) => ({ ...p, [card.id]: true }))}
                  className="mt-3 w-full rounded-lg border border-indigo-200 bg-indigo-50 py-1.5 text-xs font-semibold text-indigo-700 hover:bg-indigo-100"
                >
                  Reveal Meaning & Rate SRS
                </button>
              )}
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
