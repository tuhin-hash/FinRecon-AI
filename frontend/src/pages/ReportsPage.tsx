import React, { useEffect, useState } from 'react';
import { motion } from 'framer-motion';
import { Download, FileSpreadsheet, FileText } from 'lucide-react';
import { formatDateTime, reconApi, reportsApi } from '../services/api';
import type { GeneratedReport, ReconciliationSession } from '../types';

export const ReportsPage: React.FC = () => {
  const [reports, setReports] = useState<GeneratedReport[]>([]);
  const [sessions, setSessions] = useState<ReconciliationSession[]>([]);
  const [title, setTitle] = useState('FinRecon AI Monthly Reconciliation Summary');
  const [format, setFormat] = useState<'excel' | 'pdf'>('excel');
  const [sessionId, setSessionId] = useState<number | ''>('');
  const [generating, setGenerating] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const loadData = async () => {
    try {
      const [rptList, sessList] = await Promise.all([reportsApi.list(), reconApi.sessions()]);
      setReports(rptList);
      setSessions(sessList);
      if (sessList.length > 0 && !sessionId) {
        setSessionId(sessList[0].id);
      }
    } catch (err: any) {
      setError(err?.response?.data?.detail ?? 'Failed to load reports.');
    }
  };

  useEffect(() => {
    loadData();
  }, []);

  const handleGenerate = async (e: React.FormEvent) => {
    e.preventDefault();
    setGenerating(true);
    setError(null);
    try {
      const created = await reportsApi.generate({
        title,
        report_format: format,
        session_id: sessionId ? Number(sessionId) : null,
      });
      setReports((prev) => [created, ...prev]);
    } catch (err: any) {
      setError(err?.response?.data?.detail ?? 'Report generation failed.');
    } finally {
      setGenerating(false);
    }
  };

  return (
    <motion.div initial={{ opacity: 0 }} animate={{ opacity: 1 }} className="space-y-6">
      <div>
        <h1 className="text-2xl font-semibold text-slate-900 tracking-tight">Reports Center</h1>
        <p className="text-sm text-slate-500 mt-0.5">
          Generate and download audit-ready Excel workbooks and PDF financial summaries.
        </p>
      </div>

      {error && <div className="rounded-lg bg-rose-50 border border-rose-200 text-rose-700 px-4 py-3 text-sm">{error}</div>}

      <form onSubmit={handleGenerate} className="bg-white rounded-xl border border-slate-200 p-5 shadow-sm grid grid-cols-1 md:grid-cols-4 gap-4 items-end">
        <div className="md:col-span-2">
          <label className="block text-xs font-medium text-slate-700 mb-1">Report Title</label>
          <input
            required
            value={title}
            onChange={(e) => setTitle(e.target.value)}
            className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
          />
        </div>
        <div>
          <label className="block text-xs font-medium text-slate-700 mb-1">Format</label>
          <select
            value={format}
            onChange={(e) => setFormat(e.target.value as 'excel' | 'pdf')}
            className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm bg-white"
          >
            <option value="excel">Excel (.xlsx)</option>
            <option value="pdf">PDF Summary (.pdf)</option>
          </select>
        </div>
        <div>
          <label className="block text-xs font-medium text-slate-700 mb-1">Session (Optional)</label>
          <select
            value={sessionId}
            onChange={(e) => setSessionId(e.target.value ? Number(e.target.value) : '')}
            className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm bg-white"
          >
            <option value="">All Data</option>
            {sessions.map((s) => (
              <option key={s.id} value={s.id}>{s.session_code} ({s.match_rate}%)</option>
            ))}
          </select>
        </div>
        <div className="md:col-span-4 flex justify-end">
          <button
            type="submit"
            disabled={generating}
            className="rounded-lg bg-navy-900 hover:bg-navy-800 text-white px-5 py-2.5 text-sm font-medium disabled:opacity-60"
          >
            {generating ? 'Generating...' : 'Generate Report'}
          </button>
        </div>
      </form>

      <div className="bg-white rounded-xl border border-slate-200 shadow-sm overflow-hidden">
        <div className="px-5 py-4 border-b border-slate-200">
          <h2 className="text-sm font-semibold text-slate-900">Generated Report History</h2>
        </div>
        <div className="overflow-x-auto">
          <table className="w-full text-sm text-left">
            <thead className="bg-slate-50 text-xs uppercase text-slate-500">
              <tr>
                <th className="px-5 py-3">Code</th>
                <th className="px-5 py-3">Title</th>
                <th className="px-5 py-3">Format</th>
                <th className="px-5 py-3 text-right">Size</th>
                <th className="px-5 py-3">Created</th>
                <th className="px-5 py-3 text-right">Action</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {reports.length === 0 && (
                <tr>
                  <td colSpan={6} className="px-5 py-8 text-center text-slate-400">
                    No reports generated yet.
                  </td>
                </tr>
              )}
              {reports.map((r) => (
                <tr key={r.id} className="hover:bg-slate-50/70">
                  <td className="px-5 py-3 font-mono text-xs text-slate-700">{r.report_code}</td>
                  <td className="px-5 py-3 font-medium text-slate-900">{r.title}</td>
                  <td className="px-5 py-3">
                    <span className="inline-flex items-center gap-1.5 text-xs font-medium text-slate-700 uppercase">
                      {r.report_format === 'excel' ? (
                        <FileSpreadsheet className="h-4 w-4 text-emerald-600" />
                      ) : (
                        <FileText className="h-4 w-4 text-rose-600" />
                      )}
                      {r.report_format}
                    </span>
                  </td>
                  <td className="px-5 py-3 text-right tabular-nums text-xs text-slate-600">
                    {(r.file_size_bytes / 1024).toFixed(1)} KB
                  </td>
                  <td className="px-5 py-3 text-xs text-slate-500">{formatDateTime(r.created_at)}</td>
                  <td className="px-5 py-3 text-right">
                    <button
                      onClick={() => reportsApi.download(r)}
                      className="inline-flex items-center gap-1.5 rounded-lg border border-slate-300 px-3 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-50"
                    >
                      <Download className="h-3.5 w-3.5" />
                      Download
                    </button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </motion.div>
  );
};
