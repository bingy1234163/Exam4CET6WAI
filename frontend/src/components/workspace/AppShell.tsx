"use client";

import React, { useCallback, useEffect, useRef, useState } from "react";
import Link from "next/link";
import {
  Award,
  BarChart3,
  BookMarked,
  BookOpen,
  Bug,
  ClipboardCheck,
  Compass,
  Eye,
  EyeOff,
  Globe2,
  Headphones,
  LayoutDashboard,
  LayoutGrid,
  MessageSquare,
  Minimize2,
  PanelLeft,
  PanelRight,
  PanelTop,
  PenTool,
  RotateCcw,
  Settings,
  Shield,
  Swords,
  UserCircle2,
  Wand2,
} from "lucide-react";
import { api, setAuthToken } from "@/lib/api";
import { AudioCoordinatorProvider } from "@/lib/audio";
import type {
  AuthUser,
  ChatContextPayload,
  MainTab,
  MistakeItem,
  PdcaRoiResponse,
  ScoreAnalytics,
  StudyPlan,
  UserProfile,
  VocabCard,
  WordbookCatalogItem,
} from "@/lib/types";
import { AnalyticsPanel } from "@/components/analytics/AnalyticsPanel";
import { ScoringPanel } from "@/components/analytics/ScoringPanel";
import { MultiplayerArenaPanel } from "@/components/arena/MultiplayerArenaPanel";
import { AccountManagerModal } from "@/components/auth/AccountManagerModal";
import { ReportIssueModal } from "@/components/feedback/ReportIssueModal";
import { SetupModal, type MenuPosition } from "@/components/workspace/SetupModal";
import { ContextChatPanel } from "@/components/chat/ContextChatPanel";
import { DashboardPanel } from "@/components/dashboard/DashboardPanel";
import { DemoAssistPanel } from "@/components/demo/DemoAssistPanel";
import { DemoGuidePanel } from "@/components/demo/DemoGuidePanel";
import { SimulateExamStudio } from "@/components/mock/SimulateExamStudio";
import { ErrorReplayPanel } from "@/components/practice/ErrorReplayPanel";
import { ListeningStudio } from "@/components/practice/ListeningStudio";
import { ReadingTrainer } from "@/components/practice/ReadingTrainer";
import { WritingTranslationStudio } from "@/components/practice/WritingTranslationStudio";
import { CustomExamPanel, type ExamCatalogItem } from "@/components/practice/CustomExamPanel";
import { FlashcardStudio } from "@/components/vocab/FlashcardStudio";

const NAV_ITEMS: { id: MainTab; label: string; icon: React.ComponentType<{ className?: string }> }[] = [
  { id: "dashboard", label: "PDCA & Plan", icon: LayoutDashboard },
  { id: "mock", label: "Simulate Exam", icon: ClipboardCheck },
  { id: "custom_exam", label: "Custom Exam", icon: Wand2 },
  { id: "scoring", label: "Scoring", icon: Award },
  { id: "arena", label: "Arena", icon: Swords },
  { id: "analytics", label: "Score Analytics", icon: BarChart3 },
  { id: "listening", label: "Listening", icon: Headphones },
  { id: "reading", label: "Reading", icon: BookOpen },
  { id: "writing", label: "Writing & Trans.", icon: PenTool },
  { id: "errors", label: "Error Replay", icon: RotateCcw },
  { id: "vocab", label: "FlashCard", icon: BookMarked },
  { id: "demo", label: "Demo & Guide", icon: Compass },
];

type DeviceClass = "pc" | "tablet" | "mobile";
type DeviceFontMap = Record<DeviceClass, number>;
type PanelKey = "main" | "chat" | "demo";
type OpenPanels = Record<PanelKey, boolean>;
type DragHandle = "main-chat" | "main-demo" | "chat-demo" | null;

const FONT_CONFIG_STORAGE_KEY = "exam4cet6wai_device_font_px_v2";
const DEFAULT_DEVICE_FONTS: DeviceFontMap = {
  pc: 18,
  tablet: 17,
  mobile: 16,
};
const DEVICE_FONT_PRESETS: Record<DeviceClass, { label: string; px: number }[]> = {
  pc: [
    { label: "S", px: 16 },
    { label: "M", px: 18 },
    { label: "L", px: 20 },
    { label: "XL", px: 22 },
  ],
  tablet: [
    { label: "S", px: 15 },
    { label: "M", px: 17 },
    { label: "L", px: 19 },
    { label: "XL", px: 21 },
  ],
  mobile: [
    { label: "S", px: 14 },
    { label: "M", px: 16 },
    { label: "L", px: 18 },
    { label: "XL", px: 20 },
  ],
};
const MIN_FONT_PX = 13;
const MAX_FONT_PX = 24;

