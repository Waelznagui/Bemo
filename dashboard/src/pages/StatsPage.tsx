import React, { useCallback, useEffect, useState } from 'react';
import {
  BarChart, Bar, XAxis, YAxis, Tooltip, ResponsiveContainer, Cell,
  AreaChart, Area, CartesianGrid
} from 'recharts';
import { Clock, Activity, TrendingUp, Zap } from 'lucide-react';
import { API } from '../services/api';
import { SubjectStat, StudySession, TodayStats, WeeklyDay } from '../types';

function fmtSeconds(s: number): string {
  const h = Math.floor(s / 3600);
  const m = Math.floor((s % 3600) / 60);
  if (h > 0) return `${h}h ${m}m`;
  if (m > 0) return `${m}m`;
  return `${Math.floor(s)}s`;
}

const StatsPage: React.FC = () => {
  const [subjectStats, setSubjectStats] = useState<SubjectStat[]>([]);
  const [weekly, setWeekly] = useState<WeeklyDay[]>([]);
  const [sessions, setSessions] = useState<StudySession[]>([]);
  const [today, setToday] = useState<TodayStats>({ total_seconds: 0, total_breaks: 0, sessions_count: 0 });

  const load = useCallback(async () => {
    try {
      const [ss, w, sess, t] = await Promise.all([
        API.getSubjectStats(), API.getWeeklyStats(), API.getRecentSessions(20), API.getTodayStats(),
      ]);
      setSubjectStats(ss);
      setWeekly(w);
      setSessions(sess);
      setToday(t);
    } catch {}
  }, []);

  useEffect(() => { load(); }, [load]);

  const weekTotal = weekly.reduce((a, d) => a + d.total_seconds, 0);
  const weekSessions = weekly.reduce((a, d) => a + d.sessions_count, 0);
  const weeklyMinutes = weekly.map(d => ({ ...d, minutes: Math.round(d.total_seconds / 60) }));
  const avgDaily = weekTotal > 0 ? weekTotal / 7 : 0;

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-xl font-bold" style={{ color: 'var(--text-1)' }}>Stats</h1>
        <p className="text-[13px]" style={{ color: 'var(--text-2)' }}>Your study performance</p>
      </div>

      {/* KPI row */}
      <div className="grid grid-cols-2 md:grid-cols-4 gap-3">
        {[
          { label: 'This week', value: fmtSeconds(weekTotal), icon: Clock, accent: '#7c5cfc' },
          { label: 'Sessions', value: weekSessions.toString(), icon: Zap, accent: '#5b8def' },
          { label: 'Today', value: fmtSeconds(today.total_seconds), icon: Activity, accent: '#34d399' },
          { label: 'Avg/day', value: fmtSeconds(avgDaily), icon: TrendingUp, accent: '#fbbf24' },
        ].map(k => (
          <div key={k.label} className="glow-card p-4">
            <div className="flex items-center gap-2 mb-2">
              <div className="w-7 h-7 rounded-lg flex items-center justify-center"
                style={{ background: k.accent + '15' }}>
                <k.icon className="w-3.5 h-3.5" style={{ color: k.accent }} />
              </div>
              <span className="text-[11px] font-medium" style={{ color: 'var(--text-3)' }}>{k.label}</span>
            </div>
            <p className="text-xl font-bold font-mono" style={{ color: 'var(--text-1)' }}>{k.value}</p>
          </div>
        ))}
      </div>

      {/* Weekly chart */}
      <div className="card p-5">
        <h2 className="text-[13px] font-semibold mb-4" style={{ color: 'var(--text-1)' }}>Weekly Activity</h2>
        <div style={{ height: 200 }}>
          <ResponsiveContainer width="100%" height="100%">
            <AreaChart data={weeklyMinutes} margin={{ left: -20, right: 4, top: 8, bottom: 0 }}>
              <defs>
                <linearGradient id="weekGrad" x1="0" y1="0" x2="0" y2="1">
                  <stop offset="0%" stopColor="#7c5cfc" stopOpacity={0.25} />
                  <stop offset="100%" stopColor="#7c5cfc" stopOpacity={0} />
                </linearGradient>
              </defs>
              <CartesianGrid strokeDasharray="3 3" stroke="var(--border)" vertical={false} />
              <XAxis dataKey="day" stroke="var(--text-3)" fontSize={11} axisLine={false} tickLine={false} />
              <YAxis stroke="var(--text-3)" fontSize={11} axisLine={false} tickLine={false} tickFormatter={v => `${v}m`} />
              <Tooltip formatter={(v: number) => [`${v} min`, 'Study time']}
                contentStyle={{ background: 'var(--surface)', border: '1px solid var(--border-2)', borderRadius: 10, color: 'var(--text-1)', fontSize: 12, boxShadow: '0 8px 24px rgba(0,0,0,0.2)' }}
                cursor={{ stroke: 'var(--accent)', strokeWidth: 1, strokeDasharray: '4 4' }} />
              <Area type="monotone" dataKey="minutes" stroke="#7c5cfc" strokeWidth={2.5} fill="url(#weekGrad)"
                dot={{ r: 4, fill: '#7c5cfc', stroke: 'var(--surface)', strokeWidth: 2 }}
                activeDot={{ r: 6, fill: '#7c5cfc', stroke: 'var(--surface)', strokeWidth: 3 }} />
            </AreaChart>
          </ResponsiveContainer>
        </div>
      </div>

      {/* Subject chart */}
      {subjectStats.length > 0 && (
        <div className="card p-5">
          <h2 className="text-[13px] font-semibold mb-4" style={{ color: 'var(--text-1)' }}>Time per Subject</h2>
          <div style={{ height: Math.max(140, subjectStats.length * 40) }}>
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={subjectStats} layout="vertical" margin={{ left: 0, right: 12, top: 0, bottom: 0 }}>
                <XAxis type="number" tickFormatter={v => `${Math.round(v / 60)}m`}
                  stroke="var(--text-3)" fontSize={11} axisLine={false} tickLine={false} />
                <YAxis type="category" dataKey="name"
                  stroke="var(--text-2)" fontSize={12} axisLine={false} tickLine={false} width={80} />
                <Tooltip formatter={(v: number) => [fmtSeconds(v), 'Total']}
                  contentStyle={{ background: 'var(--surface)', border: '1px solid var(--border-2)', borderRadius: 10, color: 'var(--text-1)', fontSize: 12 }}
                  cursor={{ fill: 'var(--accent-soft)' }} />
                <Bar dataKey="total_seconds" radius={[0, 6, 6, 0]} maxBarSize={16}>
                  {subjectStats.map((e, i) => <Cell key={i} fill={e.color} />)}
                </Bar>
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>
      )}

      {/* Recent sessions */}
      {sessions.length > 0 && (
        <div className="card p-5">
          <h2 className="text-[13px] font-semibold mb-3" style={{ color: 'var(--text-1)' }}>Recent Sessions</h2>
          <div className="space-y-0.5">
            {sessions.map(s => (
              <div key={s.id} className="flex items-center gap-3 py-2.5 px-2 rounded-lg transition-all duration-150 cursor-default"
                onMouseEnter={e => { e.currentTarget.style.background = 'var(--surface-2)'; }}
                onMouseLeave={e => { e.currentTarget.style.background = 'transparent'; }}>
                <div className="w-1.5 h-8 rounded-full" style={{ background: 'var(--accent)', opacity: 0.3 }} />
                <span className="text-[13px] flex-1 font-medium" style={{ color: 'var(--text-1)' }}>{s.subject_name}</span>
                <span className="text-[11px] font-mono" style={{ color: 'var(--text-3)' }}>
                  {new Date(s.start_time).toLocaleDateString('en-US', { month: 'short', day: 'numeric' })}
                </span>
                <span className="text-[13px] font-mono font-medium w-16 text-right" style={{ color: 'var(--text-2)' }}>
                  {fmtSeconds(s.duration_seconds)}
                </span>
              </div>
            ))}
          </div>
        </div>
      )}

      {subjectStats.length === 0 && sessions.length === 0 && (
        <div className="card p-12 text-center">
          <TrendingUp className="w-8 h-8 mx-auto mb-3" style={{ color: 'var(--accent)', opacity: 0.3 }} />
          <p className="text-[13px]" style={{ color: 'var(--text-2)' }}>No data yet</p>
          <p className="text-[12px] mt-1" style={{ color: 'var(--text-3)' }}>Complete a study session to see your stats</p>
        </div>
      )}
    </div>
  );
};

export default StatsPage;
