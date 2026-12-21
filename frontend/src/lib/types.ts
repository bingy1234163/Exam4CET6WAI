export type MainTab =
  | "dashboard"
  | "mock"
  | "analytics"
  | "listening"
  | "reading"
  | "writing"
  | "vocab"
  | "demo";

export interface UserProfile {
  id: string;
  name: string;
  target_score: number;
  exam_date: string;
  persona_version: "V1_CRAMMER" | "V2_HIGH_SCORE" | "V3_FOUNDATION";
  avg_daily_minutes: number;
  weekday_minutes_map: Record<string, number>;
  estimated_score: number;
  pdca_stage: "PLAN" | "DO" | "CHECK" | "ACT";
  chat_retention_days?: number;
}

export interface SubsectionMethodology {
  title: string;
  steps: string[];
  exam_rule: string;
}

export interface RoiRanking {
  key: string;
  label: string;
  tab: MainTab;
  subsection: string;
  weight_pct: number;
  current_accuracy_pct: number;
  expected_gain_pts: number;
  roi_score: number;
  rationale: string;
  methodology?: SubsectionMethodology;
}

export interface AreaPdcaSummary {
  area: "listening" | "reading" | "writing";
  label: string;
  weight_pct: number;
  current_score: number;
  previous_score: number;
  delta_vs_previous: number;
  target_score: number;
  max_score: number;
  gap_to_target: number;
  target_accuracy_pct: number;
  milestone: {
    current_score: number;
    next_level_target: number;
    final_target: number;
    score_gap: number;
    progress_pct: number;
  };
  priority_subsection: RoiRanking;
  subsections: RoiRanking[];
  unmastered_mistakes: number;
  pdca_steps: { stage: string; title: string; summary: string }[];
}

export interface MockExamReport {
  attempt_id: string;
  exam_id: string;
  exam_title: string;
  mode: "timed" | "flexible";
  duration_sec: number;
  analysis: {
    total_score: number;
    previous_total: number;
    delta_vs_previous: number;
    answered_mcq: number;
    total_mcq: number;
    missed_logged: number;
    section_breakdown: {
      section: string;
      label: string;
      score: number;
      max_score: number;
      target: number;
      gap_to_target: number;
      accuracy_pct: number;
    }[];
    subsection_breakdown: {
      key: string;
      label: string;
      tab: MainTab;
      subsection: string;
      weight_pct: number;
      correct: number | null;
      total: number | null;
      accuracy_pct: number;
    }[];
    error_tags: { error_type: string; count: number }[];
    writing_rubric?: RubricResult;
    translation_rubric?: RubricResult;
  };
  priority: RoiRanking[];
  suggested_materials: PdcaRoiResponse["selected_materials"];
  methodologies: {
    key: string;
    label: string;
    tab: MainTab;
    subsection: string;
    expected_gain_pts: number;
    methodology: SubsectionMethodology;
  }[];
  target: {
    milestone: PdcaRoiResponse["milestone"];
    section_targets: Record<string, number>;
  };
}

export interface PdcaRoiResponse {
  pdca_stage: string;
  pdca_steps: { stage: string; title: string; summary: string; active: boolean }[];
  milestone: {
    current_score: number;
    next_level_target: number;
    final_target: number;
    score_gap: number;
    progress_pct: number;
  };
  next_focus_area: RoiRanking;
  secondary_focus_area: RoiRanking;
  roi_rankings: RoiRanking[];
  selected_materials: {
    material_id: string;
    title: string;
    tab: MainTab;
    subsection: string;
    target_level: string;
    estimated_minutes: number;
    reason: string;
  }[];
  unmastered_mistakes: number;
}

export interface StudyPlan {
  id: string;
  target_score: number;
  exam_date: string;
  days_remaining: number;
  phase: string;
  avg_daily_minutes: number;
  weekday_minutes_map: Record<string, number>;
  completed_count: number;
  total_tasks: number;
  tasks: {
    id: string;
    title: string;
    section: MainTab;
    subsection: string;
    pdca_stage: string;
    estimated_minutes: number;
    reason: string;
    completed: boolean;
  }[];
  roadmap: {
    phase: string;
    window: string;
    target_score: number;
    focus: string;
    active: boolean;
  }[];
  updated_at: string;
}

