import React from 'react';
import {
  LayoutDashboard,
  UploadCloud,
  GitCompareArrows,
  ShieldAlert,
  FileBarChart2,
  Bot,
  History,
  LogOut,
  Landmark,
} from 'lucide-react';
import type { User } from '../types';
import { Badge } from './Badge';

export type NavPage =
  | 'overview'
  | 'imports'
  | 'reconciliation'
  | 'anomalies'
  | 'reports'
  | 'assistant'
  | 'audit';

interface LayoutProps {
  user: User;
  activePage: NavPage;
  onSelectPage: (page: NavPage) => void;
  onLogout: () => void;
  children: React.ReactNode;
}

const navItems: Array<{ id: NavPage; label: string; icon: React.ComponentType<{ className?: string }>; adminOnly?: boolean }> = [
  { id: 'overview', label: 'Executive Overview', icon: LayoutDashboard },
  { id: 'imports', label: 'Data Imports', icon: UploadCloud },
  { id: 'reconciliation', label: 'Reconciliation', icon: GitCompareArrows },
  { id: 'anomalies', label: 'Anomalies', icon: ShieldAlert },
  { id: 'reports', label: 'Reports Center', icon: FileBarChart2 },
  { id: 'assistant', label: 'AI Assistant', icon: Bot },
  { id: 'audit', label: 'Audit Trail', icon: History, adminOnly: true },
];

export const Layout: React.FC<LayoutProps> = ({ user, activePage, onSelectPage, onLogout, children }) => {
  const canViewAudit = user.role === 'admin' || user.role === 'auditor';

  return (
    <div className="min-h-screen flex bg-slate-50">
      {/* Sidebar */}
      <aside className="w-64 bg-navy-900 text-slate-200 flex flex-col shrink-0 border-r border-slate-800 sticky top-0 h-screen">
        <div className="h-16 px-5 flex items-center gap-3 border-b border-slate-800">
          <div className="h-9 w-9 rounded-lg bg-brand-teal flex items-center justify-center shadow-sm">
            <Landmark className="h-5 w-5 text-white" />
          </div>
          <div>
            <p className="text-sm font-semibold text-white tracking-tight">FinRecon AI</p>
            <p className="text-[11px] text-slate-400">Reconciliation Platform</p>
          </div>
        </div>

        <nav className="flex-1 p-3 space-y-1">
          {navItems
            .filter((item) => !item.adminOnly || canViewAudit)
            .map((item) => {
              const Icon = item.icon;
              const active = activePage === item.id;
              return (
                <button
                  key={item.id}
                  onClick={() => onSelectPage(item.id)}
                  className={`w-full flex items-center gap-3 px-3 py-2.5 rounded-lg text-sm font-medium transition-colors ${
                    active
                      ? 'bg-brand-teal/20 text-emerald-300 border border-brand-teal/40'
                      : 'text-slate-300 hover:bg-slate-800/80 hover:text-white border border-transparent'
                  }`}
                >
                  <Icon className="h-4 w-4 shrink-0" />
                  <span>{item.label}</span>
                </button>
              );
            })}
        </nav>

        <div className="p-4 border-t border-slate-800">
          <div className="flex items-center justify-between gap-2 mb-3">
            <div className="min-w-0">
              <p className="text-sm font-medium text-white truncate">{user.full_name}</p>
              <p className="text-xs text-slate-400 truncate">{user.email}</p>
            </div>
            <Badge value={user.role} />
          </div>
          <button
            onClick={onLogout}
            className="w-full flex items-center justify-center gap-2 px-3 py-2 rounded-lg text-xs font-medium text-slate-300 hover:text-white hover:bg-slate-800 border border-slate-700 transition-colors"
          >
            <LogOut className="h-3.5 w-3.5" />
            Sign Out
          </button>
        </div>
      </aside>

      {/* Main content */}
      <main className="flex-1 min-w-0 overflow-auto">
        <div className="max-w-7xl mx-auto p-6 lg:p-8">{children}</div>
      </main>
    </div>
  );
};
