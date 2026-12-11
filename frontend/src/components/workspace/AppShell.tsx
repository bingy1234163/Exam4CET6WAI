"use client";

import React, { useCallback, useEffect, useState } from "react";
import {
  BarChart3,
  BookMarked,
  BookOpen,
  Headphones,
  LayoutDashboard,
  MessageSquare,
  PenTool,
  X,
} from "lucide-react";
import { api } from "@/lib/api";
import { AudioCoordinatorProvider } from "@/lib/audio";
import type {
  ChatContextPayload,
  MainTab,
  MistakeItem,
  PdcaRoiResponse,
  ScoreAnalytics,
  StudyPlan,
  UserProfile,
  VocabCard,
} from "@/lib/types";
import { AnalyticsPanel } from "@/components/analytics/AnalyticsPanel";
import { ContextChatPanel } from "@/components/chat/ContextChatPanel";
import { DashboardPanel } from "@/components/dashboard/DashboardPanel";
import { ListeningStudio } from "@/components/practice/ListeningStudio";
import { ReadingTrainer } from "@/components/practice/ReadingTrainer";
import { WritingTranslationStudio } from "@/components/practice/WritingTranslationStudio";
import { VocabMistakePanel } from "@/components/vocab/VocabMistakePanel";

const NAV_ITEMS: { id: MainTab; label: string; icon: React.ComponentType<{ className?: string }> }[] = [
  { id: "dashboard", label: "PDCA & Plan", icon: LayoutDashboard },
  { id: "analytics", label: "Score Analytics", icon: BarChart3 },
  { id: "listening", label: "Listening", icon: Headphones },
  { id: "reading", label: "Reading", icon: BookOpen },
  { id: "writing", label: "Writing & Trans.", icon: PenTool },
  { id: "vocab", label: "Mistakes & SRS", icon: BookMarked },
];

