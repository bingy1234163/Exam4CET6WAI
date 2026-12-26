"use client";

import React, { useEffect, useState } from "react";
import { BookOpen, Loader2, Pause, Play, Sparkles, Square, Volume2 } from "lucide-react";
import { CopyButton } from "@/components/common/CopyButton";
import { AreaPdcaBar } from "@/components/pdca/AreaPdcaBar";
import { ErrorReplayPanel } from "@/components/practice/ErrorReplayPanel";
import { PracticeSimilarBar } from "@/components/practice/PracticeSimilarBar";
import { api } from "@/lib/api";
import { useAudioCoordinator } from "@/lib/audio";
import type { ChatContextPayload, MainTab, SimilarPracticeResponse } from "@/lib/types";

interface Props {
  examId: string;
  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  sections: any;
  initialSubsection?: string;
  onAskChat: (prompt: string, patch?: Partial<ChatContextPayload>) => void;
  onSubmitted: () => void;
  onNavigateArea?: (tab: MainTab, subHint?: string) => void;
}

export function ReadingTrainer({
  examId,
  sections,
  initialSubsection,
  onAskChat,
  onSubmitted,
  onNavigateArea,
}: Props) {
  const [sub, setSub] = useState<"reading_a_banked_cloze" | "reading_b_matching" | "reading_c_careful">(
    initialSubsection === "reading_b_matching" || initialSubsection === "reading_c_careful"
      ? initialSubsection
      : "reading_a_banked_cloze"
  );
  const [showErrorReplay, setShowErrorReplay] = useState(false);
  const [passageIdx, setPassageIdx] = useState(0);
  const [answers, setAnswers] = useState<Record<string, string>>({});
  const [feedback, setFeedback] = useState<
    Record<
      number,
      {
        is_correct: boolean;
        correct_answer: string;
        explanation: string;
        key_phrase?: string;
        search_strategy?: string;
      }
    >
  >({});
  const [scoreBanner, setScoreBanner] = useState("");
  const [pdcaRefresh, setPdcaRefresh] = useState(0);
  const [highlighted, setHighlighted] = useState("");
  const [similarItem, setSimilarItem] = useState<SimilarPracticeResponse | null>(null);
  const [answersHydrated, setAnswersHydrated] = useState(false);
  const [pointHydrated, setPointHydrated] = useState(false);
  const audio = useAudioCoordinator();
  const [rate, setRate] = useState(1.0);

  const pointStorageKey = `exam4cet6wai_reading_point_${examId}`;

  useEffect(() => {
    try {
      const raw = window.localStorage.getItem(pointStorageKey);
      if (raw) {
        const parsed = JSON.parse(raw) as { sub?: string; passageIdx?: number };
        if (
          !initialSubsection &&
          (parsed.sub === "reading_c_careful" ||
            parsed.sub === "reading_b_matching" ||
            parsed.sub === "reading_a_banked_cloze")
        ) {
          setSub(parsed.sub);
        }
        if (typeof parsed.passageIdx === "number" && parsed.passageIdx >= 0) {
          setPassageIdx(parsed.passageIdx);
        }
      }
    } catch {
      // ignore storage errors
    } finally {
      setPointHydrated(true);
    }
  }, [pointStorageKey, initialSubsection]);

  useEffect(() => {
    if (!pointHydrated) return;
    try {
      window.localStorage.setItem(pointStorageKey, JSON.stringify({ sub, passageIdx }));
    } catch {
      // ignore storage errors
    }
  }, [pointHydrated, pointStorageKey, sub, passageIdx]);

  const activeAnswerExamId = similarItem ? similarItem.exam_id : examId;

  useEffect(() => {
    let active = true;
    setAnswersHydrated(false);
    api
      .getSavedAnswers("reading", activeAnswerExamId, sub)
      .then((res) => {
        if (!active) return;
        const saved = res.saved?.answers?.mcqAnswers;
        if (saved && typeof saved === "object") {
          setAnswers(saved);
        }
        setAnswersHydrated(true);
      })
      .catch(() => {
        if (active) setAnswersHydrated(true);
      });
    return () => {
      active = false;
    };
  }, [activeAnswerExamId, sub]);

  useEffect(() => {
    if (!answersHydrated || Object.keys(answers).length === 0) return;
    const id = window.setTimeout(() => {
      api
        .saveAnswers({
          scope: "reading",
          exam_id: activeAnswerExamId,
          subsection: sub,
          answers: { mcqAnswers: answers },
        })
        .catch(() => {});
    }, 600);
    return () => window.clearTimeout(id);
  }, [answersHydrated, activeAnswerExamId, sub, answers]);

  const captureSelection = () => {
    if (typeof window === "undefined") return;
    const sel = window.getSelection()?.toString().trim() || "";
    if (sel.length >= 6) setHighlighted(sel);
  };

  const handleSubmit = async (qNumbers: number[]) => {
    const subset: Record<string, string> = {};
    for (const n of qNumbers) {
      if (answers[String(n)]) subset[String(n)] = answers[String(n)];
    }
    if (Object.keys(subset).length === 0) return;
    const res = await api.submitMcq({
      exam_id: similarItem ? similarItem.exam_id : examId,
      section: "reading",
      subsection: sub,
      answers: subset,
      duration_sec: 360,
    });
    const map: Record<
      number,
      {
        is_correct: boolean;
        correct_answer: string;
        explanation: string;
        key_phrase?: string;
        search_strategy?: string;
      }
    > = {};
    for (const r of res.results) map[r.question_number] = r;
    setFeedback(map);
    setScoreBanner(
      `Scored ${res.correct_count}/${res.total_graded} (${res.accuracy_pct}%) · Estimated Total: ${res.estimated_total_710}`
    );
    setPdcaRefresh((n) => n + 1);
    onSubmitted();
  };

  const carefulPassages = sections?.reading_c_careful?.passages || [];
  const activeCareful =
    similarItem && sub === "reading_c_careful"
      ? similarItem.payload
      : carefulPassages[passageIdx] || carefulPassages[0];
  const activeCarefulText: string =
    activeCareful?.text || activeCareful?.passage || activeCareful?.content || "";
  const readingB =
    similarItem && sub === "reading_b_matching"
      ? similarItem.payload
      : sections?.reading_b_matching;
  const readingA =
    similarItem && sub === "reading_a_banked_cloze"
      ? similarItem.payload
      : sections?.reading_a_banked_cloze;
  const readingAText: string =
    readingA?.passage || readingA?.text || readingA?.content || "";

  const readingBFullText: string = (readingB?.paragraphs || [])
    // eslint-disable-next-line @typescript-eslint/no-explicit-any
    .map((p: any) => `Paragraph ${p.label}. ${p.text || ""}`)
    .join("\n\n");

  const cleanTextForTts = (raw: string) =>
    raw.replace(/_{2,}\s*\(?(\d+)\)?\s*_{2,}/g, " blank $1 ").replace(/\s+/g, " ").trim();

  const activePassageAudioSource = `reading:${activeAnswerExamId}:${sub}:${passageIdx}`;
  const activePassageText =
    sub === "reading_c_careful"
      ? activeCarefulText
      : sub === "reading_b_matching"
        ? readingBFullText
        : readingAText;

  const isReadingAudioActive =
    Boolean(audio.activeSource?.startsWith("reading:")) &&
    (audio.isPlaying || audio.isPaused || audio.isLoading);

  const isThisPassageActive =
    audio.activeSource === activePassageAudioSource &&
    (audio.isPlaying || audio.isPaused || audio.isLoading);

  const playReadingText = (sourceId: string, text: string) => {
    const cleaned = cleanTextForTts(text);
    if (!cleaned) return;
    if (audio.activeSource === sourceId && (audio.isPlaying || audio.isPaused)) {
      audio.togglePause();
      return;
    }
    audio.speak(sourceId, cleaned, { rate, voicePreset: audio.voicePreset });
  };

  const formatAudioTime = (sec: number) => {
    if (!Number.isFinite(sec) || sec < 0) return "0:00";
    const m = Math.floor(sec / 60);
    const s = Math.floor(sec % 60);
    return `${m}:${s < 10 ? "0" : ""}${s}`;
  };

  return (
    <div className="space-y-5">
      <AreaPdcaBar
        area="reading"
        refreshKey={pdcaRefresh}
        onFocusSubsection={(subsection) => {
          if (
            subsection === "reading_c_careful" ||
            subsection === "reading_b_matching" ||
            subsection === "reading_a_banked_cloze"
          ) {
            setSub(subsection);
            setSimilarItem(null);
            setFeedback({});
            setScoreBanner("");
          }
        }}
        onAskChat={(prompt) => onAskChat(prompt, { section: "reading", subsection: sub })}
      />
      <PracticeSimilarBar
        section="reading"
        subsection={sub}
        activeSimilar={similarItem}
        highlightPrompt={Boolean(scoreBanner)}
        onLoaded={(item) => {
          setSimilarItem(item);
          setAnswers({});
          setFeedback({});
          setScoreBanner("");
        }}
        onResetToMain={() => {
          setSimilarItem(null);
          setAnswers({});
          setFeedback({});
          setScoreBanner("");
        }}
      />
      {/* Sub-section Selector + Highlight-to-Ask Banner */}
      <div className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-slate-200 bg-white p-4 shadow-sm">
        <div className="flex flex-wrap gap-2">
          {(
            [
              ["reading_a_banked_cloze", "Reading A · Banked Cloze (5%)"],
              ["reading_b_matching", "Reading B · Paragraph Matching (10%)"],
              ["reading_c_careful", "Reading C · Careful Reading (20%)"],
            ] as const
          ).map(([key, label]) => (
            <button
              key={key}
              onClick={() => {
                setShowErrorReplay(false);
                setSub(key);
                setSimilarItem(null);
                setFeedback({});
                setScoreBanner("");
              }}
              className={`rounded-lg px-3 py-1.5 text-xs font-semibold ${
                !showErrorReplay && sub === key
                  ? "bg-indigo-600 text-white"
                  : "bg-slate-100 text-slate-700 hover:bg-slate-200"
              }`}
            >
              {label}
            </button>
          ))}
          <button
            type="button"
            onClick={() => {
              audio.stop();
              setShowErrorReplay((v) => !v);
            }}
            className={`rounded-lg px-3 py-1.5 text-xs font-semibold ${
              showErrorReplay
                ? "bg-rose-600 text-white"
                : "bg-rose-50 text-rose-700 border border-rose-200 hover:bg-rose-100"
            }`}
          >
            Error Replay
          </button>
        </div>

        {highlighted && (
          <div className="flex flex-wrap items-center gap-1.5">
            <button
              type="button"
              onClick={() => playReadingText("reading:selection", highlighted)}
              className="inline-flex items-center gap-1 rounded-lg bg-indigo-50 border border-indigo-300 px-3 py-1.5 text-xs font-semibold text-indigo-800 hover:bg-indigo-100"
            >
              <Volume2 className="h-3.5 w-3.5" />
              {audio.activeSource === "reading:selection" && audio.isPlaying ? "Pause Selection" : "Read Selection"}
            </button>
            <CopyButton text={highlighted} label="Copy Selection" />
            <button
              onClick={async () => {
                const word = highlighted.trim().split(/\s+/).slice(0, 4).join(" ");
                await api.saveVocab({
                  word,
                  meaning: "Saved from Reading highlight",
                  source_sentence: highlighted.trim(),
                  section: "reading",
                  deck_id: "context",
                });
                setScoreBanner(`Added "${word}" to Flashcards (Exam Context Deck).`);
                onSubmitted();
              }}
              className="inline-flex items-center gap-1 rounded-lg bg-emerald-50 border border-emerald-300 px-3 py-1.5 text-xs font-semibold text-emerald-800 hover:bg-emerald-100"
            >
              + Add to Flashcard
            </button>
            <button
              onClick={() =>
                onAskChat(`Break down this sentence and save key vocabulary: "${highlighted}"`, {
                  section: "reading",
                  subsection: sub,
                  selected_text: highlighted,
                })
              }
              className="inline-flex items-center gap-1.5 rounded-lg bg-amber-100 border border-amber-300 px-3 py-1.5 text-xs font-semibold text-amber-950 hover:bg-amber-200"
            >
              <Sparkles className="h-3.5 w-3.5" /> Ask Chat about Selection
            </button>
          </div>
        )}
      </div>

      {showErrorReplay ? (
        <ErrorReplayPanel
          section="reading"
          title="Reading · Error Replay"
          onRefreshParent={onSubmitted}
          onAskChat={(prompt, extra) => onAskChat(prompt, extra)}
          onPracticeSimilar={(_sec, subsection) => {
            if (
              subsection === "reading_a_banked_cloze" ||
              subsection === "reading_b_matching" ||
              subsection === "reading_c_careful"
            ) {
              setSub(subsection);
            }
            setShowErrorReplay(false);
          }}
          onNavigateArea={(tab, hint) => {
            if (tab === "reading") {
              if (
                hint === "reading_a_banked_cloze" ||
                hint === "reading_b_matching" ||
                hint === "reading_c_careful"
              ) {
                setSub(hint);
              }
              setShowErrorReplay(false);
            } else {
              onNavigateArea?.(tab, hint);
            }
          }}
        />
      ) : (
        <>
      {scoreBanner && (
        <div className="rounded-lg bg-emerald-50 border border-emerald-200 px-4 py-2.5 text-xs font-semibold text-emerald-800">
          {scoreBanner}
        </div>
      )}

      {/* Reading Audio Read-Aloud Bar */}
      {activePassageText && (
        <div className="rounded-xl border border-indigo-100 bg-indigo-50/40 px-4 py-2.5 space-y-2">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div className="flex flex-wrap items-center gap-2">
              {isThisPassageActive ? (
                <>
                  <button
                    type="button"
                    disabled={audio.isLoading}
                    onClick={() => audio.togglePause()}
                    className="inline-flex items-center gap-1.5 rounded-lg bg-indigo-600 px-3 py-1.5 text-xs font-semibold text-white hover:bg-indigo-700 disabled:opacity-60"
                  >
                    {audio.isLoading ? (
                      <>
                        <Loader2 className="h-3.5 w-3.5 animate-spin" /> Loading Audio...
                      </>
                    ) : audio.isPaused ? (
                      <>
                        <Play className="h-3.5 w-3.5" /> Resume
                      </>
                    ) : (
                      <>
                        <Pause className="h-3.5 w-3.5" /> Pause
                      </>
                    )}
                  </button>
                  <button
                    type="button"
                    onClick={() => audio.stop()}
                    className="inline-flex items-center gap-1 rounded-lg border border-slate-200 bg-white px-2.5 py-1.5 text-xs font-semibold text-slate-700 hover:bg-slate-50"
                  >
                    <Square className="h-3 w-3" /> Stop
                  </button>
                </>
              ) : (
                <button
                  type="button"
                  onClick={() => playReadingText(activePassageAudioSource, activePassageText)}
                  className="inline-flex items-center gap-1.5 rounded-lg bg-indigo-600 px-3 py-1.5 text-xs font-semibold text-white hover:bg-indigo-700"
                >
                  <Volume2 className="h-3.5 w-3.5" /> Read Passage Aloud
                </button>
              )}

              <select
                value={rate}
                aria-label="Reading playback speed"
                onChange={(e) => {
                  const next = Number(e.target.value);
                  setRate(next);
                  audio.setPlaybackRate(next);
                }}
                className="rounded-lg border border-slate-200 bg-white px-2 py-1 text-xs font-semibold text-slate-700"
              >
                {[0.75, 0.85, 1.0, 1.15, 1.25].map((r) => (
                  <option key={r} value={r}>
                    {r}x
                  </option>
                ))}
              </select>

              <select
                value={audio.voicePreset}
                aria-label="Reading voice tone"
                onChange={(e) => audio.setVoicePreset(e.target.value)}
                className="rounded-lg border border-slate-200 bg-white px-2 py-1 text-xs font-medium text-slate-700"
              >
                {audio.voices.map((v) => (
                  <option key={v.id} value={v.id}>
                    {v.name} ({v.accent} · {v.sex})
                  </option>
                ))}
              </select>
            </div>

            {isReadingAudioActive && audio.duration > 0 && (
              <div className="flex items-center gap-2 text-[11px] font-medium text-indigo-800">
                <span>{formatAudioTime(audio.currentTime)}</span>
                <input
                  type="range"
                  min={0}
                  max={audio.duration}
                  step={0.5}
                  value={Math.min(audio.currentTime, audio.duration)}
                  onChange={(e) => audio.seek(Number(e.target.value))}
                  aria-label="Reading audio progress"
                  className="w-28 accent-indigo-600"
                />
                <span>{formatAudioTime(audio.duration)}</span>
              </div>
            )}
          </div>
          {isReadingAudioActive && audio.error && (
            <div className="text-[11px] text-rose-700">{audio.error}</div>
          )}
        </div>
      )}

      {/* Reading C: Careful Reading */}
      {sub === "reading_c_careful" && activeCareful && (
        <div className="grid grid-cols-1 xl:grid-cols-2 gap-5">
          <div
            onMouseUp={captureSelection}
            className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm space-y-3"
          >
            <div className="flex items-center justify-between">
              <div className="flex items-center gap-2 text-xs font-bold text-indigo-700">
                <BookOpen className="h-4 w-4" />
                <span>{activeCareful.title}</span>
              </div>
              <div className="flex items-center gap-1.5">
                <CopyButton text={activeCarefulText} label="Copy Passage" />
                {!similarItem &&
                  carefulPassages.map((_: unknown, i: number) => (
                    <button
                      key={i}
                      onClick={() => setPassageIdx(i)}
                      className={`rounded px-2 py-0.5 text-xs font-semibold ${
                        i === passageIdx ? "bg-indigo-100 text-indigo-800" : "bg-slate-100 text-slate-600"
                      }`}
                    >
                      Passage {i + 1}
                    </button>
                  ))}
              </div>
            </div>
            <p className="text-xs text-slate-400">
              Tip: Highlight any sentence to copy or trigger Highlight-to-Ask in Context Chat.
            </p>
            <div className="text-sm leading-7 text-slate-800 whitespace-pre-line select-text">
              {activeCarefulText}
            </div>
          </div>

          <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm space-y-4">
            {/* eslint-disable-next-line @typescript-eslint/no-explicit-any */}
            {(activeCareful.questions || []).map((q: any) => {
              const fb = feedback[q.number];
              return (
                <div key={q.number} className="rounded-lg border border-slate-200 p-3.5 space-y-2">
                  <div className="text-xs font-bold text-slate-900">
                    Q{q.number}. {q.stem}
                  </div>
                  <div className="space-y-1.5">
                    {Object.entries(q.options || {}).map(([k, v]) => (
                      <div
                        key={k}
                        role="radio"
                        aria-checked={answers[String(q.number)] === k}
                        tabIndex={0}
                        onClick={() => {
                          if (window.getSelection()?.toString().trim()) return;
                          setAnswers((p) => ({ ...p, [String(q.number)]: k }));
                        }}
                        onKeyDown={(e) => {
                          if (e.key === "Enter" || e.key === " ") {
                            e.preventDefault();
                            setAnswers((p) => ({ ...p, [String(q.number)]: k }));
                          }
                        }}
                        className={`w-full cursor-pointer select-text text-left rounded-md border px-2.5 py-1.5 text-xs ${
                          answers[String(q.number)] === k
                            ? "border-indigo-600 bg-indigo-50 font-semibold text-indigo-950"
                            : "border-slate-200 hover:bg-slate-50"
                        }`}
                      >
                        <strong className="mr-1.5">{k}.</strong>
                        {String(v)}
                      </div>
                    ))}
                  </div>
                  {fb && (
                    <div
                      className={`rounded p-2.5 text-xs space-y-1.5 ${
                        fb.is_correct ? "bg-emerald-50 text-emerald-900" : "bg-rose-50 text-rose-900"
                      }`}
                    >
                      <div>
                        <strong>{fb.is_correct ? "Correct" : `Answer: ${fb.correct_answer}`}</strong> —{" "}
                        {fb.explanation}
                      </div>
                      {fb.key_phrase && (
                        <div className="rounded bg-white/70 px-2 py-1 text-[11px] text-slate-800">
                          <strong className="text-indigo-800">Key Phrase in Text:</strong> {fb.key_phrase}
                        </div>
                      )}
                      {fb.search_strategy && (
                        <div className="text-[11px] text-slate-700">
                          <strong className="text-slate-900">Search Strategy:</strong> {fb.search_strategy}
                        </div>
                      )}
                    </div>
                  )}
                </div>
              );
            })}
            <button
              // eslint-disable-next-line @typescript-eslint/no-explicit-any
              onClick={() => handleSubmit((activeCareful.questions || []).map((q: any) => q.number))}
              className="w-full rounded-lg bg-indigo-600 py-2 text-sm font-semibold text-white hover:bg-indigo-700"
            >
              Submit Reading C Answers
            </button>
          </div>
        </div>
      )}

      {/* Reading B: Paragraph Matching */}
      {sub === "reading_b_matching" && readingB && (
        <div className="space-y-4">
          <div
            onMouseUp={captureSelection}
            className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm max-h-[360px] overflow-y-auto space-y-3"
          >
            <div className="flex items-center justify-between">
              <h3 className="text-sm font-bold text-slate-900">{readingB.title}</h3>
              <span className="text-[11px] text-slate-400">Scroll paragraphs independently</span>
            </div>
            {/* eslint-disable-next-line @typescript-eslint/no-explicit-any */}
            {(readingB.paragraphs || []).map((p: any) => {
              const paraSrc = `reading:${activeAnswerExamId}:b:${p.label}`;
              const paraPlaying = audio.activeSource === paraSrc && audio.isPlaying;
              return (
                <div key={p.label} className="flex items-start gap-2 text-xs leading-6 text-slate-700">
                  <button
                    type="button"
                    title={`Read paragraph [${p.label}] aloud`}
                    onClick={() => playReadingText(paraSrc, p.text || "")}
                    className={`mt-0.5 shrink-0 inline-flex items-center gap-0.5 rounded px-1.5 py-0.5 text-[10px] font-bold transition-colors ${
                      paraPlaying
                        ? "bg-indigo-600 text-white"
                        : "bg-indigo-100 text-indigo-800 hover:bg-indigo-200"
                    }`}
                  >
                    {paraPlaying ? <Pause className="h-2.5 w-2.5" /> : <Volume2 className="h-2.5 w-2.5" />}
                    [{p.label}]
                  </button>
                  <p className="flex-1">{p.text}</p>
                </div>
              );
            })}
          </div>

          <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm space-y-3">
            <div className="flex items-center justify-between">
              <span className="text-xs font-bold uppercase tracking-wide text-slate-700">
                Matching Questions ({(readingB.questions || []).length})
              </span>
              <span className="text-[11px] text-slate-400">Scroll questions independently</span>
            </div>
            <div className="max-h-[320px] overflow-y-auto pr-1 space-y-2.5">
              {/* eslint-disable-next-line @typescript-eslint/no-explicit-any */}
              {(readingB.questions || []).map((q: any) => {
                const fb = feedback[q.number];
                return (
                  <div key={q.number} className="rounded-lg border border-slate-200 p-3 space-y-1.5">
                    <div className="flex items-start justify-between gap-2">
                      <p className="text-xs text-slate-800">
                        <strong>Q{q.number}.</strong> {q.statement}
                      </p>
                      <select
                        value={answers[String(q.number)] || ""}
                        onChange={(e) => setAnswers((p) => ({ ...p, [String(q.number)]: e.target.value }))}
                        className="rounded border border-slate-300 px-2 py-1 text-xs font-semibold"
                      >
                        <option value="">--</option>
                        {/* eslint-disable-next-line @typescript-eslint/no-explicit-any */}
                        {(readingB.paragraphs || []).map((p: any) => (
                          <option key={p.label} value={p.label}>
                            {p.label}
                          </option>
                        ))}
                      </select>
                    </div>
                    {fb && (
                      <div
                        className={`rounded p-2 text-[11px] space-y-1 ${
                          fb.is_correct ? "bg-emerald-50 text-emerald-800" : "bg-rose-50 text-rose-800"
                        }`}
                      >
                        <div>
                          <strong>{fb.is_correct ? "Correct" : `Answer: ${fb.correct_answer}`}</strong> — {fb.explanation}
                        </div>
                        {fb.key_phrase && (
                          <div className="rounded bg-white/70 px-2 py-1 text-slate-800">
                            <strong className="text-indigo-800">Key Phrase in Text:</strong> {fb.key_phrase}
                          </div>
                        )}
                        {fb.search_strategy && (
                          <div className="text-slate-700">
                            <strong className="text-slate-900">Search Strategy:</strong> {fb.search_strategy}
                          </div>
                        )}
                      </div>
                    )}
                  </div>
                );
              })}
            </div>
            <button
              // eslint-disable-next-line @typescript-eslint/no-explicit-any
              onClick={() => handleSubmit((readingB.questions || []).map((q: any) => q.number))}
              className="w-full rounded-lg bg-indigo-600 py-2 text-sm font-semibold text-white hover:bg-indigo-700"
            >
              Submit Reading B Matching
            </button>
          </div>
        </div>
      )}

      {/* Reading A: Banked Cloze */}
      {sub === "reading_a_banked_cloze" && readingA && (
        <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm space-y-4">
          <div onMouseUp={captureSelection} className="text-sm leading-7 text-slate-800 whitespace-pre-line">
            {readingAText}
          </div>
          <div className="rounded-lg bg-slate-50 border border-slate-200 p-3">
            <div className="text-xs font-bold text-slate-700 mb-2">15-Word Bank (A–O)</div>
            <div className="grid grid-cols-3 sm:grid-cols-5 gap-2 text-xs">
              {Object.entries(readingA.word_bank || {}).map(([k, w]) => (
                <div key={k} className="rounded bg-white border border-slate-200 px-2 py-1">
                  <strong>{k})</strong> {String(w)}
                </div>
              ))}
            </div>
          </div>
          <div className="grid grid-cols-2 sm:grid-cols-5 gap-2">
            {/* eslint-disable-next-line @typescript-eslint/no-explicit-any */}
            {(readingA.questions || []).map((q: any) => (
              <div key={q.number} className="flex items-center gap-1.5 rounded border border-slate-200 p-2 text-xs">
                <span className="font-bold">#{q.number}</span>
                <select
                  value={answers[String(q.number)] || ""}
                  onChange={(e) => setAnswers((p) => ({ ...p, [String(q.number)]: e.target.value }))}
                  className="w-full rounded border border-slate-300 px-1 py-0.5 text-xs"
                >
                  <option value="">--</option>
                  {Object.keys(readingA.word_bank || {}).map((k) => (
                    <option key={k} value={k}>
                      {k}
                    </option>
                  ))}
                </select>
              </div>
            ))}
          </div>
          <button
            // eslint-disable-next-line @typescript-eslint/no-explicit-any
            onClick={() => handleSubmit((readingA.questions || []).map((q: any) => q.number))}
            className="rounded-lg bg-indigo-600 px-5 py-2 text-sm font-semibold text-white hover:bg-indigo-700"
          >
            Submit Banked Cloze
          </button>
          {Object.keys(feedback).length > 0 && (
            <div className="space-y-2 pt-2 border-t border-slate-100">
              <div className="text-xs font-bold text-slate-800">Answer Breakdown, Key Phrases &amp; Search Strategy</div>
              {/* eslint-disable-next-line @typescript-eslint/no-explicit-any */}
              {(readingA.questions || []).map((q: any) => {
                const fb = feedback[q.number];
                if (!fb) return null;
                return (
                  <div
                    key={`ra-fb-${q.number}`}
                    className={`rounded-lg p-2.5 text-xs space-y-1 ${
                      fb.is_correct ? "bg-emerald-50 text-emerald-900" : "bg-rose-50 text-rose-900"
                    }`}
                  >
                    <div>
                      <strong>
                        #{q.number} {fb.is_correct ? "Correct" : `Answer: ${fb.correct_answer}`}
                      </strong>{" "}
                      — {fb.explanation}
                    </div>
                    {fb.key_phrase && (
                      <div className="rounded bg-white/70 px-2 py-1 text-[11px] text-slate-800">
                        <strong className="text-indigo-800">Key Phrase in Text:</strong> {fb.key_phrase}
                      </div>
                    )}
                    {fb.search_strategy && (
                      <div className="text-[11px] text-slate-700">
                        <strong className="text-slate-900">Search Strategy:</strong> {fb.search_strategy}
                      </div>
                    )}
                  </div>
                );
              })}
            </div>
          )}
        </div>
      )}
        </>
      )}
    </div>
  );
}
