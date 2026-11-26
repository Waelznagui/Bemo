import React, { useEffect, useState } from 'react';
import { motion, AnimatePresence } from 'motion/react';
import {
  LayoutDashboard, FileText, Calendar, Menu, X,
  Sun, Moon, BarChart3, BookOpen, Zap
} from 'lucide-react';

interface ShellProps {
  children: React.ReactNode;
  activePage: string;
  setActivePage: (page: string) => void;
}

const navItems = [
  { id: 'dashboard', label: 'Home',       icon: LayoutDashboard },
  { id: 'stats',     label: 'Stats',      icon: BarChart3 },
  { id: 'planner',   label: 'Planner',    icon: BookOpen },
  { id: 'schedule',  label: 'Schedule',   icon: Calendar },
  { id: 'files',     label: 'Knowledge',  icon: FileText },
];

function useTheme() {
  const [theme, setTheme] = useState<'dark' | 'light'>(() => {
    if (typeof window !== 'undefined') {
      return (localStorage.getItem('theme') as 'dark' | 'light') || 'dark';
    }
    return 'dark';
  });
  useEffect(() => {
    document.documentElement.setAttribute('data-theme', theme);
    localStorage.setItem('theme', theme);
  }, [theme]);
  const toggle = () => setTheme(t => t === 'dark' ? 'light' : 'dark');
  return { theme, toggle };
}

const Shell: React.FC<ShellProps> = ({ children, activePage, setActivePage }) => {
  const [mobileOpen, setMobileOpen] = useState(false);
  const { theme, toggle } = useTheme();

  return (
    <div className="flex min-h-screen" style={{ background: 'var(--bg)' }}>

      {/* Desktop Sidebar */}
      <aside className="hidden md:flex flex-col w-[200px] sticky top-0 h-screen"
        style={{ background: 'var(--sidebar-bg)', borderRight: '1px solid var(--border)' }}>

        {/* Logo */}
        <div className="px-5 py-5 flex items-center gap-2">
          <div className="w-7 h-7 rounded-lg flex items-center justify-center"
            style={{ background: 'var(--gradient)' }}>
            <Zap className="w-4 h-4 text-white" />
          </div>
          <span className="text-[14px] font-semibold" style={{ color: 'var(--text-1)' }}>StudyBot</span>
        </div>

        <nav className="flex-1 px-3 space-y-0.5 mt-2">
          {navItems.map(item => {
            const active = activePage === item.id;
            return (
              <button key={item.id} onClick={() => setActivePage(item.id)}
                className="w-full flex items-center gap-2.5 px-3 py-2 rounded-lg text-[13px] transition-all duration-200"
                style={{
                  color: active ? 'var(--accent)' : 'var(--text-2)',
                  background: active ? 'var(--accent-glow)' : 'transparent',
                  fontWeight: active ? 600 : 400,
                }}>
                <item.icon className="w-4 h-4 flex-shrink-0" />
                {item.label}
                {active && (
                  <motion.div layoutId="nav-indicator" className="ml-auto w-1.5 h-1.5 rounded-full"
                    style={{ background: 'var(--accent)' }}
                    transition={{ type: 'spring', stiffness: 500, damping: 30 }} />
                )}
              </button>
            );
          })}
        </nav>

        <div className="px-3 pb-4">
          <button onClick={toggle}
            className="w-full flex items-center gap-2.5 px-3 py-2 rounded-lg text-[13px] transition-all"
            style={{ color: 'var(--text-3)' }}>
            {theme === 'dark' ? <Sun className="w-4 h-4" /> : <Moon className="w-4 h-4" />}
            {theme === 'dark' ? 'Light mode' : 'Dark mode'}
          </button>
        </div>
      </aside>

      {/* Mobile Top Bar */}
      <div className="md:hidden fixed top-0 left-0 right-0 h-12 z-50 flex items-center justify-between px-4 backdrop-blur-lg"
        style={{ background: 'rgba(12,12,14,0.8)', borderBottom: '1px solid var(--border)' }}>
        <div className="flex items-center gap-2">
          <div className="w-6 h-6 rounded-md flex items-center justify-center" style={{ background: 'var(--gradient)' }}>
            <Zap className="w-3 h-3 text-white" />
          </div>
          <span className="text-[13px] font-semibold" style={{ color: 'var(--text-1)' }}>StudyBot</span>
        </div>
        <div className="flex items-center gap-3">
          <button onClick={toggle} style={{ color: 'var(--text-3)' }}>
            {theme === 'dark' ? <Sun className="w-4 h-4" /> : <Moon className="w-4 h-4" />}
          </button>
          <button onClick={() => setMobileOpen(true)} style={{ color: 'var(--text-2)' }}>
            <Menu className="w-5 h-5" />
          </button>
        </div>
      </div>

      {/* Mobile Drawer */}
      <AnimatePresence>
        {mobileOpen && (
          <>
            <motion.div initial={{ opacity: 0 }} animate={{ opacity: 1 }} exit={{ opacity: 0 }}
              onClick={() => setMobileOpen(false)} className="fixed inset-0 z-[60] md:hidden"
              style={{ background: 'rgba(0,0,0,0.6)', backdropFilter: 'blur(4px)' }} />
            <motion.aside
              initial={{ x: '-100%' }} animate={{ x: 0 }} exit={{ x: '-100%' }}
              transition={{ type: 'spring', damping: 30, stiffness: 300 }}
              className="fixed inset-y-0 left-0 w-56 z-[70] md:hidden flex flex-col px-3 py-4"
              style={{ background: 'var(--bg)', borderRight: '1px solid var(--border)' }}>
              <div className="flex items-center justify-between px-2 mb-4">
                <div className="flex items-center gap-2">
                  <div className="w-6 h-6 rounded-md flex items-center justify-center" style={{ background: 'var(--gradient)' }}>
                    <Zap className="w-3 h-3 text-white" />
                  </div>
                  <span className="font-semibold text-[13px]" style={{ color: 'var(--text-1)' }}>StudyBot</span>
                </div>
                <button onClick={() => setMobileOpen(false)} style={{ color: 'var(--text-2)' }}><X className="w-5 h-5" /></button>
              </div>
              <nav className="space-y-0.5">
                {navItems.map(item => {
                  const active = activePage === item.id;
                  return (
                    <button key={item.id}
                      onClick={() => { setActivePage(item.id); setMobileOpen(false); }}
                      className="w-full flex items-center gap-3 px-3 py-2.5 rounded-lg text-[13px]"
                      style={{
                        color: active ? 'var(--accent)' : 'var(--text-2)',
                        background: active ? 'var(--accent-glow)' : 'transparent',
                        fontWeight: active ? 600 : 400,
                      }}>
                      <item.icon className="w-4 h-4" /> {item.label}
                    </button>
                  );
                })}
              </nav>
            </motion.aside>
          </>
        )}
      </AnimatePresence>

      {/* Main content */}
      <main className="flex-1 overflow-y-auto pt-12 md:pt-0">
        <div className="max-w-[960px] mx-auto px-6 py-8">
          {children}
        </div>
      </main>
    </div>
  );
};

export default Shell;
