import React, { useEffect, useState } from 'react';
import { motion } from 'framer-motion';
import {
  AreaChart,
  Area,
  BarChart,
  Bar,
  XAxis,
  YAxis,
  Tooltip,
  ResponsiveContainer,
  CartesianGrid,
  Cell,
  PieChart,
  Pie,
} from 'recharts';
import {
  TrendingUp,
  CheckCircle2,
  AlertTriangle,
  Scale,
  RefreshCw,
} from 'lucide-react';
import { analyticsApi, formatCurrency } from '../services/api';
import type { AnalyticsSummary, CategoryBreakdown, TrendPoint } from '../types';

const SEVERITY_COLORS: Record<string, string> = {
  critical: '#be123c',
  high: '#c2410c',
  medium: '#d97706',
  low: '#64748b',
};

export const OverviewPage: React.FC = () => {
  const [summary, setSummary] = useState<AnalyticsSummary | null>(null);
  const [trends, setTrends] = useState<TrendPoint[]>([]);
  const [categories, setCategories] = useState<CategoryBreakdown[]>([]);
  const [granularity, setGranularity] = useState<'daily' | 'monthly'>('monthly');
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const loadData = async (gran = granularity) => {
    setLoading(true);
    setError(null);
    try {
      const [sumRes, trendRes, catRes] = await Promise.all([
        analyticsApi.summary(),
        analyticsApi.trends(gran),
        analyticsApi.categories(),
      ]);
      setSummary(sumRes);
      setTrends(trendRes);
      setCategories(catRes.slice(0, 8));
    } catch (err: any) {
      setError(err?.response?.data?.detail ?? 'Failed to load live analytics from API.');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadData(granularity);
  }, [granularity]);

  const severityData = summary
    ? Object.entries(summary.anomaly_severity_distribution)
        .filter(([, count]) => count > 0)
        .map(([name, value]) => ({ name, value }))
    : [];

  return (
    <motion.div initial={{ opacity: 0 }} animate={{ opacity: 1 }} className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-semibold text-slate-900 tracking-tight">Executive Overview</h1>
          <p className="text-sm text-slate-500 mt-0.5">
            Real-time financial reconciliation metrics computed directly from database records.
          </p>
        </div>
        <button
          onClick={() => loadData(granularity)}
          className="inline-flex items-center gap-2 rounded-lg border border-slate-300 bg-white px-3.5 py-2 text-xs font-medium text-slate-700 hover:bg-slate-50 transition-colors"
        >
          <RefreshCw className={`h-3.5 w-3.5 ${loading ? 'animate-spin' : ''}`} />
          Refresh
        </button>
      </div>

      {error && (
        <div className="rounded-lg bg-rose-50 border border-rose-200 text-rose-700 px-4 py-3 text-sm">{error}</div>
      )}

      {/* KPI cards */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
        {[
          {
            label: 'Total Transaction Volume',
            value: summary ? formatCurrency(summary.total_transaction_volume) : '—',
            sub: summary ? `${summary.total_bank_transactions} bank tx · ${summary.total_ledger_entries} ledger` : '',
            icon: TrendingUp,
            accent: 'text-navy-900 bg-slate-100',
          },
          {
            label: 'Reconciliation Success Rate',
            value: summary ? `${summary.reconciliation_success_rate.toFixed(2)}%` : '—',
            sub: summary ? `${summary.matched_count} matched · ${summary.unmatched_count} unmatched` : '',
            icon: CheckCircle2,
            accent: 'text-emerald-700 bg-emerald-50',
          },
          {
            label: 'Outstanding Unmatched',
            value: summary ? formatCurrency(summary.unmatched_amount) : '—',
            sub: summary ? `Matched: ${formatCurrency(summary.matched_amount)}` : '',
            icon: Scale,
            accent: 'text-teal-700 bg-teal-50',
          },
          {
            label: 'Flagged Anomalies',
            value: summary ? String(summary.total_anomalies) : '—',
            sub: summary ? `${summary.flagged_transactions} transactions flagged for review` : '',
            icon: AlertTriangle,
            accent: 'text-orange-700 bg-orange-50',
          },
        ].map((card) => {
          const Icon = card.icon;
          return (
            <div key={card.label} className="bg-white rounded-xl border border-slate-200 p-5 shadow-sm min-w-0">
              <div className="flex items-start justify-between gap-2">
                <p className="text-xs font-medium text-slate-500 uppercase tracking-wider leading-snug">{card.label}</p>
                <div className={`h-8 w-8 rounded-lg flex items-center justify-center shrink-0 ${card.accent}`}>
                  <Icon className="h-4 w-4" />
                </div>
              </div>
              <p className="text-xl xl:text-2xl font-semibold text-slate-900 mt-3 tabular-nums truncate" title={card.value}>{card.value}</p>
              <p className="text-xs text-slate-500 mt-1 tabular-nums truncate">{card.sub}</p>
            </div>
          );
        })}
      </div>

      {/* Charts row */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        <div className="lg:col-span-2 bg-white rounded-xl border border-slate-200 p-5 shadow-sm">
          <div className="flex items-center justify-between mb-4">
            <div>
              <h2 className="text-sm font-semibold text-slate-900">Cash Flow & Volume Trends</h2>
              <p className="text-xs text-slate-500">Credits vs. debits aggregated by period</p>
            </div>
            <div className="inline-flex rounded-lg border border-slate-200 p-0.5 bg-slate-50">
              {(['daily', 'monthly'] as const).map((g) => (
                <button
                  key={g}
                  onClick={() => setGranularity(g)}
                  className={`px-3 py-1 rounded-md text-xs font-medium capitalize transition-colors ${
                    granularity === g ? 'bg-white text-slate-900 shadow-sm' : 'text-slate-500 hover:text-slate-700'
                  }`}
                >
                  {g}
                </button>
              ))}
            </div>
          </div>
          {trends.length === 0 ? (
            <div className="h-64 flex items-center justify-center text-sm text-slate-400">
              No transaction data yet. Import a CSV or Excel statement to populate charts.
            </div>
          ) : (
            <div className="h-64">
              <ResponsiveContainer width="100%" height="100%">
                <AreaChart data={trends}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                  <XAxis dataKey="period" tick={{ fontSize: 11, fill: '#64748b' }} />
                  <YAxis tick={{ fontSize: 11, fill: '#64748b' }} tickFormatter={(v) => `$${(v / 1000).toFixed(0)}k`} />
                  <Tooltip formatter={(v: number) => formatCurrency(v)} />
                  <Area type="monotone" dataKey="credits" stroke="#0f766e" fill="#99f6e4" fillOpacity={0.35} name="Credits" />
                  <Area type="monotone" dataKey="debits" stroke="#0f172a" fill="#cbd5e1" fillOpacity={0.35} name="Debits" />
                </AreaChart>
              </ResponsiveContainer>
            </div>
          )}
        </div>

        <div className="bg-white rounded-xl border border-slate-200 p-5 shadow-sm">
          <h2 className="text-sm font-semibold text-slate-900">Anomaly Severity</h2>
          <p className="text-xs text-slate-500 mb-4">Distribution of flagged outliers</p>
          {severityData.length === 0 ? (
            <div className="h-64 flex items-center justify-center text-sm text-slate-400 text-center px-4">
              No anomaly records yet. Run detection from the Anomalies view.
            </div>
          ) : (
            <>
              <div className="h-48">
                <ResponsiveContainer width="100%" height="100%">
                  <PieChart>
                    <Pie data={severityData} dataKey="value" nameKey="name" innerRadius={48} outerRadius={72} paddingAngle={3}>
                      {severityData.map((entry) => (
                        <Cell key={entry.name} fill={SEVERITY_COLORS[entry.name] ?? '#64748b'} />
                      ))}
                    </Pie>
                    <Tooltip />
                  </PieChart>
                </ResponsiveContainer>
              </div>
              <div className="grid grid-cols-2 gap-2 mt-2">
                {severityData.map((entry) => (
                  <div key={entry.name} className="flex items-center justify-between text-xs px-2 py-1 rounded bg-slate-50">
                    <span className="flex items-center gap-1.5 capitalize text-slate-600">
                      <span className="h-2.5 w-2.5 rounded-full" style={{ background: SEVERITY_COLORS[entry.name] }} />
                      {entry.name}
                    </span>
                    <span className="font-semibold text-slate-900 tabular-nums">{entry.value}</span>
                  </div>
                ))}
              </div>
            </>
          )}
        </div>
      </div>

      {/* Category breakdown */}
      <div className="bg-white rounded-xl border border-slate-200 p-5 shadow-sm">
        <h2 className="text-sm font-semibold text-slate-900">Volume by Category</h2>
        <p className="text-xs text-slate-500 mb-4">Top transaction categories across bank accounts</p>
        {categories.length === 0 ? (
          <div className="h-48 flex items-center justify-center text-sm text-slate-400">
            No categorized transactions available.
          </div>
        ) : (
          <div className="h-64">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={categories} layout="vertical" margin={{ left: 20 }}>
                <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" horizontal={false} />
                <XAxis type="number" tick={{ fontSize: 11, fill: '#64748b' }} tickFormatter={(v) => `$${(v / 1000).toFixed(0)}k`} />
                <YAxis type="category" dataKey="category" width={130} tick={{ fontSize: 11, fill: '#334155' }} />
                <Tooltip formatter={(v: number) => formatCurrency(v)} />
                <Bar dataKey="total_amount" fill="#0f766e" radius={[0, 4, 4, 0]} name="Total Amount" />
              </BarChart>
            </ResponsiveContainer>
          </div>
        )}
      </div>
    </motion.div>
  );
};
