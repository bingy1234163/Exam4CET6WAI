"use client";

import React, { useCallback, useEffect, useRef, useState } from "react";
import {
  AlertTriangle,
  Bot,
  CheckCircle2,
  FilePlus2,
  RefreshCw,
  Send,
  Sparkles,
  Trash2,
  Wand2,
} from "lucide-react";
import { api } from "@/lib/api";
import type {
  AdminExamCatalogResponse,
  AdminExamChatAction,
  AdminExamDetail,
} from "@/lib/types";

interface ChatTurn {
  id: string;
  role: "user" | "assistant";
  content: string;
  source?: "llm" | "rule_based";
  actions?: AdminExamChatAction[];
}

const PRESET_TOPICS = [
  "Artificial Intelligence Governance & Higher Education",
  "Urban Carbon Neutrality & Smart Mobility",
  "Biotechnology Ethics & Global Public Health",
  "Digital Economy, Remote Work & Cultural Heritage",
];

const QUICK_PROMPTS = [
  "Summarize current exam status & quality gates",
  "Explain the weakest quality dimension and why",
  "How should we improve this exam and SKILL.md?",
  "Suggest the next high-yield CET-6 exam topic",
];

const DIMENSION_LABELS: Record<string, string> = {
  structural_compliance: "Structural Compliance (25%)",
  length_and_pacing: "Length & Pacing (20%)",
  lexical_and_readability: "Lexical & Readability (20%)",
  distractor_and_answer_quality: "Distractor & Answer Quality (20%)",
  originality_and_authenticity: "Originality & Authenticity (15%)",
};

