"use client";

import React, { useState } from "react";
import { ErrorReplayPanel } from "@/components/practice/ErrorReplayPanel";
import { FlashcardStudio } from "@/components/vocab/FlashcardStudio";
import type { MainTab, MistakeItem, VocabCard } from "@/lib/types";

interface Props {
  mistakes: MistakeItem[];
  vocab: VocabCard[];
  onRefresh: () => void;
  onAskChat: (prompt: string, extra?: { section?: string; question_number?: number }) => void;
  onPracticeSimilar?: (section: string, subsection: string) => void;
  onNavigateArea?: (tab: MainTab, subHint?: string) => void;
}

export function VocabMistakePanel({
  mistakes,
  vocab,
  onRefresh,
  onAskChat,
  onPracticeSimilar,
  onNavigateArea,
}: Props) {
  const [subTab, setSubTab] = useState<"mistakes" | "vocab">("vocab");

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
          FlashCard ({vocab.length})
        </button>
        <button
          onClick={() => setSubTab("mistakes")}
          className={`rounded-lg px-4 py-2 text-sm font-semibold ${
            subTab === "mistakes"
              ? "bg-rose-600 text-white"
              : "bg-white border border-slate-200 text-slate-700 hover:bg-slate-50"
          }`}
        >
          Error Replay ({mistakes.filter((m) => !m.mastered).length} active)
        </button>
      </div>

      {subTab === "mistakes" ? (
        <ErrorReplayPanel
          section="all"
          title="All Sections · Error Replay"
          onRefreshParent={onRefresh}
          onAskChat={onAskChat}
          onPracticeSimilar={onPracticeSimilar}
          onNavigateArea={onNavigateArea}
        />
      ) : (
        <FlashcardStudio onRefreshParent={onRefresh} onAskChat={onAskChat} />
      )}
    </div>
  );
}