function detectDeviceClass(width: number): DeviceClass {
  if (width >= 1024) return "pc";
  if (width >= 640) return "tablet";
  return "mobile";
}

const OPEN_PANELS_STORAGE_KEY = "exam4cet6wai_open_panels_v1";
const CHAT_WIDTH_STORAGE_KEY = "exam4cet6wai_chat_width";
const DEMO_WIDTH_STORAGE_KEY = "exam4cet6wai_demo_width";
const REENTRY_NAV_STORAGE_KEY = "exam4cet6wai_reentry_nav_v1";
const MENU_POSITION_STORAGE_KEY = "exam4cet6wai_menu_position_v1";
const MENU_HIDDEN_STORAGE_KEY = "exam4cet6wai_menu_hidden_v1";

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
  const [navHydrated, setNavHydrated] = useState(false);
  const [menuPosition, setMenuPosition] = useState<MenuPosition>("top");
  const [menuHidden, setMenuHidden] = useState(false);
  const [setupModalOpen, setSetupModalOpen] = useState(false);

  // Restore last active tab, subsection & menu position (Top / Right / Left)
  useEffect(() => {
    try {
      const savedPos = window.localStorage.getItem(MENU_POSITION_STORAGE_KEY);
      if (savedPos === "left" || savedPos === "right" || savedPos === "top") {
        setMenuPosition(savedPos);
      }
      const savedHidden = window.localStorage.getItem(MENU_HIDDEN_STORAGE_KEY);
      if (savedHidden === "1") {
        setMenuHidden(true);
      }
      const params = new URLSearchParams(window.location.search);
      const urlTab = params.get("tab") as MainTab | null;
      if (urlTab && NAV_ITEMS.some((item) => item.id === urlTab)) {
        setActiveTab(urlTab);
      } else {
        const raw = window.localStorage.getItem(REENTRY_NAV_STORAGE_KEY);
        if (raw) {
          const parsed = JSON.parse(raw) as { activeTab?: MainTab; subHint?: string };
          if (parsed.activeTab && NAV_ITEMS.some((item) => item.id === parsed.activeTab)) {
            setActiveTab(parsed.activeTab);
            if (typeof parsed.subHint === "string") setSubHint(parsed.subHint);
          }
        }
      }
    } catch {
      // ignore storage errors
    } finally {
      setNavHydrated(true);
    }
  }, []);

  const toggleMenuHidden = () => {
    setMenuHidden((prev) => {
      const next = !prev;
      try {
        window.localStorage.setItem(MENU_HIDDEN_STORAGE_KEY, next ? "1" : "0");
      } catch {
        // ignore storage errors
      }
      return next;
    });
  };

  const changeMenuPosition = (next: MenuPosition) => {
    setMenuPosition(next);
    try {
      window.localStorage.setItem(MENU_POSITION_STORAGE_KEY, next);
    } catch {
      // ignore storage errors
    }
  };

  useEffect(() => {
    if (!navHydrated) return;
    try {
      window.localStorage.setItem(
        REENTRY_NAV_STORAGE_KEY,
        JSON.stringify({ activeTab, subHint })
      );
    } catch {
      // ignore storage errors
    }
  }, [navHydrated, activeTab, subHint]);
  const [deviceClass, setDeviceClass] = useState<DeviceClass>("pc");
  const [deviceFonts, setDeviceFonts] = useState<DeviceFontMap>(DEFAULT_DEVICE_FONTS);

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

  // Per-device font size detection & persistence (PC / Tablet / Mobile)
  useEffect(() => {
    const updateDevice = () => setDeviceClass(detectDeviceClass(window.innerWidth));
    updateDevice();
    window.addEventListener("resize", updateDevice);
    try {
      const raw = window.localStorage.getItem(FONT_CONFIG_STORAGE_KEY);
      if (raw) {
        const parsed = JSON.parse(raw) as Partial<DeviceFontMap>;
        setDeviceFonts({
          pc:
            typeof parsed.pc === "number" && parsed.pc >= MIN_FONT_PX && parsed.pc <= MAX_FONT_PX
              ? parsed.pc
              : DEFAULT_DEVICE_FONTS.pc,
          tablet:
            typeof parsed.tablet === "number" &&
            parsed.tablet >= MIN_FONT_PX &&
            parsed.tablet <= MAX_FONT_PX
              ? parsed.tablet
              : DEFAULT_DEVICE_FONTS.tablet,
          mobile:
            typeof parsed.mobile === "number" &&
            parsed.mobile >= MIN_FONT_PX &&
            parsed.mobile <= MAX_FONT_PX
              ? parsed.mobile
              : DEFAULT_DEVICE_FONTS.mobile,
        });
      }
    } catch {
      // Ignore storage access errors
    }
    return () => window.removeEventListener("resize", updateDevice);
  }, []);

  const activeFontPx = deviceFonts[deviceClass];

  useEffect(() => {
    document.documentElement.style.fontSize = `${activeFontPx}px`;
    try {
      window.localStorage.setItem(FONT_CONFIG_STORAGE_KEY, JSON.stringify(deviceFonts));
    } catch {
      // Ignore storage access errors
    }
  }, [activeFontPx, deviceFonts]);

  const setDeviceFontPx = (dev: DeviceClass, px: number) => {
    const clamped = Math.max(MIN_FONT_PX, Math.min(MAX_FONT_PX, Math.round(px)));
    setDeviceFonts((prev) => ({ ...prev, [dev]: clamped }));
  };

  const [profile, setProfile] = useState<UserProfile | null>(null);
  const [roi, setRoi] = useState<PdcaRoiResponse | null>(null);
  const [plan, setPlan] = useState<StudyPlan | null>(null);
  const [analytics, setAnalytics] = useState<ScoreAnalytics | null>(null);
  const [mistakes, setMistakes] = useState<MistakeItem[]>([]);
  const [vocab, setVocab] = useState<VocabCard[]>([]);
  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  const [exam, setExam] = useState<{ id: string; title: string; quality_score: number; payload: any } | null>(null);
  const [examList, setExamList] = useState<ExamCatalogItem[]>([]);
  const [wordbooks, setWordbooks] = useState<WordbookCatalogItem[]>([]);
  const [defaultWordbook, setDefaultWordbook] = useState<string>(() => {
    if (typeof window === "undefined") return "cet6_core";
    return window.localStorage.getItem("exam4cet6wai_default_wordbook") || "cet6_core";
  });
  const [showChinese, setShowChinese] = useState<boolean>(() => {
    if (typeof window === "undefined") return true;
    const raw = window.localStorage.getItem("exam4cet6wai_show_chinese");
    return raw === null ? true : raw === "true";
  });
  const [error, setError] = useState<string | null>(null);
  const [authUser, setAuthUser] = useState<AuthUser | null>(null);
  const [accountModalOpen, setAccountModalOpen] = useState(false);
  const [reportModalOpen, setReportModalOpen] = useState(false);

  const [chatContext, setChatContext] = useState<ChatContextPayload>({
    active_tab: "dashboard",
    exam_id: "cet6-mock-demo-001",
  });
  const [externalPrompt, setExternalPrompt] = useState<{ id: number; text: string } | null>(null);

  const loadAll = useCallback(async () => {
    try {
      const [meRes, p, r, pl, an, mk, vc, exList, wbRes] = await Promise.all([
        api.getAuthMe().catch(() => ({ user: null })),
        api.getProfile(),
        api.getPdcaRoi(),
        api.getPlan(),
        api.getAnalytics(),
        api.listMistakes(),
        api.listVocab(),
        api.listExams(),
        api.flashcardsWordbooks().catch(() => ({ wordbooks: [] })),
      ]);
      setAuthUser(meRes.user);
      setProfile(p);
      if (p.default_wordbook) {
        setDefaultWordbook(p.default_wordbook);
        if (typeof window !== "undefined") {
          window.localStorage.setItem("exam4cet6wai_default_wordbook", p.default_wordbook);
        }
      }
      if (typeof p.show_chinese === "boolean") {
        setShowChinese(p.show_chinese);
        if (typeof window !== "undefined") {
          window.localStorage.setItem("exam4cet6wai_show_chinese", String(p.show_chinese));
        }
      }
      setWordbooks(wbRes.wordbooks || []);
      setRoi(r);
      setPlan(pl);
      setAnalytics(an);
      setMistakes(mk.mistakes);
      setVocab(vc.cards);
      setExamList(exList.exams);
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

  // Capture live 3rd-party OAuth callback token from URL hash (#oauth_token=...)
  useEffect(() => {
    if (typeof window === "undefined") return;
    const hash = window.location.hash || "";
    if (hash.includes("oauth_token=")) {
      const params = new URLSearchParams(hash.replace(/^#/, ""));
      const tok = params.get("oauth_token");
      if (tok) {
        setAuthToken(tok);
        window.history.replaceState(null, "", window.location.pathname + window.location.search);
      }
    }
  }, []);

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
          onNavigate={handleNavigate}
          onTargetUpdated={() => void loadAll()}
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
          onNavigateArea={handleNavigate}
        />
      )}

      {activeTab === "reading" && exam && (
        <ReadingTrainer
          examId={exam.id}
          sections={exam.payload.sections}
          initialSubsection={subHint}
          onAskChat={(prompt, patch) => triggerChat(prompt, patch)}
          onSubmitted={() => void loadAll()}
          onNavigateArea={handleNavigate}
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
          onNavigateArea={handleNavigate}
        />
      )}

      {activeTab === "errors" && (
        <ErrorReplayPanel
          section="all"
          title="Error Replay · All Areas"
          onRefreshParent={() => void loadAll()}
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
          onNavigateArea={handleNavigate}
        />
      )}

      {activeTab === "vocab" && (
        <FlashcardStudio
          defaultWordbook={defaultWordbook}
          defaultShowChinese={showChinese}
          onRefreshParent={() => void loadAll()}
          onAskChat={(prompt, extra) => triggerChat(prompt, extra)}
        />
      )}

      {activeTab === "custom_exam" && (
        <CustomExamPanel
          exams={examList}
          selectedExamId={exam?.id || ""}
          defaultWordbook={defaultWordbook}
          wordbooks={wordbooks}
          onSelectAndLaunch={async (examId, targetTab) => {
            const full = await api.getExam(examId);
            setExam(full);
            setChatContext((prev) => ({ ...prev, exam_id: full.id }));
            handleNavigate(targetTab);
          }}
          onExamGenerated={async (newExamId) => {
            const [exList, full] = await Promise.all([api.listExams(), api.getExam(newExamId)]);
            setExamList(exList.exams);
            setExam(full);
            setChatContext((prev) => ({ ...prev, exam_id: full.id }));
          }}
        />
      )}

      {activeTab === "scoring" && <ScoringPanel onNavigate={handleNavigate} />}

      {activeTab === "arena" && (
        <MultiplayerArenaPanel
          defaultDisplayName={authUser?.name || profile?.name || "Player"}
          defaultWordbook={defaultWordbook}
          defaultShowChinese={showChinese}
          wordbooks={wordbooks}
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
  const isAdminUser = Boolean(
    authUser?.authenticated && !authUser.is_guest && authUser.permissions?.includes("rbac:manage")
  );
  const isSignedIn = Boolean(authUser?.authenticated && !authUser.is_guest);

  const renderSideMenu = (side: "left" | "right") => (
    <aside
      className={`flex w-52 shrink-0 flex-col justify-between bg-white p-2.5 overflow-y-auto ${
        side === "left" ? "border-r border-slate-200" : "border-l border-slate-200"
      }`}
    >
      <div className="space-y-3">
        <div className="flex items-center justify-between gap-1.5 px-1">
          <div className="flex items-center gap-1.5 min-w-0">
            <Link
              href="/"
              title="Back to All Apps Portal"
              className="shrink-0 rounded-lg border border-slate-200 bg-slate-50 p-1 text-slate-600 hover:bg-slate-100 hover:text-indigo-700"
            >
              <LayoutGrid className="h-3.5 w-3.5" />
            </Link>
            <Link
              href="/society"
              title="WAI Society & Marketplace"
              className="shrink-0 rounded-lg border border-amber-200 bg-amber-50 p-1 text-amber-700 hover:bg-amber-100"
            >
              <Globe2 className="h-3.5 w-3.5" />
            </Link>
            <span className="truncate rounded-lg bg-indigo-600 px-2 py-1 text-xs font-extrabold tracking-wide text-white">
              Exam4CET6WAI
            </span>
          </div>
          <button
            type="button"
            onClick={toggleMenuHidden}
            title="Hide menu"
            className="rounded-md p-1 text-slate-500 hover:bg-slate-100 hover:text-slate-900"
          >
            <EyeOff className="h-3.5 w-3.5" />
          </button>
        </div>

        <div className="flex items-center justify-between rounded-lg bg-slate-50 border border-slate-200/80 px-2.5 py-1.5 text-[11px] text-slate-600">
          <span>
            Score <strong>{roi.milestone.current_score}</strong>/{profile.target_score}
          </span>
          <span className="rounded-full bg-emerald-50 border border-emerald-200 px-1.5 py-0.2 text-[10px] font-semibold text-emerald-700">
            {plan.days_remaining}d
          </span>
        </div>

        <nav aria-label="Function menu" className="space-y-1">
          {NAV_ITEMS.map(({ id, label, icon: Icon }) => (
            <button
              key={id}
              type="button"
              onClick={() => handleNavigate(id)}
              className={`w-full flex items-center gap-2 rounded-lg px-2.5 py-2 text-left text-xs font-semibold transition-colors ${
                activeTab === id
                  ? id === "demo"
                    ? "bg-emerald-50 text-emerald-700 ring-1 ring-emerald-200"
                    : "bg-indigo-50 text-indigo-700 ring-1 ring-indigo-200"
                  : "text-slate-600 hover:bg-slate-100 hover:text-slate-900"
              }`}
            >
              <Icon className="h-4 w-4 shrink-0" />
              <span className="truncate">{label}</span>
            </button>
          ))}
        </nav>
      </div>

      {/* Unified Utility Controls (grouped right with the menu) */}
      <div className="mt-4 space-y-1.5 border-t border-slate-200 pt-3">
        <button
          type="button"
          onClick={() => setSetupModalOpen(true)}
          className="w-full flex items-center gap-2 rounded-lg border border-slate-200 bg-slate-50 px-2.5 py-1.5 text-xs font-semibold text-slate-700 hover:bg-slate-100"
        >
          <Settings className="h-3.5 w-3.5 text-indigo-600" />
          <span>Setup</span>
        </button>

        <button
          type="button"
          onClick={() => setReportModalOpen(true)}
          className="w-full flex items-center gap-2 rounded-lg border border-slate-200 bg-slate-50 px-2.5 py-1.5 text-xs font-semibold text-slate-700 hover:bg-slate-100"
        >
          <Bug className="h-3.5 w-3.5 text-rose-500" />
          <span>Report</span>
        </button>

        {isAdminUser && (
          <Link
            href="/admin"
            className="w-full flex items-center gap-2 rounded-lg border border-slate-900 bg-slate-900 px-2.5 py-1.5 text-xs font-semibold text-white hover:bg-slate-800"
          >
            <Shield className="h-3.5 w-3.5 text-amber-300" />
            <span>Admin Console</span>
          </Link>
        )}

        <button
          type="button"
          onClick={() => setAccountModalOpen(true)}
          className={`w-full flex items-center gap-2 rounded-lg border px-2.5 py-1.5 text-xs font-semibold transition-colors ${
            isSignedIn
              ? "border-indigo-200 bg-indigo-50 text-indigo-800 hover:bg-indigo-100"
              : "border-slate-300 bg-white text-slate-700 hover:bg-slate-50"
          }`}
        >
          {isSignedIn && authUser ? (
            <>
              <Shield className="h-3.5 w-3.5 text-indigo-600 shrink-0" />
              <span className="truncate flex-1 text-left">{authUser.name}</span>
              <span className="rounded bg-indigo-600 px-1 py-0.2 text-[9px] uppercase text-white">
                {authUser.role}
              </span>
            </>
          ) : (
            <>
              <UserCircle2 className="h-3.5 w-3.5 text-slate-500" />
              <span>Sign In</span>
            </>
          )}
        </button>
      </div>
    </aside>
  );

  return (
    <AudioCoordinatorProvider>
      <div className="relative flex h-screen flex-col overflow-hidden bg-slate-50">
        {/* Floating Restore Bar when Menu is Hidden */}
        {menuHidden && (
          <div
            className={`fixed top-2 z-40 flex items-center gap-1.5 ${
              menuPosition === "left" ? "left-3" : "right-3"
            }`}
          >
            <button
              type="button"
              onClick={toggleMenuHidden}
              className="inline-flex items-center gap-1 rounded-full border border-indigo-200 bg-white/95 px-3 py-1 text-xs font-semibold text-indigo-700 shadow-md hover:bg-indigo-50"
            >
              <Eye className="h-3.5 w-3.5" /> Show Menu
            </button>
            <button
              type="button"
              onClick={() => setSetupModalOpen(true)}
              title="Open Setup"
              className="inline-flex items-center gap-1 rounded-full border border-slate-200 bg-white/95 p-1.5 text-slate-700 shadow-md hover:bg-slate-50"
            >
              <Settings className="h-3.5 w-3.5" />
            </button>
          </div>
        )}

        {/* Unified Top Bar (shown on all screens in Top mode, and mobile/tablet when Desktop is Left/Right) */}
        {!menuHidden && (
          <header
            className={`flex ${
              menuPosition !== "top" ? "lg:hidden" : ""
            } shrink-0 items-center justify-between gap-2 border-b border-slate-200 bg-white px-3 sm:px-4 py-1.5`}
          >
            <div className="flex items-center gap-2 min-w-0 flex-1 overflow-x-auto">
              <Link
                href="/"
                title="Back to All Apps Portal"
                className="inline-flex shrink-0 items-center gap-1 rounded-lg border border-slate-200 bg-slate-50 px-2 py-1 text-[11px] font-semibold text-slate-600 hover:bg-slate-100 hover:text-indigo-700"
              >
                <LayoutGrid className="h-3.5 w-3.5" />
                <span className="hidden xl:inline">Apps</span>
              </Link>
              <Link
                href="/society"
                title="WAI Society & Marketplace"
                className="inline-flex shrink-0 items-center gap-1 rounded-lg border border-amber-200 bg-amber-50 px-2 py-1 text-[11px] font-semibold text-amber-800 hover:bg-amber-100"
              >
                <Globe2 className="h-3.5 w-3.5" />
                <span className="hidden xl:inline">Society</span>
              </Link>
              <span className="shrink-0 rounded-lg bg-indigo-600 px-2.5 py-1 text-xs font-extrabold tracking-wide text-white">
                Exam4CET6WAI
              </span>
              <nav aria-label="Function menu" className="flex items-center gap-1">
                {NAV_ITEMS.map(({ id, label, icon: Icon }) => (
                  <button
                    key={id}
                    type="button"
                    onClick={() => handleNavigate(id)}
                    className={`inline-flex shrink-0 items-center gap-1.5 rounded-lg px-2.5 py-1.5 text-xs font-semibold transition-colors ${
                      activeTab === id
                        ? id === "demo"
                          ? "bg-emerald-50 text-emerald-700 ring-1 ring-emerald-200"
                          : "bg-indigo-50 text-indigo-700 ring-1 ring-indigo-200"
                        : "text-slate-600 hover:bg-slate-100 hover:text-slate-900"
                    }`}
                  >
                    <Icon className="h-3.5 w-3.5" />
                    {label}
                  </button>
                ))}
              </nav>
            </div>

            {/* Unified Utility Controls aligned with Top Menu */}
            <div className="flex items-center gap-1.5 shrink-0 border-l border-slate-200 pl-2">
              <button
                type="button"
                onClick={() => setSetupModalOpen(true)}
                title="Workspace Setup (Menu position, Panels, Font size, Voice)"
                className="inline-flex items-center gap-1 rounded-lg border border-slate-200 bg-slate-50 px-2.5 py-1 text-xs font-semibold text-slate-700 hover:bg-slate-100"
              >
                <Settings className="h-3.5 w-3.5 text-indigo-600" />
                <span className="hidden sm:inline">Setup</span>
              </button>

              <button
                type="button"
                onClick={() => setReportModalOpen(true)}
                title="Report a Bug or Enhancement Request"
                className="inline-flex items-center gap-1 rounded-lg border border-slate-200 bg-slate-50 px-2 py-1 text-xs font-semibold text-slate-700 hover:bg-slate-100"
              >
                <Bug className="h-3.5 w-3.5 text-rose-500" />
                <span className="hidden sm:inline">Report</span>
              </button>

              {isAdminUser && (
                <Link
                  href="/admin"
                  title="Open Full Admin Console & Exam Generation Studio"
                  className="inline-flex items-center gap-1 rounded-lg border border-slate-900 bg-slate-900 px-2.5 py-1 text-xs font-semibold text-white hover:bg-slate-800"
                >
                  <Shield className="h-3.5 w-3.5 text-amber-300" />
                  <span>Admin</span>
                </Link>
              )}

              <button
                type="button"
                onClick={() => setAccountModalOpen(true)}
                className={`inline-flex items-center gap-1.5 rounded-lg border px-2.5 py-1 text-xs font-semibold transition-colors ${
                  isSignedIn
                    ? "border-indigo-200 bg-indigo-50 text-indigo-800 hover:bg-indigo-100"
                    : "border-slate-300 bg-white text-slate-700 hover:bg-slate-50"
                }`}
                title={
                  isSignedIn && authUser
                    ? `Signed in as ${authUser.name} (${authUser.role})`
                    : "Guest Mode — click to Sign In, Register, or connect WeChat"
                }
              >
                {isSignedIn && authUser ? (
                  <>
                    <Shield className="h-3.5 w-3.5 text-indigo-600" />
                    <span className="max-w-[90px] truncate">{authUser.name}</span>
                    <span className="hidden sm:inline rounded bg-indigo-600 px-1.5 py-0.2 text-[9px] uppercase text-white">
                      {authUser.role}
                    </span>
                  </>
                ) : (
                  <>
                    <UserCircle2 className="h-3.5 w-3.5 text-slate-500" />
                    <span>Sign In</span>
                  </>
                )}
              </button>

              <button
                type="button"
                onClick={toggleMenuHidden}
                title="Hide menu bar"
                className="inline-flex items-center rounded-lg border border-slate-200 bg-slate-50 p-1.5 text-slate-500 hover:bg-slate-100 hover:text-slate-900"
              >
                <EyeOff className="h-3.5 w-3.5" />
              </button>
            </div>
          </header>
        )}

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
          {/* Optional Left Unified Menu & Controls Sidebar */}
          {!menuHidden && menuPosition === "left" && renderSideMenu("left")}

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

          {/* Optional Right Unified Menu & Controls Sidebar */}
          {!menuHidden && menuPosition === "right" && renderSideMenu("right")}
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

        <AccountManagerModal
          open={accountModalOpen}
          user={authUser}
          onClose={() => setAccountModalOpen(false)}
          onAuthChanged={loadAll}
        />
        <ReportIssueModal
          open={reportModalOpen}
          onClose={() => setReportModalOpen(false)}
          activeTab={activeTab}
          deviceClass={deviceClass}
        />
        <SetupModal
          open={setupModalOpen}
          onClose={() => setSetupModalOpen(false)}
          menuPosition={menuPosition}
          onChangeMenuPosition={changeMenuPosition}
          menuHidden={menuHidden}
          onToggleMenuHidden={toggleMenuHidden}
          openPanels={openPanels}
          openCount={openCount}
          onTogglePanel={togglePanel}
          deviceClass={deviceClass}
          deviceFonts={deviceFonts}
          devicePresets={DEVICE_FONT_PRESETS}
          minFontPx={MIN_FONT_PX}
          maxFontPx={MAX_FONT_PX}
          onChangeDeviceFont={setDeviceFontPx}
          onResetFonts={() => setDeviceFonts(DEFAULT_DEVICE_FONTS)}
          defaultWordbook={defaultWordbook}
          wordbooks={wordbooks}
          onChangeDefaultWordbook={async (bookId) => {
            setDefaultWordbook(bookId);
            if (typeof window !== "undefined") {
              window.localStorage.setItem("exam4cet6wai_default_wordbook", bookId);
            }
            try {
              const updated = await api.updateProfile({ default_wordbook: bookId });
              setProfile(updated);
            } catch {
              // ignore transient error
            }
          }}
          showChinese={showChinese}
          onChangeShowChinese={async (show) => {
            setShowChinese(show);
            if (typeof window !== "undefined") {
              window.localStorage.setItem("exam4cet6wai_show_chinese", String(show));
            }
            try {
              const updated = await api.updateProfile({ show_chinese: show });
              setProfile(updated);
            } catch {
              // ignore transient error
            }
          }}
          onOpenAccount={() => setAccountModalOpen(true)}
          onOpenReport={() => setReportModalOpen(true)}
        />
      </div>
    </AudioCoordinatorProvider>
  );
}
