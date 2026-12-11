export type MainTab =
  | "dashboard"
  | "analytics"
  | "listening"
  | "reading"
  | "writing"
  | "vocab";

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

export interface RubricResult {
  section: "writing" | "translation";
  score_106_5: number;
  band: string;
  band_note: string;
  word_count: number;
  summary: string;
  diffs: { original: string; improved: string; reason: string }[];
  upgrade_550_sample: string;
}