export interface ScoreAnalytics {
  summary: {
    latest_total: number;
    previous_total: number;
    delta_vs_previous: number;
    next_level_target: number;
    gap_to_next_target: number;
    final_target: number;
    attempts_count: number;
  };
  timeline: {
    attempt_id: string;
    date: string;
    mode: string;
    section: string;
    total_score: number;
    writing: number;
    listening: number;
    reading: number;
    translation: number;
    duration_sec: number;
  }[];
  section_comparison: {
    section: string;
    current: number;
    previous: number;
    delta_vs_previous: number;
    target: number;
    gap_to_target: number;
    max_score: number;
  }[];
  subsections: { subsection: string; accuracy_pct: number }[];
  error_tags: { error_type: string; count: number }[];
  pacing: {
    section: string;
    actual_sec_per_q: number;
    budget_sec_per_q: number;
    status: "on_pace" | "over_budget";
  }[];
}

export interface MistakeItem {
  id: string;
  exam_id: string;
  section: string;
  subsection: string;
  question_number: number;
  prompt_snippet: string;
  user_answer: string;
  correct_answer: string;
  error_type: string;
  explanation: string;
  audio_ref: Record<string, unknown>;
  consecutive_correct: number;
  mastered: boolean;
}

export interface VocabCard {
  id: string;
  word: string;
  meaning: string;
  source_sentence: string;
  section: string;
  question_number?: number | null;
  interval_days: number;
  ease_factor: number;
  next_review_at: string;
  reviews_count: number;
}

export interface ChatContextPayload {
  active_tab: MainTab;
  exam_id: string;
  section?: string;
  subsection?: string;
  question_number?: number;
  selected_text?: string;
  audio_item_id?: string;
  audio_title?: string;
  audio_script?: string;
  focus_line_index?: number;
  analytics_slice?: Record<string, unknown>;
}

export interface ChatWidget {
  type: "micro_drill" | "rubric_diff" | "listening_clip" | "vocab_flashcard" | "pdca_roi_card";
  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  payload: Record<string, any>;
}

export interface ChatMessage {
  id: string;
  role: "user" | "assistant";
  content: string;
  tool_calls?: { tool: string; args: Record<string, unknown> }[];
  widgets?: ChatWidget[];
  audio_clip?: { text: string; title: string; speed: number } | null;
  created_at: string;
}

export interface ChatExchangeSummary {
  id: string;
  title: string;
  created_at: string;
  active_tab: string;
  messages: ChatMessage[];
}

export interface ChatHistoryBundle {
  active_tab: string;
  retention_days: number;
  total_chats: number;
  messages: ChatMessage[];
  history_titles: ChatExchangeSummary[];
}

export interface RubricResult {
  section: "writing" | "translation";
  grading_source?: "ai_llm" | "rule_based";
  score_106_5: number;
  band: string;
  band_note: string;
  word_count: number;
  summary: string;
  diffs: { original: string; improved: string; reason: string }[];
  upgrade_550_sample: string;
}

export type SimilarDifficultyMode = "same" | "step_up" | "target_error";

export interface SimilarPracticeResponse {
  item_id: string;
  exam_id: string;
  section: "listening" | "reading" | "writing" | "translation";
  subsection: string;
  title: string;
  difficulty: number;
  error_tags: string[];
  match_reason: string;
  pool_size: number;
  unseen_remaining: number;
  pool_cycled: boolean;
  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  payload: any;
}

export interface MockHistoryItem {
  attempt_id: string;
  exam_id: string;
  created_at: string;
  date: string;
  total_score: number;
  duration_sec: number;
  sim_mode: string;
  writing: number;
  listening: number;
  reading: number;
  translation: number;
}

export interface AttemptDetail {
  attempt_id: string;
  exam_id: string;
  mode: string;
  section: string;
  total_score_710: number;
  duration_sec: number;
  created_at: string;
  section_scores: {
    writing: number;
    listening: number;
    reading: number;
    translation: number;
  };
  subsections: { subsection: string; accuracy_pct: number }[];
  feedback_summary: Record<string, unknown>;
  report: MockExamReport | null;
  mistakes: MistakeItem[];
  suggested_chat_prompt: string;
}