export function AdminExamStudioTab() {
  const [catalog, setCatalog] = useState<AdminExamCatalogResponse | null>(null);
  const [selectedExamId, setSelectedExamId] = useState<string | null>(null);
  const [detail, setDetail] = useState<AdminExamDetail | null>(null);
  const [loadingList, setLoadingList] = useState(true);
  const [loadingDetail, setLoadingDetail] = useState(false);

  // Generator state
  const [topic, setTopic] = useState(PRESET_TOPICS[0]);
  const [customTitle, setCustomTitle] = useState("");
  const [mode, setMode] = useState<"auto" | "llm" | "offline">("auto");
  const [generating, setGenerating] = useState(false);
  const [enhancing, setEnhancing] = useState(false);
  const [notice, setNotice] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  // AI Chat state
  const [chatScope, setChatScope] = useState<"selected" | "catalog">("selected");
  const [chatInput, setChatInput] = useState("");
  const [chatLoading, setChatLoading] = useState(false);
  const [messages, setMessages] = useState<ChatTurn[]>([
    {
      id: "welcome",
      role: "assistant",
      content:
        "Welcome to the **Exam Generation AI Advisor**. Select any exam on the left to inspect its 5-dimension CET-6 quality metrics, or ask me to explain status, diagnose gate failures, enhance `SKILL.md`, or plan your next exam.",
    },
  ]);
  const chatEndRef = useRef<HTMLDivElement | null>(null);

  const loadDetail = useCallback(async (examId: string) => {
    setLoadingDetail(true);
    try {
      const d = await api.adminGetExamDetail(examId);
      setDetail(d);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Failed to inspect exam");
    } finally {
      setLoadingDetail(false);
    }
  }, []);

  const loadCatalog = useCallback(
    async (preferExamId?: string) => {
      setLoadingList(true);
      setError(null);
      try {
        const res = await api.adminListExams();
        setCatalog(res);
        const targetId =
          preferExamId ||
          (selectedExamId && res.exams.some((x) => x.id === selectedExamId)
            ? selectedExamId
            : res.exams[0]?.id || null);
        setSelectedExamId(targetId);
        if (targetId) {
          void loadDetail(targetId);
        } else {
          setDetail(null);
        }
      } catch (e) {
        setError(e instanceof Error ? e.message : "Failed to load exam catalog");
      } finally {
        setLoadingList(false);
      }
    },
    [selectedExamId, loadDetail]
  );

  useEffect(() => {
    void loadCatalog();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  useEffect(() => {
    chatEndRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages, chatLoading]);

  const handleGenerate = async (overrideTopic?: string) => {
    const useTopic = (overrideTopic ?? topic).trim();
    if (!useTopic) return;
    setGenerating(true);
    setError(null);
    setNotice(null);
    try {
      const res = await api.adminGenerateExam({
        topic: useTopic,
        mode,
        title: customTitle.trim(),
      });
      setCustomTitle("");
      const msg =
        `Generated "${res.exam.title}" (${res.used_mode}) — Quality ${res.exam.quality_score}/100 (Grade ${res.exam.grade}).` +
        (res.fallback_note ? ` ${res.fallback_note}` : "");
      setNotice(msg);
      await loadCatalog(res.exam.id);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Exam generation failed");
    } finally {
      setGenerating(false);
    }
  };

  const handleEnhanceSkill = async (examIds?: string[]) => {
    setEnhancing(true);
    setError(null);
    setNotice(null);
    try {
      const res = await api.adminEnhanceExamSkill({
        exam_ids: examIds && examIds.length > 0 ? examIds : selectedExamId ? [selectedExamId] : [],
        use_llm: Boolean(catalog?.summary.llm_configured),
      });
      if (res.status === "enhanced") {
        setNotice(
          `SKILL.md enhanced from v${res.from_version} → v${res.to_version} (${res.added_rules.length} new rule(s) locked in).`
        );
      } else {
        setNotice(res.message || `SKILL.md v${res.version} already covers all diagnosed rules.`);
      }
      await loadCatalog(selectedExamId || undefined);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Failed to enhance SKILL.md");
    } finally {
      setEnhancing(false);
    }
  };

  const handleDeleteExam = async (examId: string, title: string) => {
    if (!window.confirm(`Delete exam "${title}" from the catalog?`)) return;
    setError(null);
    setNotice(null);
    try {
      await api.adminDeleteExam(examId);
      setNotice(`Deleted exam "${title}".`);
      await loadCatalog();
    } catch (e) {
      setError(e instanceof Error ? e.message : "Failed to delete exam");
    }
  };

  const sendChat = async (promptOverride?: string, forceExamId?: string | null) => {
    const text = (promptOverride ?? chatInput).trim();
    if (!text || chatLoading) return;

    const scopedExamId =
      forceExamId !== undefined
        ? forceExamId
        : chatScope === "selected"
          ? selectedExamId
          : null;

    const userTurn: ChatTurn = {
      id: `u-${Date.now()}`,
      role: "user",
      content: text,
    };
    const nextHistory = [...messages, userTurn];
    setMessages(nextHistory);
    if (!promptOverride) setChatInput("");
    setChatLoading(true);
    setError(null);

    try {
      const res = await api.adminExamChat({
        message: text,
        exam_id: scopedExamId,
        history: nextHistory
          .filter((m) => m.id !== "welcome")
          .slice(-8)
          .map((m) => ({ role: m.role, content: m.content })),
      });
      setMessages((prev) => [
        ...prev,
        {
          id: `a-${Date.now()}`,
          role: "assistant",
          content: res.reply,
          source: res.source,
          actions: res.suggested_actions,
        },
      ]);
    } catch (e) {
      setMessages((prev) => [
        ...prev,
        {
          id: `e-${Date.now()}`,
          role: "assistant",
          content: `Error: ${e instanceof Error ? e.message : "Failed to reach Exam Studio AI"}`,
        },
      ]);
    } finally {
      setChatLoading(false);
    }
  };

  const handleChatAction = async (act: AdminExamChatAction) => {
    if (act.type === "enhance_skill") {
      await handleEnhanceSkill(act.exam_id ? [act.exam_id] : undefined);
    } else if (act.type === "generate_exam") {
      if (act.topic) setTopic(act.topic);
      await handleGenerate(act.topic || topic);
    }
  };

  return (
    <div className="space-y-4">
      {error && (
        <div className="rounded-lg border border-rose-200 bg-rose-50 px-3 py-2 text-xs text-rose-700">
          {error}
        </div>
      )}
      {notice && (
        <div className="rounded-lg border border-emerald-200 bg-emerald-50 px-3 py-2 text-xs text-emerald-700">
          {notice}
        </div>
      )}

      {/* Top KPI Summary */}
      {catalog && (
        <div className="grid grid-cols-2 gap-3 lg:grid-cols-5">
          {[
            { label: "Total Exams", value: catalog.summary.total_exams, sub: "Available in app" },
            {
              label: "Quality Gates Passed",
              value: `${catalog.summary.passed_gates_count}/${catalog.summary.total_exams}`,
              sub: "All 6 CET-6 gates",
            },
            {
              label: "Avg Quality Score",
              value: `${catalog.summary.avg_quality_score}/100`,
              sub: "5-dimension engine",
            },
            {
              label: "Student Attempts",
              value: catalog.summary.total_attempts,
              sub: "Across catalog",
            },
            {
              label: "Generator Skill",
              value: `v${catalog.summary.skill_version}`,
              sub: catalog.summary.llm_configured
                ? `LLM: ${catalog.summary.llm_model}`
                : "Offline calibrated",
            },
          ].map((k) => (
            <div key={k.label} className="rounded-xl border border-slate-200 bg-white p-3">
              <div className="text-[11px] font-medium text-slate-500">{k.label}</div>
              <div className="mt-1 text-lg font-extrabold text-slate-900">{k.value}</div>
              <div className="text-[11px] text-slate-400">{k.sub}</div>
            </div>
          ))}
        </div>
      )}

      {/* Main Split Workspace: Left = Generator + Catalog + Inspector | Right = AI Advisor Chat */}
      <div className="grid grid-cols-1 gap-4 xl:grid-cols-12">
        {/* LEFT 7 COLS */}
        <div className="space-y-4 xl:col-span-7">
          {/* Exam Generator Form */}
          <div className="rounded-xl border border-slate-200 bg-white p-4 space-y-3">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div className="flex items-center gap-2">
                <FilePlus2 className="h-4 w-4 text-indigo-600" />
                <h2 className="text-sm font-bold text-slate-900">Generate New CET-6 Mock Exam</h2>
              </div>
              <div className="flex items-center gap-2">
                <button
                  type="button"
                  disabled={enhancing}
                  onClick={() => void handleEnhanceSkill()}
                  className="inline-flex items-center gap-1 rounded-lg border border-amber-200 bg-amber-50 px-2.5 py-1 text-xs font-semibold text-amber-800 hover:bg-amber-100 disabled:opacity-50"
                >
                  <Wand2 className="h-3.5 w-3.5" />
                  {enhancing ? "Enhancing..." : "Enhance SKILL.md"}
                </button>
                <button
                  type="button"
                  onClick={() => void loadCatalog()}
                  className="inline-flex items-center gap-1 rounded-lg border border-slate-200 bg-white px-2.5 py-1 text-xs font-semibold text-slate-700 hover:bg-slate-50"
                >
                  <RefreshCw className="h-3.5 w-3.5" /> Refresh
                </button>
              </div>
            </div>

            <div className="grid grid-cols-1 gap-2 sm:grid-cols-3">
              <label className="sm:col-span-2 block space-y-1 text-xs">
                <span className="font-semibold text-slate-700">Exam Theme / Topic</span>
                <input
                  type="text"
                  value={topic}
                  onChange={(e) => setTopic(e.target.value)}
                  placeholder="e.g., AI Governance, Urban Sustainability, Academic Research"
                  className="w-full rounded-lg border border-slate-300 px-2.5 py-1.5 text-xs"
                />
              </label>
              <label className="block space-y-1 text-xs">
                <span className="font-semibold text-slate-700">Engine Mode</span>
                <select
                  value={mode}
                  onChange={(e) => setMode(e.target.value as "auto" | "llm" | "offline")}
                  className="w-full rounded-lg border border-slate-300 bg-white px-2.5 py-1.5 text-xs"
                >
                  <option value="auto">Auto (LLM → Offline)</option>
                  <option value="llm">LLM Only (Kimi)</option>
                  <option value="offline">Offline Calibrated (Instant)</option>
                </select>
              </label>
            </div>

            <div className="flex flex-wrap items-center gap-1.5">
              {PRESET_TOPICS.map((t) => (
                <button
                  key={t}
                  type="button"
                  onClick={() => setTopic(t)}
                  className="rounded-full border border-slate-200 bg-slate-50 px-2.5 py-0.5 text-[11px] text-slate-600 hover:border-indigo-300 hover:bg-indigo-50 hover:text-indigo-700"
                >
                  {t}
                </button>
              ))}
            </div>

            <div className="flex flex-wrap items-center gap-2">
              <input
                type="text"
                value={customTitle}
                onChange={(e) => setCustomTitle(e.target.value)}
                placeholder="Optional custom title (leave blank for auto-title)"
                className="flex-1 min-w-[200px] rounded-lg border border-slate-300 px-2.5 py-1.5 text-xs"
              />
              <button
                type="button"
                disabled={generating || !topic.trim()}
                onClick={() => void handleGenerate()}
                className="inline-flex items-center gap-1.5 rounded-lg bg-indigo-600 px-4 py-1.5 text-xs font-semibold text-white hover:bg-indigo-700 disabled:opacity-50"
              >
                <Sparkles className="h-3.5 w-3.5" />
                {generating ? "Generating & Assessing..." : "Generate & Save Exam"}
              </button>
            </div>
          </div>

          {/* Exam Catalog Table */}
          <div className="rounded-xl border border-slate-200 bg-white p-4 space-y-2.5">
            <h3 className="text-xs font-bold uppercase tracking-wide text-slate-600">
              Exam Catalog & Live Quality Status ({catalog?.exams.length || 0})
            </h3>
            {loadingList && !catalog ? (
              <div className="py-6 text-center text-xs text-slate-400">Assessing exam catalog...</div>
            ) : (
              <div className="overflow-x-auto">
                <table className="w-full text-left text-xs">
                  <thead className="border-b border-slate-200 text-[11px] text-slate-500">
                    <tr>
                      <th className="py-2 pr-2">Exam</th>
                      <th className="py-2 px-2">Quality</th>
                      <th className="py-2 px-2">Gates</th>
                      <th className="py-2 px-2">Attempts</th>
                      <th className="py-2 pl-2 text-right">Actions</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-100">
                    {(catalog?.exams || []).map((ex) => {
                      const active = ex.id === selectedExamId;
                      return (
                        <tr
                          key={ex.id}
                          onClick={() => {
                            setSelectedExamId(ex.id);
                            void loadDetail(ex.id);
                          }}
                          className={`cursor-pointer transition-colors ${
                            active ? "bg-indigo-50/70" : "hover:bg-slate-50"
                          }`}
                        >
                          <td className="py-2 pr-2">
                            <div className="font-semibold text-slate-900">{ex.title}</div>
                            <div className="text-[11px] text-slate-500">
                              {ex.id} · {ex.source}
                            </div>
                          </td>
                          <td className="py-2 px-2 whitespace-nowrap">
                            <span className="font-bold text-slate-900">{ex.quality_score}</span>
                            <span className="ml-1 rounded bg-slate-100 px-1.5 py-0.5 text-[10px] font-bold text-slate-700">
                              {ex.grade}
                            </span>
                          </td>
                          <td className="py-2 px-2 whitespace-nowrap">
                            {ex.passed ? (
                              <span className="inline-flex items-center gap-1 rounded-full bg-emerald-100 px-2 py-0.5 text-[10px] font-semibold text-emerald-800">
                                <CheckCircle2 className="h-3 w-3" /> Passed
                              </span>
                            ) : (
                              <span className="inline-flex items-center gap-1 rounded-full bg-amber-100 px-2 py-0.5 text-[10px] font-semibold text-amber-800">
                                <AlertTriangle className="h-3 w-3" /> {ex.recommendations_count} fix(es)
                              </span>
                            )}
                          </td>
                          <td className="py-2 px-2 whitespace-nowrap text-slate-600">
                            {ex.attempts_count}
                            {ex.attempts_count > 0 && (
                              <span className="ml-1 text-[10px] text-slate-400">
                                (avg {ex.avg_score_710})
                              </span>
                            )}
                          </td>
                          <td
                            className="py-2 pl-2 text-right whitespace-nowrap space-x-1"
                            onClick={(e) => e.stopPropagation()}
                          >
                            <button
                              type="button"
                              onClick={() => {
                                setSelectedExamId(ex.id);
                                setChatScope("selected");
                                void loadDetail(ex.id);
                                void sendChat(
                                  `Inspect exam "${ex.title}" (${ex.id}): explain its status, quality dimensions, and concrete ways to improve it.`,
                                  ex.id
                                );
                              }}
                              className="rounded border border-indigo-200 bg-indigo-50 px-2 py-0.5 text-[11px] font-semibold text-indigo-700 hover:bg-indigo-100"
                            >
                              Discuss
                            </button>
                            {(catalog?.exams.length || 0) > 1 && (
                              <button
                                type="button"
                                onClick={() => void handleDeleteExam(ex.id, ex.title)}
                                title="Delete exam"
                                className="rounded border border-rose-200 bg-white p-1 text-rose-600 hover:bg-rose-50"
                              >
                                <Trash2 className="h-3 w-3" />
                              </button>
                            )}
                          </td>
                        </tr>
                      );
                    })}
                  </tbody>
                </table>
              </div>
            )}
          </div>

          {/* Selected Exam 5-Dimension Quality Inspector */}
          {detail && (
            <div className="rounded-xl border border-slate-200 bg-white p-4 space-y-3">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div>
                  <h3 className="text-sm font-bold text-slate-900">
                    Quality Inspector · {detail.title}
                  </h3>
                  <div className="text-[11px] text-slate-500">
                    Overall {detail.assessment.overall_score}/100 (Grade {detail.assessment.grade}) ·{" "}
                    {detail.assessment.passed ? "All 6 Gates Passed" : "Action Needed"}
                  </div>
                </div>
                {loadingDetail && <span className="text-[11px] text-slate-400">Refreshing...</span>}
              </div>

              <div className="space-y-2">
                {Object.entries(DIMENSION_LABELS).map(([key, label]) => {
                  const score = Number(detail.assessment.dimensions[key]?.score ?? 0);
                  const barColor =
                    score >= 85 ? "bg-emerald-500" : score >= 75 ? "bg-amber-500" : "bg-rose-500";
                  return (
                    <div key={key} className="space-y-0.5 text-xs">
                      <div className="flex items-center justify-between">
                        <span className="font-medium text-slate-700">{label}</span>
                        <span className="font-bold text-slate-900">{score.toFixed(1)}/100</span>
                      </div>
                      <div className="h-2 w-full overflow-hidden rounded-full bg-slate-100">
                        <div
                          className={`h-full rounded-full ${barColor}`}
                          style={{ width: `${Math.min(100, Math.max(0, score))}%` }}
                        />
                      </div>
                    </div>
                  );
                })}
              </div>

              {/* Section Content Snapshot */}
              <div className="rounded-lg border border-slate-100 bg-slate-50 p-3 text-[11px] text-slate-600 space-y-1">
                <div>
                  <strong className="text-slate-800">Writing:</strong>{" "}
                  {detail.section_summary.writing_topic || "—"}
                </div>
                <div>
                  <strong className="text-slate-800">Reading B:</strong>{" "}
                  {detail.section_summary.reading_b_title || "—"} ·{" "}
                  <strong className="text-slate-800">Reading C:</strong>{" "}
                  {detail.section_summary.reading_c_titles.join(" / ") || "—"}
                </div>
                <div>
                  <strong className="text-slate-800">Translation:</strong>{" "}
                  {detail.section_summary.translation_snippet || "—"}
                </div>
              </div>

              {/* Recommendations */}
              {detail.assessment.recommendations.length > 0 ? (
                <div className="space-y-1.5">
                  <div className="flex items-center justify-between">
                    <span className="text-xs font-bold text-slate-800">
                      Diagnostics & Improvement Recommendations ({detail.assessment.recommendations.length})
                    </span>
                    <button
                      type="button"
                      disabled={enhancing}
                      onClick={() => void handleEnhanceSkill([detail.id])}
                      className="rounded border border-amber-200 bg-amber-50 px-2 py-0.5 text-[11px] font-semibold text-amber-800 hover:bg-amber-100"
                    >
                      Apply to SKILL.md
                    </button>
                  </div>
                  {detail.assessment.recommendations.map((rec, idx) => (
                    <div
                      key={`${rec.rule_id}-${idx}`}
                      className="rounded-lg border border-amber-200 bg-amber-50/60 px-2.5 py-1.5 text-[11px] text-amber-900"
                    >
                      <span className="font-bold uppercase">[{rec.severity}]</span>{" "}
                      <span className="font-semibold">{rec.dimension}:</span> {rec.message}
                    </div>
                  ))}
                </div>
              ) : (
                <div className="rounded-lg border border-emerald-200 bg-emerald-50 px-3 py-2 text-xs text-emerald-800">
                  All 5 quality dimensions and 6 CET-6 gates passed with zero blocking recommendations.
                </div>
              )}
            </div>
          )}
        </div>

        {/* RIGHT 5 COLS: AI CHAT ADVISOR */}
        <div className="xl:col-span-5">
          <div className="sticky top-4 flex h-[680px] flex-col rounded-xl border border-slate-200 bg-white shadow-sm">
            {/* Chat Header */}
            <div className="flex items-center justify-between border-b border-slate-200 px-3.5 py-2.5">
              <div className="flex items-center gap-2">
                <div className="flex h-7 w-7 items-center justify-center rounded-lg bg-indigo-600 text-white">
                  <Bot className="h-4 w-4" />
                </div>
                <div>
                  <div className="text-xs font-bold text-slate-900">Exam Studio AI Advisor</div>
                  <div className="text-[10px] text-slate-500">
                    Discuss status, explain metrics & improve exams
                  </div>
                </div>
              </div>
              <div className="flex rounded-lg border border-slate-200 bg-slate-50 p-0.5 text-[10px] font-semibold">
                <button
                  type="button"
                  onClick={() => setChatScope("selected")}
                  className={`rounded px-2 py-0.5 ${
                    chatScope === "selected" ? "bg-white text-indigo-700 shadow-sm" : "text-slate-600"
                  }`}
                >
                  Selected Exam
                </button>
                <button
                  type="button"
                  onClick={() => setChatScope("catalog")}
                  className={`rounded px-2 py-0.5 ${
                    chatScope === "catalog" ? "bg-white text-indigo-700 shadow-sm" : "text-slate-600"
                  }`}
                >
                  All Exams
                </button>
              </div>
            </div>

            {/* Context Pill + Quick Prompts */}
            <div className="border-b border-slate-100 bg-slate-50/70 px-3.5 py-2 space-y-1.5">
              <div className="text-[11px] text-slate-600">
                <span className="font-semibold text-slate-800">Context:</span>{" "}
                {chatScope === "selected" && detail
                  ? `${detail.title} (${detail.assessment.overall_score}/100, Grade ${detail.assessment.grade})`
                  : `Full Catalog (${catalog?.summary.total_exams || 0} exams)`}
              </div>
              <div className="flex flex-wrap gap-1">
                {QUICK_PROMPTS.map((q) => (
                  <button
                    key={q}
                    type="button"
                    disabled={chatLoading}
                    onClick={() => void sendChat(q)}
                    className="rounded-full border border-slate-200 bg-white px-2 py-0.5 text-[10px] font-medium text-slate-700 hover:border-indigo-300 hover:text-indigo-700 disabled:opacity-50"
                  >
                    {q}
                  </button>
                ))}
              </div>
            </div>

            {/* Messages */}
            <div className="flex-1 overflow-y-auto p-3.5 space-y-3">
              {messages.map((m) => (
                <div
                  key={m.id}
                  className={`flex flex-col ${m.role === "user" ? "items-end" : "items-start"}`}
                >
                  <div
                    className={`max-w-[92%] whitespace-pre-wrap rounded-xl px-3 py-2 text-xs leading-relaxed ${
                      m.role === "user"
                        ? "bg-indigo-600 text-white"
                        : "border border-slate-200 bg-slate-50 text-slate-800"
                    }`}
                  >
                    {m.content}
                  </div>
                  {m.role === "assistant" && m.actions && m.actions.length > 0 && (
                    <div className="mt-1.5 flex flex-wrap gap-1.5">
                      {m.actions.map((act, idx) => (
                        <button
                          key={`${m.id}-act-${idx}`}
                          type="button"
                          disabled={generating || enhancing}
                          onClick={() => void handleChatAction(act)}
                          className="inline-flex items-center gap-1 rounded-lg border border-indigo-200 bg-indigo-50 px-2.5 py-1 text-[11px] font-semibold text-indigo-700 hover:bg-indigo-100 disabled:opacity-50"
                        >
                          <Sparkles className="h-3 w-3" />
                          {act.label}
                        </button>
                      ))}
                    </div>
                  )}
                </div>
              ))}
              {chatLoading && (
                <div className="text-xs italic text-slate-400">Analyzing exam metrics...</div>
              )}
              <div ref={chatEndRef} />
            </div>

            {/* Input */}
            <form
              onSubmit={(e) => {
                e.preventDefault();
                void sendChat();
              }}
              className="flex items-center gap-2 border-t border-slate-200 p-2.5"
            >
              <input
                type="text"
                value={chatInput}
                onChange={(e) => setChatInput(e.target.value)}
                placeholder="Ask about exam status, quality gates, or how to improve..."
                className="flex-1 rounded-lg border border-slate-300 px-3 py-1.5 text-xs focus:border-indigo-500 focus:outline-none"
              />
              <button
                type="submit"
                disabled={chatLoading || !chatInput.trim()}
                className="inline-flex items-center gap-1 rounded-lg bg-indigo-600 px-3 py-1.5 text-xs font-semibold text-white hover:bg-indigo-700 disabled:opacity-50"
              >
                <Send className="h-3.5 w-3.5" /> Send
              </button>
            </form>
          </div>
        </div>
      </div>
    </div>
  );
}
