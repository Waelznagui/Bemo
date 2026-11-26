import React, { useEffect, useState } from 'react';
import { motion, AnimatePresence } from 'motion/react';
import { Plus, Loader2, Sparkles, Clock, Trash2, Calendar } from 'lucide-react';
import { API } from '../services/api';
import { Subject, PlannerResult, PlannerSubject, PlannerScheduleItem } from '../types';

const PlannerPage: React.FC = () => {
  const [dbSubjects, setDbSubjects] = useState<Subject[]>([]);
  const [goals, setGoals] = useState<PlannerSubject[]>([]);
  const [startDate, setStartDate] = useState(new Date().toISOString().split('T')[0]);
  const [endDate, setEndDate] = useState(new Date(Date.now() + 7 * 86400000).toISOString().split('T')[0]);
  const [dailyHours, setDailyHours] = useState(6);
  const [loading, setLoading] = useState(false);
  const [plan, setPlan] = useState<PlannerResult | null>(null);

  // Form state for adding new subjects
  const [newSubject, setNewSubject] = useState('');
  const [newVolume, setNewVolume] = useState(10);
  const [newTd, setNewTd] = useState(4);
  const [newNiveau, setNewNiveau] = useState(5);
  const [newExamDate, setNewExamDate] = useState('');

  useEffect(() => {
    API.getSubjects().then(setDbSubjects).catch(() => {});
  }, []);

  const addGoal = () => {
    if (!newSubject.trim()) return;
    if (goals.some(g => g.name.toLowerCase() === newSubject.trim().toLowerCase())) return;
    
    setGoals(prev => [...prev, {
      name: newSubject.trim(),
      volume: newVolume,
      td: newTd,
      niveau: newNiveau,
      exam_date: newExamDate || undefined
    }]);
    setNewSubject('');
    setNewVolume(10);
    setNewTd(4);
    setNewNiveau(5);
    setNewExamDate('');
  };

  const removeGoal = (i: number) => setGoals(prev => prev.filter((_, idx) => idx !== i));

  const generate = async () => {
    if (goals.length === 0) return;
    setLoading(true);
    setPlan(null);
    try {
      const result = await API.generatePlan({
        subjects: goals,
        start_date: startDate,
        end_date: endDate,
        daily_hours: dailyHours
      });
      setPlan(result);
    } catch {
      alert("Failed to generate plan.");
    } finally {
      setLoading(false);
    }
  };

  // Group schedule by days
  const groupedSchedule: Record<string, PlannerScheduleItem[]> = {};
  if (plan?.schedule) {
    for (const item of plan.schedule) {
      if (!groupedSchedule[item.date]) {
        groupedSchedule[item.date] = [];
      }
      groupedSchedule[item.date].push(item);
    }
  }

  return (
    <div className="space-y-8">
      <div>
        <h1 className="text-lg font-semibold" style={{ color: 'var(--text-1)' }}>Study Planner</h1>
        <p className="text-[13px]" style={{ color: 'var(--text-3)' }}>
          Add subjects, set parameters, and generate an algorithm-based plan
        </p>
      </div>

      {/* Current goals list */}
      {goals.length > 0 && (
        <div className="space-y-1.5">
          {goals.map((g, i) => {
            return (
              <div key={i} className="flex items-center gap-3 py-2.5 px-3 rounded-lg"
                style={{ background: 'var(--surface-2)' }}>
                <span className="w-2.5 h-2.5 rounded-full flex-shrink-0 bg-blue-500" />
                <span className="flex-1 text-[13px] font-medium" style={{ color: 'var(--text-1)' }}>{g.name}</span>
                <span className="text-[12px] font-mono" style={{ color: 'var(--text-3)' }}>Course: {g.volume}h</span>
                <span className="text-[12px] font-mono" style={{ color: 'var(--text-3)' }}>TD: {g.td}h</span>
                <span className="text-[12px] font-mono" style={{ color: 'var(--text-3)' }}>Lvl: {g.niveau}/10</span>
                {g.exam_date && (
                  <span className="text-[11px] font-medium px-2 py-0.5 rounded-full flex items-center gap-1 bg-red-500/10 text-red-500">
                    <Calendar className="w-3 h-3" />
                    {g.exam_date}
                  </span>
                )}
                <button onClick={() => removeGoal(i)} className="p-1 opacity-30 hover:opacity-100 transition-opacity"
                  style={{ color: 'var(--text-3)' }}>
                  <Trash2 className="w-3.5 h-3.5" />
                </button>
              </div>
            );
          })}
        </div>
      )}

      {/* Add subject form */}
      <div className="space-y-3">
        <div className="flex items-end gap-2 flex-wrap">
          <div className="flex-1 min-w-[150px]">
            <span className="text-[11px] block mb-1" style={{ color: 'var(--text-3)' }}>Subject</span>
            <input value={newSubject} onChange={e => setNewSubject(e.target.value)}
              onKeyDown={e => e.key === 'Enter' && addGoal()}
              placeholder="e.g. Mathematics"
              list="existing-subjects"
              className="w-full px-3 py-2 rounded-lg text-[13px] focus:outline-none"
              style={{ background: 'var(--surface-2)', border: '1px solid var(--border)', color: 'var(--text-1)' }} />
            <datalist id="existing-subjects">
              {dbSubjects.map(s => <option key={s.id} value={s.name} />)}
            </datalist>
          </div>
          <div className="w-20">
            <span className="text-[11px] block mb-1 truncate" style={{ color: 'var(--text-3)' }}>Course (h)</span>
            <input type="number" min={0} value={newVolume} onChange={e => setNewVolume(Number(e.target.value))}
              className="w-full px-3 py-2 rounded-lg text-[13px] font-mono focus:outline-none"
              style={{ background: 'var(--surface-2)', border: '1px solid var(--border)', color: 'var(--text-1)' }} />
          </div>
          <div className="w-20">
            <span className="text-[11px] block mb-1" style={{ color: 'var(--text-3)' }}>TD (h)</span>
            <input type="number" min={0} value={newTd} onChange={e => setNewTd(Number(e.target.value))}
               className="w-full px-3 py-2 rounded-lg text-[13px] font-mono focus:outline-none"
               style={{ background: 'var(--surface-2)', border: '1px solid var(--border)', color: 'var(--text-1)' }} />
          </div>
          <div className="w-20">
            <span className="text-[11px] block mb-1 truncate" style={{ color: 'var(--text-3)' }}>Mastery 1-10</span>
            <input type="number" min={1} max={10} value={newNiveau} onChange={e => setNewNiveau(Number(e.target.value))}
               className="w-full px-3 py-2 rounded-lg text-[13px] font-mono focus:outline-none"
               style={{ background: 'var(--surface-2)', border: '1px solid var(--border)', color: 'var(--text-1)' }} />
          </div>
          <div className="w-32">
            <span className="text-[11px] block mb-1" style={{ color: 'var(--text-3)' }}>Exam Date (opt)</span>
            <input type="date" value={newExamDate} onChange={e => setNewExamDate(e.target.value)}
               className="w-full px-3 py-2 rounded-lg text-[13px] focus:outline-none"
               style={{ background: 'var(--surface-2)', border: '1px solid var(--border)', color: 'var(--text-1)' }} />
          </div>
          <button onClick={addGoal} className="btn-ghost px-3 py-2" disabled={!newSubject.trim()}>
            <Plus className="w-4 h-4" /> Add
          </button>
        </div>
      </div>

      <div className="divider" />

      {/* Config + generate */}
      <div className="flex items-end gap-4">
        <div className="w-32">
          <span className="text-[11px] block mb-1" style={{ color: 'var(--text-3)' }}>Start Date</span>
          <input type="date" value={startDate} onChange={e => setStartDate(e.target.value)}
            className="w-full px-3 py-2 rounded-lg text-[13px] focus:outline-none"
            style={{ background: 'var(--surface-2)', border: '1px solid var(--border)', color: 'var(--text-1)' }} />
        </div>
        <div className="w-32">
          <span className="text-[11px] block mb-1" style={{ color: 'var(--text-3)' }}>End Date</span>
          <input type="date" value={endDate} onChange={e => setEndDate(e.target.value)}
            className="w-full px-3 py-2 rounded-lg text-[13px] focus:outline-none"
            style={{ background: 'var(--surface-2)', border: '1px solid var(--border)', color: 'var(--text-1)' }} />
        </div>
        <div className="w-24">
          <span className="text-[11px] block mb-1 truncate" style={{ color: 'var(--text-3)' }}>Hours / Day</span>
          <input type="number" min={1} max={24} value={dailyHours} onChange={e => setDailyHours(Number(e.target.value))}
            className="w-full px-3 py-2 rounded-lg text-[13px] font-mono focus:outline-none"
            style={{ background: 'var(--surface-2)', border: '1px solid var(--border)', color: 'var(--text-1)' }} />
        </div>
        <button onClick={generate} disabled={goals.length === 0 || loading} className="btn-primary flex-1 sm:flex-none">
          {loading ? <Loader2 className="w-4 h-4 animate-spin" /> : <Sparkles className="w-4 h-4" />}
          {loading ? 'Generating...' : 'Generate Plan'}
        </button>
      </div>

      {/* Generated plan */}
      <AnimatePresence>
        {plan && (
          <motion.div initial={{ opacity: 0, y: 12 }} animate={{ opacity: 1, y: 0 }} className="space-y-6">
            <div className="divider" />
            
            <div className="space-y-4">
              <h3 className="text-sm font-semibold" style={{ color: 'var(--text-1)' }}>Subjects Analysis</h3>
              <div className="grid gap-2 sm:grid-cols-2 md:grid-cols-3">
                 {plan.scored.map((s, i) => (
                    <div key={i} className="p-3 rounded-lg border border-opacity-10" style={{ background: 'var(--surface-2)', borderColor: 'var(--border)' }}>
                       <div className="font-medium text-[13px] mb-1" style={{ color: 'var(--text-1)' }}>{s.name}</div>
                       <div className="text-[11px]" style={{ color: 'var(--text-3)' }}>Allocated: <span className="font-mono text-blue-400">{s.allocated_hours}h</span></div>
                       <div className="text-[11px]" style={{ color: 'var(--text-3)' }}>Base Score: <span className="font-mono">{s.base_score}</span></div>
                       <div className="text-[11px]" style={{ color: 'var(--text-3)' }}>Urgency Multiplier: <span className="font-mono text-red-400">{s.urgency}x</span></div>
                    </div>
                 ))}
              </div>
            </div>

            <div className="space-y-4 mt-6">
              <h3 className="text-sm font-semibold" style={{ color: 'var(--text-1)' }}>Daily Schedule</h3>
              {Object.entries(groupedSchedule).map(([date, items]) => (
                <div key={date}>
                  <h4 className="text-[12px] font-medium mb-2 uppercase tracking-wide" style={{ color: 'var(--text-2)' }}>
                    {items[0].weekday} {items[0].day} {items[0].month}
                  </h4>
                  <div className="space-y-1">
                    {items.map((item, bi) => (
                      <div key={bi} className="flex items-center gap-3 py-2 px-3 rounded-lg transition-colors border border-transparent hover:border-blue-500/20"
                        style={{ background: 'var(--surface-2)' }}>
                        <span className="w-2 h-2 rounded-full flex-shrink-0 bg-blue-500" />
                        <span className="text-[13px] font-medium w-32" style={{ color: 'var(--text-1)' }}>
                          {item.subject}
                        </span>
                        <span className="text-[12px] font-mono flex-1 flex items-center" style={{ color: 'var(--text-3)' }}>
                          <Clock className="w-3 h-3 mr-1" />
                          {item.hours > 0 ? `${item.hours} hours` : `${item.minutes} mins`}
                        </span>
                      </div>
                    ))}
                  </div>
                </div>
              ))}
            </div>
          </motion.div>
        )}
      </AnimatePresence>

      {/* Empty state */}
      {goals.length === 0 && !plan && (
        <div className="text-center py-12">
          <p className="text-[13px]" style={{ color: 'var(--text-3)' }}>
            Add subjects above to get started
          </p>
        </div>
      )}
    </div>
  );
};

export default PlannerPage;

