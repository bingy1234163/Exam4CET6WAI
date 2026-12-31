export type MainTab =
  | "dashboard"
  | "mock"
  | "custom_exam"
  | "scoring"
  | "arena"
  | "analytics"
  | "listening"
  | "reading"
  | "writing"
  | "errors"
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
  default_wordbook?: string;
  show_chinese?: boolean;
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
    original_goal?: number;
    goal_reached?: boolean;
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
    original_goal?: number;
    goal_reached?: boolean;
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
    original_goal?: number;
    goal_reached?: boolean;
    suggested_final_target?: number;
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
  meaning_en?: string;
  phonetic?: string;
  pos?: string;
  source_sentence: string;
  collocations?: string;
  roots_affixes?: string;
  confusable_words?: string;
  mnemonic?: string;
  deck_id?: string;
  section: string;
  question_number?: number | null;
  interval_days: number;
  ease_factor: number;
  next_review_at: string;
  reviews_count: number;
  state?: "new" | "learning" | "review" | "relearning";
  stability?: number;
  difficulty?: number;
  lapses?: number;
  is_leech?: boolean;
  is_due?: boolean;
  is_mastered?: boolean;
  retrievability_pct?: number;
  interval_previews?: Record<"again" | "hard" | "good" | "easy", string>;
}

export interface FlashcardDeck {
  id: string;
  name: string;
  description: string;
  total: number;
  due: number;
  new: number;
  leeches: number;
  mastered: number;
}

export interface WordbookCatalogItem {
  id: string;
  deck_id: string;
  name: string;
  source: string;
  description: string;
  total_words: number;
  loaded_count: number;
  remaining_count: number;
}

export interface FlashcardStats {
  total: number;
  due_today: number;
  new_count: number;
  leeches_count: number;
  mastered_count: number;
  avg_retention_pct: number;
  days_until_exam: number;
  recommended_new_per_day: number;
  forecast_14d: { date: string; due: number }[];
}

export interface FunPackWord {
  word: string;
  phonetic?: string;
  pos?: string;
  meaning: string;
  meaning_en?: string;
  sentence?: string;
}

export interface FunPackResponse {
  topic: string;
  source: string;
  presets: { id: string; label: string }[];
  words: FunPackWord[];
  story: string;
}

export interface AdminLogEntry {
  timestamp: string;
  level: string;
  service: string;
  message: string;
  method: string;
  path: string;
  status_code: number | null;
  duration_ms: number | null;
  user_id: string;
  error: string;
  traceback: string;
  issue_id?: string;
}

