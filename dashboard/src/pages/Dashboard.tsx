import React, { useCallback, useEffect, useRef, useState } from 'react';
import { motion, AnimatePresence } from 'motion/react';
import {
  Play, Pause, Square, Plus, Search, SkipForward,
  Brain, Clock, Coffee, Activity, Timer, Zap
} from 'lucide-react';
import { useLiveState } from '../hooks/useLiveState';
import { API } from '../services/api';
import { Subject, TodayStats } from '../types';

function fmtSeconds(s: number): string {
  const h = Math.floor(s / 3600);
  const m = Math.floor((s % 3600) / 60);
  if (h > 0) return `${h}h ${m}m`;
  if (m > 0) return `${m}m`;
  return `${Math.floor(s)}s`;
}
function fmtCountdown(s: number): string {
  const m = Math.floor(s / 60);
  const sec = Math.floor(s % 60);
  return `${String(m).padStart(2, '0')}:${String(sec).padStart(2, '0')}`;
}

// ── Animated Ring ─────────────────────────────────────────────────
const Ring: React.FC<{ remaining: number; total: number; color: string; label: string; isBreak: boolean }> = ({
  remaining, total, color, label, isBreak
}) => {
  const r = 52;
  const circ = 2 * Math.PI * r;
  const pct = total > 0 ? Math.max(0, Math.min(1, remaining / total)) : 0;
  return (
    <div className="relative flex items-center justify-center" style={{ width: 140, height: 140 }}>
      {/* Glow backdrop */}
      {pct > 0 && (
        <div className="absolute inset-0 rounded-full" style={{
          background: `radial-gradient(circle, ${color}10 0%, transparent 70%)`,
          animation: 'pulse-glow 3s ease-in-out infinite',
        }} />
      )}
      <svg width={140} height={140} style={{ transform: 'rotate(-90deg)' }}>
        <circle cx={70} cy={70} r={r} fill="none" stroke="var(--surface-2)" strokeWidth={5} />
        <circle cx={70} cy={70} r={r} fill="none" stroke={color} strokeWidth={5}
          strokeDasharray={`${circ * pct} ${circ}`} strokeLinecap="round"
          style={{ transition: 'stroke-dasharray 0.8s ease', filter: `drop-shadow(0 0 6px ${color}40)` }} />
      </svg>
      <div className="absolute flex flex-col items-center">
        <span className="font-mono text-2xl font-bold" style={{ color: 'var(--text-1)' }}>
          {fmtCountdown(remaining)}
        </span>
        <span className="text-[10px] font-medium mt-0.5" style={{ color: isBreak ? color : 'var(--text-3)' }}>{label}</span>
      </div>
    </div>
  );
};

