import React from 'react';
import { 
  Sparkles, BrainCircuit, Calendar, 
  ChevronRight, Lock, Beaker, GraduationCap 
} from 'lucide-react';
import { motion } from 'motion/react';
import { cn } from '../lib/utils';

const Planner: React.FC = () => {
  return (
    <div className="space-y-8 pb-20">
      <header>
        <h2 className="font-display font-bold text-3xl text-white tracking-tight">AI Study Planner</h2>
        <p className="text-slate-400">Generate optimized revision trajectories based on system data</p>
      </header>

      <section className="grid grid-cols-1 lg:grid-cols-12 gap-8">
        <div className="lg:col-span-12">
          <div className="glass-card p-1 items-center justify-between mb-8 flex bg-teal-500/5 border-teal-500/20">
             <div className="flex items-center gap-4 px-6 py-2">
                <BrainCircuit className="w-5 h-5 text-teal-400" />
                <span className="text-xs font-mono font-bold text-teal-400 uppercase tracking-widest leading-none">Neural Planner Engine [V0.1.0-BETA]</span>
             </div>
             <div className="px-6 border-l border-white/10 hidden md:block">
                <span className="text-[10px] font-bold text-slate-500 uppercase tracking-wider">Status: Awaiting Param Validation</span>
             </div>
          </div>
        </div>

        {/* Input Form Column */}
        <div className="lg:col-span-7 space-y-6">
          <div className="glass-card p-8 space-y-8 relative overflow-hidden">
             {/* Decorative Background UI */}
             <div className="absolute top-0 right-0 p-8 opacity-[0.03] pointer-events-none">
                <GraduationCap className="w-64 h-64 text-white" />
             </div>

             <div className="space-y-6 relative z-10">
                <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
                  <div className="space-y-2">
                    <label className="text-[10px] font-bold text-slate-500 uppercase tracking-widest">Main Subjects</label>
                    <input 
                      type="text" 
                      placeholder="e.g. Physics, Calculus, Robotics"
                      className="w-full bg-navy-950/50 border border-white/10 rounded-xl px-4 py-3 text-sm focus:border-teal-500/50 focus:ring-1 focus:ring-teal-500/20 outline-none transition-all"
                    />
                  </div>
                  <div className="space-y-2">
                    <label className="text-[10px] font-bold text-slate-500 uppercase tracking-widest">Exam Target Date</label>
                    <div className="relative">
                      <Calendar className="absolute right-4 top-1/2 -translate-y-1/2 w-4 h-4 text-slate-500" />
                      <input 
                        type="date" 
                        className="w-full bg-navy-950/50 border border-white/10 rounded-xl px-4 py-3 text-sm focus:border-teal-500/50 focus:ring-1 focus:ring-teal-500/20 outline-none transition-all"
                      />
                    </div>
                  </div>
                </div>

                <div className="space-y-2">
                  <label className="text-[10px] font-bold text-slate-500 uppercase tracking-widest">Preparation Level (0-100%)</label>
                  <div className="flex items-center gap-4">
                    <input type="range" className="flex-1 accent-teal-500" />
                    <span className="font-mono text-sm text-teal-400 w-12 text-right">45%</span>
                  </div>
                </div>

                <div className="space-y-2">
                  <label className="text-[10px] font-bold text-slate-500 uppercase tracking-widest">Available Daily Time (Hours)</label>
                  <div className="flex gap-2">
                    {[1, 2, 4, 6, 8].map(h => (
                      <button key={h} className="flex-1 py-3 glass-card bg-navy-950/30 border-white/5 hover:border-teal-500/30 text-xs font-bold transition-all">
                        {h}H
                      </button>
                    ))}
                  </div>
                </div>

                <div className="pt-6">
                  <button 
                    disabled 
                    className="w-full group relative py-4 bg-slate-800 text-slate-500 rounded-xl font-display font-bold uppercase tracking-widest text-sm flex items-center justify-center gap-2 cursor-not-allowed border border-white/5"
                  >
                    <Lock className="w-4 h-4" />
                    <span>Generate Revision Plan</span>
                    <div className="absolute inset-0 bg-black/20 opacity-0 group-hover:opacity-100 transition-opacity flex items-center justify-center">
                       <span className="text-[10px] bg-slate-900 border border-white/10 px-3 py-1 rounded-full text-slate-300">Feature Lock: Model Pending</span>
                    </div>
                  </button>
                  <p className="text-center text-[10px] text-slate-600 mt-4 font-medium uppercase tracking-tighter italic">
                    "Artificial Intelligence will formulate a curriculum based on mapped RAG and performance metrics."
                  </p>
                </div>
             </div>
          </div>
        </div>

        {/* Info/Preview Column */}
        <div className="lg:col-span-5 flex flex-col gap-6">
           <div className="glass-card p-6 border-amber-500/20 bg-amber-500/5">
              <div className="flex gap-4">
                 <div className="p-2 bg-amber-500/10 rounded-lg h-fit">
                    <Beaker className="w-5 h-5 text-amber-500" />
                 </div>
                 <div className="space-y-1">
                    <h4 className="text-sm font-bold text-white uppercase tracking-tight">Experimental Feature</h4>
                    <p className="text-xs text-amber-500/80 leading-relaxed font-medium">
                      The Planner module requires a high-performance LLM deployment. Ensure your HF_TOKEN is configured with 
                      Llama-3-70B access for optimal results.
                    </p>
                 </div>
              </div>
           </div>

           <div className="glass-card flex-1 p-8 flex flex-col items-center justify-center text-center space-y-6 relative overflow-hidden">
              <div className="w-20 h-20 rounded-full border border-dashed border-white/10 flex items-center justify-center relative">
                 <Sparkles className="w-10 h-10 text-slate-700 animate-pulse" />
                 <div className="absolute inset-0 rounded-full border border-teal-500/10 animate-[spin_10s_linear_infinite]" />
              </div>
              <div className="space-y-2">
                <h3 className="font-display font-bold text-xl text-slate-500">Plan Pending Initialization</h3>
                <p className="text-sm text-slate-600 max-w-xs mx-auto">
                   Once generated, your timeline will appear here as a tactical gantt chart with milestone metrics.
                </p>
              </div>
              
              {/* Fake UI Skeleton for future state */}
              <div className="w-full space-y-3 opacity-[0.02]">
                {[1, 2, 3].map(i => (
                  <div key={i} className="h-12 bg-white rounded-lg flex items-center px-4 justify-between">
                    <div className="w-24 h-2 bg-white/20 rounded" />
                    <div className="w-12 h-2 bg-white/20 rounded" />
                  </div>
                ))}
              </div>
           </div>
        </div>
      </section>
    </div>
  );
};

export default Planner;
