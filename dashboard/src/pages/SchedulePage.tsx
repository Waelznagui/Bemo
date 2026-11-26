import React, { useCallback, useEffect, useState } from 'react';
import { motion, AnimatePresence } from 'motion/react';
import { ChevronLeft, ChevronRight, Plus, X, Trash2, Clock } from 'lucide-react';
import { API } from '../services/api';
import { ScheduleEvent, Subject } from '../types';

function getMonday(d: Date): Date {
  const dt = new Date(d);
  const day = dt.getDay();
  const diff = dt.getDate() - day + (day === 0 ? -6 : 1);
  dt.setDate(diff);
  dt.setHours(0, 0, 0, 0);
  return dt;
}
function addDays(d: Date, n: number): Date { const r = new Date(d); r.setDate(r.getDate() + n); return r; }
function fmtDate(d: Date): string { return d.toLocaleDateString('en-US', { month: 'short', day: 'numeric' }); }
function fmtDay(d: Date): string { return d.toLocaleDateString('en-US', { weekday: 'short' }); }
function isoDate(d: Date): string { return d.toISOString().split('T')[0]; }
function isToday(d: Date): boolean {
  const t = new Date();
  return d.getDate() === t.getDate() && d.getMonth() === t.getMonth() && d.getFullYear() === t.getFullYear();
}

const HOURS = Array.from({ length: 17 }, (_, i) => i + 6);

const EventModal: React.FC<{
  event: Partial<ScheduleEvent> | null; subjects: Subject[];
  onSave: (e: Omit<ScheduleEvent, 'id'>) => void; onDelete?: () => void; onClose: () => void;
}> = ({ event, subjects, onSave, onDelete, onClose }) => {
  const [title, setTitle] = useState(event?.title || '');
  const [subjectName, setSubjectName] = useState(event?.subject_name || '');
  const [startTime, setStartTime] = useState(event?.start_time?.slice(0, 16) || '');
  const [endTime, setEndTime] = useState(event?.end_time?.slice(0, 16) || '');
  const [color, setColor] = useState(event?.color || '#6366f1');
  const [notes, setNotes] = useState(event?.notes || '');

  useEffect(() => {
    if (subjectName) { const s = subjects.find(x => x.name === subjectName); if (s) setColor(s.color); }
  }, [subjectName, subjects]);

  const handleSubmit = () => {
    if (!title.trim() || !startTime || !endTime) return;
    onSave({ title: title.trim(), subject_name: subjectName || null, start_time: new Date(startTime).toISOString(), end_time: new Date(endTime).toISOString(), color, notes });
  };

  return (
    <motion.div initial={{ opacity: 0 }} animate={{ opacity: 1 }} exit={{ opacity: 0 }}
      className="fixed inset-0 z-50 flex items-center justify-center p-4"
      style={{ background: 'rgba(0,0,0,0.6)' }} onClick={onClose}>
      <motion.div initial={{ scale: 0.95, opacity: 0 }} animate={{ scale: 1, opacity: 1 }} exit={{ scale: 0.95, opacity: 0 }}
        onClick={e => e.stopPropagation()} className="w-full max-w-md rounded-xl p-5 space-y-4"
        style={{ background: 'var(--surface-2)', border: '1px solid var(--border)' }}>
        <div className="flex items-center justify-between">
          <h3 className="text-[13px] font-semibold" style={{ color: 'var(--text-1)' }}>{event?.id ? 'Edit Event' : 'New Event'}</h3>
          <button onClick={onClose} style={{ color: 'var(--text-3)' }}><X className="w-4 h-4" /></button>
        </div>
        <div className="space-y-3">
          <input value={title} onChange={e => setTitle(e.target.value)} placeholder="Title"
            className="w-full px-3 py-2 rounded-lg text-[13px] focus:outline-none"
            style={{ background: 'var(--surface-3)', border: '1px solid var(--border)', color: 'var(--text-1)' }} />
          <select value={subjectName} onChange={e => setSubjectName(e.target.value)}
            className="w-full px-3 py-2 rounded-lg text-[13px] focus:outline-none"
            style={{ background: 'var(--surface-3)', border: '1px solid var(--border)', color: 'var(--text-1)' }}>
            <option value="">No subject</option>
            {subjects.map(s => <option key={s.id} value={s.name}>{s.name}</option>)}
          </select>
          <div className="grid grid-cols-2 gap-3">
            <div>
              <span className="text-[10px] block mb-1" style={{ color: 'var(--text-3)' }}>Start</span>
              <input type="datetime-local" value={startTime} onChange={e => setStartTime(e.target.value)}
                className="w-full px-2 py-1.5 rounded-lg text-[12px] focus:outline-none"
                style={{ background: 'var(--surface-3)', border: '1px solid var(--border)', color: 'var(--text-1)' }} />
            </div>
            <div>
              <span className="text-[10px] block mb-1" style={{ color: 'var(--text-3)' }}>End</span>
              <input type="datetime-local" value={endTime} onChange={e => setEndTime(e.target.value)}
                className="w-full px-2 py-1.5 rounded-lg text-[12px] focus:outline-none"
                style={{ background: 'var(--surface-3)', border: '1px solid var(--border)', color: 'var(--text-1)' }} />
            </div>
          </div>
          <textarea value={notes} onChange={e => setNotes(e.target.value)} placeholder="Notes (optional)" rows={2}
            className="w-full px-3 py-2 rounded-lg text-[13px] focus:outline-none resize-none"
            style={{ background: 'var(--surface-3)', border: '1px solid var(--border)', color: 'var(--text-1)' }} />
        </div>
        <div className="flex gap-2">
          <button onClick={handleSubmit} className="btn-primary flex-1" disabled={!title.trim() || !startTime || !endTime}>
            {event?.id ? 'Update' : 'Create'}
          </button>
          {event?.id && onDelete && (
            <button onClick={onDelete} className="btn-ghost" style={{ borderColor: 'rgba(239,68,68,0.3)', color: '#ef4444' }}>
              <Trash2 className="w-4 h-4" />
            </button>
          )}
        </div>
      </motion.div>
    </motion.div>
  );
};