export interface AdminLogsResponse {
  entries: AdminLogEntry[];
  summary: {
    total_buffered: number;
    matched: number;
    error_count: number;
    warn_count: number;
    log_file_path: string;
    auto_monitor_enabled?: boolean;
    auto_issues_created?: number;
  };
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
  contact_email?: string;
  contact_info?: string;
  screenshot_data_url?: string;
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
  notify_on_auto_log?: boolean;
  auto_log_slack?: boolean;
  auto_log_email?: boolean;
  auto_log_mobile?: boolean;
  auto_log_wechat?: boolean;
  notify_on_manual_report?: boolean;
  manual_report_slack?: boolean;
  manual_report_email?: boolean;
  manual_report_mobile?: boolean;
  manual_report_wechat?: boolean;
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

export interface AdminAppConfig {
  free_ai_coach_daily_minutes: number;
  default_answer_retention_days: 7 | 30 | 180 | 365;
  default_storage_limit_mb: number;
  allow_guest_mode: boolean;
  oauth_allow_sandbox: boolean;
  payments_allow_sandbox: boolean;
  plan_price_pro_monthly_cny: number;
  plan_price_pro_season_cny: number;
  plan_price_pro_yearly_cny: number;
  app_banner_notice: string;
}

export interface AdminAnalyticsOverview {
  kpis: {
    total_users: number;
    registered_users: number;
    pro_users: number;
    pro_conversion_pct: number;
    total_attempts: number;
    full_mocks: number;
    avg_estimated_score: number;
    paid_orders: number;
    total_revenue_cny: number;
    open_p0_p1_issues: number;
    total_issues: number;
    saved_answers_kb: number;
    ai_coach_active_users_today: number;
    ai_coach_minutes_today: number;
  };
  role_breakdown: { role: string; count: number }[];
  score_distribution: { bucket: string; count: number }[];
  section_performance: {
    section: string;
    attempts: number;
    avg_scaled_score: number;
    avg_pct: number;
  }[];
  top_mistakes: { section: string; error_tag: string; count: number }[];
  daily_trend: { day: string; attempts: number; avg_score: number }[];
  revenue_by_provider: { provider: string; orders: number; revenue_cny: number }[];
  preset_queries: { id: string; title: string; description: string; sql: string }[];
}

export interface AdminSqlQueryResult {
  columns: string[];
  rows: (string | number | boolean | null)[][];
  row_count: number;
  truncated: boolean;
}

export interface AdminExamSummaryItem {
  id: string;
  title: string;
  source: string;
  created_at: string;
  quality_score: number;
  grade: string;
  passed: boolean;
  dimension_scores: Record<string, number>;
  recommendations_count: number;
  error_count: number;
  warning_count: number;
  attempts_count: number;
  avg_score_710: number;
  last_attempt_at: string;
}

export interface AdminExamCatalogResponse {
  exams: AdminExamSummaryItem[];
  summary: {
    total_exams: number;
    passed_gates_count: number;
    avg_quality_score: number;
    total_attempts: number;
    skill_version: string;
    llm_configured: boolean;
    llm_model: string;
  };
}

export interface AdminExamRecommendation {
  dimension: string;
  rule_id: string;
  severity: string;
  message: string;
}

export interface AdminExamDetail {
  id: string;
  title: string;
  source: string;
  created_at: string;
  quality_score: number;
  assessment: {
    exam_id: string;
    exam_title: string;
    overall_score: number;
    grade: string;
    passed: boolean;
    quality_gates: Record<string, boolean>;
    dimensions: Record<string, { score: number; weight: number; [key: string]: unknown }>;
    recommendations: AdminExamRecommendation[];
  };
  section_summary: {
    writing_topic: string;
    listening_counts: { long_conversations: number; passages: number; lectures: number };
    reading_a_blanks: number;
    reading_b_title: string;
    reading_c_titles: string[];
    translation_snippet: string;
  };
  usage_by_section: { section: string; attempts: number; avg_score_710: number }[];
}

export interface AdminExamChatAction {
  type: "enhance_skill" | "generate_exam";
  label: string;
  exam_id?: string;
  topic?: string;
}

export interface AdminExamChatResponse {
  reply: string;
  source: "llm" | "rule_based";
  exam_id: string | null;
  suggested_actions: AdminExamChatAction[];
}

export interface ErrorReplayRelatedArea {
  label: string;
  tab: MainTab;
  section: string;
  subsection: string;
  reason: string;
}

export interface ErrorReplayItem {
  id: string;
  exam_id: string;
  exam_title: string;
  section: string;
  subsection: string;
  question_number: number;
  prompt_snippet: string;
  original_stem: string;
  options: Record<string, string>;
  source_text: string;
  item_title: string;
  user_answer: string;
  correct_answer: string;
  error_type: string;
  explanation: string;
  key_phrase: string;
  search_strategy: string;
  hint: {
    analysis: string;
    skill_hint: string;
    focus_stem?: string;
  };
  takeaway: string;
  related_areas: ErrorReplayRelatedArea[];
  audio_ref: Record<string, unknown>;
  consecutive_correct: number;
  mastered: boolean;
  resolved: boolean;
  next_review_at: string;
  last_reviewed_at: string;
  days_until_review: number;
  replay_status: "due" | "scheduled" | "resolved";
  created_at: string;
}

export interface ErrorReplayListResponse {
  items: ErrorReplayItem[];
  counts: {
    due: number;
    scheduled: number;
    resolved: number;
    total_in_range: number;
  };
  order: "desc" | "asc";
  range_days: number | null;
}

export interface ErrorReplaySubmitResponse {
  id: string;
  is_correct: boolean;
  selected_answer: string;
  correct_answer: string;
  explanation: string;
  key_phrase: string;
  search_strategy: string;
  takeaway: string;
  related_areas: ErrorReplayRelatedArea[];
  consecutive_correct: number;
  mastered: boolean;
  resolved: boolean;
  next_review_at: string;
  can_resolve: boolean;
}

export interface SelfScoreEntry {
  id: string;
  user_id: string;
  label: string;
  listening_a: number;
  listening_b: number;
  listening_c: number;
  reading_a: number;
  reading_b: number;
  reading_c: number;
  writing_raw: number;
  translation_raw: number;
  listening_score: number;
  reading_score: number;
  writing_score: number;
  translation_score: number;
  total_score_710: number;
  note: string;
  created_at: string;
}

export interface ScoringOverview {
  summary: {
    total_points: number;
    points_today: number;
    points_7d: number;
    latest_exam_score: number;
    latest_self_score: number | null;
    target_score: number;
    level: string;
    next_level: string;
    next_level_points: number;
    points_to_next: number;
    progress_pct: number;
  };
  by_action: {
    action: string;
    label: string;
    count: number;
    points_per: number;
    points: number;
    share_pct: number;
    tab: string;
  }[];
  by_section: {
    section: string;
    label: string;
    actions_count: number;
    points: number;
    tab: string;
  }[];
  by_period: {
    period: string;
    label: string;
    points: number;
  }[];
  self_scores: SelfScoreEntry[];
}

export interface MpRoomPlayer {
  rank: number;
  user_id: string;
  display_name: string;
  is_bot: boolean;
  score: number;
  correct_count: number;
  answered_count: number;
  streak: number;
  finished: boolean;
}

export interface MpQuestion {
  index: number;
  prompt: string;
  sub_hint?: string;
  options: Record<string, string>;
  answer?: string;
  answer_text?: string;
  explanation?: string;
}

export interface MpRoomState {
  code: string;
  mode: "word_battle" | "mcq_duel";
  topic: string;
  host_user_id: string;
  status: "waiting" | "active" | "finished";
  round_seconds: number;
  total_questions: number;
  created_at: string;
  started_at: string;
  players: MpRoomPlayer[];
  questions: MpQuestion[];
  my_answers: Record<string, { choice: string; is_correct: boolean; points: number }>;
}

export interface MpOpenRoom {
  code: string;
  mode: string;
  topic: string;
  status: string;
  created_at: string;
  player_count: number;
}

export interface MpChallengeState {
  code: string;
  creator_name: string;
  mode: "word_battle" | "mcq_duel";
  topic: string;
  total_questions: number;
  questions: MpQuestion[];
  attempts: {
    user_id: string;
    display_name: string;
    score: number;
    correct: number;
    total: number;
    accuracy: number;
    duration_sec: number;
    submitted_at: string;
  }[];
  created_at: string;
}

export interface MpLeaderboardResponse {
  leaderboard: {
    rank: number;
    user_id: string;
    display_name: string;
    weekly_points: number;
    total_points: number;
    arena_points: number;
    arena_games: number;
    level: string;
    is_me: boolean;
  }[];
  squads: {
    code: string;
    name: string;
    weekly_goal_points: number;
    team_points: number;
    progress_pct: number;
    members: { user_id: string; display_name: string; weekly_points: number }[];
  }[];
}

export interface SocietyListing {
  id: string;
  seller_user_id: string;
  seller_name: string;
  app_scope: string;
  category: "flashcard_deck" | "custom_exam" | "utility" | "gaming_item" | "score_bounty" | "other";
  trade_mode: "free" | "coins" | "exchange" | "cash";
  title: string;
  description: string;
  price_coins: number;
  price_cash: number;
  cash_currency: "CNY" | "USD";
  exchange_want: string;
  payload_note: string;
  claims_count: number;
  status: string;
  created_at: string;
}

export interface SocietyWallet {
  balance_coins: number;
  welcome_bonus: number;
  action_points_coins: number;
  arena_coins: number;
  marketplace_earned: number;
  marketplace_spent: number;
  ledger: {
    id: string;
    delta_coins: number;
    currency: string;
    cash_amount: number;
    reason: string;
    created_at: string;
  }[];
  inventory: {
    id: string;
    listing_id: string;
    title: string;
    category: string;
    trade_mode: string;
    seller_name: string;
    payload_note: string;
    exchange_offer: string;
    acquired_at: string;
  }[];
}

export interface SocietyChatResponse {
  channel: string;
  channels: { id: string; label: string; desc: string }[];
  messages: {
    id: string;
    channel: string;
    user_id: string;
    display_name: string;
    content: string;
    created_at: string;
  }[];
}

export interface SocietyPost {
  id: string;
  user_id: string;
  display_name: string;
  tag: string;
  title: string;
  body: string;
  likes: number;
  created_at: string;
}


