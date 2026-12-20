import React, { useEffect, useState } from 'react';
import { motion } from 'framer-motion';
import { Play } from 'lucide-react';
import { formatCurrency, formatDateTime, reconApi } from '../services/api';
import type { ReconciliationMatch, ReconciliationSession } from '../types';
import { Badge } from '../components/Badge';

export const ReconciliationPage: React.FC = () => {
  const [sessions, setSessions] = useState<ReconciliationSession[]>([]);
  const [activeSession, setActiveSession] = useState<ReconciliationSession | null>(null);
  const [matches, setMatches] = useState<ReconciliationMatch[]>([]);
  const [matchFilter, setMatchFilter] = useState<string>('');
  const [amountTol, setAmountTol] = useState(0.05);
  const [dateTol, setDateTol] = useState(3);
  const [fuzzyTol, setFuzzyTol] = useState(0.78);
  const [running, setRunning] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const loadSessions = async () => {
    try {
      const list = await reconApi.sessions();
      setSessions(list);
      if (list.length > 0 && !activeSession) {
        setActiveSession(list[0]);
      }
    } catch (err: any) {
      setError(err?.response?.data?.detail ?? 'Failed to load reconciliation sessions.');
    }
  };

  const loadMatches = async (sessionId: number, filter: string) => {
    try {
      const list = await reconApi.matches(sessionId, filter || undefined);
      setMatches(list);
    } catch (err: any) {
      setError(err?.response?.data?.detail ?? 'Failed to load session matches.');
    }
  };

  useEffect(() => {
    loadSessions();
  }, []);

  useEffect(() => {
    if (activeSession) {
      loadMatches(activeSession.id, matchFilter);
    }
  }, [activeSession, matchFilter]);

  const handleRun = async () => {
    setRunning(true);
    setError(null);
    try {
      const created = await reconApi.run({
        amount_tolerance: amountTol,
        date_tolerance_days: dateTol,
        fuzzy_threshold: fuzzyTol,
      });
      setSessions((prev) => [created, ...prev]);
      setActiveSession(created);
    } catch (err: any) {
      setError(err?.response?.data?.detail ?? 'Reconciliation run failed.');
    } finally {
      setRunning(false);
    }
  };

  return (
    <motion.div initial={{ opacity: 0 }} animate={{ opacity: 1 }} className="space-y-6">
      <div>
        <h1 className="text-2xl font-semibold text-slate-900 tracking-tight">Reconciliation Console</h1>
        <p className="text-sm text-slate-500 mt-0.5">
          Execute multi-stage automated matching (exact, tolerance, reference, fuzzy) and inspect discrepancies.
        </p>
      </div>

      {error && <div className="rounded-lg bg-rose-50 border border-rose-200 text-rose-700 px-4 py-3 text-sm">{error}</div>}

      {/* Controls */}
      <div className="bg-white rounded-xl border border-slate-200 p-5 shadow-sm grid grid-cols-1 md:grid-cols-4 gap-5 items-end">
        <div>
          <label className="block text-xs font-medium text-slate-700 mb-1">Amount Tolerance ($)</label>
          <input
            type="number"
            step="0.01"
            min="0"
            value={amountTol}
            onChange={(e) => setAmountTol(Number(e.target.value))}
            className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm tabular-nums"
          />
        </div>
        <div>
          <label className="block text-xs font-medium text-slate-700 mb-1">Date Tolerance (days)</label>
          <input
            type="number"
            min="0"
            max="30"
            value={dateTol}
            onChange={(e) => setDateTol(Number(e.target.value))}
            className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm tabular-nums"
          />
        </div>
        <div>
          <label className="block text-xs font-medium text-slate-700 mb-1">Fuzzy Threshold ({fuzzyTol.toFixed(2)})</label>
          <input
            type="range"
            min="0.5"
            max="0.98"
            step="0.02"
            value={fuzzyTol}
            onChange={(e) => setFuzzyTol(Number(e.target.value))}
            className="w-full accent-brand-teal"
          />
        </div>
        <button
          onClick={handleRun}
          disabled={running}
          className="inline-flex items-center justify-center gap-2 rounded-lg bg-brand-teal hover:bg-teal-800 text-white py-2.5 px-4 text-sm font-medium disabled:opacity-60 transition-colors"
        >
          <Play className="h-4 w-4" />
          {running ? 'Running Engine...' : 'Run Reconciliation'}
        </button>
      </div>

      {/* Sessions & Matches */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        <div className="bg-white rounded-xl border border-slate-200 shadow-sm overflow-hidden">
          <div className="px-4 py-3 border-b border-slate-200">
            <h2 className="text-sm font-semibold text-slate-900">Sessions ({sessions.length})</h2>
          </div>
          <div className="divide-y divide-slate-100 max-h-[460px] overflow-y-auto">
            {sessions.length === 0 && (
              <p className="p-6 text-sm text-slate-400 text-center">No sessions yet.</p>
            )}
            {sessions.map((s) => (
              <button
                key={s.id}
                onClick={() => setActiveSession(s)}
                className={`w-full text-left p-4 hover:bg-slate-50 transition-colors ${
                  activeSession?.id === s.id ? 'bg-teal-50/60 border-l-4 border-brand-teal' : ''
                }`}
              >
                <div className="flex items-center justify-between">
                  <span className="font-mono text-xs font-semibold text-slate-800">{s.session_code}</span>
                  <span className="text-xs font-semibold text-emerald-700 tabular-nums">{s.match_rate.toFixed(1)}%</span>
                </div>
                <p className="text-xs text-slate-500 mt-1 tabular-nums">
                  {s.matched_count} matched · {s.unmatched_bank_count} bank unmatched
                </p>
                <p className="text-[11px] text-slate-400 mt-0.5">{formatDateTime(s.started_at)}</p>
              </button>
            ))}
          </div>
        </div>

        <div className="lg:col-span-2 bg-white rounded-xl border border-slate-200 shadow-sm overflow-hidden">
          <div className="px-5 py-3 border-b border-slate-200 flex flex-wrap items-center justify-between gap-2">
            <div>
              <h2 className="text-sm font-semibold text-slate-900">
                {activeSession ? `Matches — ${activeSession.session_code}` : 'Select a session'}
              </h2>
              {activeSession && (
                <p className="text-xs text-slate-500 tabular-nums">
                  Matched {formatCurrency(activeSession.matched_amount)} · Unmatched {formatCurrency(activeSession.unmatched_amount)}
                </p>
              )}
            </div>
            <select
              value={matchFilter}
              onChange={(e) => setMatchFilter(e.target.value)}
              className="rounded-lg border border-slate-300 px-3 py-1.5 text-xs bg-white"
            >
              <option value="">All Match Types</option>
              <option value="exact">Exact</option>
              <option value="tolerance">Tolerance</option>
              <option value="reference">Reference</option>
              <option value="fuzzy">Fuzzy</option>
              <option value="partial">Partial</option>
              <option value="unmatched_bank">Unmatched Bank</option>
              <option value="unmatched_ledger">Unmatched Ledger</option>
            </select>
          </div>
          <div className="overflow-x-auto max-h-[420px] overflow-y-auto">
            <table className="w-full text-xs text-left">
              <thead className="bg-slate-50 uppercase text-slate-500 sticky top-0">
                <tr>
                  <th className="px-4 py-2.5">Type</th>
                  <th className="px-4 py-2.5 text-right">Score</th>
                  <th className="px-4 py-2.5 text-right">Diff ($)</th>
                  <th className="px-4 py-2.5">Explanation</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {matches.length === 0 && (
                  <tr>
                    <td colSpan={4} className="px-4 py-8 text-center text-slate-400">
                      No records match this filter.
                    </td>
                  </tr>
                )}
                {matches.map((m) => (
                  <tr key={m.id} className="hover:bg-slate-50/70">
                    <td className="px-4 py-2.5 whitespace-nowrap"><Badge value={m.match_type} /></td>
                    <td className="px-4 py-2.5 text-right tabular-nums font-medium">{(m.confidence_score * 100).toFixed(0)}%</td>
                    <td className="px-4 py-2.5 text-right tabular-nums">{formatCurrency(m.amount_difference)}</td>
                    <td className="px-4 py-2.5 text-slate-600">{m.explanation}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      </div>
    </motion.div>
  );
};
