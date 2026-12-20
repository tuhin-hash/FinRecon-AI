import React, { useState } from 'react';
import { motion } from 'framer-motion';
import { Landmark, ArrowRight, ShieldCheck } from 'lucide-react';
import { authApi, TOKEN_KEY, USER_KEY } from '../services/api';
import type { User, UserRole } from '../types';

interface AuthPageProps {
  onAuthenticated: (user: User) => void;
}

export const AuthPage: React.FC<AuthPageProps> = ({ onAuthenticated }) => {
  const [mode, setMode] = useState<'login' | 'register'>('login');
  const [email, setEmail] = useState('');
  const [fullName, setFullName] = useState('');
  const [password, setPassword] = useState('');
  const [role, setRole] = useState<UserRole>('admin');
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    setLoading(true);
    try {
      if (mode === 'register') {
        await authApi.register(email, fullName, password, role);
      }
      const tokenRes = await authApi.login(email, password);
      localStorage.setItem(TOKEN_KEY, tokenRes.access_token);
      localStorage.setItem(USER_KEY, JSON.stringify(tokenRes.user));
      onAuthenticated(tokenRes.user);
    } catch (err: any) {
      setError(err?.response?.data?.detail ?? 'Authentication failed. Check your credentials and API server.');
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="min-h-screen bg-navy-950 flex flex-col lg:flex-row">
      {/* Left branding panel */}
      <div className="lg:w-1/2 p-10 lg:p-16 flex flex-col justify-between bg-gradient-to-br from-navy-900 via-navy-950 to-slate-900 border-b lg:border-b-0 lg:border-r border-slate-800">
        <div className="flex items-center gap-3">
          <div className="h-10 w-10 rounded-xl bg-brand-teal flex items-center justify-center">
            <Landmark className="h-6 w-6 text-white" />
          </div>
          <div>
            <p className="text-lg font-semibold text-white tracking-tight">FinRecon AI</p>
            <p className="text-xs text-slate-400">Enterprise Financial Operations</p>
          </div>
        </div>

        <div className="my-12 max-w-lg">
          <h1 className="text-3xl lg:text-4xl font-semibold text-white leading-tight tracking-tight">
            Automated bank reconciliation & explainable anomaly intelligence.
          </h1>
          <p className="mt-4 text-slate-400 text-sm leading-relaxed">
            Ingest CSV/Excel bank statements and internal ledgers, run multi-stage matching
            (exact, tolerance, reference, and fuzzy), surface statistical outliers with Isolation Forest,
            and generate audit-ready Excel & PDF reports.
          </p>
          <div className="mt-8 grid grid-cols-2 gap-4">
            {[
              { label: 'Matching Stages', value: '5-Tier Engine' },
              { label: 'ML Detection', value: 'Isolation Forest' },
              { label: 'Local AI', value: 'Ollama Grounded' },
              { label: 'Security', value: 'Argon2 + JWT RBAC' },
            ].map((stat) => (
              <div key={stat.label} className="rounded-lg bg-slate-900/70 border border-slate-800 p-3.5">
                <p className="text-[11px] uppercase tracking-wider text-slate-400">{stat.label}</p>
                <p className="text-sm font-semibold text-emerald-300 mt-1">{stat.value}</p>
              </div>
            ))}
          </div>
        </div>

        <div className="flex items-center gap-2 text-xs text-slate-500">
          <ShieldCheck className="h-4 w-4 text-brand-emerald" />
          <span>All analytics are computed directly from live database records.</span>
        </div>
      </div>

      {/* Right form panel */}
      <div className="lg:w-1/2 flex items-center justify-center p-8 lg:p-16 bg-slate-50">
        <motion.div
          initial={{ opacity: 0, y: 12 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ duration: 0.3 }}
          className="w-full max-w-md bg-white rounded-2xl shadow-sm border border-slate-200 p-8"
        >
          <h2 className="text-2xl font-semibold text-slate-900">
            {mode === 'login' ? 'Sign in to workspace' : 'Create account'}
          </h2>
          <p className="text-sm text-slate-500 mt-1">
            {mode === 'login' ? 'Enter your credentials to access FinRecon AI.' : 'Register a new user to begin reconciling.'}
          </p>

          {error && (
            <div className="mt-4 rounded-lg bg-rose-50 border border-rose-200 text-rose-700 px-3.5 py-2.5 text-sm">
              {error}
            </div>
          )}

          <form onSubmit={handleSubmit} className="mt-6 space-y-4">
            {mode === 'register' && (
              <>
                <div>
                  <label className="block text-xs font-medium text-slate-700 mb-1">Full Name</label>
                  <input
                    type="text"
                    required
                    value={fullName}
                    onChange={(e) => setFullName(e.target.value)}
                    placeholder="Alex Morgan"
                    className="w-full rounded-lg border border-slate-300 px-3.5 py-2.5 text-sm focus:outline-none focus:ring-2 focus:ring-brand-teal"
                  />
                </div>
                <div>
                  <label className="block text-xs font-medium text-slate-700 mb-1">Role</label>
                  <select
                    value={role}
                    onChange={(e) => setRole(e.target.value as UserRole)}
                    className="w-full rounded-lg border border-slate-300 px-3.5 py-2.5 text-sm bg-white focus:outline-none focus:ring-2 focus:ring-brand-teal"
                  >
                    <option value="admin">Admin</option>
                    <option value="analyst">Analyst</option>
                    <option value="auditor">Auditor</option>
                    <option value="viewer">Viewer</option>
                  </select>
                </div>
              </>
            )}

            <div>
              <label className="block text-xs font-medium text-slate-700 mb-1">Email Address</label>
              <input
                type="email"
                required
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                placeholder="analyst@company.com"
                className="w-full rounded-lg border border-slate-300 px-3.5 py-2.5 text-sm focus:outline-none focus:ring-2 focus:ring-brand-teal"
              />
            </div>

            <div>
              <label className="block text-xs font-medium text-slate-700 mb-1">Password</label>
              <input
                type="password"
                required
                minLength={8}
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                placeholder="Minimum 8 characters"
                className="w-full rounded-lg border border-slate-300 px-3.5 py-2.5 text-sm focus:outline-none focus:ring-2 focus:ring-brand-teal"
              />
            </div>

            <button
              type="submit"
              disabled={loading}
              className="w-full mt-2 flex items-center justify-center gap-2 rounded-lg bg-navy-900 hover:bg-navy-800 text-white py-2.5 text-sm font-medium transition-colors disabled:opacity-60"
            >
              <span>{loading ? 'Authenticating...' : mode === 'login' ? 'Sign In' : 'Create Account'}</span>
              <ArrowRight className="h-4 w-4" />
            </button>
          </form>

          <div className="mt-6 text-center text-xs text-slate-500">
            {mode === 'login' ? (
              <>
                Need an account?{' '}
                <button
                  onClick={() => { setMode('register'); setError(null); }}
                  className="font-medium text-brand-teal hover:underline"
                >
                  Register here
                </button>
              </>
            ) : (
              <>
                Already have an account?{' '}
                <button
                  onClick={() => { setMode('login'); setError(null); }}
                  className="font-medium text-brand-teal hover:underline"
                >
                  Sign in
                </button>
              </>
            )}
          </div>
        </motion.div>
      </div>
    </div>
  );
};
