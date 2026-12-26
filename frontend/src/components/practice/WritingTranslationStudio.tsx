"use client";

import React, { useEffect, useState } from "react";
import { PenTool, Sparkles } from "lucide-react";
import { CopyButton } from "@/components/common/CopyButton";
import { AreaPdcaBar } from "@/components/pdca/AreaPdcaBar";
import { ErrorReplayPanel } from "@/components/practice/ErrorReplayPanel";
import { PracticeSimilarBar } from "@/components/practice/PracticeSimilarBar";
import { api } from "@/lib/api";
import type { MainTab, RubricResult, SimilarPracticeResponse } from "@/lib/types";

interface Props {
  examId: string;
  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  writingData: any;
  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  translationData: any;
  initialSub?: string;
  onAskChat?: (prompt: string) => void;
  onSubmitted: () => void;
  onNavigateArea?: (tab: MainTab, subHint?: string) => void;
}

export function WritingTranslationStudio({
  examId,
  writingData,
  translationData,
  initialSub,
  onAskChat,
  onSubmitted,
  onNavigateArea,
}: Props) {
  const [sub, setSub] = useState<"writing" | "translation">(
    initialSub === "translation" ? "translation" : "writing"
  );
  const [showErrorReplay, setShowErrorReplay] = useState(false);
  const [essay, setEssay] = useState("");
  const [translation, setTranslation] = useState("");
  const [result, setResult] = useState<RubricResult | null>(null);
  const [loading, setLoading] = useState(false);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);
  const [pdcaRefresh, setPdcaRefresh] = useState(0);
  const [similarItem, setSimilarItem] = useState<SimilarPracticeResponse | null>(null);
  const [sampleExpanded, setSampleExpanded] = useState(false);
  const [answersHydrated, setAnswersHydrated] = useState(false);
  const [pointHydrated, setPointHydrated] = useState(false);

  const pointStorageKey = `exam4cet6wai_writing_point_${examId}`;

  useEffect(() => {
    try {
      const raw = window.localStorage.getItem(pointStorageKey);
      if (raw) {
        const parsed = JSON.parse(raw) as { sub?: string };
        if (!initialSub && (parsed.sub === "writing" || parsed.sub === "translation")) {
          setSub(parsed.sub);
        }
      }
    } catch {
      // ignore storage errors
    } finally {
      setPointHydrated(true);
    }
  }, [pointStorageKey, initialSub]);

  useEffect(() => {
    if (!pointHydrated) return;
    try {
      window.localStorage.setItem(pointStorageKey, JSON.stringify({ sub }));
    } catch {
      // ignore storage errors
    }
  }, [pointHydrated, pointStorageKey, sub]);

  const activeAnswerExamId = similarItem ? similarItem.exam_id : examId;

  useEffect(() => {
    let active = true;
    setAnswersHydrated(false);
    api
      .getSavedAnswers(sub, activeAnswerExamId, sub)
      .then((res) => {
        if (!active) return;
        const text = res.saved?.answers?.text;
        if (typeof text === "string" && text.length > 0) {
          if (sub === "writing") setEssay(text);
          else setTranslation(text);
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

  const activeTextValue = sub === "writing" ? essay : translation;
  useEffect(() => {
    if (!answersHydrated || !activeTextValue.trim()) return;
    const id = window.setTimeout(() => {
      api
        .saveAnswers({
          scope: sub,
          exam_id: activeAnswerExamId,
          subsection: sub,
          answers: { text: activeTextValue },
        })
        .catch(() => {});
    }, 600);
    return () => window.clearTimeout(id);
  }, [answersHydrated, activeAnswerExamId, sub, activeTextValue]);

  const activePrompt =
    similarItem && sub === "writing" ? similarItem.payload?.prompt || "" : writingData?.prompt || "";
  const activeChinese =
    similarItem && sub === "translation"
      ? similarItem.payload?.source_chinese || ""
      : translationData?.source_chinese || "";
  const activeRefEnglish =
    similarItem && sub === "translation"
      ? similarItem.payload?.reference_english || ""
      : translationData?.reference_english || "";

  const wordCount = (sub === "writing" ? essay : translation)
    .trim()
    .split(/\s+/)
    .filter(Boolean).length;

  const handleGrade = async () => {
    setLoading(true);
    setErrorMsg(null);
    setSampleExpanded(false);
    const activeExamId = similarItem ? similarItem.exam_id : examId;
    try {
      if (sub === "writing") {
        const r = await api.gradeWriting({
          exam_id: activeExamId,
          prompt: activePrompt,
          essay_text: essay,
          target_band: 500,
        });
        setResult(r);
      } else {
        const r = await api.gradeTranslation({
          exam_id: activeExamId,
          source_chinese: activeChinese,
          translation_text: translation,
          reference_english: activeRefEnglish,
          target_band: 500,
        });
        setResult(r);
      }
      setPdcaRefresh((n) => n + 1);
      onSubmitted();
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : "Failed to grade submission. Please retry.");
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="space-y-5">
      <AreaPdcaBar
        area="writing"
        refreshKey={pdcaRefresh}
        onFocusSubsection={(subsection) => {
          if (subsection === "writing" || subsection === "translation") {
            setSub(subsection);
            setSimilarItem(null);
            setResult(null);
          }
        }}
        onAskChat={onAskChat}
      />
      <PracticeSimilarBar
        section={sub}
        subsection={sub}
        activeSimilar={similarItem}
        highlightPrompt={Boolean(result)}
        onLoaded={(item) => {
          setSimilarItem(item);
          setResult(null);
          setErrorMsg(null);
          if (sub === "writing") setEssay("");
          else setTranslation("");
        }}
        onResetToMain={() => {
          setSimilarItem(null);
          setResult(null);
          setErrorMsg(null);
        }}
      />
      <div className="flex flex-wrap items-center gap-2">
        <button
          onClick={() => {
            setShowErrorReplay(false);
            setSub("writing");
            setSimilarItem(null);
            setResult(null);
          }}
          className={`rounded-lg px-4 py-2 text-sm font-semibold ${
            !showErrorReplay && sub === "writing"
              ? "bg-indigo-600 text-white"
              : "bg-white border border-slate-200 text-slate-700"
          }`}
        >
          Writing (15% · 106.5 pts)
        </button>
        <button
          onClick={() => {
            setShowErrorReplay(false);
            setSub("translation");
            setSimilarItem(null);
            setResult(null);
          }}
          className={`rounded-lg px-4 py-2 text-sm font-semibold ${
            !showErrorReplay && sub === "translation"
              ? "bg-indigo-600 text-white"
              : "bg-white border border-slate-200 text-slate-700"
          }`}
        >
          Translation ZH→EN (15% · 106.5 pts)
        </button>
        <button
          type="button"
          onClick={() => setShowErrorReplay((v) => !v)}
          className={`rounded-lg px-4 py-2 text-sm font-semibold ${
            showErrorReplay
              ? "bg-rose-600 text-white"
              : "bg-rose-50 text-rose-700 border border-rose-200 hover:bg-rose-100"
          }`}
        >
          Error Replay
        </button>
      </div>

      {showErrorReplay ? (
        <ErrorReplayPanel
          section="writing"
          title="Writing & Translation · Error Replay"
          onRefreshParent={onSubmitted}
          onAskChat={(prompt) => onAskChat?.(prompt)}
          onPracticeSimilar={(_sec, subsection) => {
            if (subsection === "writing" || subsection === "translation") {
              setSub(subsection);
            }
            setShowErrorReplay(false);
          }}
          onNavigateArea={(tab, hint) => {
            if (tab === "writing") {
              if (hint === "writing" || hint === "translation") setSub(hint);
              setShowErrorReplay(false);
            } else {
              onNavigateArea?.(tab, hint);
            }
          }}
        />
      ) : (
        <>

      <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm space-y-4">
        <div className="rounded-lg bg-slate-50 border border-slate-200 p-4 text-sm leading-relaxed text-slate-800 select-text">
          <div className="flex items-center justify-between gap-2 mb-1">
            <div className="text-xs font-bold uppercase text-indigo-700 flex items-center gap-1.5">
              <PenTool className="h-3.5 w-3.5" />
              {sub === "writing" ? "CET-6 Writing Prompt (150–200 words)" : "Chinese Source Passage"}
            </div>
            <CopyButton
              text={sub === "writing" ? activePrompt : activeChinese}
              label="Copy Prompt"
            />
          </div>
          {sub === "writing" ? activePrompt : activeChinese}
        </div>

        <textarea
          rows={9}
          value={sub === "writing" ? essay : translation}
          onChange={(e) => (sub === "writing" ? setEssay(e.target.value) : setTranslation(e.target.value))}
          onClick={(e) => {
            if (e.detail === 3) {
              e.preventDefault();
              const el = e.currentTarget;
              el.select();
              requestAnimationFrame(() => el.select());
            }
          }}
          placeholder={
            sub === "writing"
              ? "Write your CET-6 essay here (target 150–200 words)..."
              : "Write your English translation here..."
          }
          className="w-full rounded-lg border border-slate-300 p-3 text-sm leading-relaxed focus:border-indigo-500 focus:outline-none"
        />

        <div className="flex flex-wrap items-center justify-between gap-2">
          <span className="text-xs text-slate-500">
            Word count: <strong>{wordCount}</strong>{" "}
            {sub === "writing" && "(CET-6 target: 150–200 words)"}
            {wordCount < 5 && (
              <span className="ml-1.5 text-amber-700 font-medium">· Write at least 5 words to grade</span>
            )}
          </span>
          <button
            disabled={loading || wordCount < 5}
            onClick={handleGrade}
            className="inline-flex items-center gap-1.5 rounded-lg bg-indigo-600 px-5 py-2 text-sm font-semibold text-white hover:bg-indigo-700 disabled:opacity-50"
          >
            <Sparkles className="h-4 w-4" />
            {loading ? "Grading..." : "Grade & Generate Rubric Diff"}
          </button>
        </div>

        {errorMsg && (
          <div className="rounded-lg border border-rose-200 bg-rose-50 px-3.5 py-2.5 text-xs text-rose-700">
            <strong>Grading error:</strong> {errorMsg}
          </div>
        )}
      </div>

      {result && (
        <div className="rounded-xl border-2 border-indigo-200 bg-white p-5 shadow-sm space-y-4">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div>
              <div className="text-xs font-bold uppercase text-indigo-600">{result.band}</div>
              <div className="text-2xl font-bold text-slate-900">
                {result.score_106_5} <span className="text-sm font-normal text-slate-500">/ 106.5</span>
              </div>
            </div>
            <p className="text-xs text-slate-600 max-w-md">{result.summary}</p>
          </div>

          <div className="space-y-2.5">
            <div className="text-xs font-bold uppercase text-slate-700">Inline Rubric Diff & Live Rewrite Hints</div>
            {result.diffs.map((d, idx) => (
              <div key={idx} className="rounded-lg border border-slate-200 p-3 text-xs space-y-1 select-text">
                <div className="flex items-start justify-between gap-2">
                  <div className="text-rose-700 line-through">{d.original}</div>
                  <CopyButton text={d.improved} label="Copy" />
                </div>
                <div className="text-emerald-800 font-semibold">{d.improved}</div>
                <div className="text-slate-500">{d.reason}</div>
              </div>
            ))}
          </div>

          {(() => {
            const fullSample = (result.upgrade_550_sample || "").trim();
            const sampleWords = fullSample.split(/\s+/).filter(Boolean).length;
            const sentenceMatches = fullSample.match(/[^.!?]+[.!?]+/g) || [];
            const previewSample =
              sentenceMatches.length > 2
                ? sentenceMatches.slice(0, 2).join(" ").trim()
                : fullSample.slice(0, 220).trim();
            const hasMore = fullSample.length > previewSample.length + 10;
            return (
              <div className="rounded-lg bg-indigo-50 border border-indigo-200 p-3.5 text-xs select-text space-y-2">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div className="font-bold text-indigo-900">
                    550-Band Upgrade Sample
                    <span className="ml-1.5 font-normal text-indigo-700">({sampleWords} words)</span>
                  </div>
                  <div className="flex items-center gap-1.5">
                    {hasMore && (
                      <button
                        type="button"
                        onClick={() => setSampleExpanded((v) => !v)}
                        className="rounded-md border border-indigo-300 bg-white px-2.5 py-1 text-[11px] font-semibold text-indigo-700 hover:bg-indigo-100"
                      >
                        {sampleExpanded ? "Collapse" : "Expand Full Text"}
                      </button>
                    )}
                    <CopyButton text={fullSample} label="Copy Full Sample" />
                  </div>
                </div>
                <p className="text-indigo-950 leading-relaxed whitespace-pre-line">
                  {sampleExpanded || !hasMore ? fullSample : `${previewSample}…`}
                </p>
              </div>
            );
          })()}
        </div>
      )}
        </>
      )}
    </div>
  );
}