// ── Subject Combobox ──────────────────────────────────────────────
const SubjectCombobox: React.FC<{
  subjects: Subject[]; selected: Subject | null;
  onSelect: (s: Subject) => void; onCreate: (n: string) => void; disabled: boolean;
}> = ({ subjects, selected, onSelect, onCreate, disabled }) => {
  const [open, setOpen] = useState(false);
  const [query, setQuery] = useState('');
  const ref = useRef<HTMLDivElement>(null);

  useEffect(() => {
    const h = (e: MouseEvent) => { if (ref.current && !ref.current.contains(e.target as Node)) setOpen(false); };
    document.addEventListener('mousedown', h);
    return () => document.removeEventListener('mousedown', h);
  }, []);

  const filtered = subjects.filter(s => s.name.toLowerCase().includes(query.toLowerCase()));
  const exact = subjects.some(s => s.name.toLowerCase() === query.toLowerCase().trim());

  return (
    <div ref={ref} className="relative">
      <div onClick={() => !disabled && setOpen(true)}
        className="flex items-center gap-2.5 px-3.5 py-2.5 rounded-xl text-[13px] cursor-pointer transition-all duration-200"
        style={{
          background: 'var(--surface-2)', border: `1px solid ${open ? 'var(--accent)' : 'var(--border)'}`,
          color: selected ? 'var(--text-1)' : 'var(--text-3)', opacity: disabled ? 0.4 : 1,
          boxShadow: open ? '0 0 0 3px var(--accent-glow)' : 'none',
        }}>
        {selected && <span className="w-2.5 h-2.5 rounded-full flex-shrink-0" style={{ background: selected.color }} />}
        <Search className="w-3.5 h-3.5 flex-shrink-0" style={{ color: 'var(--text-3)' }} />
        {open ? (
          <input autoFocus value={query} onChange={e => setQuery(e.target.value)}
            onKeyDown={e => {
              if (e.key === 'Enter') {
                if (filtered.length > 0) onSelect(filtered[0]);
                else if (query.trim()) onCreate(query.trim());
                setOpen(false); setQuery('');
              }
              if (e.key === 'Escape') { setOpen(false); setQuery(''); }
            }}
            placeholder="Search or create..." className="flex-1 bg-transparent text-[13px] focus:outline-none"
            style={{ color: 'var(--text-1)' }} />
        ) : (
          <span className="flex-1 truncate">{selected?.name || 'Select subject...'}</span>
        )}
      </div>
      <AnimatePresence>
        {open && (
          <motion.div initial={{ opacity: 0, y: -6, scale: 0.98 }} animate={{ opacity: 1, y: 0, scale: 1 }}
            exit={{ opacity: 0, y: -6, scale: 0.98 }} transition={{ duration: 0.15 }}
            className="absolute left-0 right-0 top-full mt-1.5 z-20 rounded-xl overflow-hidden py-1"
            style={{ background: 'var(--surface)', border: '1px solid var(--border-2)', boxShadow: '0 12px 40px rgba(0,0,0,0.35)' }}>
            <div className="max-h-48 overflow-y-auto">
              {filtered.map(s => (
                <button key={s.id} onClick={() => { onSelect(s); setOpen(false); setQuery(''); }}
                  className="w-full flex items-center gap-2.5 px-3.5 py-2 text-[13px] text-left transition-all"
                  style={{ color: 'var(--text-1)' }}
                  onMouseEnter={e => (e.currentTarget.style.background = 'var(--accent-soft)')}
                  onMouseLeave={e => (e.currentTarget.style.background = 'transparent')}>
                  <span className="w-2.5 h-2.5 rounded-full" style={{ background: s.color }} />
                  {s.name}
                  <span className="ml-auto text-[11px] font-mono" style={{ color: 'var(--text-3)' }}>{fmtSeconds(s.total_seconds)}</span>
                </button>
              ))}
              {query.trim() && !exact && (
                <button onClick={() => { onCreate(query.trim()); setOpen(false); setQuery(''); }}
                  className="w-full flex items-center gap-2 px-3.5 py-2 text-[13px]"
                  style={{ color: 'var(--accent)' }}>
                  <Plus className="w-3.5 h-3.5" /> Create "{query.trim()}"
                </button>
              )}
            </div>
          </motion.div>
        )}
      </AnimatePresence>
    </div>
  );
};

