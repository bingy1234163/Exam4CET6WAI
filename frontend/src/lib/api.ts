import type {
  AdminAnalyticsOverview,
  AdminAppConfig,
  AdminExamCatalogResponse,
  AdminExamChatResponse,
  AdminExamDetail,
  AdminSqlQueryResult,
  AdminUserSummary,
  AreaPdcaSummary,
  AttemptDetail,
  AuthUser,
  ChatContextPayload,
  ChatHistoryBundle,
  ChatMessage,
  ErrorReplayListResponse,
  ErrorReplaySubmitResponse,
  IssueReport,
  MistakeItem,
  MockExamReport,
  MockHistoryItem,
  NotificationLogEntry,
  NotificationSettings,
  OAuthProviderInfo,
  PaymentEntitlement,
  PaymentOrder,
  PaymentPlan,
  PaymentProviderStatus,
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
const AUTH_TOKEN_STORAGE_KEY = "exam4cet6wai_auth_token";

export function getAuthToken(): string | null {
  if (typeof window === "undefined") return null;
  return window.localStorage.getItem(AUTH_TOKEN_STORAGE_KEY);
}

export function setAuthToken(token: string | null): void {
  if (typeof window === "undefined") return;
  if (token) window.localStorage.setItem(AUTH_TOKEN_STORAGE_KEY, token);
  else window.localStorage.removeItem(AUTH_TOKEN_STORAGE_KEY);
}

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
  const token = getAuthToken();
  const res = await fetch(`${API_BASE}${path}`, {
    ...init,
    headers: {
      "Content-Type": "application/json",
      "X-Session-Id": getClientSessionId(),
      ...(token ? { Authorization: `Bearer ${token}` } : {}),
      ...(init?.headers || {}),
    },
    cache: "no-store",
  });
  if (!res.ok) {
    const text = await res.text();
    try {
      const parsed = JSON.parse(text);
      if (parsed && typeof parsed.detail === "string") {
        throw new Error(parsed.detail);
      }
    } catch (e) {
      if (e instanceof Error && !e.message.startsWith("Unexpected")) throw e;
    }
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
  getAttemptDetail: (attemptId: string) =>
    request<AttemptDetail>(`/api/analytics/attempts/${encodeURIComponent(attemptId)}`),
  getMockHistory: () => request<{ attempts: MockHistoryItem[] }>("/api/mock/history"),

  listExams: () =>
    request<{
      exams: {
        id: string;
        title: string;
        source: string;
        category?: "oob" | "custom";
        quality_score: number;
        created_at?: string;
      }[];
    }>("/api/exams"),
  generateCustomExam: (body: {
    prompt: string;
    title?: string;
    focus_section?: "full" | "listening" | "reading" | "writing" | "translation";
    difficulty?: "foundation" | "standard" | "challenging";
    mode?: "auto" | "llm" | "offline";
    wordbook_id?: string;
  }) =>
    request<{
      exam: {
        id: string;
        title: string;
        source: string;
        category: "custom";
        quality_score: number;
        created_at: string;
      };
      used_mode: string;
      fallback_note?: string;
      assessment: {
        overall_score: number;
        passed_gates?: number;
        total_gates?: number;
      };
    }>("/api/exams/generate-custom", {
      method: "POST",
      body: JSON.stringify(body),
    }),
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
        key_phrase?: string;
        search_strategy?: string;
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
  listErrorReplay: (params?: {
    section?: string;
    subsection?: string;
    order?: "desc" | "asc";
    range_days?: number;
    date_from?: string;
    date_to?: string;
    include_scheduled?: boolean;
    include_resolved?: boolean;
  }) => {
    const qs = new URLSearchParams();
    if (params?.section) qs.set("section", params.section);
    if (params?.subsection) qs.set("subsection", params.subsection);
    if (params?.order) qs.set("order", params.order);
    if (params?.range_days !== undefined) qs.set("range_days", String(params.range_days));
    if (params?.date_from) qs.set("date_from", params.date_from);
    if (params?.date_to) qs.set("date_to", params.date_to);
    if (params?.include_scheduled) qs.set("include_scheduled", "true");
    if (params?.include_resolved) qs.set("include_resolved", "true");
    const suffix = qs.toString() ? `?${qs.toString()}` : "";
    return request<ErrorReplayListResponse>(`/api/error-replay${suffix}`);
  },
  redrillMistake: (id: string, selected_answer: string) =>
    request<ErrorReplaySubmitResponse>(`/api/mistakes/${id}/redrill`, {
      method: "POST",
      body: JSON.stringify({ selected_answer }),
    }),
  resolveMistake: (id: string, resolved = true) =>
    request<{ id: string; resolved: boolean; mastered: boolean; resolved_at: string }>(
      `/api/mistakes/${id}/resolve`,
      {
        method: "POST",
        body: JSON.stringify({ resolved }),
      }
    ),

  listVocab: () => request<{ cards: VocabCard[] }>("/api/vocab"),
  saveVocab: (body: {
    word: string;
    meaning?: string;
    source_sentence: string;
    section: string;
    question_number?: number;
    deck_id?: string;
    phonetic?: string;
    pos?: string;
    meaning_en?: string;
    collocations?: string;
    roots_affixes?: string;
    confusable_words?: string;
    mnemonic?: string;
  }) => request<{ id: string; word: string; status: string; card?: VocabCard }>("/api/vocab", { method: "POST", body: JSON.stringify(body) }),
  reviewVocab: (id: string, rating: "again" | "hard" | "good" | "easy") =>
    request<{ id: string; interval_days: number; card?: VocabCard }>(`/api/vocab/${id}/review`, {
      method: "POST",
      body: JSON.stringify({ rating }),
    }),

  // WordRememberWAI FSRS Flashcards
  flashcardsDecks: () => request<{ decks: import("./types").FlashcardDeck[] }>("/api/flashcards/decks"),
  flashcardsList: (deckId = "all", filterMode = "all") =>
    request<{ cards: VocabCard[] }>(
      `/api/flashcards/cards?deck_id=${encodeURIComponent(deckId)}&filter_mode=${encodeURIComponent(filterMode)}`
    ),
  flashcardsCreate: (body: {
    word: string;
    meaning: string;
    source_sentence?: string;
    deck_id?: string;
    phonetic?: string;
    pos?: string;
    meaning_en?: string;
    collocations?: string;
    roots_affixes?: string;
    confusable_words?: string;
    mnemonic?: string;
  }) => request<{ card: VocabCard }>("/api/flashcards/cards", { method: "POST", body: JSON.stringify(body) }),
  flashcardsDelete: (id: string) =>
    request<{ deleted: boolean; id: string }>(`/api/flashcards/cards/${encodeURIComponent(id)}`, { method: "DELETE" }),
  flashcardsReview: (id: string, rating: "again" | "hard" | "good" | "easy") =>
    request<{ card: VocabCard }>(`/api/flashcards/cards/${encodeURIComponent(id)}/review`, {
      method: "POST",
      body: JSON.stringify({ rating }),
    }),
  flashcardsSeedCet6: () =>
    request<{ added: number; total_in_deck: number; decks: import("./types").FlashcardDeck[] }>(
      "/api/flashcards/seed-cet6",
      { method: "POST" }
    ),
  flashcardsImportCsv: (csv_text: string, deck_id = "custom") =>
    request<{ imported: number; deck_id: string; decks: import("./types").FlashcardDeck[] }>(
      "/api/flashcards/import-csv",
      { method: "POST", body: JSON.stringify({ csv_text, deck_id }) }
    ),
  flashcardsWordbooks: () =>
    request<{ wordbooks: import("./types").WordbookCatalogItem[] }>("/api/flashcards/wordbooks"),
  flashcardsWordbookWords: (bookId: string, limit = 0) =>
    request<{
      book_id: string;
      deck_id: string;
      name: string;
      source: string;
      total_words: number;
      words: import("./types").FunPackWord[];
    }>(
      `/api/flashcards/wordbooks/${encodeURIComponent(bookId)}/words${limit > 0 ? `?limit=${limit}` : ""}`
    ),
  flashcardsLoadWordbook: (bookId: string, batch_size = 50) =>
    request<{
      book_id: string;
      book_name: string;
      deck_id: string;
      added: number;
      remaining: number;
      total_words: number;
      decks: import("./types").FlashcardDeck[];
      wordbooks: import("./types").WordbookCatalogItem[];
    }>(`/api/flashcards/wordbooks/${encodeURIComponent(bookId)}/load`, {
      method: "POST",
      body: JSON.stringify({ batch_size }),
    }),
  flashcardsImportFile: (body: {
    filename: string;
    content_base64: string;
    deck_id?: string;
  }) =>
    request<{
      imported: number;
      skipped_duplicates: number;
      total_parsed: number;
      format: string;
      encoding: string;
      deck_id: string;
      decks: import("./types").FlashcardDeck[];
      wordbooks: import("./types").WordbookCatalogItem[];
    }>("/api/flashcards/import-file", {
      method: "POST",
      body: JSON.stringify(body),
    }),
  flashcardsStats: () => request<import("./types").FlashcardStats>("/api/flashcards/stats"),
  flashcardsFunPack: (topic: string, count = 8) =>
    request<import("./types").FunPackResponse>("/api/flashcards/fun-pack", {
      method: "POST",
      body: JSON.stringify({ topic, count }),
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

  // Auth, 3rd-party OAuth (WeChat/Google/GitHub), Account & RBAC
  getAuthProviders: () =>
    request<{ providers: OAuthProviderInfo[]; roles: Record<string, string[]> }>("/api/auth/providers"),
  getAuthMe: () => request<{ user: AuthUser }>("/api/auth/me"),
  register: (body: {
    username: string;
    password: string;
    display_name?: string;
    email?: string;
    claim_guest_data?: boolean;
  }) =>
    request<{ token: string; expires_at: string; claimed_guest_data: boolean; user: AuthUser }>(
      "/api/auth/register",
      { method: "POST", body: JSON.stringify(body) }
    ),
  login: (body: { identifier: string; password: string }) =>
    request<{ token: string; expires_at: string; user: AuthUser }>("/api/auth/login", {
      method: "POST",
      body: JSON.stringify(body),
    }),
  logout: () => request<{ status: string }>("/api/auth/logout", { method: "POST" }),
  updateAccountProfile: (body: {
    name?: string;
    email?: string;
    target_score?: number;
    exam_date?: string;
    avg_daily_minutes?: number;
    chat_retention_days?: number;
  }) => request<{ user: AuthUser }>("/api/auth/profile", { method: "PATCH", body: JSON.stringify(body) }),
  changePassword: (body: { current_password: string; new_password: string }) =>
    request<{ status: string }>("/api/auth/change-password", { method: "POST", body: JSON.stringify(body) }),
  deleteAccount: (password: string) =>
    request<{ status: string }>("/api/auth/account", { method: "DELETE", body: JSON.stringify({ password }) }),

  startOAuth: (provider: string, mode: "login" | "link" = "login") => {
    const origin = typeof window !== "undefined" ? window.location.origin : "";
    const qs = new URLSearchParams({ mode, redirect_origin: origin });
    return request<{
      provider: string;
      mode: "live" | "sandbox";
      state: string;
      authorize_url: string | null;
      message?: string;
    }>(`/api/auth/oauth/${encodeURIComponent(provider)}/start?${qs.toString()}`);
  },
  completeOAuthSandbox: (
    provider: string,
    body: { state: string; display_name: string; provider_user_id?: string }
  ) =>
    request<{ mode: string; token?: string; user: AuthUser }>(
      `/api/auth/oauth/${encodeURIComponent(provider)}/sandbox-complete`,
      { method: "POST", body: JSON.stringify(body) }
    ),
  unlinkOAuth: (provider: string) =>
    request<{ user: AuthUser }>(`/api/auth/oauth/${encodeURIComponent(provider)}/unlink`, {
      method: "DELETE",
    }),

  adminListUsers: () =>
    request<{ users: AdminUserSummary[]; roles: Record<string, string[]> }>("/api/admin/users"),
  adminUpdateUser: (userId: string, body: { role?: "student" | "teacher" | "admin"; is_active?: boolean }) =>
    request<{ user: AuthUser }>(`/api/admin/users/${encodeURIComponent(userId)}`, {
      method: "PATCH",
      body: JSON.stringify(body),
    }),

  // Saved Answers, Back-Check History & Per-User 100MB Storage Quota
  getAnswerSettings: () =>
    request<{
      answer_retention_days: 7 | 30 | 180 | 365;
      allowed_retention_days: number[];
      storage_limit_mb: number;
      estimated_bytes: number;
      saved_count: number;
    }>("/api/answers/settings"),
  updateAnswerSettings: (body: { answer_retention_days?: 7 | 30 | 180 | 365; storage_limit_mb?: number }) =>
    request<{
      answer_retention_days: 7 | 30 | 180 | 365;
      allowed_retention_days: number[];
      storage_limit_mb: number;
      estimated_bytes: number;
      saved_count: number;
    }>("/api/answers/settings", { method: "PATCH", body: JSON.stringify(body) }),
  getSavedAnswers: (scope: "mock" | "listening" | "reading" | "writing" | "translation", examId: string, subsection = "") => {
    const qs = new URLSearchParams({ scope, exam_id: examId, subsection });
    return request<{
      saved: {
        scope: string;
        exam_id: string;
        subsection: string;
        // eslint-disable-next-line @typescript-eslint/no-explicit-any
        answers: Record<string, any>;
        byte_size: number;
        updated_at: string;
        expires_at: string;
      } | null;
    }>(`/api/answers?${qs.toString()}`);
  },
  saveAnswers: (body: {
    scope: "mock" | "listening" | "reading" | "writing" | "translation";
    exam_id: string;
    subsection?: string;
    // eslint-disable-next-line @typescript-eslint/no-explicit-any
    answers: Record<string, any>;
  }) =>
    request<{ updated_at: string; expires_at: string; estimated_bytes: number; evicted_count: number }>(
      "/api/answers",
      { method: "PUT", body: JSON.stringify(body) }
    ),
  deleteSavedAnswers: (params?: { scope?: string; exam_id?: string; subsection?: string }) => {
    const qs = new URLSearchParams();
    if (params?.scope) qs.set("scope", params.scope);
    if (params?.exam_id) qs.set("exam_id", params.exam_id);
    if (params?.subsection !== undefined) qs.set("subsection", params.subsection);
    const suffix = qs.toString() ? `?${qs.toString()}` : "";
    return request<{ deleted: number }>(`/api/answers${suffix}`, { method: "DELETE" });
  },

  // ER / Bug Reports & Admin Notification Settings
  createIssueReport: (body: {
    title: string;
    description: string;
    type_hint?: "bug" | "er" | "ux" | "content" | "performance" | "security";
    active_tab?: string;
    device_class?: string;
    contact_email?: string;
    contact_info?: string;
    screenshot_data_url?: string;
    // eslint-disable-next-line @typescript-eslint/no-explicit-any
    context?: Record<string, any>;
  }) =>
    request<{ report: IssueReport }>("/api/reports", {
      method: "POST",
      body: JSON.stringify(body),
    }),
  listMyIssueReports: () => request<{ reports: IssueReport[] }>("/api/reports/mine"),
  adminListIssueReports: (filters?: {
    report_type?: string;
    impact?: string;
    priority?: string;
    status?: string;
  }) => {
    const qs = new URLSearchParams();
    if (filters?.report_type) qs.set("report_type", filters.report_type);
    if (filters?.impact) qs.set("impact", filters.impact);
    if (filters?.priority) qs.set("priority", filters.priority);
    if (filters?.status) qs.set("status", filters.status);
    const suffix = qs.toString() ? `?${qs.toString()}` : "";
    return request<{ reports: IssueReport[] }>(`/api/admin/reports${suffix}`);
  },
  adminUpdateIssueReport: (
    reportId: string,
    body: {
      report_type?: string;
      impact?: string;
      priority?: string;
      status?: string;
      pr_url?: string;
    }
  ) =>
    request<{ report: IssueReport }>(`/api/admin/reports/${encodeURIComponent(reportId)}`, {
      method: "PATCH",
      body: JSON.stringify(body),
    }),
  adminGetNotificationSettings: () =>
    request<NotificationSettings>("/api/admin/notifications/settings"),
  adminUpdateNotificationSettings: (body: Partial<NotificationSettings>) =>
    request<NotificationSettings>("/api/admin/notifications/settings", {
      method: "PATCH",
      body: JSON.stringify(body),
    }),
  adminTestNotification: (channel?: "slack" | "wechat" | "email" | "mobile") =>
    request<{ deliveries: NotificationLogEntry[] }>("/api/admin/notifications/test", {
      method: "POST",
      body: JSON.stringify({ channel }),
    }),

  // WeChat Pay & Alipay Payments
  getChatQuota: () =>
    request<{
      is_pro: boolean;
      plan_tier: string;
      unlimited: boolean;
      limit_seconds: number | null;
      used_seconds: number;
      remaining_seconds: number | null;
      exceeded: boolean;
      usage_date: string;
    }>("/api/chat/quota"),
  getPaymentPlans: () =>
    request<{
      plans: PaymentPlan[];
      providers: PaymentProviderStatus[];
      entitlement: PaymentEntitlement;
    }>("/api/payments/plans"),
  createPaymentOrder: (body: {
    provider: "wechat" | "alipay";
    plan_id: "pro_monthly" | "pro_season" | "pro_yearly";
    return_origin?: string;
  }) =>
    request<{ order: PaymentOrder }>("/api/payments/orders", {
      method: "POST",
      body: JSON.stringify(body),
    }),
  listMyPaymentOrders: () =>
    request<{ orders: PaymentOrder[]; entitlement: PaymentEntitlement }>("/api/payments/orders"),
  completeSandboxPayment: (orderId: string) =>
    request<{ order: PaymentOrder; entitlement: PaymentEntitlement }>(
      `/api/payments/orders/${encodeURIComponent(orderId)}/sandbox-pay`,
      { method: "POST" }
    ),
  adminListPaymentOrders: () =>
    request<{
      orders: PaymentOrder[];
      summary: { total_orders: number; paid_orders: number; total_revenue_cny: number };
    }>("/api/admin/payments/orders"),
  adminRefundPaymentOrder: (orderId: string) =>
    request<{ order: PaymentOrder }>(
      `/api/admin/payments/orders/${encodeURIComponent(orderId)}/refund`,
      { method: "POST" }
    ),

  // Admin Console: App Config, Editable RBAC, User Plans & Data Analysis
  adminGetConfig: () => request<{ config: AdminAppConfig }>("/api/admin/config"),
  adminUpdateConfig: (patch: Partial<AdminAppConfig>) =>
    request<{ config: AdminAppConfig }>("/api/admin/config", {
      method: "PATCH",
      body: JSON.stringify(patch),
    }),
  adminGetRbacPermissions: () =>
    request<{ all_permissions: string[]; roles: Record<string, string[]> }>("/api/admin/rbac/permissions"),
  adminUpdateRolePermissions: (role: string, permissions: string[]) =>
    request<{ all_permissions: string[]; roles: Record<string, string[]> }>(
      `/api/admin/rbac/permissions/${encodeURIComponent(role)}`,
      {
        method: "PUT",
        body: JSON.stringify({ permissions }),
      }
    ),
  adminResetRbacPermissions: () =>
    request<{ all_permissions: string[]; roles: Record<string, string[]> }>(
      "/api/admin/rbac/permissions/reset",
      { method: "POST" }
    ),
  adminSetUserPlan: (
    userId: string,
    plan_tier: "free" | "pro_monthly" | "pro_season" | "pro_yearly",
    duration_days = 30
  ) =>
    request<{ user_id: string; plan_tier: string; plan_expires_at: string }>(
      `/api/admin/users/${encodeURIComponent(userId)}/plan`,
      {
        method: "PATCH",
        body: JSON.stringify({ plan_tier, duration_days }),
      }
    ),
  adminGetAnalytics: () => request<AdminAnalyticsOverview>("/api/admin/analytics"),
  adminSearchLogs: (opts?: { q?: string; level?: string; status_min?: number; limit?: number }) => {
    const params = new URLSearchParams();
    if (opts?.q) params.set("q", opts.q);
    if (opts?.level) params.set("level", opts.level);
    if (opts?.status_min !== undefined) params.set("status_min", String(opts.status_min));
    if (opts?.limit !== undefined) params.set("limit", String(opts.limit));
    const qs = params.toString();
    return request<import("./types").AdminLogsResponse>(`/api/admin/logs${qs ? `?${qs}` : ""}`);
  },
  adminToggleLogMonitor: (enabled: boolean) =>
    request<{ enabled: boolean; auto_issues_created: number }>("/api/admin/logs/monitor", {
      method: "POST",
      body: JSON.stringify({ enabled }),
    }),
  adminCreateIssueFromLog: (entry: import("./types").AdminLogEntry) =>
    request<{ id: string; deduplicated: boolean }>("/api/admin/logs/create-issue", {
      method: "POST",
      body: JSON.stringify(entry),
    }),
  adminRunAnalyticsQuery: (sql: string, max_rows = 200) =>
    request<AdminSqlQueryResult>("/api/admin/analytics/query", {
      method: "POST",
      body: JSON.stringify({ sql, max_rows }),
    }),

  // Admin Exam Generation Studio & AI Chat
  adminListExams: () => request<AdminExamCatalogResponse>("/api/admin/exams"),
  adminGetExamDetail: (examId: string) =>
    request<AdminExamDetail>(`/api/admin/exams/${encodeURIComponent(examId)}`),
  adminGenerateExam: (payload: { topic: string; mode?: "auto" | "llm" | "offline"; title?: string }) =>
    request<{
      exam: {
        id: string;
        title: string;
        source: string;
        quality_score: number;
        grade: string;
        passed: boolean;
        created_at: string;
      };
      used_mode: string;
      fallback_note: string;
      assessment: AdminExamDetail["assessment"];
    }>("/api/admin/exams/generate", {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  adminEnhanceExamSkill: (payload: { exam_ids?: string[]; use_llm?: boolean }) =>
    request<{
      status: string;
      version?: string;
      from_version?: string;
      to_version?: string;
      added_rules: string[];
      message?: string;
    }>("/api/admin/exams/enhance-skill", {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  adminDeleteExam: (examId: string) =>
    request<{ deleted: boolean; exam_id: string }>(`/api/admin/exams/${encodeURIComponent(examId)}`, {
      method: "DELETE",
    }),
  adminExamChat: (payload: {
    message: string;
    exam_id?: string | null;
    history?: { role: "user" | "assistant"; content: string }[];
  }) =>
    request<AdminExamChatResponse>("/api/admin/exams/chat", {
      method: "POST",
      body: JSON.stringify(payload),
    }),

  // Scoring Hub (Self-Scoring + Score by Action / Section / Period)
  getScoringOverview: () =>
    request<import("./types").ScoringOverview>("/api/scoring/overview"),
  saveSelfScore: (body: {
    label?: string;
    listening_a: number;
    listening_b: number;
    listening_c: number;
    reading_a: number;
    reading_b: number;
    reading_c: number;
    writing_raw: number;
    translation_raw: number;
    note?: string;
  }) =>
    request<{
      self_score: import("./types").SelfScoreEntry;
      overview: import("./types").ScoringOverview;
    }>("/api/scoring/self-score", {
      method: "POST",
      body: JSON.stringify(body),
    }),
  deleteSelfScore: (scoreId: string) =>
    request<{ deleted: boolean; overview: import("./types").ScoringOverview }>(
      `/api/scoring/self-score/${encodeURIComponent(scoreId)}`,
      { method: "DELETE" }
    ),

  // Multiplayer Arena
  mpListRooms: () =>
    request<{ rooms: import("./types").MpOpenRoom[] }>("/api/multiplayer/rooms"),
  mpCreateRoom: (body: {
    mode: "word_battle" | "mcq_duel";
    topic: string;
    display_name: string;
    include_bot?: boolean;
    wordbook_id?: string;
  }) =>
    request<import("./types").MpRoomState>("/api/multiplayer/rooms", {
      method: "POST",
      body: JSON.stringify(body),
    }),
  mpGetRoom: (code: string) =>
    request<import("./types").MpRoomState>(`/api/multiplayer/rooms/${encodeURIComponent(code)}`),
  mpJoinRoom: (code: string, display_name: string) =>
    request<import("./types").MpRoomState>(`/api/multiplayer/rooms/${encodeURIComponent(code)}/join`, {
      method: "POST",
      body: JSON.stringify({ display_name }),
    }),
  mpStartRoom: (code: string) =>
    request<import("./types").MpRoomState>(`/api/multiplayer/rooms/${encodeURIComponent(code)}/start`, {
      method: "POST",
    }),
  mpAnswerRoom: (code: string, body: { question_index: number; choice: string; elapsed_ms: number }) =>
    request<{
      already_answered: boolean;
      is_correct: boolean;
      points_earned: number;
      correct_answer: string;
      explanation: string;
      room: import("./types").MpRoomState;
    }>(`/api/multiplayer/rooms/${encodeURIComponent(code)}/answer`, {
      method: "POST",
      body: JSON.stringify(body),
    }),
  mpCreateChallenge: (body: {
    mode: "word_battle" | "mcq_duel";
    topic: string;
    display_name: string;
    wordbook_id?: string;
  }) =>
    request<import("./types").MpChallengeState>("/api/multiplayer/challenges", {
      method: "POST",
      body: JSON.stringify(body),
    }),
  mpGetChallenge: (code: string) =>
    request<import("./types").MpChallengeState>(`/api/multiplayer/challenges/${encodeURIComponent(code)}`),
  mpSubmitChallenge: (
    code: string,
    body: { display_name: string; answers: Record<string, string>; duration_sec: number }
  ) =>
    request<{
      score: number;
      correct: number;
      total: number;
      accuracy: number;
      review: { index: number; picked: string; answer: string; is_correct: boolean; explanation: string }[];
      challenge: import("./types").MpChallengeState;
    }>(`/api/multiplayer/challenges/${encodeURIComponent(code)}/submit`, {
      method: "POST",
      body: JSON.stringify(body),
    }),
  mpLeaderboard: () =>
    request<import("./types").MpLeaderboardResponse>("/api/multiplayer/leaderboard"),
  mpCreateSquad: (body: { name: string; display_name: string; weekly_goal_points?: number }) =>
    request<import("./types").MpLeaderboardResponse>("/api/multiplayer/squads", {
      method: "POST",
      body: JSON.stringify(body),
    }),
  mpJoinSquad: (code: string, display_name: string) =>
    request<import("./types").MpLeaderboardResponse>(
      `/api/multiplayer/squads/${encodeURIComponent(code)}/join`,
      {
        method: "POST",
        body: JSON.stringify({ display_name }),
      }
    ),

  // WAI Society & Ecosystem
  societyWallet: () =>
    request<import("./types").SocietyWallet>("/api/society/wallet"),
  societyListings: (params?: { category?: string; trade_mode?: string; q?: string }) => {
    const sp = new URLSearchParams();
    if (params?.category && params.category !== "all") sp.set("category", params.category);
    if (params?.trade_mode && params.trade_mode !== "all") sp.set("trade_mode", params.trade_mode);
    if (params?.q) sp.set("q", params.q);
    const qs = sp.toString();
    return request<{ listings: import("./types").SocietyListing[] }>(
      `/api/society/listings${qs ? `?${qs}` : ""}`
    );
  },
  societyCreateListing: (body: {
    seller_name: string;
    app_scope?: string;
    category: import("./types").SocietyListing["category"];
    trade_mode: import("./types").SocietyListing["trade_mode"];
    title: string;
    description: string;
    price_coins?: number;
    price_cash?: number;
    cash_currency?: "CNY" | "USD";
    exchange_want?: string;
    payload_note?: string;
  }) =>
    request<{
      listing: import("./types").SocietyListing;
      listings: import("./types").SocietyListing[];
    }>("/api/society/listings", {
      method: "POST",
      body: JSON.stringify(body),
    }),
  societyAcquireListing: (
    listingId: string,
    body: {
      buyer_name: string;
      exchange_offer?: string;
      payment_method?: "coins" | "wechat_sandbox" | "alipay_sandbox";
    }
  ) =>
    request<{
      inventory_id: string;
      wallet: import("./types").SocietyWallet;
      listings: import("./types").SocietyListing[];
    }>(`/api/society/listings/${encodeURIComponent(listingId)}/acquire`, {
      method: "POST",
      body: JSON.stringify(body),
    }),
  societyChatList: (channel: string) =>
    request<import("./types").SocietyChatResponse>(
      `/api/society/chat?channel=${encodeURIComponent(channel)}`
    ),
  societyChatPost: (body: { channel: string; display_name: string; content: string }) =>
    request<import("./types").SocietyChatResponse>("/api/society/chat", {
      method: "POST",
      body: JSON.stringify(body),
    }),
  societyPostsList: () =>
    request<{ posts: import("./types").SocietyPost[] }>("/api/society/posts"),
  societyCreatePost: (body: {
    display_name: string;
    tag: string;
    title: string;
    body: string;
  }) =>
    request<{ posts: import("./types").SocietyPost[] }>("/api/society/posts", {
      method: "POST",
      body: JSON.stringify(body),
    }),
  societyLikePost: (postId: string) =>
    request<{ posts: import("./types").SocietyPost[] }>(
      `/api/society/posts/${encodeURIComponent(postId)}/like`,
      { method: "POST" }
    ),
};
