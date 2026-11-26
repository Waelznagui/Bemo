// ── Session & Subject ──────────────────────────────────────────────
export interface Subject {
  id: number;
  name: string;
  color: string;
  total_seconds: number;
}

export interface StudySession {
  id: number;
  subject_name: string;
  start_time: string;
  end_time: string | null;
  duration_seconds: number;
  breaks_taken: number;
  avg_fatigue_score: number;
}

export interface SubjectStat {
  name: string;
  color: string;
  total_seconds: number;
}

export interface TodayStats {
  total_seconds: number;
  total_breaks: number;
  sessions_count: number;
}

// ── Live WebSocket State ───────────────────────────────────────────
export interface LiveState {
  session_active: boolean;
  subject: string | null;
  subject_color: string;
  fatigue_level: 'None' | 'Low' | 'High';
  fatigue_score: number;
  current_state: string;
  time_remaining_sec: number;
  total_elapsed_sec: number;
  breaks_taken: number;
  pomodoro_duration_min: number;
  break_duration_min: number;
  break_remaining_sec: number;
  is_break: boolean;
  session_id: number | null;
}

// ── RAG ────────────────────────────────────────────────────────────
export interface RagDocument {
  id: number;
  name: string;
  filename: string;
  size: number;
  upload_date: string;
}

export interface ChatMessage {
  id: string;
  role: 'user' | 'assistant';
  content: string;
  sources?: Array<{ page: number; similarity_score: number }>;
  timestamp: string;
}

// ── Schedule ───────────────────────────────────────────────────────
// ── Stats ──────────────────────────────────────────────────────────
export interface WeeklyDay {
  day: string;
  date: string;
  total_seconds: number;
  sessions_count: number;
}

// ── Planner ────────────────────────────────────────────────────────
export interface PlannerSubject {
  name: string;
  volume: number;
  td: number;
  niveau: number;
  exam_date?: string;
}

export interface PlannerGenerateRequest {
  subjects: PlannerSubject[];
  start_date: string;
  end_date: string;
  daily_hours: number;
}

export interface PlannerScoredSubject extends PlannerSubject {
  base_score: number;
  urgency: number;
  final_score: number;
  allocated_hours: number;
}

export interface PlannerScheduleItem {
  date: string;
  weekday: string;
  day: number;
  month: string;
  year: number;
  subject: string;
  hours: number;
  minutes: number;
}

export interface PlannerResult {
  scored: PlannerScoredSubject[];
  schedule: PlannerScheduleItem[];
}

export interface PlannerProgressRequest {
  subject: string;
  hours_done: number;
}

export interface PlannerStatsMessage {
  type: 'encouragement' | 'info' | 'success' | 'good' | 'warning' | 'alert';
  priority: number;
  subject: string;
  text: string;
}

export interface PlannerStatsSubject {
  subject: string;
  allocated: number;
  done: number;
  percent: number;
  niveau: number;
  urgency: number;
  score: number;
}

export interface PlannerStatsResult {
  per_subject: PlannerStatsSubject[];
  messages: PlannerStatsMessage[];
  overall_percent: number;
  total_allocated: number;
  total_done: number;
  alert_count: number;
}

// ── Schedule ───────────────────────────────────────────────────────
export interface ScheduleEvent {
  id: number;
  title: string;
  subject_name: string | null;
  start_time: string;
  end_time: string;
  color: string;
  notes: string;
}