const SchedulePage: React.FC = () => {
  const [weekStart, setWeekStart] = useState(() => getMonday(new Date()));
  const [events, setEvents] = useState<ScheduleEvent[]>([]);
  const [subjects, setSubjects] = useState<Subject[]>([]);
  const [modal, setModal] = useState<{ event: Partial<ScheduleEvent> | null } | null>(null);

  const load = useCallback(async () => {
    try {
      const [evts, subs] = await Promise.all([API.getScheduleEvents(isoDate(weekStart)), API.getSubjects()]);
      setEvents(evts); setSubjects(subs);
    } catch {}
  }, [weekStart]);

  useEffect(() => { load(); }, [load]);

  const days = Array.from({ length: 7 }, (_, i) => addDays(weekStart, i));

  const handleSave = async (evt: Omit<ScheduleEvent, 'id'>) => {
    if (modal?.event?.id) await API.updateScheduleEvent(modal.event.id, evt);
    else await API.createScheduleEvent(evt);
    setModal(null); await load();
  };

  const handleDelete = async () => {
    if (modal?.event?.id) { await API.deleteScheduleEvent(modal.event.id); setModal(null); await load(); }
  };

  const handleSlotClick = (day: Date, hour: number) => {
    const start = new Date(day); start.setHours(hour, 0, 0, 0);
    const end = new Date(start); end.setHours(hour + 1);
    setModal({ event: { title: '', start_time: start.toISOString().slice(0, 16), end_time: end.toISOString().slice(0, 16), color: '#6366f1', notes: '' } });
  };

  const getEventStyle = (evt: ScheduleEvent) => {
    const start = new Date(evt.start_time);
    const end = new Date(evt.end_time);
    const startMin = start.getHours() * 60 + start.getMinutes();
    const endMin = end.getHours() * 60 + end.getMinutes();
    const top = ((startMin - 360) / 60) * 48;
    const height = Math.max(((endMin - startMin) / 60) * 48, 20);
    return { top, height };
  };

  return (
    <div className="space-y-4">
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-lg font-semibold" style={{ color: 'var(--text-1)' }}>Schedule</h1>
          <p className="text-[13px]" style={{ color: 'var(--text-3)' }}>Plan your week</p>
        </div>
        <button onClick={() => setModal({ event: { title: '', color: '#6366f1', notes: '' } })} className="btn-primary">
          <Plus className="w-4 h-4" /> New
        </button>
      </div>

      <div className="flex items-center gap-3">
        <button onClick={() => setWeekStart(addDays(weekStart, -7))} className="btn-ghost p-2"><ChevronLeft className="w-4 h-4" /></button>
        <button onClick={() => setWeekStart(getMonday(new Date()))} className="btn-ghost px-3 py-1.5 text-[12px]">Today</button>
        <button onClick={() => setWeekStart(addDays(weekStart, 7))} className="btn-ghost p-2"><ChevronRight className="w-4 h-4" /></button>
        <span className="text-[13px]" style={{ color: 'var(--text-2)' }}>
          {fmtDate(weekStart)} — {fmtDate(addDays(weekStart, 6))}
        </span>
      </div>

      <div className="overflow-x-auto rounded-lg" style={{ border: '1px solid var(--border)' }}>
        <div style={{ minWidth: 700 }}>
          <div className="grid" style={{ gridTemplateColumns: '48px repeat(7, 1fr)', borderBottom: '1px solid var(--border)' }}>
            <div style={{ borderRight: '1px solid var(--border)' }} />
            {days.map((d, i) => (
              <div key={i} className="text-center py-2" style={{ borderRight: i < 6 ? '1px solid var(--border)' : 'none' }}>
                <p className="text-[10px]" style={{ color: 'var(--text-3)' }}>{fmtDay(d)}</p>
                <p className={`text-[13px] font-medium mt-0.5 ${isToday(d) ? 'rounded-full w-6 h-6 flex items-center justify-center mx-auto' : ''}`}
                  style={{ color: isToday(d) ? 'var(--bg)' : 'var(--text-1)', background: isToday(d) ? 'var(--text-1)' : 'transparent' }}>
                  {d.getDate()}
                </p>
              </div>
            ))}
          </div>

          <div className="relative" style={{ height: HOURS.length * 48 }}>
            {HOURS.map((h, i) => (
              <div key={h} className="absolute left-0 right-0 grid"
                style={{ top: i * 48, height: 48, gridTemplateColumns: '48px repeat(7, 1fr)' }}>
                <div className="flex items-start justify-end pr-1.5 pt-0.5"
                  style={{ borderRight: '1px solid var(--border)', borderBottom: '1px solid var(--border)' }}>
                  <span className="text-[10px] font-mono" style={{ color: 'var(--text-3)' }}>{String(h).padStart(2, '0')}:00</span>
                </div>
                {days.map((d, di) => (
                  <div key={di} onClick={() => handleSlotClick(d, h)}
                    className="cursor-pointer transition-colors"
                    style={{ borderRight: di < 6 ? '1px solid var(--border)' : 'none', borderBottom: '1px solid var(--border)' }}
                    onMouseEnter={e => (e.currentTarget.style.background = 'var(--accent-soft)')}
                    onMouseLeave={e => (e.currentTarget.style.background = 'transparent')} />
                ))}
              </div>
            ))}

            {events.map(evt => {
              const start = new Date(evt.start_time);
              const dayIdx = days.findIndex(d => d.getDate() === start.getDate() && d.getMonth() === start.getMonth() && d.getFullYear() === start.getFullYear());
              if (dayIdx < 0) return null;
              const { top, height } = getEventStyle(evt);
              const colWidth = `calc((100% - 48px) / 7)`;
              const left = `calc(48px + ${dayIdx} * ${colWidth})`;
              return (
                <div key={evt.id} onClick={e => { e.stopPropagation(); setModal({ event: evt }); }}
                  className="absolute rounded px-1.5 py-0.5 cursor-pointer overflow-hidden"
                  style={{ top, left, width: colWidth, height: Math.max(height, 20), background: evt.color + '20', borderLeft: `3px solid ${evt.color}`, zIndex: 10 }}>
                  <p className="text-[11px] font-medium truncate" style={{ color: 'var(--text-1)' }}>{evt.title}</p>
                  {height > 30 && (
                    <p className="text-[9px] flex items-center gap-0.5" style={{ color: 'var(--text-3)' }}>
                      <Clock className="w-2.5 h-2.5" />{new Date(evt.start_time).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })}
                    </p>
                  )}
                </div>
              );
            })}
          </div>
        </div>
      </div>

      <AnimatePresence>
        {modal && <EventModal event={modal.event} subjects={subjects} onSave={handleSave}
          onDelete={modal.event?.id ? handleDelete : undefined} onClose={() => setModal(null)} />}
      </AnimatePresence>
    </div>
  );
};

export default SchedulePage;
