"use client";

import React, { useCallback, useEffect, useRef, useState } from "react";
import {
  ArrowLeft,
  BookMarked,
  Headphones,
  History,
  Loader2,
  Mic,
  MicOff,
  Minimize2,
  Pause,
  Play,
  Repeat,
  Send,
  Sparkles,
  Square,
  Trash2,
  Volume2,
  VolumeX,
} from "lucide-react";
import { CopyButton } from "@/components/common/CopyButton";
import { api } from "@/lib/api";
import { useAudioCoordinator } from "@/lib/audio";
import type { ChatContextPayload, ChatExchangeSummary, ChatMessage, ChatWidget } from "@/lib/types";

interface Props {
  context: ChatContextPayload;
  externalPrompt: { id: number; text: string } | null;
  onVocabSaved: () => void;
  canMinimize?: boolean;
  onMinimize?: () => void;
}

export function ContextChatPanel({
  context,
  externalPrompt,
  onVocabSaved,
  canMinimize = false,
  onMinimize,
}: Props) {
  const audio = useAudioCoordinator();
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [historyTitles, setHistoryTitles] = useState<ChatExchangeSummary[]>([]);
  const [retentionDays, setRetentionDays] = useState<number>(30);
  const [showHistory, setShowHistory] = useState<boolean>(false);
  const [viewingExchange, setViewingExchange] = useState<ChatExchangeSummary | null>(null);
  const [input, setInput] = useState("");
  const [sending, setSending] = useState(false);
  const [voiceReply, setVoiceReply] = useState(true);
  const [listeningMic, setListeningMic] = useState(false);
  const [drillSelections, setDrillSelections] = useState<Record<string, string>>({});
  const [savedWords, setSavedWords] = useState<Record<string, boolean>>({});
  const [clipFocusOverride, setClipFocusOverride] = useState<Record<string, number>>({});
  const [quota, setQuota] = useState<{
    is_pro: boolean;
    unlimited: boolean;
    remaining_seconds: number | null;
    exceeded: boolean;
  } | null>(null);
  const bottomRef = useRef<HTMLDivElement | null>(null);
  const lastExtIdRef = useRef<number>(0);

  const loadAreaHistory = useCallback(async (tab: string) => {
    try {
      const [res, q] = await Promise.all([api.getChatHistory(tab, 2), api.getChatQuota()]);
      setMessages(res.messages);
      setHistoryTitles(res.history_titles || []);
      setRetentionDays(res.retention_days || 30);
      setQuota(q);
    } catch {
      // ignore transient load failure
    }
  }, []);

  useEffect(() => {
    setShowHistory(false);
    setViewingExchange(null);
    void loadAreaHistory(context.active_tab);
  }, [context.active_tab, loadAreaHistory]);

  const handleRetentionChange = async (days: number) => {
    setRetentionDays(days);
    try {
      await api.updateProfile({ chat_retention_days: days });
      await loadAreaHistory(context.active_tab);
    } catch {
      // ignore
    }
  };

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages, viewingExchange]);

  const sendPrompt = async (text: string) => {
    const trimmed = text.trim();
    if (!trimmed || sending) return;
    setSending(true);
    setShowHistory(false);
    setViewingExchange(null);
    setInput("");
    const optimistic: ChatMessage = {
      id: `local-${Date.now()}`,
      role: "user",
      content: trimmed,
      created_at: new Date().toISOString(),
    };
    setMessages((prev) => [...prev, optimistic]);
    try {
      const reply = await api.sendChat({
        message: trimmed,
        context,
        voice_mode: voiceReply,
      });
      setMessages((prev) => [...prev, reply]);
      void loadAreaHistory(context.active_tab);
      if (voiceReply && reply.audio_clip?.text) {
        audio.speak(`chat-reply-${reply.id}`, reply.audio_clip.text, {
          rate: reply.audio_clip.speed || 1.0,
        });
      }
    } catch (err) {
      const msg = err instanceof Error ? err.message : "Failed to send message.";
      setMessages((prev) => [
        ...prev,
        {
          id: `err-${Date.now()}`,
          role: "assistant",
          content: msg,
          created_at: new Date().toISOString(),
        },
      ]);
      void loadAreaHistory(context.active_tab);
    } finally {
      setSending(false);
    }
  };

  useEffect(() => {
    if (externalPrompt && externalPrompt.id !== lastExtIdRef.current) {
      lastExtIdRef.current = externalPrompt.id;
      void sendPrompt(externalPrompt.text);
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [externalPrompt]);

  const toggleVoiceInput = () => {
    if (typeof window === "undefined") return;
    // eslint-disable-next-line @typescript-eslint/no-explicit-any
    const SR = (window as any).SpeechRecognition || (window as any).webkitSpeechRecognition;
    if (!SR) {
      setInput("Replay the lecture clip and explain the contrast signpost");
      return;
    }
    const rec = new SR();
    rec.lang = "en-US";
    rec.interimResults = false;
    rec.onstart = () => setListeningMic(true);
    rec.onend = () => setListeningMic(false);
    // eslint-disable-next-line @typescript-eslint/no-explicit-any
    rec.onresult = (e: any) => {
      const transcript = e.results?.[0]?.[0]?.transcript || "";
      if (transcript) void sendPrompt(transcript);
    };
    rec.start();
  };

  const renderWidget = (w: ChatWidget, msgId: string, idx: number) => {
    const wKey = `${msgId}-${idx}`;
    if (w.type === "listening_clip") {
      const p = w.payload;
      // eslint-disable-next-line @typescript-eslint/no-explicit-any
      const lines: any[] = p.script_lines || [];
      // eslint-disable-next-line @typescript-eslint/no-explicit-any
      const evidenceItems: any[] = p.evidence_items || [];
      const activeFocusIdx =
        clipFocusOverride[wKey] !== undefined ? clipFocusOverride[wKey] : (p.focus_line_index ?? 0);
      const activeEvidence =
        evidenceItems.find((e) => e.line_index === activeFocusIdx) || p.focused_question || null;
      const isClipActive =
        (audio.isPlaying || audio.isPaused || audio.isLoading) &&
        audio.activeSource?.startsWith(`chat-clip-${wKey}`);
      return (
        <div key={wKey} className="mt-2 rounded-lg border border-indigo-200 bg-indigo-50/70 p-3 space-y-2">
          <div className="flex flex-wrap items-center justify-between gap-1.5">
            <span className="text-xs font-bold text-indigo-900 flex items-center gap-1.5 select-text">
              <Headphones className="h-3.5 w-3.5 shrink-0" /> {p.title}
            </span>
            <div className="flex items-center gap-1">
              {isClipActive && !audio.isLoading && (
                <button
                  onClick={audio.togglePause}
                  className="inline-flex items-center gap-1 rounded bg-amber-500 px-2 py-0.5 text-[10px] font-semibold text-white hover:bg-amber-600"
                >
                  {audio.isPaused ? <Play className="h-2.5 w-2.5" /> : <Pause className="h-2.5 w-2.5" />}
                  {audio.isPaused ? "Resume" : "Pause"}
                </button>
              )}
              {isClipActive && (
                <button
                  onClick={audio.stop}
                  className="inline-flex items-center gap-1 rounded bg-rose-600 px-2 py-0.5 text-[10px] font-semibold text-white hover:bg-rose-700"
                >
                  <Square className="h-2.5 w-2.5" /> Stop
                </button>
              )}
            </div>
          </div>

          {evidenceItems.length > 0 && (
            <div className="flex flex-wrap items-center gap-1">
              {evidenceItems.map((ev) => {
                const isSelected = ev.line_index === activeFocusIdx;
                const targetLine = lines[ev.line_index];
                return (
                  <button
                    key={ev.question_number}
                    type="button"
                    onClick={() => {
                      setClipFocusOverride((prev) => ({ ...prev, [wKey]: ev.line_index }));
                      if (targetLine?.text) {
                        audio.speak(`chat-clip-${wKey}-${ev.line_index}`, targetLine.text, { rate: 0.9 });
                      }
                    }}
                    className={`rounded-full px-2 py-0.5 text-[10px] font-semibold border transition-colors ${
                      isSelected
                        ? "bg-indigo-600 text-white border-indigo-600"
                        : ev.missed
                        ? "bg-rose-50 text-rose-700 border-rose-200 hover:bg-rose-100"
                        : "bg-white text-indigo-700 border-indigo-200 hover:bg-indigo-50"
                    }`}
                    title={`Jump to Q${ev.question_number} answer evidence (${ev.priority_label})`}
                  >
                    Q{ev.question_number} {ev.missed ? "Missed" : "Evidence"}
                  </button>
                );
              })}
            </div>
          )}

          {activeEvidence && (
            <div className="rounded bg-white/90 border border-indigo-200 px-2.5 py-1.5 text-[11px] text-slate-700 select-text">
              <span className="font-bold text-indigo-800">
                Q{activeEvidence.question_number} ({activeEvidence.priority_label}):
              </span>{" "}
              Answer <strong>{activeEvidence.answer}</strong>
              {activeEvidence.answer_text ? ` — ${activeEvidence.answer_text}` : ""}
            </div>
          )}

          <div className="space-y-1 max-h-44 overflow-y-auto">
            {lines.map((ln) => {
              const focused = ln.index === activeFocusIdx;
              return (
                <div
                  key={ln.index}
                  className={`flex items-start justify-between gap-2 rounded p-1.5 text-[11px] ${
                    focused ? "bg-white border border-indigo-400 font-medium text-indigo-950" : "text-slate-700"
                  }`}
                >
                  <span className="select-text">
                    <span className="font-mono text-[10px] text-slate-400 mr-1">#{ln.index + 1}</span>
                    {focused && (
                      <span className="mr-1 rounded bg-indigo-100 px-1 py-0.5 text-[9px] font-bold text-indigo-700">
                        KEY
                      </span>
                    )}
                    {ln.text}
                  </span>
                  <div className="shrink-0 flex gap-1">
                    <button
                      onClick={() => {
                        setClipFocusOverride((prev) => ({ ...prev, [wKey]: ln.index }));
                        audio.speak(`chat-clip-${wKey}-${ln.index}`, ln.text, { rate: 0.9 });
                      }}
                      className="rounded bg-indigo-600 px-1.5 py-0.5 text-[10px] text-white"
                      title="Play line"
                    >
                      <Play className="h-2.5 w-2.5" />
                    </button>
                    <button
                      onClick={() => {
                        setClipFocusOverride((prev) => ({ ...prev, [wKey]: ln.index }));
                        audio.speak(`chat-clip-${wKey}-${ln.index}`, ln.text, { rate: 0.85, loop: true });
                      }}
                      className="rounded border border-indigo-300 bg-white px-1.5 py-0.5 text-[10px] text-indigo-700"
                      title="Loop line at 0.85x"
                    >
                      <Repeat className="h-2.5 w-2.5" />
                    </button>
                  </div>
                </div>
              );
            })}
          </div>
        </div>
      );
    }

    if (w.type === "micro_drill") {
      const p = w.payload;
      return (
        <div key={wKey} className="mt-2 rounded-lg border border-emerald-200 bg-emerald-50/60 p-3 space-y-2.5">
          <div className="text-xs font-bold text-emerald-950">{p.title}</div>
          {/* eslint-disable-next-line @typescript-eslint/no-explicit-any */}
          {(p.questions || []).map((q: any) => {
            const qk = `${wKey}-q${q.question_number}`;
            const chosen = drillSelections[qk];
            return (
              <div key={qk} className="rounded bg-white border border-emerald-200 p-2.5 space-y-1.5 text-xs">
                <div className="font-semibold text-slate-900">
                  Q{q.question_number}. {q.stem}
                </div>
                <div className="grid grid-cols-1 gap-1">
                  {Object.entries(q.options || {}).map(([k, v]) => (
                    <button
                      key={k}
                      onClick={() => setDrillSelections((prev) => ({ ...prev, [qk]: k }))}
                      className={`text-left rounded border px-2 py-1 text-[11px] ${
                        chosen === k
                          ? k === q.correct_answer
                            ? "border-emerald-600 bg-emerald-100 font-semibold"
                            : "border-rose-500 bg-rose-50 font-semibold"
                          : "border-slate-200 hover:bg-slate-50"
                      }`}
                    >
                      <strong>{k}.</strong> {String(v)}
                    </button>
                  ))}
                </div>
                {chosen && (
                  <div className="text-[11px] text-slate-600 pt-1">
                    <strong>{chosen === q.correct_answer ? "Correct!" : `Answer: ${q.correct_answer}`}</strong>{" "}
                    — {q.explanation}
                  </div>
                )}
              </div>
            );
          })}
        </div>
      );
    }

    if (w.type === "vocab_flashcard") {
      const p = w.payload;
      const isSaved = savedWords[wKey] || p.saved;
      return (
        <div key={wKey} className="mt-2 rounded-lg border border-amber-200 bg-amber-50/70 p-3 text-xs space-y-1.5">
          <div className="flex items-center justify-between">
            <span className="font-bold text-amber-950 flex items-center gap-1">
              <BookMarked className="h-3.5 w-3.5" /> {p.word}
            </span>
            <button
              disabled={isSaved}
              onClick={async () => {
                await api.saveVocab({
                  word: p.word,
                  meaning: p.meaning,
                  source_sentence: p.source_sentence,
                  section: p.section || "reading",
                });
                setSavedWords((prev) => ({ ...prev, [wKey]: true }));
                onVocabSaved();
              }}
              className="rounded bg-amber-600 px-2 py-0.5 text-[10px] font-semibold text-white hover:bg-amber-700 disabled:bg-emerald-600"
            >
              {isSaved ? "Added to Flashcard" : "+ Add to Flashcard"}
            </button>
          </div>
          <p className="italic text-slate-700">&ldquo;{p.source_sentence}&rdquo;</p>
        </div>
      );
    }

    if (w.type === "pdca_roi_card") {
      const p = w.payload;
      return (
        <div key={wKey} className="mt-2 rounded-lg border border-indigo-200 bg-white p-3 text-xs space-y-1">
          <div className="flex items-center justify-between font-bold text-indigo-800">
            <span>ROI Focus: {p.next_focus_area}</span>
            <span>+{p.expected_gain_pts} pts</span>
          </div>
          <div className="text-slate-600">
            Target: <strong>{p.current_score} → {p.next_level_target}</strong> · {p.days_remaining}d left ({p.phase})
          </div>
          <div className="text-[11px] text-slate-500">Material: {p.recommended_action}</div>
        </div>
      );
    }

    return null;
  };

  const quickChips =
    context.active_tab === "demo"
      ? [
          "How should I plan my first week to reach 425+?",
          "How do I use Q# Evidence audio in Listening?",
          "What is my highest ROI focus?",
          "Give me a 3-min micro-drill",
        ]
      : [
          "What is my highest ROI focus?",
          "Replay listening clip with loop",
          "Give me a 3-min micro-drill",
          "Compare my score history",
        ];

  return (
    <aside className="flex h-full flex-col border-l border-slate-200 bg-white">
      {/* Header + Active Context Badge */}
      <div className="border-b border-slate-200 p-3.5 space-y-2">
        <div className="flex items-center justify-between">
          <div className="flex items-center gap-2">
            <Sparkles className="h-4 w-4 text-indigo-600" />
            <span className="text-sm font-bold text-slate-900">Context-Aware AI Coach</span>
          </div>
          <div className="flex items-center gap-1.5">
            <select
              value={audio.voicePreset}
              onChange={(e) => audio.setVoicePreset(e.target.value)}
              className="rounded-md border border-slate-200 bg-slate-50 px-1.5 py-1 text-[11px] text-slate-700"
              title="Voice tone for chat & listening audio"
              aria-label="Voice tone"
            >
              {audio.voices.map((v) => (
                <option key={v.id} value={v.id}>
                  {v.name} ({v.accent})
                </option>
              ))}
            </select>
            {quota && (
              <span
                className={`rounded-full px-2 py-0.5 text-[10px] font-bold ${
                  quota.unlimited
                    ? "bg-emerald-50 text-emerald-700 border border-emerald-200"
                    : quota.exceeded
                      ? "bg-rose-100 text-rose-700 border border-rose-200"
                      : "bg-amber-50 text-amber-800 border border-amber-200"
                }`}
                title={
                  quota.unlimited
                    ? "Pro Plan — Unlimited AI Coach"
                    : "Free Plan — 15 min/day AI Coach limit"
                }
              >
                {quota.unlimited
                  ? "Pro · Unlimited"
                  : quota.exceeded
                    ? "0m left (Upgrade)"
                    : `Free · ${Math.ceil((quota.remaining_seconds || 0) / 60)}m/15m`}
              </span>
            )}
            <button
              onClick={() => {
                if (voiceReply) audio.stop();
                setVoiceReply((v) => !v);
              }}
              className={`rounded-md p-1.5 text-xs ${
                voiceReply ? "bg-indigo-100 text-indigo-700" : "bg-slate-100 text-slate-500"
              }`}
              title={voiceReply ? "Voice replies ON" : "Voice replies OFF"}
            >
              {voiceReply ? <Volume2 className="h-3.5 w-3.5" /> : <VolumeX className="h-3.5 w-3.5" />}
            </button>
            <button
              type="button"
              onClick={() => setShowHistory((s) => !s)}
              className={`inline-flex items-center gap-1 rounded-md px-1.5 py-1 text-[11px] font-medium ${
                showHistory
                  ? "bg-indigo-600 text-white"
                  : "bg-slate-100 text-slate-600 hover:bg-slate-200"
              }`}
              title={`Chat history for ${context.active_tab} (last ${retentionDays} days)`}
            >
              <History className="h-3.5 w-3.5" />
              <span>{historyTitles.length}</span>
            </button>
            <button
              onClick={async () => {
                audio.stop();
                await api.clearChat(context.active_tab);
                setMessages([]);
                setHistoryTitles([]);
                setViewingExchange(null);
              }}
              className="rounded-md p-1.5 text-slate-400 hover:bg-slate-100 hover:text-slate-700"
              title={`Clear ${context.active_tab} chat history`}
            >
              <Trash2 className="h-3.5 w-3.5" />
            </button>
            {onMinimize && (
              <button
                type="button"
                onClick={onMinimize}
                disabled={!canMinimize}
                className="rounded-md p-1.5 text-slate-400 hover:bg-slate-100 hover:text-slate-700 disabled:cursor-not-allowed disabled:opacity-40"
                title={canMinimize ? "Minimize AI Coach panel" : "Keep at least one panel open"}
                aria-label="Minimize AI Coach panel"
              >
                <Minimize2 className="h-3.5 w-3.5" />
              </button>
            )}
          </div>
        </div>
        <div className="flex flex-wrap items-center gap-1.5 text-[11px]">
          <span className="rounded-full bg-indigo-50 border border-indigo-200 px-2 py-0.5 font-medium text-indigo-700">
            Context: {context.active_tab}
            {context.section ? ` · ${context.section}` : ""}
            {context.question_number ? ` · Q${context.question_number}` : ""}
          </span>
          {context.selected_text && (
            <span className="truncate max-w-[200px] rounded-full bg-amber-50 border border-amber-200 px-2 py-0.5 text-amber-800">
              &ldquo;{context.selected_text}&rdquo;
            </span>
          )}
        </div>

        {/* Always-accessible Now Playing / Pause / Stop bar whenever audio is active */}
        {(audio.isPlaying || audio.isPaused || audio.isLoading) && (
          <div className="flex items-center gap-1.5 rounded-lg border border-rose-200 bg-rose-50/80 px-2.5 py-1.5 text-[11px] text-rose-900">
            {audio.isLoading ? (
              <Loader2 className="h-3.5 w-3.5 shrink-0 animate-spin text-rose-600" />
            ) : (
              <Volume2 className="h-3.5 w-3.5 shrink-0 text-rose-600" />
            )}
            <span className="font-semibold shrink-0">
              {audio.isLoading
                ? "Loading…"
                : audio.isPaused
                ? "Paused"
                : audio.isLooping
                ? "Looping"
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
              className="min-w-0 flex-1 accent-rose-600 cursor-pointer"
              aria-label="Chat audio progress"
            />
            {!audio.isLoading && (
              <button
                onClick={audio.togglePause}
                className="inline-flex shrink-0 items-center gap-1 rounded-md bg-amber-500 px-2 py-1 text-[10px] font-semibold text-white hover:bg-amber-600"
                title={audio.isPaused ? "Resume audio" : "Pause audio"}
              >
                {audio.isPaused ? <Play className="h-2.5 w-2.5" /> : <Pause className="h-2.5 w-2.5" />}
                {audio.isPaused ? "Resume" : "Pause"}
              </button>
            )}
            <button
              onClick={audio.stop}
              className="inline-flex shrink-0 items-center gap-1 rounded-md bg-rose-600 px-2 py-1 text-[10px] font-semibold text-white hover:bg-rose-700"
            >
              <Square className="h-2.5 w-2.5" /> Stop
            </button>
          </div>
        )}
      </div>

      {/* Area History Title List + Configurable Retention */}
      {showHistory && (
        <div className="border-b border-slate-200 bg-slate-50/90 p-3 space-y-2 max-h-60 overflow-y-auto">
          <div className="flex flex-wrap items-center justify-between gap-2 text-[11px]">
            <span className="font-semibold text-slate-700">
              {context.active_tab} History ({historyTitles.length} chats)
            </span>
            <label className="inline-flex items-center gap-1 text-slate-600">
              <span>Keep:</span>
              <select
                value={retentionDays}
                onChange={(e) => void handleRetentionChange(Number(e.target.value))}
                className="rounded border border-slate-200 bg-white px-1.5 py-0.5 text-[11px] text-slate-700"
                title="Older chats beyond this limit are automatically deleted"
              >
                <option value={7}>7 days</option>
                <option value={14}>14 days</option>
                <option value={30}>1 month (30d)</option>
                <option value={60}>2 months (60d)</option>
                <option value={90}>3 months (90d)</option>
              </select>
            </label>
          </div>
          {historyTitles.length === 0 ? (
            <p className="text-[11px] text-slate-500">
              No saved chats for <strong>{context.active_tab}</strong> in the last {retentionDays} days.
            </p>
          ) : (
            <div className="space-y-1">
              {historyTitles.map((ex, idx) => {
                const isSelected = viewingExchange?.id === ex.id;
                const ts = ex.created_at ? new Date(ex.created_at).toLocaleString([], { month: "short", day: "numeric", hour: "2-digit", minute: "2-digit" }) : "";
                return (
                  <button
                    key={ex.id}
                    type="button"
                    onClick={() => {
                      setViewingExchange(ex);
                      setShowHistory(false);
                    }}
                    className={`w-full rounded-lg border px-2.5 py-1.5 text-left transition ${
                      isSelected
                        ? "border-indigo-400 bg-indigo-50 text-indigo-900"
                        : "border-slate-200 bg-white text-slate-700 hover:border-indigo-300 hover:bg-indigo-50/40"
                    }`}
                  >
                    <div className="flex items-center justify-between gap-2 text-[11px]">
                      <span className="truncate font-medium">{ex.title}</span>
                      <span className="shrink-0 text-[10px] text-slate-400">
                        {idx < 2 ? "Recent · " : ""}
                        {ts}
                      </span>
                    </div>
                  </button>
                );
              })}
            </div>
          )}
          <div className="text-[10px] text-slate-400">
            Default view shows the latest 2 chats. Chats older than {retentionDays} days are deleted automatically.
          </div>
        </div>
      )}

      {/* Messages */}
      <div className="flex-1 overflow-y-auto p-3.5 space-y-3">
        {viewingExchange ? (
          <div className="flex items-center justify-between gap-2 rounded-lg border border-indigo-200 bg-indigo-50 px-3 py-1.5 text-[11px] text-indigo-800">
            <span className="truncate">
              Viewing history: <strong>{viewingExchange.title}</strong>
            </span>
            <button
              type="button"
              onClick={() => setViewingExchange(null)}
              className="inline-flex shrink-0 items-center gap-1 rounded bg-white px-2 py-0.5 font-semibold text-indigo-700 border border-indigo-200 hover:bg-indigo-100"
            >
              <ArrowLeft className="h-3 w-3" /> Latest 2
            </button>
          </div>
        ) : historyTitles.length > 2 ? (
          <div className="flex items-center justify-between rounded-lg bg-slate-50 border border-slate-200 px-3 py-1.5 text-[11px] text-slate-600">
            <span>Showing last 2 of {historyTitles.length} chats in {context.active_tab}</span>
            <button
              type="button"
              onClick={() => setShowHistory(true)}
              className="font-semibold text-indigo-600 hover:underline"
            >
              View History
            </button>
          </div>
        ) : null}

        {(viewingExchange ? viewingExchange.messages : messages).length === 0 && (
          <div className="rounded-xl border border-dashed border-slate-300 bg-slate-50 p-4 text-xs text-slate-600 space-y-2">
            <p className="font-semibold text-slate-800">
              AI Coach for <span className="capitalize">{context.active_tab}</span>
            </p>
            <p>
              Chat history is matched to this function area (showing the last 2 chats by default; {retentionDays}-day history available above).
            </p>
          </div>
        )}
        {(viewingExchange ? viewingExchange.messages : messages).map((m) => (
          <div key={m.id} className={`flex flex-col ${m.role === "user" ? "items-end" : "items-start"}`}>
            <div
              className={`max-w-[92%] rounded-xl px-3.5 py-2.5 text-xs leading-relaxed ${
                m.role === "user"
                  ? "bg-indigo-600 text-white"
                  : "bg-slate-100 text-slate-900 border border-slate-200"
              }`}
            >
              <div className="select-text whitespace-pre-wrap">{m.content}</div>
              {m.role === "assistant" && (
                <div className="mt-2 flex flex-wrap items-center gap-1.5">
                  {m.audio_clip?.text && (() => {
                    const isThisActive =
                      (audio.isPlaying || audio.isPaused || audio.isLoading) &&
                      (audio.activeSource === `chat-reply-${m.id}` || audio.activeSource === `chat-msg-${m.id}`);
                    return isThisActive ? (
                      <>
                        {!audio.isLoading && (
                          <button
                            onClick={audio.togglePause}
                            className="inline-flex items-center gap-1 rounded bg-amber-500 px-2 py-0.5 text-[10px] font-semibold text-white hover:bg-amber-600"
                          >
                            {audio.isPaused ? <Play className="h-2.5 w-2.5" /> : <Pause className="h-2.5 w-2.5" />}
                            {audio.isPaused ? "Resume" : "Pause"}
                          </button>
                        )}
                        <button
                          onClick={audio.stop}
                          className="inline-flex items-center gap-1 rounded bg-rose-600 px-2 py-0.5 text-[10px] font-semibold text-white hover:bg-rose-700"
                        >
                          <Square className="h-2.5 w-2.5" /> Stop Audio
                        </button>
                      </>
                    ) : (
                      <button
                        onClick={() =>
                          audio.speak(`chat-msg-${m.id}`, m.audio_clip!.text, {
                            rate: m.audio_clip!.speed || 1.0,
                          })
                        }
                        className="inline-flex items-center gap-1 rounded bg-white border border-slate-300 px-2 py-0.5 text-[10px] font-semibold text-indigo-700 hover:bg-indigo-50"
                      >
                        <Volume2 className="h-3 w-3" /> Play Audio Reply
                      </button>
                    );
                  })()}
                  <CopyButton text={m.content} label="Copy" />
                </div>
              )}
              {(m.widgets || []).map((w, i) => renderWidget(w, m.id, i))}
            </div>
          </div>
        ))}
        <div ref={bottomRef} />
      </div>

      {/* Quick Chips + Voice/Text Input */}
      <div className="border-t border-slate-200 p-3 space-y-2">
        <div className="flex flex-wrap gap-1.5">
          {quickChips.map((chip) => (
            <button
              key={chip}
              onClick={() => sendPrompt(chip)}
              className="rounded-full border border-slate-200 bg-slate-50 px-2.5 py-1 text-[11px] text-slate-700 hover:border-indigo-300 hover:bg-indigo-50"
            >
              {chip}
            </button>
          ))}
        </div>
        <form
          onSubmit={(e) => {
            e.preventDefault();
            void sendPrompt(input);
          }}
          className="flex items-center gap-1.5"
        >
          <button
            type="button"
            onClick={toggleVoiceInput}
            className={`rounded-lg p-2 border ${
              listeningMic
                ? "border-rose-500 bg-rose-50 text-rose-600 animate-pulse"
                : "border-slate-300 text-slate-600 hover:bg-slate-50"
            }`}
            title="Voice input (Speech-to-Text)"
          >
            {listeningMic ? <MicOff className="h-4 w-4" /> : <Mic className="h-4 w-4" />}
          </button>
          <input
            value={input}
            onChange={(e) => setInput(e.target.value)}
            placeholder="Ask by text or voice (e.g. Replay lecture clip)..."
            className="flex-1 rounded-lg border border-slate-300 px-3 py-2 text-xs focus:border-indigo-500 focus:outline-none"
          />
          <button
            disabled={sending || !input.trim()}
            type="submit"
            className="rounded-lg bg-indigo-600 p-2 text-white hover:bg-indigo-700 disabled:opacity-50"
            aria-label="Send message"
          >
            <Send className="h-4 w-4" />
          </button>
        </form>
      </div>
    </aside>
  );
}
