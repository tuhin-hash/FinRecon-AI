import React, { Suspense, lazy, useEffect, useState } from 'react';
import { Layout, type NavPage } from './components/Layout';
import { authApi, TOKEN_KEY, USER_KEY } from './services/api';
import type { User } from './types';

const AuthPage = lazy(() => import('./pages/AuthPage').then((m) => ({ default: m.AuthPage })));
const OverviewPage = lazy(() => import('./pages/OverviewPage').then((m) => ({ default: m.OverviewPage })));
const ImportsPage = lazy(() => import('./pages/ImportsPage').then((m) => ({ default: m.ImportsPage })));
const ReconciliationPage = lazy(() => import('./pages/ReconciliationPage').then((m) => ({ default: m.ReconciliationPage })));
const AnomaliesPage = lazy(() => import('./pages/AnomaliesPage').then((m) => ({ default: m.AnomaliesPage })));
const ReportsPage = lazy(() => import('./pages/ReportsPage').then((m) => ({ default: m.ReportsPage })));
const AssistantPage = lazy(() => import('./pages/AssistantPage').then((m) => ({ default: m.AssistantPage })));
const AuditPage = lazy(() => import('./pages/AuditPage').then((m) => ({ default: m.AuditPage })));

const PageLoader: React.FC = () => (
  <div className="flex items-center justify-center py-20 text-sm text-slate-500">
    <span className="inline-block h-4 w-4 rounded-full border-2 border-brand-teal border-t-transparent animate-spin mr-2.5" />
    Loading module...
  </div>
);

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
    return (
      <Suspense fallback={<PageLoader />}>
        <AuthPage onAuthenticated={setUser} />
      </Suspense>
    );
  }

  return (
    <Layout user={user} activePage={activePage} onSelectPage={setActivePage} onLogout={handleLogout}>
      <Suspense fallback={<PageLoader />}>
        {activePage === 'overview' && <OverviewPage />}
        {activePage === 'imports' && <ImportsPage />}
        {activePage === 'reconciliation' && <ReconciliationPage />}
        {activePage === 'anomalies' && <AnomaliesPage />}
        {activePage === 'reports' && <ReportsPage />}
        {activePage === 'assistant' && <AssistantPage />}
        {activePage === 'audit' && <AuditPage />}
      </Suspense>
    </Layout>
  );
}

export default App;
