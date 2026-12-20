import axios from 'axios';
import type {
  AnalyticsSummary,
  AnomalyRecord,
  AssistantResponse,
  AuditLog,
  BankAccount,
  CategoryBreakdown,
  GeneratedReport,
  ImportBatch,
  ReconciliationMatch,
  ReconciliationSession,
  TokenResponse,
  TrendPoint,
  User,
  UserRole,
} from '../types';

export const TOKEN_KEY = 'finrecon_access_token';
export const USER_KEY = 'finrecon_user';

export const api = axios.create({
  baseURL: '/api/v1',
  timeout: 60000,
});

api.interceptors.request.use((config) => {
  const token = localStorage.getItem(TOKEN_KEY);
  if (token) {
    config.headers.Authorization = `Bearer ${token}`;
  }
  return config;
});

export function formatCurrency(value: number, currency = 'USD'): string {
  return new Intl.NumberFormat('en-US', {
    style: 'currency',
    currency,
    maximumFractionDigits: 2,
  }).format(value ?? 0);
}

export function formatDateTime(value: string | null | undefined): string {
  if (!value) return '—';
  return new Date(value).toLocaleString('en-US', {
    month: 'short',
    day: 'numeric',
    year: 'numeric',
    hour: '2-digit',
    minute: '2-digit',
  });
}

export const authApi = {
  async login(email: string, password: string): Promise<TokenResponse> {
    const { data } = await api.post<TokenResponse>('/auth/login', { email, password });
    return data;
  },
  async register(email: string, full_name: string, password: string, role: UserRole): Promise<User> {
    const { data } = await api.post<User>('/auth/register', { email, full_name, password, role });
    return data;
  },
  async me(): Promise<User> {
    const { data } = await api.get<User>('/auth/me');
    return data;
  },
};

export const accountsApi = {
  async list(): Promise<BankAccount[]> {
    const { data } = await api.get<BankAccount[]>('/accounts');
    return data;
  },
  async create(payload: {
    account_name: string;
    account_number: string;
    bank_name: string;
    currency: string;
    current_balance: number;
  }): Promise<BankAccount> {
    const { data } = await api.post<BankAccount>('/accounts', payload);
    return data;
  },
};

export const importsApi = {
  async upload(file: File, sourceType: 'bank_statement' | 'internal_ledger', bankAccountId: number): Promise<ImportBatch> {
    const form = new FormData();
    form.append('file', file);
    form.append('source_type', sourceType);
    form.append('bank_account_id', String(bankAccountId));
    const { data } = await api.post<ImportBatch>('/imports/upload', form);
    return data;
  },
  async history(): Promise<ImportBatch[]> {
    const { data } = await api.get<ImportBatch[]>('/imports/history');
    return data;
  },
};

export const reconApi = {
  async run(payload: {
    bank_account_id?: number | null;
    amount_tolerance: number;
    date_tolerance_days: number;
    fuzzy_threshold: number;
  }): Promise<ReconciliationSession> {
    const { data } = await api.post<ReconciliationSession>('/reconciliation/run', payload);
    return data;
  },
  async sessions(): Promise<ReconciliationSession[]> {
    const { data } = await api.get<ReconciliationSession[]>('/reconciliation/sessions');
    return data;
  },
  async matches(sessionId: number, matchType?: string): Promise<ReconciliationMatch[]> {
    const params = matchType ? { match_type: matchType, limit: 500 } : { limit: 500 };
    const { data } = await api.get<ReconciliationMatch[]>(`/reconciliation/sessions/${sessionId}/matches`, { params });
    return data;
  },
};

export const anomaliesApi = {
  async detect(payload: { contamination: number; clear_existing: boolean }): Promise<{
    scanned: number;
    flagged_records: number;
    flagged_transactions: number;
  }> {
    const { data } = await api.post('/anomalies/detect', payload);
    return data;
  },
  async list(params?: { severity?: string; review_status?: string }): Promise<AnomalyRecord[]> {
    const { data } = await api.get<AnomalyRecord[]>('/anomalies', { params });
    return data;
  },
  async update(id: number, review_status: string, reviewer_notes: string): Promise<AnomalyRecord> {
    const { data } = await api.patch<AnomalyRecord>(`/anomalies/${id}`, { review_status, reviewer_notes });
    return data;
  },
};

export const analyticsApi = {
  async summary(): Promise<AnalyticsSummary> {
    const { data } = await api.get<AnalyticsSummary>('/analytics/summary');
    return data;
  },
  async trends(granularity: 'daily' | 'monthly'): Promise<TrendPoint[]> {
    const { data } = await api.get<TrendPoint[]>('/analytics/trends', { params: { granularity } });
    return data;
  },
  async categories(): Promise<CategoryBreakdown[]> {
    const { data } = await api.get<CategoryBreakdown[]>('/analytics/categories');
    return data;
  },
};

export const reportsApi = {
  async generate(payload: { title: string; report_format: 'excel' | 'pdf'; session_id?: number | null }): Promise<GeneratedReport> {
    const { data } = await api.post<GeneratedReport>('/reports/generate', payload);
    return data;
  },
  async list(): Promise<GeneratedReport[]> {
    const { data } = await api.get<GeneratedReport[]>('/reports');
    return data;
  },
  async download(report: GeneratedReport): Promise<void> {
    const res = await api.get(`/reports/${report.id}/download`, { responseType: 'blob' });
    const url = window.URL.createObjectURL(res.data);
    const a = document.createElement('a');
    a.href = url;
    a.download = report.file_name;
    document.body.appendChild(a);
    a.click();
    a.remove();
    window.URL.revokeObjectURL(url);
  },
};

export const assistantApi = {
  async query(question: string, use_ollama = true): Promise<AssistantResponse> {
    const { data } = await api.post<AssistantResponse>('/assistant/query', { question, use_ollama });
    return data;
  },
};

export const auditApi = {
  async logs(): Promise<AuditLog[]> {
    const { data } = await api.get<AuditLog[]>('/audit/logs');
    return data;
  },
};
