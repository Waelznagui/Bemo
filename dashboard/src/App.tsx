import React, { useState } from 'react';
import Shell from './components/layout/Shell';
import Dashboard from './pages/Dashboard';
import StatsPage from './pages/StatsPage';
import PlannerPage from './pages/PlannerPage';
import SchedulePage from './pages/SchedulePage';
import RAGPage from './pages/RAGPage';

export default function App() {
  const [activePage, setActivePage] = useState('dashboard');

  const renderPage = () => {
    switch (activePage) {
      case 'dashboard': return <Dashboard />;
      case 'stats':     return <StatsPage />;
      case 'planner':   return <PlannerPage />;
      case 'schedule':  return <SchedulePage />;
      case 'files':     return <RAGPage />;
      default:          return <Dashboard />;
    }
  };

  return (
    <Shell activePage={activePage} setActivePage={setActivePage}>
      {renderPage()}
    </Shell>
  );
}
