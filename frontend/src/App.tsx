import React, { useEffect, useState } from 'react';
import { Layout, type NavPage } from './components/Layout';
import { AuthPage } from './pages/AuthPage';
import { OverviewPage } from './pages/OverviewPage';
import { ImportsPage } from './pages/ImportsPage';
import { ReconciliationPage } from './pages/ReconciliationPage';
import { AnomaliesPage } from './pages/AnomaliesPage';
import { ReportsPage } from './pages/ReportsPage';
import { AssistantPage } from './pages/AssistantPage';
import { AuditPage } from './pages/AuditPage';
import { authApi, TOKEN_KEY, USER_KEY } from './services/api';
import type { User } from './types';

export function App() {
  const [user, setUser] = useState<User | null>(null);
  const [checking, setChecking] = useState(true);
  const [activePage, setActivePage] = useState<NavPage>('overview');

  useEffect(() => {
    const token = localStorage.getItem(TOKEN_KEY);
    if (!token) {
      setChecking(false);
      return;
    }
    authApi
      .me()
      .then((u) => {
        setUser(u);
        localStorage.setItem(USER_KEY, JSON.stringify(u));
      })
      .catch(() => {
        localStorage.removeItem(TOKEN_KEY);
        localStorage.removeItem(USER_KEY);
      })
      .finally(() => setChecking(false));
  }, []);

  const handleLogout = () => {
    localStorage.removeItem(TOKEN_KEY);
    localStorage.removeItem(USER_KEY);
    setUser(null);
    setActivePage('overview');
  };

  if (checking) {
    return (
      <div className="min-h-screen flex items-center justify-center bg-slate-50 text-sm text-slate-500">
        Loading FinRecon AI...
      </div>
    );
  }

  if (!user) {
    return <AuthPage onAuthenticated={setUser} />;
  }

  return (
    <Layout user={user} activePage={activePage} onSelectPage={setActivePage} onLogout={handleLogout}>
      {activePage === 'overview' && <OverviewPage />}
      {activePage === 'imports' && <ImportsPage />}
      {activePage === 'reconciliation' && <ReconciliationPage />}
      {activePage === 'anomalies' && <AnomaliesPage />}
      {activePage === 'reports' && <ReportsPage />}
      {activePage === 'assistant' && <AssistantPage />}
      {activePage === 'audit' && <AuditPage />}
    </Layout>
  );
}

export default App;
