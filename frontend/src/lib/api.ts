import type {
  AreaPdcaSummary,
  ChatContextPayload,
  ChatHistoryBundle,
  ChatMessage,
  MistakeItem,
  MockExamReport,
  PdcaRoiResponse,
  RubricResult,
  ScoreAnalytics,
  SimilarDifficultyMode,
  SimilarPracticeResponse,
  StudyPlan,
  UserProfile,
  VocabCard,
} from "./types";

const API_BASE = (process.env.NEXT_PUBLIC_API_BASE || "").replace(/\/$/, "");
const SESSION_STORAGE_KEY = "exam4cet6wai_session_id";

export function getClientSessionId(): string {
  if (typeof window === "undefined") return "default-user";
  let sid = window.localStorage.getItem(SESSION_STORAGE_KEY);
  if (!sid || !/^[A-Za-z0-9_-]{4,64}$/.test(sid)) {
    const rand =
      typeof crypto !== "undefined" && typeof crypto.randomUUID === "function"
        ? crypto.randomUUID().replace(/-/g, "").slice(0, 16)
        : Math.random().toString(36).slice(2, 14);
    sid = `u-${rand}`;
    window.localStorage.setItem(SESSION_STORAGE_KEY, sid);
  }
  return sid;
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(`${API_BASE}${path}`, {
    ...init,
    headers: {
      "Content-Type": "application/json",
      "X-Session-Id": getClientSessionId(),
      ...(init?.headers || {}),
    },
    cache: "no-store",
  });
  if (!res.ok) {
    const text = await res.text();
    throw new Error(`API ${res.status}: ${text}`);
  }
  return res.json() as Promise<T>;
}

export const api = {
  getProfile: () => request<UserProfile>("/api/profile"),
  updateProfile: (body: Partial<UserProfile>) =>
    request<UserProfile>("/api/profile", { method: "PUT", body: JSON.stringify(body) }),

  getPdcaRoi: () => request<PdcaRoiResponse>("/api/pdca/roi"),
  getAreaPdca: (area: "listening" | "reading" | "writing") =>
    request<AreaPdcaSummary>(`/api/pdca/area/${area}`),
  getPlan: () => request<StudyPlan>("/api/plan"),
  regeneratePlan: (body: { target_score?: number; exam_date?: string; avg_daily_minutes?: number }) =>
    request<StudyPlan>("/api/plan/generate", { method: "POST", body: JSON.stringify(body) }),
  toggleTask: (taskId: string, completed: boolean) =>
    request<StudyPlan>(`/api/plan/tasks/${taskId}`, {
      method: "PATCH",
      body: JSON.stringify({ completed }),
    }),

  getAnalytics: () => request<ScoreAnalytics>("/api/analytics/scores"),
  getDrilldown: (params: { section?: string; error_type?: string }) => {
    const qs = new URLSearchParams();
    if (params.section) qs.set("section", params.section);
    if (params.error_type) qs.set("error_type", params.error_type);
    return request<{
      count: number;
      mistakes: MistakeItem[];
      suggested_chat_prompt: string;
    }>(`/api/analytics/drilldown?${qs.toString()}`);
  },

  listExams: () =>
    request<{ exams: { id: string; title: string; source: string; quality_score: number }[] }>("/api/exams"),
  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  getExam: (examId: string) => request<{ id: string; title: string; quality_score: number; payload: any }>(`/api/exams/${examId}`),

  getSimilarPractice: (body: {
    section: "listening" | "reading" | "writing" | "translation";
    subsection: string;
    difficulty_mode?: SimilarDifficultyMode;
    current_item_id?: string | null;
    exclude_ids?: string[];
  }) =>
    request<SimilarPracticeResponse>("/api/practice/similar", {
      method: "POST",
      body: JSON.stringify(body),
    }),

  submitMcq: (body: {
    exam_id: string;
    section: "listening" | "reading";
    subsection: string;
    answers: Record<string, string>;
    duration_sec: number;
  }) =>
    request<{
      attempt_id: string;
      correct_count: number;
      total_graded: number;
      accuracy_pct: number;
      estimated_total_710: number;
      results: {
        question_number: number;
        user_answer: string;
        correct_answer: string;
        is_correct: boolean;
        explanation: string;
      }[];
    }>("/api/practice/submit-mcq", { method: "POST", body: JSON.stringify(body) }),

  submitMockExam: (body: {
    exam_id: string;
    mcq_answers: Record<string, string>;
    essay_text: string;
    translation_text: string;
    duration_sec: number;
    mode: "timed" | "flexible";
  }) =>
    request<MockExamReport>("/api/mock/submit", { method: "POST", body: JSON.stringify(body) }),

  gradeWriting: (body: { exam_id: string; prompt: string; essay_text: string; target_band: number }) =>
    request<RubricResult>("/api/practice/grade-writing", { method: "POST", body: JSON.stringify(body) }),

  gradeTranslation: (body: {
    exam_id: string;
    source_chinese: string;
    translation_text: string;
    reference_english: string;
    target_band: number;
  }) =>
    request<RubricResult>("/api/practice/grade-translation", { method: "POST", body: JSON.stringify(body) }),

  listMistakes: () => request<{ mistakes: MistakeItem[] }>("/api/mistakes"),
  redrillMistake: (id: string, selected_answer: string) =>
    request<{
      id: string;
      is_correct: boolean;
      correct_answer: string;
      explanation: string;
      consecutive_correct: number;
      mastered: boolean;
    }>(`/api/mistakes/${id}/redrill`, {
      method: "POST",
      body: JSON.stringify({ selected_answer }),
    }),

  listVocab: () => request<{ cards: VocabCard[] }>("/api/vocab"),
  saveVocab: (body: {
    word: string;
    meaning?: string;
    source_sentence: string;
    section: string;
    question_number?: number;
  }) => request<{ id: string; word: string; status: string }>("/api/vocab", { method: "POST", body: JSON.stringify(body) }),
  reviewVocab: (id: string, rating: "again" | "hard" | "good" | "easy") =>
    request<{ id: string; interval_days: number }>(`/api/vocab/${id}/review`, {
      method: "POST",
      body: JSON.stringify({ rating }),
    }),

  getChatHistory: (activeTab?: string, recentChats = 2) => {
    const params = new URLSearchParams();
    if (activeTab) params.set("active_tab", activeTab);
    params.set("recent_chats", String(recentChats));
    return request<ChatHistoryBundle>(`/api/chat/history?${params.toString()}`);
  },
  sendChat: (body: { message: string; context: ChatContextPayload; voice_mode?: boolean }) =>
    request<ChatMessage>("/api/chat/message", { method: "POST", body: JSON.stringify(body) }),
  clearChat: (activeTab?: string) => {
    const qs = activeTab ? `?active_tab=${encodeURIComponent(activeTab)}` : "";
    return request<{ status: string }>(`/api/chat/history${qs}`, { method: "DELETE" });
  },
};
