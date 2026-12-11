"use client";

import React, { useMemo, useState } from "react";
import { Headphones, Loader2, MessageSquare, Play, Repeat, Square } from "lucide-react";
import { api } from "@/lib/api";
import { useAudioCoordinator } from "@/lib/audio";
import type { ChatContextPayload } from "@/lib/types";

function formatTime(sec: number): string {
  if (!Number.isFinite(sec) || sec < 0) return "0:00";
  const m = Math.floor(sec / 60);
  const s = Math.floor(sec % 60);
  return `${m}:${String(s).padStart(2, "0")}`;
}

interface Props {
  examId: string;
  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  listeningData: any;
  initialSubsection?: string;
  onSyncContext: (patch: Partial<ChatContextPayload>) => void;
  onAskChat: (prompt: string, patch?: Partial<ChatContextPayload>) => void;
  onSubmitted: () => void;
}

export function ListeningStudio({
  examId,
  listeningData,
  initialSubsection,
  onSyncContext,
  onAskChat,
  onSubmitted,
}: Props) {
  const audio = useAudioCoordinator();
  const [sub, setSub] = useState<"lectures" | "long_conversations" | "passages">(
    initialSubsection === "long_conversations" || initialSubsection === "passages"
      ? initialSubsection
      : "lectures"
  );
  const [itemIdx, setItemIdx] = useState(0);
  const [mode, setMode] = useState<"exam" | "review">("review");
  const [speed, setSpeed] = useState(1.0);
  const [answers, setAnswers] = useState<Record<string, string>>({});
  const [feedback, setFeedback] = useState<
    Record<number, { is_correct: boolean; correct_answer: string; explanation: string }>
  >({});
  const [scoreBanner, setScoreBanner] = useState<string>("");

  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  const items: any[] = listeningData?.[sub] || [];
  const activeItem = items[itemIdx] || items[0];

  const scriptLines = useMemo(() => {
    const raw: string = activeItem?.script || "";
    return raw
      .split(/(?<=[.!?])\s+|\n+/)
      .map((s) => s.trim())
      .filter(Boolean);
  }, [activeItem]);

  if (!activeItem) {
    return <div className="text-sm text-slate-500">No listening items loaded.</div>;
  }

  const handleSubmit = async () => {
    const itemAnswers: Record<string, string> = {};
    // eslint-disable-next-line @typescript-eslint/no-explicit-any
    for (const q of activeItem.questions || []) {
      const val = answers[String(q.number)];
      if (val) itemAnswers[String(q.number)] = val;
    }
    if (Object.keys(itemAnswers).length === 0) return;
    const res = await api.submitMcq({
      exam_id: examId,
      section: "listening",
      subsection: `listening.${sub}`,
      answers: itemAnswers,
      duration_sec: 180,
    });
    const map: Record<number, { is_correct: boolean; correct_answer: string; explanation: string }> = {};
    for (const r of res.results) {
      map[r.question_number] = r;
    }
    setFeedback(map);
    setScoreBanner(
      `Scored ${res.correct_count}/${res.total_graded} (${res.accuracy_pct}%) · Updated Estimated Score: ${res.estimated_total_710}`
    );
    onSubmitted();
  };

  return (
    <div className="space-y-5">
      {/* Subsection & Mode Bar */}
      <div className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-slate-200 bg-white p-4 shadow-sm">
        <div className="flex flex-wrap items-center gap-2">
          {(
            [
              ["lectures", "Lectures (20%)"],
              ["long_conversations", "Long Conversations (8%)"],
              ["passages", "Passages (7%)"],
            ] as const
          ).map(([key, label]) => (
            <button
              key={key}
              onClick={() => {
                setSub(key);
                setItemIdx(0);
                setFeedback({});
                setScoreBanner("");
                audio.stop();
              }}
              className={`rounded-lg px-3 py-1.5 text-xs font-semibold ${
                sub === key
                  ? "bg-indigo-600 text-white"
                  : "bg-slate-100 text-slate-700 hover:bg-slate-200"
              }`}
            >
              {label}
            </button>
          ))}
        </div>
        <div className="flex items-center gap-2">
          <button
            onClick={() => setMode("exam")}
            className={`rounded-md px-2.5 py-1 text-xs font-semibold ${
              mode === "exam" ? "bg-slate-900 text-white" : "border border-slate-300 text-slate-700"
            }`}
          >
            Exam Mode (Single Play)
          </button>
          <button
            onClick={() => setMode("review")}
            className={`rounded-md px-2.5 py-1 text-xs font-semibold ${
              mode === "review" ? "bg-indigo-600 text-white" : "border border-slate-300 text-slate-700"
            }`}
          >
            Intensive Review
          </button>
        </div>
      </div>

      {/* Item Selector + Audio Player Controls */}
      <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <div className="flex items-center gap-2 text-xs font-semibold text-indigo-600">
              <Headphones className="h-4 w-4" />
              <span>{activeItem.title}</span>
            </div>
            <div className="mt-1 flex gap-1.5">
              {items.map((it, idx) => (
                <button
                  key={it.id || idx}
                  onClick={() => {
                    setItemIdx(idx);
                    setFeedback({});
                    audio.stop();
                    onSyncContext({
                      section: "listening",
                      subsection: `listening.${sub}`,
                      audio_item_id: it.id,
                      audio_title: it.title,
                      audio_script: it.script,
                    });
                  }}
                  className={`rounded px-2 py-0.5 text-xs font-medium ${
                    idx === itemIdx ? "bg-indigo-100 text-indigo-800" : "bg-slate-100 text-slate-600"
                  }`}
                >
                  Item #{idx + 1}
                </button>
              ))}
            </div>
          </div>

          <div className="flex flex-wrap items-center gap-2">
            {(audio.isPlaying || audio.isLoading) && audio.activeSource?.startsWith("main-listening") ? (
              <button
                onClick={audio.stop}
                className="inline-flex items-center gap-1.5 rounded-lg bg-rose-600 px-3 py-1.5 text-xs font-semibold text-white hover:bg-rose-700"
              >
                {audio.isLoading ? (
                  <>
                    <Loader2 className="h-3.5 w-3.5 animate-spin" /> Loading Audio…
                  </>
                ) : (
                  <>
                    <Square className="h-3.5 w-3.5" /> Stop Audio
                  </>
                )}
              </button>
            ) : (
              <button
                onClick={() => {
                  onSyncContext({
                    section: "listening",
                    subsection: `listening.${sub}`,
                    audio_item_id: activeItem.id,
                    audio_title: activeItem.title,
                    audio_script: activeItem.script,
                  });
                  audio.speak("main-listening-full", activeItem.script, { rate: speed, loop: false });
                }}
                className="inline-flex items-center gap-1.5 rounded-lg bg-indigo-600 px-3 py-1.5 text-xs font-semibold text-white hover:bg-indigo-700"
              >
                <Play className="h-3.5 w-3.5" /> Play Full Track
              </button>
            )}

            <select
              value={speed}
              onChange={(e) => {
                const nextRate = Number(e.target.value);
                setSpeed(nextRate);
                audio.setPlaybackRate(nextRate);
              }}
              className="rounded-md border border-slate-300 px-2 py-1 text-xs"
              aria-label="Playback speed"
            >
              <option value={0.75}>0.75x</option>
              <option value={0.9}>0.9x</option>
              <option value={1.0}>1.0x (CET-6)</option>
              <option value={1.25}>1.25x</option>
            </select>

            <button
              onClick={() =>
                onAskChat(`Replay key evidence clip for "${activeItem.title}" and explain the signpost.`, {
                  section: "listening",
                  subsection: `listening.${sub}`,
                  audio_item_id: activeItem.id,
                  audio_title: activeItem.title,
                  audio_script: activeItem.script,
                  focus_line_index: Math.min(2, Math.max(0, scriptLines.length - 1)),
                })
              }
              className="inline-flex items-center gap-1 rounded-lg border border-indigo-200 bg-indigo-50 px-3 py-1.5 text-xs font-semibold text-indigo-700 hover:bg-indigo-100"
            >
              <MessageSquare className="h-3.5 w-3.5" /> Review Audio in Chat
            </button>
          </div>
        </div>

        {/* Live Audio Progress Bar & Error Banner */}
        {audio.activeSource?.startsWith("main-listening") && (audio.isPlaying || audio.isLoading) && (
          <div className="flex items-center gap-3 rounded-lg bg-indigo-50/70 border border-indigo-100 px-3 py-2 text-xs text-indigo-900">
            <span className="font-semibold shrink-0">
              {audio.isLoading
                ? "Synthesizing audio…"
                : audio.isLooping
                ? "Looping sentence"
                : "Playing"}
            </span>
            <input
              type="range"
              min={0}
              max={audio.duration || 1}
              step={0.1}
              value={Math.min(audio.currentTime, audio.duration || 1)}
              onChange={(e) => audio.seek(Number(e.target.value))}
              disabled={!audio.duration}
              className="flex-1 accent-indigo-600 cursor-pointer"
              aria-label="Audio progress"
            />
            <span className="font-mono text-[11px] shrink-0">
              {formatTime(audio.currentTime)} / {formatTime(audio.duration)}
            </span>
          </div>
        )}
        {audio.error && (
          <div className="rounded-lg border border-rose-200 bg-rose-50 px-3 py-2 text-xs text-rose-700">
            {audio.error}
          </div>
        )}

        {/* Intensive Review Sentence-Synced Transcript */}
        {mode === "review" ? (
          <div className="rounded-lg border border-slate-200 bg-slate-50 p-3 max-h-56 overflow-y-auto space-y-1.5">
            <div className="text-[11px] font-semibold uppercase text-slate-500 mb-1">
              Sentence-Synced Transcript (Click Play or Loop any line)
            </div>
            {scriptLines.map((line, idx) => {
              const srcId = `main-listening-line-${idx}`;
              const playingThis = audio.isPlaying && audio.activeSource === srcId;
              return (
                <div
                  key={idx}
                  className={`flex items-start justify-between gap-2 rounded p-1.5 text-xs ${
                    playingThis ? "bg-indigo-100 text-indigo-950" : "hover:bg-white"
                  }`}
                >
                  <p className="leading-relaxed">
                    <span className="font-mono text-[10px] text-slate-400 mr-1.5">#{idx + 1}</span>
                    {line}
                  </p>
                  <div className="shrink-0 flex items-center gap-1">
                    <button
                      onClick={() => audio.speak(srcId, line, { rate: speed, loop: false })}
                      className="rounded border border-slate-300 bg-white px-1.5 py-0.5 text-[10px] hover:bg-indigo-50"
                      title="Play sentence"
                    >
                      Play
                    </button>
                    <button
                      onClick={() => audio.speak(srcId, line, { rate: speed, loop: true })}
                      className="rounded border border-indigo-200 bg-indigo-50 px-1.5 py-0.5 text-[10px] text-indigo-700 hover:bg-indigo-100 inline-flex items-center gap-0.5"
                      title="Loop single sentence"
                    >
                      <Repeat className="h-2.5 w-2.5" /> Loop
                    </button>
                  </div>
                </div>
              );
            })}
          </div>
        ) : (
          <div className="rounded-lg border border-dashed border-slate-300 bg-slate-50 p-3 text-xs text-slate-500">
            Transcript hidden in Exam Mode (single-play 140–160 wpm simulation). Switch to Intensive Review after submitting.
          </div>
        )}
      </div>

      {/* Questions */}
      <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm space-y-4">
        {scoreBanner && (
          <div className="rounded-lg bg-emerald-50 border border-emerald-200 px-3 py-2 text-xs font-semibold text-emerald-800">
            {scoreBanner}
          </div>
        )}
        {/* eslint-disable-next-line @typescript-eslint/no-explicit-any */}
        {(activeItem.questions || []).map((q: any) => {
          const fb = feedback[q.number];
          return (
            <div key={q.number} className="rounded-lg border border-slate-200 p-4 space-y-2.5">
              <div className="flex items-start justify-between gap-2">
                <div className="text-sm font-semibold text-slate-900">
                  Q{q.number}. {q.stem}
                </div>
                <button
                  onClick={() =>
                    onAskChat(`Why is the correct answer for Listening Q${q.number} right? Replay the evidence.`, {
                      section: "listening",
                      subsection: `listening.${sub}`,
                      question_number: q.number,
                      audio_item_id: activeItem.id,
                      audio_title: activeItem.title,
                      audio_script: activeItem.script,
                    })
                  }
                  className="shrink-0 text-xs text-indigo-600 hover:underline"
                >
                  Ask Chat
                </button>
              </div>
              <div className="grid grid-cols-1 sm:grid-cols-2 gap-2">
                {Object.entries(q.options || {}).map(([key, text]) => {
                  const selected = answers[String(q.number)] === key;
                  return (
                    <button
                      key={key}
                      onClick={() => setAnswers((p) => ({ ...p, [String(q.number)]: key }))}
                      className={`text-left rounded-lg border px-3 py-2 text-xs transition-colors ${
                        selected
                          ? "border-indigo-600 bg-indigo-50 text-indigo-950 font-semibold"
                          : "border-slate-200 hover:bg-slate-50 text-slate-700"
                      }`}
                    >
                      <span className="font-bold mr-1.5">{key}.</span>
                      {String(text)}
                    </button>
                  );
                })}
              </div>
              {fb && (
                <div
                  className={`rounded-md p-2.5 text-xs ${
                    fb.is_correct ? "bg-emerald-50 text-emerald-900" : "bg-rose-50 text-rose-900"
                  }`}
                >
                  <strong>{fb.is_correct ? "Correct" : `Incorrect (Answer: ${fb.correct_answer})`}</strong> —{" "}
                  {fb.explanation}
                </div>
              )}
            </div>
          );
        })}

        <div className="flex justify-end">
          <button
            onClick={handleSubmit}
            className="rounded-lg bg-indigo-600 px-5 py-2 text-sm font-semibold text-white hover:bg-indigo-700"
          >
            Submit Listening Answers (PDCA Check)
          </button>
        </div>
      </div>
    </div>
  );
}
