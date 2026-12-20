import React from 'react';

const styles: Record<string, string> = {
  matched: 'bg-emerald-50 text-emerald-700 ring-emerald-600/20',
  exact: 'bg-emerald-50 text-emerald-700 ring-emerald-600/20',
  completed: 'bg-emerald-50 text-emerald-700 ring-emerald-600/20',
  resolved: 'bg-emerald-50 text-emerald-700 ring-emerald-600/20',
  tolerance: 'bg-teal-50 text-teal-700 ring-teal-600/20',
  reference: 'bg-sky-50 text-sky-700 ring-sky-600/20',
  fuzzy: 'bg-indigo-50 text-indigo-700 ring-indigo-600/20',
  partial: 'bg-amber-50 text-amber-700 ring-amber-600/20',
  partially_matched: 'bg-amber-50 text-amber-700 ring-amber-600/20',
  medium: 'bg-amber-50 text-amber-700 ring-amber-600/20',
  under_review: 'bg-sky-50 text-sky-700 ring-sky-600/20',
  open: 'bg-slate-100 text-slate-700 ring-slate-500/20',
  dismissed: 'bg-slate-100 text-slate-500 ring-slate-400/20',
  low: 'bg-slate-100 text-slate-700 ring-slate-500/20',
  unmatched: 'bg-orange-50 text-orange-700 ring-orange-600/20',
  unmatched_bank: 'bg-orange-50 text-orange-700 ring-orange-600/20',
  unmatched_ledger: 'bg-orange-50 text-orange-700 ring-orange-600/20',
  high: 'bg-orange-50 text-orange-700 ring-orange-600/20',
  critical: 'bg-rose-50 text-rose-700 ring-rose-600/20',
  failed: 'bg-rose-50 text-rose-700 ring-rose-600/20',
  admin: 'bg-slate-900 text-white ring-slate-900/20',
  analyst: 'bg-teal-50 text-teal-700 ring-teal-600/20',
  auditor: 'bg-amber-50 text-amber-700 ring-amber-600/20',
  viewer: 'bg-slate-100 text-slate-700 ring-slate-500/20',
};

export const Badge: React.FC<{ value: string }> = ({ value }) => {
  const key = value.toLowerCase();
  const cls = styles[key] ?? 'bg-slate-100 text-slate-700 ring-slate-500/20';
  return (
    <span className={`inline-flex items-center rounded-md px-2 py-0.5 text-xs font-medium ring-1 ring-inset capitalize ${cls}`}>
      {value.replace(/_/g, ' ')}
    </span>
  );
};