export function AppShell() {
  const [activeTab, setActiveTab] = useState<MainTab>("dashboard");
  const [subHint, setSubHint] = useState<string | undefined>(undefined);
  const [mobileChatOpen, setMobileChatOpen] = useState(false);

  const [profile, setProfile] = useState<UserProfile | null>(null);
  const [roi, setRoi] = useState<PdcaRoiResponse | null>(null);
  const [plan, setPlan] = useState<StudyPlan | null>(null);
  const [analytics, setAnalytics] = useState<ScoreAnalytics | null>(null);
  const [mistakes, setMistakes] = useState<MistakeItem[]>([]);
  const [vocab, setVocab] = useState<VocabCard[]>([]);
  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  const [exam, setExam] = useState<{ id: string; title: string; quality_score: number; payload: any } | null>(null);
  const [error, setError] = useState<string | null>(null);

  const [chatContext, setChatContext] = useState<ChatContextPayload>({
    active_tab: "dashboard",
    exam_id: "cet6-mock-demo-001",
  });
  const [externalPrompt, setExternalPrompt] = useState<{ id: number; text: string } | null>(null);

  const loadAll = useCallback(async () => {
    try {
      const [p, r, pl, an, mk, vc, exList] = await Promise.all([
        api.getProfile(),
        api.getPdcaRoi(),
        api.getPlan(),
        api.getAnalytics(),
        api.listMistakes(),
        api.listVocab(),
        api.listExams(),
      ]);
      setProfile(p);
      setRoi(r);
      setPlan(pl);
      setAnalytics(an);
      setMistakes(mk.mistakes);
      setVocab(vc.cards);
      if (exList.exams.length > 0 && !exam) {
        const full = await api.getExam(exList.exams[0].id);
        setExam(full);
        setChatContext((prev) => ({ ...prev, exam_id: full.id }));
      }
      setError(null);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Failed to load data from backend API");
    }
  }, [exam]);

  useEffect(() => {
    void loadAll();
  }, [loadAll]);

  const handleNavigate = (tab: MainTab, subsection?: string) => {
    setActiveTab(tab);
    setSubHint(subsection);
    setChatContext((prev) => ({
      ...prev,
      active_tab: tab,
      section: tab === "listening" || tab === "reading" || tab === "writing" ? tab : undefined,
      subsection,
    }));
  };

  const triggerChat = (prompt: string, patch?: Partial<ChatContextPayload>) => {
    if (patch) {
      setChatContext((prev) => ({ ...prev, ...patch }));
    }
    setExternalPrompt({ id: Date.now(), text: prompt });
    setMobileChatOpen(true);
  };

  if (error) {
    return (
      <div className="min-h-screen flex items-center justify-center p-6">
        <div className="max-w-md rounded-xl border border-rose-200 bg-white p-6 shadow-sm space-y-3">
          <h1 className="text-base font-bold text-rose-700">Backend API Connection Issue</h1>
          <p className="text-xs text-slate-600">{error}</p>
          <button
            onClick={() => void loadAll()}
            className="rounded-lg bg-indigo-600 px-4 py-2 text-xs font-semibold text-white"
          >
            Retry
          </button>
        </div>
      </div>
    );
  }

  if (!profile || !roi || !plan || !analytics) {
    return (
      <div className="min-h-screen flex items-center justify-center text-sm text-slate-500">
        Loading Exam4CET6WAI workspace...
      </div>
    );
  }

  return (
    <AudioCoordinatorProvider>
      <div className="flex h-screen flex-col overflow-hidden bg-slate-50">
        {/* Top Navigation Bar */}
        <header className="flex h-14 shrink-0 items-center justify-between border-b border-slate-200 bg-white px-4">
          <div className="flex items-center gap-3">
            <span className="rounded-lg bg-indigo-600 px-2.5 py-1 text-xs font-extrabold tracking-wide text-white">
              Exam4CET6WAI
            </span>
            <nav className="hidden md:flex items-center gap-1">
              {NAV_ITEMS.map(({ id, label, icon: Icon }) => (
                <button
                  key={id}
                  onClick={() => handleNavigate(id)}
                  className={`inline-flex items-center gap-1.5 rounded-lg px-3 py-1.5 text-xs font-semibold transition-colors ${
                    activeTab === id
                      ? "bg-indigo-50 text-indigo-700"
                      : "text-slate-600 hover:bg-slate-100 hover:text-slate-900"
                  }`}
                >
                  <Icon className="h-3.5 w-3.5" />
                  {label}
                </button>
              ))}
            </nav>
          </div>

          <div className="flex items-center gap-3">
            <div className="hidden sm:flex items-center gap-2 text-xs text-slate-600">
              <span>Est. <strong>{profile.estimated_score}</strong> / {profile.target_score}</span>
              <span className="rounded-full bg-emerald-50 border border-emerald-200 px-2 py-0.5 text-[11px] font-semibold text-emerald-700">
                {plan.days_remaining}d left
              </span>
            </div>
            <button
              onClick={() => setMobileChatOpen((v) => !v)}
              className="lg:hidden inline-flex items-center gap-1 rounded-lg bg-indigo-600 px-2.5 py-1.5 text-xs font-semibold text-white"
            >
              <MessageSquare className="h-3.5 w-3.5" /> AI Coach
            </button>
          </div>
        </header>

        {/* Mobile Nav Strip */}
        <div className="flex md:hidden overflow-x-auto border-b border-slate-200 bg-white px-2 py-1.5 gap-1">
          {NAV_ITEMS.map(({ id, label }) => (
            <button
              key={id}
              onClick={() => handleNavigate(id)}
              className={`shrink-0 rounded-md px-2.5 py-1 text-xs font-semibold ${
                activeTab === id ? "bg-indigo-600 text-white" : "text-slate-600"
              }`}
            >
              {label}
            </button>
          ))}
        </div>

        {/* Split Workspace: Structured Main Panel + Function-Area Context-Aware Chat */}
        <div className="flex flex-1 overflow-hidden">
          <main className="flex-1 overflow-y-auto p-4 sm:p-6">
            <div className="mx-auto max-w-5xl">
              {activeTab === "dashboard" && (
                <DashboardPanel
                  profile={profile}
                  roi={roi}
                  plan={plan}
                  onNavigate={handleNavigate}
                  onToggleTask={async (taskId, completed) => {
                    const updated = await api.toggleTask(taskId, completed);
                    setPlan(updated);
                  }}
                  onUpdateGoal={async (target_score, exam_date) => {
                    await api.updateProfile({ target_score, exam_date });
                    await loadAll();
                  }}
                  onAskChat={(prompt) => triggerChat(prompt)}
                />
              )}

              {activeTab === "analytics" && (
                <AnalyticsPanel
                  analytics={analytics}
                  onDrillToChat={(prompt, slice) =>
                    triggerChat(prompt, {
                      active_tab: "analytics",
                      section: typeof slice.section === "string" ? slice.section : undefined,
                      analytics_slice: slice,
                    })
                  }
                />
              )}

              {activeTab === "listening" && exam && (
                <ListeningStudio
                  examId={exam.id}
                  listeningData={exam.payload.sections.listening}
                  initialSubsection={subHint}
                  onSyncContext={(patch) => setChatContext((prev) => ({ ...prev, ...patch }))}
                  onAskChat={(prompt, patch) => triggerChat(prompt, patch)}
                  onSubmitted={() => void loadAll()}
                />
              )}

              {activeTab === "reading" && exam && (
                <ReadingTrainer
                  examId={exam.id}
                  sections={exam.payload.sections}
                  initialSubsection={subHint}
                  onAskChat={(prompt, patch) => triggerChat(prompt, patch)}
                  onSubmitted={() => void loadAll()}
                />
              )}

              {activeTab === "writing" && exam && (
                <WritingTranslationStudio
                  examId={exam.id}
                  writingData={exam.payload.sections.writing}
                  translationData={exam.payload.sections.translation}
                  initialSub={subHint}
                  onSubmitted={() => void loadAll()}
                />
              )}

              {activeTab === "vocab" && (
                <VocabMistakePanel
                  mistakes={mistakes}
                  vocab={vocab}
                  onRefresh={() => void loadAll()}
                  onAskChat={(prompt, extra) => triggerChat(prompt, extra)}
                />
              )}
            </div>
          </main>

          {/* Desktop Docked Context-Aware Chat */}
          <div className="hidden lg:block w-[390px] xl:w-[420px] shrink-0 h-full">
            <ContextChatPanel
              context={chatContext}
              externalPrompt={externalPrompt}
              onVocabSaved={() => void loadAll()}
            />
          </div>

          {/* Mobile Drawer Context-Aware Chat */}
          {mobileChatOpen && (
            <div className="fixed inset-0 z-50 flex justify-end bg-slate-900/40 lg:hidden">
              <div className="relative h-full w-full max-w-md bg-white shadow-xl">
                <button
                  onClick={() => setMobileChatOpen(false)}
                  className="absolute right-3 top-3 z-10 rounded-md bg-slate-100 p-1 text-slate-600"
                  aria-label="Close chat"
                >
                  <X className="h-4 w-4" />
                </button>
                <ContextChatPanel
                  context={chatContext}
                  externalPrompt={externalPrompt}
                  onVocabSaved={() => void loadAll()}
                />
              </div>
            </div>
          )}
        </div>
      </div>
    </AudioCoordinatorProvider>
  );
}
