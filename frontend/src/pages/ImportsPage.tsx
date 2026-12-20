import React, { useEffect, useState } from 'react';
import { motion } from 'framer-motion';
import { UploadCloud, PlusCircle, CheckCircle2 } from 'lucide-react';
import { accountsApi, formatDateTime, importsApi } from '../services/api';
import type { BankAccount, ImportBatch } from '../types';
import { Badge } from '../components/Badge';

export const ImportsPage: React.FC = () => {
  const [accounts, setAccounts] = useState<BankAccount[]>([]);
  const [batches, setBatches] = useState<ImportBatch[]>([]);
  const [selectedAccountId, setSelectedAccountId] = useState<number | ''>('');
  const [sourceType, setSourceType] = useState<'bank_statement' | 'internal_ledger'>('bank_statement');
  const [file, setFile] = useState<File | null>(null);
  const [uploading, setUploading] = useState(false);
  const [message, setMessage] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  // Quick account creation
  const [showAcctForm, setShowAcctForm] = useState(false);
  const [acctName, setAcctName] = useState('');
  const [acctNumber, setAcctNumber] = useState('');
  const [bankName, setBankName] = useState('');

  const loadAll = async () => {
    try {
      const [acctList, hist] = await Promise.all([accountsApi.list(), importsApi.history()]);
      setAccounts(acctList);
      setBatches(hist);
      if (!selectedAccountId && acctList.length > 0) {
        setSelectedAccountId(acctList[0].id);
      }
    } catch (err: any) {
      setError(err?.response?.data?.detail ?? 'Failed to load accounts or import history.');
    }
  };

  useEffect(() => {
    loadAll();
  }, []);

  const handleCreateAccount = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    try {
      const created = await accountsApi.create({
        account_name: acctName,
        account_number: acctNumber,
        bank_name: bankName,
        currency: 'USD',
        current_balance: 0,
      });
      setAccounts((prev) => [...prev, created]);
      setSelectedAccountId(created.id);
      setShowAcctForm(false);
      setAcctName('');
      setAcctNumber('');
      setBankName('');
      setMessage(`Bank account "${created.account_name}" created.`);
    } catch (err: any) {
      setError(err?.response?.data?.detail ?? 'Failed to create bank account.');
    }
  };

  const handleUpload = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!file || !selectedAccountId) {
      setError('Please select a bank account and a CSV/Excel file.');
      return;
    }
    setUploading(true);
    setError(null);
    setMessage(null);
    try {
      const batch = await importsApi.upload(file, sourceType, Number(selectedAccountId));
      setMessage(
        `Imported ${batch.file_name}: ${batch.valid_rows} valid, ${batch.duplicate_rows} duplicates, ${batch.invalid_rows} invalid.`
      );
      setFile(null);
      await loadAll();
    } catch (err: any) {
      setError(err?.response?.data?.detail ?? 'File upload failed.');
    } finally {
      setUploading(false);
    }
  };

  return (
    <motion.div initial={{ opacity: 0 }} animate={{ opacity: 1 }} className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-semibold text-slate-900 tracking-tight">Data Imports</h1>
          <p className="text-sm text-slate-500 mt-0.5">
            Upload CSV or Excel bank statements and internal ledger exports with automated validation.
          </p>
        </div>
        <button
          onClick={() => setShowAcctForm((v) => !v)}
          className="inline-flex items-center gap-2 rounded-lg bg-navy-900 hover:bg-navy-800 text-white px-3.5 py-2 text-xs font-medium transition-colors"
        >
          <PlusCircle className="h-3.5 w-3.5" />
          New Bank Account
        </button>
      </div>

      {error && <div className="rounded-lg bg-rose-50 border border-rose-200 text-rose-700 px-4 py-3 text-sm">{error}</div>}
      {message && (
        <div className="rounded-lg bg-emerald-50 border border-emerald-200 text-emerald-800 px-4 py-3 text-sm flex items-center gap-2">
          <CheckCircle2 className="h-4 w-4 shrink-0" />
          <span>{message}</span>
        </div>
      )}

      {showAcctForm && (
        <form onSubmit={handleCreateAccount} className="bg-white rounded-xl border border-slate-200 p-5 shadow-sm grid grid-cols-1 md:grid-cols-4 gap-4 items-end">
          <div>
            <label className="block text-xs font-medium text-slate-700 mb-1">Account Name</label>
            <input required value={acctName} onChange={(e) => setAcctName(e.target.value)} placeholder="Operating Account" className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm" />
          </div>
          <div>
            <label className="block text-xs font-medium text-slate-700 mb-1">Account Number</label>
            <input required value={acctNumber} onChange={(e) => setAcctNumber(e.target.value)} placeholder="ACCT-2026-001" className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm" />
          </div>
          <div>
            <label className="block text-xs font-medium text-slate-700 mb-1">Bank Name</label>
            <input required value={bankName} onChange={(e) => setBankName(e.target.value)} placeholder="First Enterprise Bank" className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm" />
          </div>
          <button type="submit" className="rounded-lg bg-brand-teal hover:bg-teal-800 text-white py-2 px-4 text-sm font-medium">
            Create Account
          </button>
        </form>
      )}

      {/* Upload card */}
      <form onSubmit={handleUpload} className="bg-white rounded-xl border border-slate-200 p-6 shadow-sm space-y-4">
        <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
          <div>
            <label className="block text-xs font-medium text-slate-700 mb-1">Bank Account</label>
            <select
              required
              value={selectedAccountId}
              onChange={(e) => setSelectedAccountId(Number(e.target.value))}
              className="w-full rounded-lg border border-slate-300 px-3 py-2.5 text-sm bg-white"
            >
              {accounts.length === 0 && <option value="">No accounts yet — create one first</option>}
              {accounts.map((a) => (
                <option key={a.id} value={a.id}>
                  {a.account_name} ({a.account_number}) — {a.bank_name}
                </option>
              ))}
            </select>
          </div>
          <div>
            <label className="block text-xs font-medium text-slate-700 mb-1">Dataset Type</label>
            <select
              value={sourceType}
              onChange={(e) => setSourceType(e.target.value as 'bank_statement' | 'internal_ledger')}
              className="w-full rounded-lg border border-slate-300 px-3 py-2.5 text-sm bg-white"
            >
              <option value="bank_statement">Bank Statement (CSV / Excel)</option>
              <option value="internal_ledger">Internal Ledger (CSV / Excel)</option>
            </select>
          </div>
        </div>

        <label className="block border-2 border-dashed border-slate-300 hover:border-brand-teal rounded-xl p-8 text-center cursor-pointer transition-colors bg-slate-50/60">
          <UploadCloud className="h-8 w-8 mx-auto text-brand-teal" />
          <p className="mt-2 text-sm font-medium text-slate-700">
            {file ? file.name : 'Click to select a .csv, .xlsx, or .xls file'}
          </p>
          <p className="text-xs text-slate-500 mt-1">Max 25 MB · Automatic column normalization & deduplication</p>
          <input
            type="file"
            accept=".csv,.xlsx,.xls"
            className="hidden"
            onChange={(e) => setFile(e.target.files?.[0] ?? null)}
          />
        </label>

        <div className="flex justify-end">
          <button
            type="submit"
            disabled={uploading || !file || !selectedAccountId}
            className="rounded-lg bg-brand-teal hover:bg-teal-800 text-white px-5 py-2.5 text-sm font-medium disabled:opacity-50 transition-colors"
          >
            {uploading ? 'Validating & Importing...' : 'Upload & Process'}
          </button>
        </div>
      </form>

      {/* Import history table */}
      <div className="bg-white rounded-xl border border-slate-200 shadow-sm overflow-hidden">
        <div className="px-5 py-4 border-b border-slate-200">
          <h2 className="text-sm font-semibold text-slate-900">Import History</h2>
        </div>
        <div className="overflow-x-auto">
          <table className="w-full text-sm text-left">
            <thead className="bg-slate-50 text-xs uppercase text-slate-500">
              <tr>
                <th className="px-5 py-3">Batch</th>
                <th className="px-5 py-3">File</th>
                <th className="px-5 py-3">Source</th>
                <th className="px-5 py-3">Status</th>
                <th className="px-5 py-3 text-right">Valid</th>
                <th className="px-5 py-3 text-right">Duplicates</th>
                <th className="px-5 py-3 text-right">Invalid</th>
                <th className="px-5 py-3">Uploaded</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {batches.length === 0 && (
                <tr>
                  <td colSpan={8} className="px-5 py-8 text-center text-slate-400">
                    No import batches recorded yet.
                  </td>
                </tr>
              )}
              {batches.map((b) => (
                <tr key={b.id} className="hover:bg-slate-50/70">
                  <td className="px-5 py-3 font-mono text-xs text-slate-700">{b.batch_code}</td>
                  <td className="px-5 py-3 font-medium text-slate-900">{b.file_name}</td>
                  <td className="px-5 py-3 text-slate-600 capitalize">{b.source_type.replace('_', ' ')}</td>
                  <td className="px-5 py-3"><Badge value={b.status} /></td>
                  <td className="px-5 py-3 text-right tabular-nums text-emerald-700 font-medium">{b.valid_rows}</td>
                  <td className="px-5 py-3 text-right tabular-nums text-amber-700">{b.duplicate_rows}</td>
                  <td className="px-5 py-3 text-right tabular-nums text-rose-700">{b.invalid_rows}</td>
                  <td className="px-5 py-3 text-xs text-slate-500">{formatDateTime(b.created_at)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </motion.div>
  );
};