// ── Dashboard ─────────────────────────────────────────────────────
const Dashboard: React.FC = () => {
  const { liveState, connected } = useLiveState();
  const [subjects, setSubjects] = useState<Subject[]>([]);
  const [selectedSubject, setSelectedSubject] = useState<Subject | null>(null);
  const [duration, setDuration] = useState(25);
  const [breakDuration, setBreakDuration] = useState(5);
  const [isStarting, setIsStarting] = useState(false);
  const [isStopping, setIsStopping] = useState(false);
  const [todayStats, setTodayStats] = useState<TodayStats>({ total_seconds: 0, total_breaks: 0, sessions_count: 0 });

  const load = useCallback(async () => {
    try {
      const [subs, today] = await Promise.all([API.getSubjects(), API.getTodayStats()]);
      setSubjects(subs);
      setTodayStats(today);
      if (subs.length > 0 && !selectedSubject) setSelectedSubject(subs[0]);
    } catch {}
  }, [selectedSubject]);

  useEffect(() => { load(); }, []);

  const handleStart = async () => {
    if (!selectedSubject) return;
    setIsStarting(true);
    try { await API.startSession(selectedSubject.name, duration, selectedSubject.color, breakDuration); }
    finally { setIsStarting(false); }
  };
  const handleStop = async () => {
    setIsStopping(true);
    try { await API.stopSession(); await load(); }
    finally { setIsStopping(false); }
  };
  const handleCreate = async (name: string) => {
    const colors = ['#7c5cfc', '#ec4899', '#f97316', '#14b8a6', '#84cc16', '#8b5cf6', '#06b6d4'];
    try {
      await API.createSubject(name, colors[subjects.length % colors.length]);
      const subs = await API.getSubjects();
      setSubjects(subs);
      const created = subs.find(s => s.name === name);
      if (created) setSelectedSubject(created);
    } catch {}
  };

  const inSession = liveState.session_id !== null;
  const isBreak = liveState.is_break;
  const totalSec = liveState.pomodoro_duration_min * 60;
  const breakTotalSec = liveState.break_duration_min * 60;

  const conc =
    liveState.fatigue_level === 'High'       ? { label: 'Fatigued',   color: '#f04d68', icon: '😫' } :
    liveState.fatigue_level === 'Low'        ? { label: 'Tired',      color: '#fbbf24', icon: '😴' } :
    liveState.current_state === 'distracted' ? { label: 'Distracted', color: '#f97316', icon: '📱' } :
                                               { label: 'Focused',    color: '#34d399', icon: '🎯' };

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-xl font-bold" style={{ color: 'var(--text-1)' }}>
            Good {new Date().getHours() < 12 ? 'morning' : new Date().getHours() < 18 ? 'afternoon' : 'evening'}
          </h1>
          <p className="text-[13px] mt-0.5" style={{ color: 'var(--text-2)' }}>Ready to study?</p>
        </div>
        <div className="flex items-center gap-2 text-[12px] font-medium px-3 py-1.5 rounded-full"
          style={{
            background: connected ? 'rgba(52,211,153,0.08)' : 'var(--surface-2)',
            border: `1px solid ${connected ? 'rgba(52,211,153,0.15)' : 'var(--border)'}`,
            color: connected ? 'var(--success)' : 'var(--text-3)',
          }}>
          {connected && <div className="dot-live" />}
          {connected ? 'Connected' : 'Offline'}
        </div>
      </div>

      {/* Main session card */}
      <div className="card p-6">
        <div className="flex flex-col md:flex-row gap-8 items-center">

          {/* Timer */}
          <div className="flex flex-col items-center gap-3 flex-shrink-0">
            <Ring
              remaining={isBreak ? liveState.break_remaining_sec : liveState.time_remaining_sec}
              total={isBreak ? breakTotalSec : totalSec}
              color={isBreak ? '#34d399' : (selectedSubject?.color || '#7c5cfc')}
              label={isBreak ? '☕ Break' : liveState.session_active ? 'Studying' : 'Ready'}
              isBreak={isBreak}
            />
            {/* Concentration */}
            <motion.div className="flex items-center gap-1.5 px-3 py-1 rounded-full text-[12px] font-medium"
              animate={{ scale: conc.label === 'Distracted' ? [1, 1.05, 1] : 1 }}
              transition={{ repeat: conc.label === 'Distracted' ? Infinity : 0, duration: 1 }}
              style={{ background: conc.color + '15', color: conc.color }}>
              <span>{conc.icon}</span>
              {conc.label}
            </motion.div>
          </div>

          {/* Controls */}
          <div className="flex-1 space-y-4 w-full">
            <SubjectCombobox subjects={subjects} selected={selectedSubject}
              onSelect={setSelectedSubject} onCreate={handleCreate} disabled={inSession} />

            <div className="grid grid-cols-2 gap-4">
              <div>
                <div className="flex justify-between mb-1.5">
                  <span className="text-[11px] font-medium" style={{ color: 'var(--text-3)' }}>
                    <Timer className="w-3 h-3 inline mr-1" style={{ verticalAlign: '-1px' }} />Study
                  </span>
                  <span className="text-[12px] font-mono font-semibold" style={{ color: 'var(--text-1)' }}>{duration}m</span>
                </div>
                <input type="range" min={5} max={120} step={5} value={duration}
                  disabled={inSession} onChange={e => setDuration(Number(e.target.value))} className="w-full" />
              </div>
              <div>
                <div className="flex justify-between mb-1.5">
                  <span className="text-[11px] font-medium" style={{ color: 'var(--text-3)' }}>
                    <Coffee className="w-3 h-3 inline mr-1" style={{ verticalAlign: '-1px' }} />Break
                  </span>
                  <span className="text-[12px] font-mono font-semibold" style={{ color: 'var(--text-1)' }}>{breakDuration}m</span>
                </div>
                <input type="range" min={1} max={15} step={1} value={breakDuration}
                  disabled={inSession} onChange={e => setBreakDuration(Number(e.target.value))} className="w-full" />
              </div>
            </div>

            {/* Buttons */}
            <div className="flex gap-2.5">
              {!inSession && !isBreak ? (
                <button onClick={handleStart} disabled={!selectedSubject || isStarting} className="btn-primary flex-1">
                  {isStarting
                    ? <div className="w-4 h-4 border-2 border-white/30 border-t-white rounded-full animate-spin" />
                    : <Play className="w-4 h-4" />}
                  Start Session
                </button>
              ) : isBreak ? (
                <button onClick={() => API.resumeSession()} className="btn-ghost flex-1">
                  <SkipForward className="w-4 h-4" /> Skip Break
                </button>
              ) : (
                <>
                  <button onClick={() => liveState.session_active ? API.pauseSession() : API.resumeSession()}
                    className="btn-ghost flex-1">
                    {liveState.session_active ? <Pause className="w-4 h-4" /> : <Play className="w-4 h-4" />}
                    {liveState.session_active ? 'Pause' : 'Resume'}
                  </button>
                  <button onClick={handleStop} disabled={isStopping} className="btn-ghost"
                    style={{ borderColor: 'rgba(240,77,104,0.25)', color: 'var(--danger)' }}>
                    <Square className="w-4 h-4" /> Stop
                  </button>
                </>
              )}
            </div>

            {/* Active session bar */}
            <AnimatePresence>
              {(inSession || isBreak) && (
                <motion.div initial={{ opacity: 0, height: 0 }} animate={{ opacity: 1, height: 'auto' }}
                  exit={{ opacity: 0, height: 0 }}
                  className="flex items-center gap-2.5 px-3.5 py-2.5 rounded-xl overflow-hidden"
                  style={{ background: 'var(--surface-2)', border: '1px solid var(--border)' }}>
                  <div className="dot-live" />
                  <span className="text-[13px]" style={{ color: 'var(--text-2)' }}>
                    {isBreak ? 'Enjoy your break ☕' : (
                      <>Studying <strong style={{ color: 'var(--text-1)' }}>{liveState.subject}</strong>
                      {' · '}<span className="font-mono" style={{ color: 'var(--accent)' }}>{fmtSeconds(liveState.total_elapsed_sec)}</span></>
                    )}
                  </span>
                </motion.div>
              )}
            </AnimatePresence>
          </div>
        </div>
      </div>

      {/* KPI Cards */}
      <div className="grid grid-cols-1 sm:grid-cols-3 gap-3">
        {[
          { label: 'Focus today', value: fmtSeconds(todayStats.total_seconds + (inSession ? liveState.total_elapsed_sec : 0)), icon: Clock, accent: '#7c5cfc' },
          { label: 'Sessions', value: todayStats.sessions_count.toString(), icon: Activity, accent: '#5b8def' },
          { label: 'Breaks', value: (todayStats.total_breaks + (inSession ? liveState.breaks_taken : 0)).toString(), icon: Coffee, accent: '#34d399' },
        ].map(k => (
          <div key={k.label} className="glow-card p-4">
            <div className="flex items-center gap-2 mb-2">
              <div className="w-7 h-7 rounded-lg flex items-center justify-center"
                style={{ background: k.accent + '15' }}>
                <k.icon className="w-3.5 h-3.5" style={{ color: k.accent }} />
              </div>
              <span className="text-[11px] font-medium" style={{ color: 'var(--text-3)' }}>{k.label}</span>
            </div>
            <p className="text-2xl font-bold font-mono" style={{ color: 'var(--text-1)' }}>{k.value}</p>
          </div>
        ))}
      </div>

      {/* Empty state */}
      {subjects.length === 0 && !connected && (
        <div className="card p-10 text-center">
          <Zap className="w-8 h-8 mx-auto mb-3" style={{ color: 'var(--accent)', opacity: 0.3 }} />
          <p className="text-[13px]" style={{ color: 'var(--text-2)' }}>Backend not connected</p>
          <p className="text-[12px] mt-1" style={{ color: 'var(--text-3)' }}>
            Run <code className="font-mono px-1.5 py-0.5 rounded" style={{ background: 'var(--surface-2)' }}>python main.py</code>
          </p>
        </div>
      )}
    </div>
  );
};

export default Dashboard;