export type UserRole = "guest" | "student" | "teacher" | "admin";

export interface OAuthIdentity {
  id: string;
  provider: "wechat" | "google" | "github" | string;
  provider_user_id: string;
  display_name: string;
  avatar_url: string;
  linked_at: string;
}

export interface AuthUser {
  id: string;
  name: string;
  username: string;
  email: string;
  role: UserRole;
  permissions: string[];
  is_active: boolean;
  is_guest: boolean;
  authenticated: boolean;
  has_password: boolean;
  avatar_url: string;
  target_score: number;
  exam_date: string;
  avg_daily_minutes: number;
  estimated_score: number;
  chat_retention_days: number;
  connected_providers: OAuthIdentity[];
  created_at: string;
}

export interface OAuthProviderInfo {
  provider: "wechat" | "google" | "github";
  label: string;
  configured: boolean;
  sandbox_available: boolean;
  requires_https_domain: boolean;
}

export interface AdminUserSummary {
  id: string;
  name: string;
  username: string;
  email: string;
  role: UserRole;
  permissions: string[];
  is_active: boolean;
  estimated_score: number;
  target_score: number;
  providers: string[];
  created_at: string;
}

export type IssueReportType = "bug" | "er" | "ux" | "content" | "performance" | "security";
export type IssueImpact = "critical" | "high" | "medium" | "low";
export type IssuePriority = "P0" | "P1" | "P2" | "P3";
export type IssueStatus =
  | "new"
  | "triaged"
  | "fixing"
  | "pr_ready"
  | "approved_deploy"
  | "deployed"
  | "rejected";

export interface IssueReport {
  id: string;
  user_id: string;
  reporter_name: string;
  reporter_role: string;
  title: string;
  description: string;
  report_type: IssueReportType;
  impact: IssueImpact;
  priority: IssuePriority;
  status: IssueStatus;
  active_tab: string;
  device_class: string;
  triage_reason: string;
  pr_url: string;
  deploy_approved_by: string;
  created_at: string;
  updated_at: string;
}

export interface NotificationLogEntry {
  id: string;
  report_id: string;
  event_type: string;
  channel: string;
  status: string;
  detail: string;
  created_at: string;
}

export interface NotificationSettings {
  slack_enabled: boolean;
  slack_webhook_url: string;
  wechat_enabled: boolean;
  wechat_webhook_url: string;
  email_enabled: boolean;
  email_recipients: string;
  smtp_host: string;
  smtp_port: number;
  smtp_user: string;
  smtp_password: string;
  has_smtp_password: boolean;
  smtp_from: string;
  mobile_enabled: boolean;
  mobile_webhook_url: string;
  notify_on_p0_p1: boolean;
  notify_on_pr_ready: boolean;
  updated_at: string;
  recent_logs: NotificationLogEntry[];
}

export interface PaymentPlan {
  id: "free" | "pro_monthly" | "pro_season" | "pro_yearly";
  name: string;
  price_cny: number;
  amount_fen: number;
  duration_days: number;
  badge: string;
  features: string[];
}

export interface PaymentProviderStatus {
  provider: "wechat" | "alipay";
  label: string;
  configured: boolean;
  sandbox_available: boolean;
  requires_https_domain: boolean;
}

export interface PaymentEntitlement {
  plan_tier: string;
  plan_expires_at: string;
  is_pro: boolean;
}

export interface PaymentOrder {
  id: string;
  out_trade_no: string;
  user_id: string;
  provider: "wechat" | "alipay";
  plan_id: string;
  plan_name: string;
  amount_fen: number;
  price_cny: number;
  currency: string;
  status: "pending" | "paid" | "failed" | "refunded" | "expired";
  mode: "sandbox" | "live";
  qr_code_url: string;
  checkout_url: string;
  provider_trade_no: string;
  paid_at: string;
  expires_at: string;
  created_at: string;
}
