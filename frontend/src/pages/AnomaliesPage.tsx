import React, { useEffect, useState } from 'react';
import { motion } from 'framer-motion';
import { ShieldAlert, Sparkles } from 'lucide-react';
import { anomaliesApi, formatDateTime } from '../services/api';
import type { AnomalyRecord } from '../types';
import { Badge } from '../components/Badge';

export const AnomaliesPage: React.FC = () => {
  const [records, setRecords] = useState<AnomalyRecord[]>([]);
  const [severityFilter, setSeverityFilter] = useState('');
  const [contamination, setContamination] = useState(0.05);
  const [running, setRunning] = useState(false);
  const [notice, setNotice] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  const loadRecords = async (sev = severityFilter) => {
    try {
      const data = await anomaliesApi.list(sev ? { severity: sev } : undefined);
      setRecords(data);
    } catch (err: any) {
      setError(err?.response?.data?.detail ?? 'Failed to load anomalies.');
    }
  };

  useEffect(() => {
    loadRecords(severityFilter);
  }, [severityFilter]);

  const handleDetect = async () => {
    setRunning(true);
    setError(null);
    setNotice(null);
    try {
      const res = await anomaliesApi.detect({ contamination, clear_existing: true });
      setNotice(
        `Scanned ${res.scanned} transactions: flagged ${res.flagged_records} anomaly signals across ${res.flagged_transactions} transactions.`
      );
      await loadRecords(severityFilter);
    } catch (err: any) {
      setError(err?.response?.data?.detail ?? 'Anomaly detection failed.');
    } finally {
      setRunning(false);
    }
  };

  const handleStatusChange = async (id: number, status: string) => {
    try {
      const updated = await anomaliesApi.update(id, status, `Status updated to ${status}`);
      setRecords((prev) => prev.map((r) => (r.id === id ? updated : r)));
    } catch (err: any) {
      setError(err?.response?.data?.detail ?? 'Failed to update review status.');
    }
  };

  return (
    <motion.div initial={{ opacity: 0 }} animate={{ opacity: 1 }} className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-semibold text-slate-900 tracking-tight">Anomaly Investigation</h1>
          <p className="text-sm text-slate-500 mt-0.5">
            Isolation Forest + rule-based outlier detection. Flagged items warrant review and are not confirmed fraud.
          </p>
        </div>
        <div className="flex items-center gap-3">
          <label className="text-xs text-slate-600 flex items-center gap-2">
            Contamination
            <input
              type="number"
              min="0.01"
              max="0.25"
              step="0.01"
              value={contamination}
              onChange={(e) => setContamination(Number(e.target.value))}
              className="w-20 rounded-lg border border-slate-300 px-2.5 py-1.5 text-xs tabular-nums"
            />
          </label>
          <button
            onClick={handleDetect}
            disabled={running}
            className="inline-flex items-center gap-2 rounded-lg bg-brand-orange hover:bg-orange-800 text-white px-4 py-2 text-xs font-medium disabled:opacity-60 transition-colors"
          >
            <Sparkles className="h-3.5 w-3.5" />
            {running ? 'Scanning...' : 'Run ML Detection'}
          </button>
        </div>
      </div>

      {error && <div className="rounded-lg bg-rose-50 border border-rose-200 text-rose-700 px-4 py-3 text-sm">{error}</div>}
      {notice && <div className="rounded-lg bg-amber-50 border border-amber-200 text-amber-800 px-4 py-3 text-sm">{notice}</div>}

      <div className="bg-white rounded-xl border border-slate-200 shadow-sm overflow-hidden">
        <div className="px-5 py-3 border-b border-slate-200 flex items-center justify-between">
          <div className="flex items-center gap-2 text-sm font-semibold text-slate-900">
            <ShieldAlert className="h-4 w-4 text-brand-orange" />
            <span>Flagged Records ({records.length})</span>
          </div>
          <select
            value={severityFilter}
            onChange={(e) => setSeverityFilter(e.target.value)}
            className="rounded-lg border border-slate-300 px-3 py-1.5 text-xs bg-white"
          >
            <option value="">All Severities</option>
            <option value="critical">Critical</option>
            <option value="high">High</option>
            <option value="medium">Medium</option>
            <option value="low">Low</option>
          </select>
        </div>
        <div className="overflow-x-auto">
          <table className="w-full text-xs text-left">
            <thead className="bg-slate-50 uppercase text-slate-500">
              <tr>
                <th className="px-4 py-3">TX ID</th>
                <th className="px-4 py-3">Severity</th>
                <th className="px-4 py-3">Reason</th>
                <th className="px-4 py-3 text-right">Score</th>
                <th className="px-4 py-3">Explanation</th>
                <th className="px-4 py-3">Review Status</th>
                <th className="px-4 py-3">Detected</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {records.length === 0 && (
                <tr>
                  <td colSpan={7} className="px-4 py-8 text-center text-slate-400">
                    No anomalies flagged yet. Import transactions and run ML detection.
                  </td>
                </tr>
              )}
              {records.map((r) => (
                <tr key={r.id} className="hover:bg-slate-50/70 align-top">
                  <td className="px-4 py-3 font-mono text-slate-700">#{r.transaction_id}</td>
                  <td className="px-4 py-3"><Badge value={r.severity} /></td>
                  <td className="px-4 py-3 font-medium text-slate-800 whitespace-nowrap">{r.reason_code}</td>
                  <td className="px-4 py-3 text-right tabular-nums font-semibold">{r.anomaly_score.toFixed(2)}</td>
                  <td className="px-3 py-3 text-slate-600 min-w-[260px] max-w-md">{r.explanation}</td>
                  <td className="px-4 py-3">
                    <select
                      value={r.review_status}
                      onChange={(e) => handleStatusChange(r.id, e.target.value)}
                      className="rounded border border-slate-300 px-2 py-1 text-xs bg-white"
                    >
                      <option value="open">Open</option>
                      <option value="under_review">Under Review</option>
                      <option value="resolved">Resolved</option>
                      <option value="dismissed">Dismissed</option>
                    </select>
                  </td>
                  <td className="px-4 py-3 text-slate-500 whitespace-nowrap">{formatDateTime(r.detected_at)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </motion.div>
  );
};
