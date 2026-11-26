import { LiveState, PlannerResult, RagDocument, ScheduleEvent, Subject, StudySession, SubjectStat, TodayStats, WeeklyDay } from '../types';

const BASE = '/api';

export const API = {
  // Live status (REST fallback)
  getStatus: (): Promise<LiveState> =>
    fetch(`${BASE}/status`).then(r => r.json()),

  // Session lifecycle
  startSession: (subject: string, duration_min: number, color: string, break_duration_min = 5) =>
    fetch(`${BASE}/session/start`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ subject, duration_min, color, break_duration_min }),
    }).then(r => { if (!r.ok) throw new Error('Failed to start session'); return r.json(); }),

  pauseSession: () =>
    fetch(`${BASE}/session/pause`, { method: 'POST' }).then(r => r.json()),

  resumeSession: () =>
    fetch(`${BASE}/session/resume`, { method: 'POST' }).then(r => r.json()),

  stopSession: () =>
    fetch(`${BASE}/session/stop`, { method: 'POST' }).then(r => r.json()),

  // Subjects
  getSubjects: (): Promise<Subject[]> =>
    fetch(`${BASE}/subjects`).then(r => r.json()),

  createSubject: (name: string, color: string): Promise<{ ok: boolean }> =>
    fetch(`${BASE}/subjects`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ name, color }),
    }).then(r => { if (!r.ok) throw new Error('Subject already exists'); return r.json(); }),

  // Stats
  getSubjectStats: (): Promise<SubjectStat[]> =>
    fetch(`${BASE}/stats/subjects`).then(r => r.json()),

  getRecentSessions: (limit = 10): Promise<StudySession[]> =>
    fetch(`${BASE}/stats/sessions?limit=${limit}`).then(r => r.json()),

  getTodayStats: (): Promise<TodayStats> =>
    fetch(`${BASE}/stats/today`).then(r => r.json()),

  getWeeklyStats: (): Promise<WeeklyDay[]> =>
    fetch(`${BASE}/stats/weekly`).then(r => r.json()),

  // Planner
  generatePlan: (req: import('../types').PlannerGenerateRequest): Promise<import('../types').PlannerResult> =>
    fetch(`${BASE}/planner/generate`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(req),
    }).then(r => { if (!r.ok) throw new Error('Plan generation failed'); return r.json(); }),

  updatePlannerProgress: (req: import('../types').PlannerProgressRequest): Promise<import('../types').PlannerStatsResult> =>
    fetch(`${BASE}/planner/progress`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(req),
    }).then(r => { if (!r.ok) throw new Error('Progress update failed'); return r.json(); }),

  getPlannerStats: (): Promise<import('../types').PlannerStatsResult> =>
    fetch(`${BASE}/planner/stats`).then(r => {
      if (!r.ok) throw new Error('Failed to fetch planner stats');
      return r.json();
    }),

  // RAG documents
  getRagFiles: (): Promise<RagDocument[]> =>
    fetch(`${BASE}/rag/files`).then(r => r.json()),

  uploadRagFile: async (file: File): Promise<{ ok: boolean; filename: string }> => {
    const form = new FormData();
    form.append('file', file);
    const r = await fetch(`${BASE}/rag/upload`, { method: 'POST', body: form });
    if (!r.ok) throw new Error('Upload failed');
    return r.json();
  },

  deleteRagFile: (id: number): Promise<{ ok: boolean }> =>
    fetch(`${BASE}/rag/files/${id}`, { method: 'DELETE' }).then(r => {
      if (!r.ok) throw new Error('Delete failed');
      return r.json();
    }),

  askRag: (query: string): Promise<{ answer: string; sources: Array<{ page: number; similarity_score: number }>; retrieved_chunks_count: number }> =>
    fetch(`${BASE}/rag/ask`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ query }),
    }).then(r => { if (!r.ok) throw new Error('RAG query failed'); return r.json(); }),

  // Schedule
  getScheduleEvents: (weekStart?: string): Promise<ScheduleEvent[]> => {
    const q = weekStart ? `?week_start=${weekStart}` : '';
    return fetch(`${BASE}/schedule${q}`).then(r => r.json());
  },

  createScheduleEvent: (evt: Omit<ScheduleEvent, 'id'>): Promise<{ ok: boolean; id: number }> =>
    fetch(`${BASE}/schedule`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(evt),
    }).then(r => { if (!r.ok) throw new Error('Failed'); return r.json(); }),

  updateScheduleEvent: (id: number, evt: Partial<ScheduleEvent>): Promise<{ ok: boolean }> =>
    fetch(`${BASE}/schedule/${id}`, {
      method: 'PUT',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(evt),
    }).then(r => { if (!r.ok) throw new Error('Failed'); return r.json(); }),

  deleteScheduleEvent: (id: number): Promise<{ ok: boolean }> =>
    fetch(`${BASE}/schedule/${id}`, { method: 'DELETE' }).then(r => {
      if (!r.ok) throw new Error('Failed');
      return r.json();
    }),
};
