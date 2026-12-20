"use client";

import React, { useCallback, useEffect, useRef, useState } from "react";
import {
  BarChart3,
  BookMarked,
  BookOpen,
  ClipboardCheck,
  Compass,
  Headphones,
  LayoutDashboard,
  MessageSquare,
  Minimize2,
  PenTool,
  Type,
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
import { DemoAssistPanel } from "@/components/demo/DemoAssistPanel";
import { DemoGuidePanel } from "@/components/demo/DemoGuidePanel";
import { SimulateExamStudio } from "@/components/mock/SimulateExamStudio";
import { ListeningStudio } from "@/components/practice/ListeningStudio";
import { ReadingTrainer } from "@/components/practice/ReadingTrainer";
import { WritingTranslationStudio } from "@/components/practice/WritingTranslationStudio";
import { VocabMistakePanel } from "@/components/vocab/VocabMistakePanel";

const NAV_ITEMS: { id: MainTab; label: string; icon: React.ComponentType<{ className?: string }> }[] = [
  { id: "dashboard", label: "PDCA & Plan", icon: LayoutDashboard },
  { id: "mock", label: "Simulate Exam", icon: ClipboardCheck },
  { id: "analytics", label: "Score Analytics", icon: BarChart3 },
  { id: "listening", label: "Listening", icon: Headphones },
  { id: "reading", label: "Reading", icon: BookOpen },
  { id: "writing", label: "Writing & Trans.", icon: PenTool },
  { id: "vocab", label: "Mistakes & SRS", icon: BookMarked },
  { id: "demo", label: "Demo & Guide", icon: Compass },
];

type FontSizeKey = "sm" | "md" | "lg" | "xl";
type PanelKey = "main" | "chat" | "demo";
type OpenPanels = Record<PanelKey, boolean>;
type DragHandle = "main-chat" | "main-demo" | "chat-demo" | null;

const FONT_SIZE_STORAGE_KEY = "exam4cet6wai_font_size";
const FONT_SIZE_OPTIONS: { key: FontSizeKey; label: string; rootPx: number; title: string }[] = [
  { key: "sm", label: "S", rootPx: 14, title: "Small font (14px)" },
  { key: "md", label: "M", rootPx: 16, title: "Default font (16px)" },
  { key: "lg", label: "L", rootPx: 18, title: "Large font (18px)" },
  { key: "xl", label: "XL", rootPx: 20, title: "Extra large font (20px)" },
];

const OPEN_PANELS_STORAGE_KEY = "exam4cet6wai_open_panels_v1";
const CHAT_WIDTH_STORAGE_KEY = "exam4cet6wai_chat_width";
const DEMO_WIDTH_STORAGE_KEY = "exam4cet6wai_demo_width";

const DEFAULT_OPEN_PANELS: OpenPanels = { main: true, chat: false, demo: false };
const DEFAULT_CHAT_WIDTH = 380;
const DEFAULT_DEMO_WIDTH = 340;
const MIN_MAIN_WIDTH = 360;
const MIN_CHAT_WIDTH = 260;
const MIN_DEMO_WIDTH = 260;
const SEPARATOR_WIDTH = 6;

function clampWidths(
  chatW: number,
  demoW: number,
  panels: OpenPanels,
  containerWidth: number
): { chatWidth: number; demoWidth: number } {
  const safeContainer = Math.max(containerWidth, 600);

  if (panels.main && panels.chat && panels.demo) {
    const avail = Math.max(
      MIN_CHAT_WIDTH + MIN_DEMO_WIDTH,
      safeContainer - MIN_MAIN_WIDTH - SEPARATOR_WIDTH * 2
    );
    let nextDemo = Math.max(MIN_DEMO_WIDTH, Math.min(Math.round(demoW), avail - MIN_CHAT_WIDTH));
    let nextChat = Math.max(MIN_CHAT_WIDTH, Math.min(Math.round(chatW), avail - nextDemo));
    if (nextChat + nextDemo > avail) {
      const ratio = avail / (nextChat + nextDemo);
      nextChat = Math.max(200, Math.floor(nextChat * ratio));
      nextDemo = Math.max(200, avail - nextChat);
    }
    return { chatWidth: nextChat, demoWidth: nextDemo };
  }

  if (panels.main && panels.chat) {
    const maxChat = Math.max(MIN_CHAT_WIDTH, safeContainer - MIN_MAIN_WIDTH - SEPARATOR_WIDTH);
    return {
      chatWidth: Math.max(MIN_CHAT_WIDTH, Math.min(Math.round(chatW), maxChat)),
      demoWidth: Math.round(demoW),
    };
  }

  if (panels.main && panels.demo) {
    const maxDemo = Math.max(MIN_DEMO_WIDTH, safeContainer - MIN_MAIN_WIDTH - SEPARATOR_WIDTH);
    return {
      chatWidth: Math.round(chatW),
      demoWidth: Math.max(MIN_DEMO_WIDTH, Math.min(Math.round(demoW), maxDemo)),
    };
  }

  if (panels.chat && panels.demo) {
    const maxDemo = Math.max(MIN_DEMO_WIDTH, safeContainer - MIN_CHAT_WIDTH - SEPARATOR_WIDTH);
    return {
      chatWidth: Math.round(chatW),
      demoWidth: Math.max(MIN_DEMO_WIDTH, Math.min(Math.round(demoW), maxDemo)),
    };
  }

  return { chatWidth: Math.round(chatW), demoWidth: Math.round(demoW) };
}

export function AppShell() {
  const [activeTab, setActiveTab] = useState<MainTab>("dashboard");
  const [subHint, setSubHint] = useState<string | undefined>(undefined);
  const [fontSize, setFontSize] = useState<FontSizeKey>("md");

  // 3-panel desktop state (default: Function open, AI Coach & Demo minimized)
  const [openPanels, setOpenPanels] = useState<OpenPanels>(DEFAULT_OPEN_PANELS);
  const [chatWidth, setChatWidth] = useState<number>(DEFAULT_CHAT_WIDTH);
  const [demoWidth, setDemoWidth] = useState<number>(DEFAULT_DEMO_WIDTH);
  const [dragHandle, setDragHandle] = useState<DragHandle>(null);
  const [mobilePanel, setMobilePanel] = useState<PanelKey>("main");

  const workspaceRef = useRef<HTMLDivElement | null>(null);
  const dragStartRef = useRef<{
    x: number;
    chatWidth: number;
    demoWidth: number;
    containerWidth: number;
  } | null>(null);

  const openCount = Number(openPanels.main) + Number(openPanels.chat) + Number(openPanels.demo);
  const activeNav = NAV_ITEMS.find((item) => item.id === activeTab) ?? NAV_ITEMS[0];

  // Hydrate persisted panel state & widths
  useEffect(() => {
    try {
      const savedPanelsRaw = window.localStorage.getItem(OPEN_PANELS_STORAGE_KEY);
      let loadedPanels = DEFAULT_OPEN_PANELS;
      if (savedPanelsRaw) {
        const parsed = JSON.parse(savedPanelsRaw) as Partial<OpenPanels>;
        const candidate: OpenPanels = {
          main: typeof parsed.main === "boolean" ? parsed.main : true,
          chat: typeof parsed.chat === "boolean" ? parsed.chat : false,
          demo: typeof parsed.demo === "boolean" ? parsed.demo : false,
        };
        if (candidate.main || candidate.chat || candidate.demo) {
          loadedPanels = candidate;
          setOpenPanels(candidate);
        }
      }
      const savedChat = Number(window.localStorage.getItem(CHAT_WIDTH_STORAGE_KEY));
      const savedDemo = Number(window.localStorage.getItem(DEMO_WIDTH_STORAGE_KEY));
      const initialChat = Number.isFinite(savedChat) && savedChat >= MIN_CHAT_WIDTH ? savedChat : DEFAULT_CHAT_WIDTH;
      const initialDemo = Number.isFinite(savedDemo) && savedDemo >= MIN_DEMO_WIDTH ? savedDemo : DEFAULT_DEMO_WIDTH;
      const clamped = clampWidths(initialChat, initialDemo, loadedPanels, window.innerWidth);
      setChatWidth(clamped.chatWidth);
      setDemoWidth(clamped.demoWidth);
    } catch {
      // Ignore storage access errors
    }
  }, []);

  // Re-clamp widths on window resize or panel visibility changes
  useEffect(() => {
    const syncClamp = () => {
      const width = workspaceRef.current?.clientWidth || window.innerWidth;
      setChatWidth((prevChat) => {
        const clamped = clampWidths(prevChat, demoWidth, openPanels, width);
        if (clamped.demoWidth !== demoWidth) {
          setDemoWidth(clamped.demoWidth);
        }
        return clamped.chatWidth;
      });
    };
    syncClamp();
    window.addEventListener("resize", syncClamp);
    return () => window.removeEventListener("resize", syncClamp);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [openPanels.main, openPanels.chat, openPanels.demo]);

  // Persist panel states & widths
  useEffect(() => {
    try {
      window.localStorage.setItem(OPEN_PANELS_STORAGE_KEY, JSON.stringify(openPanels));
    } catch {
      // Ignore storage errors
    }
  }, [openPanels]);

  useEffect(() => {
    try {
      window.localStorage.setItem(CHAT_WIDTH_STORAGE_KEY, String(chatWidth));
      window.localStorage.setItem(DEMO_WIDTH_STORAGE_KEY, String(demoWidth));
    } catch {
      // Ignore storage errors
    }
  }, [chatWidth, demoWidth]);

  // Separator drag handling with strict min-width restrictions
  useEffect(() => {
    if (!dragHandle) return;
    const onMouseMove = (e: MouseEvent) => {
      const start = dragStartRef.current;
      if (!start) return;
      const dx = e.clientX - start.x;

      if (dragHandle === "main-chat") {
        // Moving divider left (dx < 0) widens chat, moving right (dx > 0) narrows chat
        const proposedChat = start.chatWidth - dx;
        const clamped = clampWidths(proposedChat, start.demoWidth, openPanels, start.containerWidth);
        setChatWidth(clamped.chatWidth);
      } else if (dragHandle === "main-demo") {
        // Moving divider left (dx < 0) widens demo
        const proposedDemo = start.demoWidth - dx;
        const clamped = clampWidths(start.chatWidth, proposedDemo, openPanels, start.containerWidth);
        setDemoWidth(clamped.demoWidth);
      } else if (dragHandle === "chat-demo") {
        if (openPanels.main) {
          // Keep main anchored: widening demo narrows chat by the exact same delta
          const totalSide = start.chatWidth + start.demoWidth;
          const minDemo = MIN_DEMO_WIDTH;
          const maxDemo = Math.max(minDemo, totalSide - MIN_CHAT_WIDTH);
          const nextDemo = Math.max(minDemo, Math.min(maxDemo, Math.round(start.demoWidth - dx)));
          const nextChat = Math.max(MIN_CHAT_WIDTH, totalSide - nextDemo);
          setDemoWidth(nextDemo);
          setChatWidth(nextChat);
        } else {
          // Only chat (flex-1) + demo (explicit width) are open
          const proposedDemo = start.demoWidth - dx;
          const clamped = clampWidths(start.chatWidth, proposedDemo, openPanels, start.containerWidth);
          setDemoWidth(clamped.demoWidth);
        }
      }
    };
    const onMouseUp = () => {
      setDragHandle(null);
      dragStartRef.current = null;
    };
    document.body.style.userSelect = "none";
    document.body.style.cursor = "col-resize";
    window.addEventListener("mousemove", onMouseMove);
    window.addEventListener("mouseup", onMouseUp);
    return () => {
      document.body.style.userSelect = "";
      document.body.style.cursor = "";
      window.removeEventListener("mousemove", onMouseMove);
      window.removeEventListener("mouseup", onMouseUp);
    };
  }, [dragHandle, openPanels]);

  const startDrag = (handle: Exclude<DragHandle, null>, e: React.MouseEvent) => {
    e.preventDefault();
    dragStartRef.current = {
      x: e.clientX,
      chatWidth,
      demoWidth,
      containerWidth: workspaceRef.current?.clientWidth || window.innerWidth,
    };
    setDragHandle(handle);
  };

  const resetPanelWidths = () => {
    const width = workspaceRef.current?.clientWidth || window.innerWidth;
    const clamped = clampWidths(DEFAULT_CHAT_WIDTH, DEFAULT_DEMO_WIDTH, openPanels, width);
    setChatWidth(clamped.chatWidth);
    setDemoWidth(clamped.demoWidth);
  };

  const togglePanel = (key: PanelKey) => {
    setOpenPanels((prev) => {
      const currentlyOpen = prev[key];
      const count = Number(prev.main) + Number(prev.chat) + Number(prev.demo);
      if (currentlyOpen && count <= 1) {
        return prev; // Always keep at least 1 panel open
      }
      return { ...prev, [key]: !currentlyOpen };
    });
  };

  const minimizePanel = (key: PanelKey) => {
    setOpenPanels((prev) => {
      const count = Number(prev.main) + Number(prev.chat) + Number(prev.demo);
      if (!prev[key] || count <= 1) return prev;
      return { ...prev, [key]: false };
    });
  };

  const restorePanel = (key: PanelKey) => {
    setOpenPanels((prev) => (prev[key] ? prev : { ...prev, [key]: true }));
    setMobilePanel(key);
  };

  // Font size persistence
  useEffect(() => {
    try {
      const saved = window.localStorage.getItem(FONT_SIZE_STORAGE_KEY) as FontSizeKey | null;
      if (saved && FONT_SIZE_OPTIONS.some((opt) => opt.key === saved)) {
        setFontSize(saved);
      }
    } catch {
      // Ignore storage access errors
    }
  }, []);

  useEffect(() => {
    const match = FONT_SIZE_OPTIONS.find((opt) => opt.key === fontSize) ?? FONT_SIZE_OPTIONS[1];
    document.documentElement.style.fontSize = `${match.rootPx}px`;
    try {
      window.localStorage.setItem(FONT_SIZE_STORAGE_KEY, fontSize);
    } catch {
      // Ignore storage access errors
    }
  }, [fontSize]);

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
    setOpenPanels((prev) => (prev.main ? prev : { ...prev, main: true }));
    setMobilePanel("main");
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
    setOpenPanels((prev) => (prev.chat ? prev : { ...prev, chat: true }));
    setMobilePanel("chat");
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

  const renderMainContent = () => (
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
          onOpenDemoAssist={() => restorePanel("demo")}
        />
      )}

      {activeTab === "mock" && exam && (
        <SimulateExamStudio
          examId={exam.id}
          examTitle={exam.title}
          sections={exam.payload.sections}
          onNavigate={handleNavigate}
          onAskChat={(prompt) => triggerChat(prompt, { active_tab: "mock" })}
          onSubmitted={() => void loadAll()}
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
          onAskChat={(prompt) => triggerChat(prompt, { section: "writing" })}
          onSubmitted={() => void loadAll()}
        />
      )}

      {activeTab === "vocab" && (
        <VocabMistakePanel
          mistakes={mistakes}
          vocab={vocab}
          onRefresh={() => void loadAll()}
          onAskChat={(prompt, extra) => triggerChat(prompt, extra)}
          onPracticeSimilar={(section, subsection) => {
            const tab: MainTab =
              section === "listening"
                ? "listening"
                : section === "reading"
                ? "reading"
                : "writing";
            const cleanedSub = subsection.startsWith("listening.")
              ? subsection.slice("listening.".length)
              : subsection;
            handleNavigate(tab, cleanedSub);
          }}
        />
      )}

      {activeTab === "demo" && (
        <DemoGuidePanel
          onNavigate={handleNavigate}
          onAskChat={(prompt) => triggerChat(prompt, { active_tab: "demo" })}
        />
      )}
    </div>
  );

  const ActiveIcon = activeNav.icon;

  return (
    <AudioCoordinatorProvider>
      <div className="flex h-screen flex-col overflow-hidden bg-slate-50">
        {/* Top Navigation Bar */}
        <header className="flex h-14 shrink-0 items-center justify-between gap-2 border-b border-slate-200 bg-white px-3 sm:px-4">
          <div className="flex items-center gap-2.5 min-w-0">
            <span className="shrink-0 rounded-lg bg-indigo-600 px-2.5 py-1 text-xs font-extrabold tracking-wide text-white">
              Exam4CET6WAI
            </span>
            <nav className="hidden xl:flex items-center gap-1">
              {NAV_ITEMS.map(({ id, label, icon: Icon }) => (
                <button
                  key={id}
                  onClick={() => handleNavigate(id)}
                  className={`inline-flex items-center gap-1.5 rounded-lg px-2.5 py-1.5 text-xs font-semibold transition-colors ${
                    activeTab === id
                      ? id === "demo"
                        ? "bg-emerald-50 text-emerald-700"
                        : "bg-indigo-50 text-indigo-700"
                      : "text-slate-600 hover:bg-slate-100 hover:text-slate-900"
                  }`}
                >
                  <Icon className="h-3.5 w-3.5" />
                  {label}
                </button>
              ))}
            </nav>
          </div>

          <div className="flex items-center gap-2 shrink-0">
            {/* Desktop 3-Panel Minimize / Restore Controls */}
            <div
              className="hidden lg:flex items-center gap-0.5 rounded-lg border border-slate-200 bg-slate-50 p-0.5"
              role="group"
              aria-label="Workspace panels"
            >
              <button
                type="button"
                onClick={() => togglePanel("main")}
                disabled={openPanels.main && openCount <= 1}
                aria-pressed={openPanels.main}
                title={
                  openPanels.main
                    ? openCount <= 1
                      ? "At least one panel must stay open"
                      : "Minimize Function panel"
                    : "Restore Function panel"
                }
                className={`inline-flex items-center gap-1 rounded-md px-2 py-1 text-[11px] font-semibold transition-colors disabled:cursor-not-allowed ${
                  openPanels.main
                    ? "bg-indigo-600 text-white shadow-sm"
                    : "text-slate-600 hover:bg-slate-200/70 hover:text-slate-900"
                }`}
              >
                <ActiveIcon className="h-3 w-3" />
                Function
              </button>
              <button
                type="button"
                onClick={() => togglePanel("chat")}
                disabled={openPanels.chat && openCount <= 1}
                aria-pressed={openPanels.chat}
                title={
                  openPanels.chat
                    ? openCount <= 1
                      ? "At least one panel must stay open"
                      : "Minimize AI Coach panel"
                    : "Restore AI Coach panel"
                }
                className={`inline-flex items-center gap-1 rounded-md px-2 py-1 text-[11px] font-semibold transition-colors disabled:cursor-not-allowed ${
                  openPanels.chat
                    ? "bg-indigo-600 text-white shadow-sm"
                    : "text-slate-600 hover:bg-slate-200/70 hover:text-slate-900"
                }`}
              >
                <MessageSquare className="h-3 w-3" />
                AI Coach
              </button>
              <button
                type="button"
                onClick={() => togglePanel("demo")}
                disabled={openPanels.demo && openCount <= 1}
                aria-pressed={openPanels.demo}
                title={
                  openPanels.demo
                    ? openCount <= 1
                      ? "At least one panel must stay open"
                      : "Minimize Demo & Assist panel"
                    : "Restore Demo & Assist panel"
                }
                className={`inline-flex items-center gap-1 rounded-md px-2 py-1 text-[11px] font-semibold transition-colors disabled:cursor-not-allowed ${
                  openPanels.demo
                    ? "bg-emerald-600 text-white shadow-sm"
                    : "text-slate-600 hover:bg-slate-200/70 hover:text-slate-900"
                }`}
              >
                <Compass className="h-3 w-3" />
                Demo &amp; Assist
              </button>
            </div>

            {/* Global Font Size Picker */}
            <div
              className="flex items-center gap-0.5 rounded-lg border border-slate-200 bg-slate-50 p-0.5"
              role="group"
              aria-label="Font size"
            >
              <Type className="ml-1.5 mr-0.5 h-3.5 w-3.5 text-slate-400" aria-hidden="true" />
              {FONT_SIZE_OPTIONS.map((opt) => (
                <button
                  key={opt.key}
                  type="button"
                  title={opt.title}
                  aria-pressed={fontSize === opt.key}
                  onClick={() => setFontSize(opt.key)}
                  className={`rounded-md px-1.5 py-0.5 text-[11px] font-semibold transition-colors ${
                    fontSize === opt.key
                      ? "bg-indigo-600 text-white shadow-sm"
                      : "text-slate-600 hover:bg-slate-200/70 hover:text-slate-900"
                  }`}
                >
                  {opt.label}
                </button>
              ))}
            </div>

            {/* Score & Days Remaining */}
            <div className="hidden 2xl:flex items-center gap-2 text-xs text-slate-600">
              <span>
                Est. <strong>{profile.estimated_score}</strong> / {profile.target_score}
              </span>
              <span className="rounded-full bg-emerald-50 border border-emerald-200 px-2 py-0.5 text-[11px] font-semibold text-emerald-700">
                {plan.days_remaining}d left
              </span>
            </div>
          </div>
        </header>

        {/* Secondary Nav Strip (for viewports < xl where top nav wraps) */}
        <div className="flex xl:hidden overflow-x-auto border-b border-slate-200 bg-white px-2 py-1.5 gap-1">
          {NAV_ITEMS.map(({ id, label, icon: Icon }) => (
            <button
              key={id}
              onClick={() => handleNavigate(id)}
              className={`inline-flex shrink-0 items-center gap-1 rounded-md px-2.5 py-1 text-xs font-semibold ${
                activeTab === id
                  ? id === "demo"
                    ? "bg-emerald-600 text-white"
                    : "bg-indigo-600 text-white"
                  : "text-slate-600 hover:bg-slate-100"
              }`}
            >
              <Icon className="h-3.5 w-3.5" />
              {label}
            </button>
          ))}
        </div>

        {/* Mobile 3-Panel Switcher (< lg) */}
        <div className="flex lg:hidden items-center gap-1 border-b border-slate-200 bg-slate-100 px-2 py-1.5">
          {(
            [
              { key: "main" as const, label: activeNav.label, icon: ActiveIcon },
              { key: "chat" as const, label: "AI Coach", icon: MessageSquare },
              { key: "demo" as const, label: "Demo & Assist", icon: Compass },
            ]
          ).map(({ key, label, icon: Icon }) => (
            <button
              key={key}
              type="button"
              onClick={() => setMobilePanel(key)}
              className={`flex-1 inline-flex items-center justify-center gap-1.5 rounded-md px-2 py-1.5 text-xs font-semibold transition-colors ${
                mobilePanel === key
                  ? key === "demo"
                    ? "bg-emerald-600 text-white shadow-sm"
                    : "bg-indigo-600 text-white shadow-sm"
                  : "bg-white text-slate-600 hover:bg-slate-50"
              }`}
            >
              <Icon className="h-3.5 w-3.5" />
              <span className="truncate">{label}</span>
            </button>
          ))}
        </div>

        {/* Desktop 3-Panel Workspace (lg+) */}
        <div ref={workspaceRef} className="hidden lg:flex flex-1 overflow-hidden">
          {/* Panel 1: Main Function Panel */}
          {openPanels.main && (
            <section className="flex flex-1 min-w-0 flex-col overflow-hidden">
              <div className="flex h-10 shrink-0 items-center justify-between border-b border-slate-200 bg-white/90 px-4">
                <div className="flex items-center gap-2 text-xs font-bold text-slate-800">
                  <ActiveIcon className="h-3.5 w-3.5 text-indigo-600" />
                  <span>{activeNav.label}</span>
                  {openCount === 1 && (
                    <span className="rounded-full bg-slate-100 px-2 py-0.5 text-[10px] font-medium text-slate-500">
                      Full Width
                    </span>
                  )}
                </div>
                <div className="flex items-center gap-1.5">
                  {!openPanels.chat && (
                    <button
                      type="button"
                      onClick={() => restorePanel("chat")}
                      className="inline-flex items-center gap-1 rounded-md border border-indigo-200 bg-indigo-50 px-2 py-1 text-[11px] font-semibold text-indigo-700 hover:bg-indigo-100"
                    >
                      <MessageSquare className="h-3 w-3" />
                      AI Coach
                    </button>
                  )}
                  {!openPanels.demo && (
                    <button
                      type="button"
                      onClick={() => restorePanel("demo")}
                      className="inline-flex items-center gap-1 rounded-md border border-emerald-200 bg-emerald-50 px-2 py-1 text-[11px] font-semibold text-emerald-700 hover:bg-emerald-100"
                    >
                      <Compass className="h-3 w-3" />
                      Demo &amp; Assist
                    </button>
                  )}
                  <button
                    type="button"
                    onClick={() => minimizePanel("main")}
                    disabled={openCount <= 1}
                    className="rounded-md p-1 text-slate-400 hover:bg-slate-100 hover:text-slate-700 disabled:cursor-not-allowed disabled:opacity-40"
                    title={openCount > 1 ? "Minimize Function panel" : "Keep at least one panel open"}
                    aria-label="Minimize Function panel"
                  >
                    <Minimize2 className="h-3.5 w-3.5" />
                  </button>
                </div>
              </div>
              <main className="flex-1 overflow-y-auto p-4 sm:p-6">{renderMainContent()}</main>
            </section>
          )}

          {/* Separator between Main and Chat (when both open) */}
          {openPanels.main && openPanels.chat && (
            <div
              role="separator"
              aria-orientation="vertical"
              aria-label="Resize Function and AI Coach panels (double-click to reset)"
              title="Drag to resize · Double-click to reset"
              onMouseDown={(e) => startDrag("main-chat", e)}
              onDoubleClick={resetPanelWidths}
              className={`flex w-1.5 shrink-0 cursor-col-resize items-center justify-center transition-colors group ${
                dragHandle === "main-chat" ? "bg-indigo-500" : "bg-slate-200/80 hover:bg-indigo-400"
              }`}
            >
              <div className="h-10 w-0.5 rounded-full bg-slate-400 group-hover:bg-white" />
            </div>
          )}

          {/* Separator between Main and Demo (when Chat is minimized) */}
          {openPanels.main && !openPanels.chat && openPanels.demo && (
            <div
              role="separator"
              aria-orientation="vertical"
              aria-label="Resize Function and Demo panels (double-click to reset)"
              title="Drag to resize · Double-click to reset"
              onMouseDown={(e) => startDrag("main-demo", e)}
              onDoubleClick={resetPanelWidths}
              className={`flex w-1.5 shrink-0 cursor-col-resize items-center justify-center transition-colors group ${
                dragHandle === "main-demo" ? "bg-emerald-500" : "bg-slate-200/80 hover:bg-emerald-400"
              }`}
            >
              <div className="h-10 w-0.5 rounded-full bg-slate-400 group-hover:bg-white" />
            </div>
          )}

          {/* Panel 2: AI Coach Chat */}
          {openPanels.chat && (
            <div
              style={openPanels.main ? { width: `${chatWidth}px` } : undefined}
              className={`h-full min-w-0 ${openPanels.main ? "shrink-0" : "flex-1"}`}
            >
              <ContextChatPanel
                context={chatContext}
                externalPrompt={externalPrompt}
                onVocabSaved={() => void loadAll()}
                canMinimize={openCount > 1}
                onMinimize={() => minimizePanel("chat")}
              />
            </div>
          )}

          {/* Separator between Chat and Demo (when both open) */}
          {openPanels.chat && openPanels.demo && (
            <div
              role="separator"
              aria-orientation="vertical"
              aria-label="Resize AI Coach and Demo panels (double-click to reset)"
              title="Drag to resize · Double-click to reset"
              onMouseDown={(e) => startDrag("chat-demo", e)}
              onDoubleClick={resetPanelWidths}
              className={`flex w-1.5 shrink-0 cursor-col-resize items-center justify-center transition-colors group ${
                dragHandle === "chat-demo" ? "bg-emerald-500" : "bg-slate-200/80 hover:bg-emerald-400"
              }`}
            >
              <div className="h-10 w-0.5 rounded-full bg-slate-400 group-hover:bg-white" />
            </div>
          )}

          {/* Panel 3: Contextual Demo & Assist */}
          {openPanels.demo && (
            <div
              style={openPanels.main || openPanels.chat ? { width: `${demoWidth}px` } : undefined}
              className={`h-full min-w-0 ${openPanels.main || openPanels.chat ? "shrink-0" : "flex-1"}`}
            >
              <DemoAssistPanel
                activeTab={activeTab}
                canMinimize={openCount > 1}
                onMinimize={() => minimizePanel("demo")}
                onOpenFullDemo={() => handleNavigate("demo")}
                onAskChat={(prompt) => triggerChat(prompt)}
              />
            </div>
          )}
        </div>

        {/* Mobile Single-Panel Workspace (< lg) */}
        <div className="flex lg:hidden flex-1 overflow-hidden">
          {mobilePanel === "main" && (
            <main className="flex-1 overflow-y-auto p-4">{renderMainContent()}</main>
          )}
          {mobilePanel === "chat" && (
            <div className="flex-1 h-full">
              <ContextChatPanel
                context={chatContext}
                externalPrompt={externalPrompt}
                onVocabSaved={() => void loadAll()}
              />
            </div>
          )}
          {mobilePanel === "demo" && (
            <div className="flex-1 h-full">
              <DemoAssistPanel
                activeTab={activeTab}
                canMinimize={false}
                onMinimize={() => setMobilePanel("main")}
                onOpenFullDemo={() => handleNavigate("demo")}
                onAskChat={(prompt) => triggerChat(prompt)}
              />
            </div>
          )}
        </div>
      </div>
    </AudioCoordinatorProvider>
  );
}
