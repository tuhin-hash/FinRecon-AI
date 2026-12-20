export type UserRole = 'admin' | 'analyst' | 'auditor' | 'viewer';

export interface User {
  id: number;
  email: string;
  full_name: string;
  role: UserRole;
  is_active: boolean;
  created_at: string;
}

export interface TokenResponse {
  access_token: string;
  token_type: string;
  expires_in_minutes: number;
  user: User;
}

export interface BankAccount {
  id: number;
  account_name: string;
  account_number: string;
  bank_name: string;
  currency: string;
  current_balance: number;
  is_active: boolean;
  created_at: string;
}

export interface ImportBatch {
  id: number;
  batch_code: string;
  source_type: 'bank_statement' | 'internal_ledger';
  bank_account_id: number | null;
  file_name: string;
  file_hash: string;
  status: 'pending' | 'completed' | 'partial' | 'failed';
  total_rows: number;
  valid_rows: number;
  duplicate_rows: number;
  invalid_rows: number;
  error_summary: Array<{ row: number; error: string }> | null;
  created_at: string;
}

export interface ReconciliationSession {
  id: number;
  session_code: string;
  bank_account_id: number | null;
  period_start: string | null;
  period_end: string | null;
  amount_tolerance: number;
  date_tolerance_days: number;
  fuzzy_threshold: number;
  status: string;
  total_bank_tx: number;
  total_ledger_entries: number;
  matched_count: number;
  partial_count: number;
  unmatched_bank_count: number;
  unmatched_ledger_count: number;
  matched_amount: number;
  unmatched_amount: number;
  match_rate: number;
  summary_notes: string | null;
  started_at: string;
  completed_at: string | null;
}

export interface ReconciliationMatch {
  id: number;
  session_id: number;
  bank_transaction_id: number | null;
  ledger_entry_id: number | null;
  match_type: string;
  confidence_score: number;
  amount_difference: number;
  date_difference_days: number | null;
  explanation: string;
  created_at: string;
}

export interface AnomalyRecord {
  id: number;
  transaction_id: number;
  detector_type: string;
  anomaly_score: number;
  severity: 'low' | 'medium' | 'high' | 'critical';
  reason_code: string;
  explanation: string;
  feature_snapshot: Record<string, unknown> | null;
  review_status: 'open' | 'under_review' | 'resolved' | 'dismissed';
  reviewer_notes: string | null;
  detected_at: string;
}

export interface AnalyticsSummary {
  total_bank_transactions: number;
  total_ledger_entries: number;
  total_transaction_volume: number;
  total_credits: number;
  total_debits: number;
  net_cash_flow: number;
  matched_count: number;
  partially_matched_count: number;
  unmatched_count: number;
  matched_amount: number;
  unmatched_amount: number;
  reconciliation_success_rate: number;
  total_anomalies: number;
  flagged_transactions: number;
  anomaly_severity_distribution: Record<string, number>;
  latest_session_code: string | null;
  latest_session_date: string | null;
}

export interface TrendPoint {
  period: string;
  count: number;
  credits: number;
  debits: number;
  volume: number;
  anomalies: number;
}

export interface CategoryBreakdown {
  category: string;
  count: number;
  total_amount: number;
  unmatched_count: number;
}

export interface GeneratedReport {
  id: number;
  report_code: string;
  title: string;
  report_format: 'excel' | 'pdf';
  session_id: number | null;
  file_name: string;
  file_size_bytes: number;
  created_at: string;
}

export interface AssistantResponse {
  answer: string;
  model_used: string;
  used_ollama: boolean;
  context_summary: AnalyticsSummary;
  generated_at: string;
}

export interface AuditLog {
  id: number;
  user_id: number | null;
  action: string;
  entity_type: string;
  entity_id: string | null;
  ip_address: string | null;
  details: Record<string, unknown> | null;
  created_at: string;
}
