from __future__ import annotations

from datetime import date, datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field

from app.models.entities import (
    AnomalyReviewStatus,
    AnomalySeverity,
    ImportSourceType,
    ImportStatus,
    MatchType,
    ReconItemStatus,
    ReconStatus,
    ReportFormat,
    TransactionDirection,
    UserRole,
)


# ---------------------------------------------------------------------------
# Auth & Users
# ---------------------------------------------------------------------------
class UserRegister(BaseModel):
    email: str = Field(min_length=5, max_length=255)
    full_name: str = Field(min_length=2, max_length=150)
    password: str = Field(min_length=8, max_length=128)
    role: UserRole = UserRole.ANALYST


class UserLogin(BaseModel):
    email: str
    password: str


class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    email: str
    full_name: str
    role: UserRole
    is_active: bool
    created_at: datetime


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    expires_in_minutes: int
    user: UserOut


# ---------------------------------------------------------------------------
# Bank Accounts
# ---------------------------------------------------------------------------
class BankAccountCreate(BaseModel):
    account_name: str = Field(min_length=2, max_length=150)
    account_number: str = Field(min_length=4, max_length=64)
    bank_name: str = Field(min_length=2, max_length=150)
    currency: str = Field(default="USD", min_length=3, max_length=3)
    current_balance: float = 0.0


class BankAccountOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    account_name: str
    account_number: str
    bank_name: str
    currency: str
    current_balance: float
    is_active: bool
    created_at: datetime


# ---------------------------------------------------------------------------
# Imports
# ---------------------------------------------------------------------------
class ImportBatchOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    batch_code: str
    source_type: ImportSourceType
    bank_account_id: int | None
    file_name: str
    file_hash: str
    status: ImportStatus
    total_rows: int
    valid_rows: int
    duplicate_rows: int
    invalid_rows: int
    error_summary: list[dict[str, Any]] | None = None
    created_at: datetime


# ---------------------------------------------------------------------------
# Transactions & Ledger
# ---------------------------------------------------------------------------
class FinancialTransactionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    bank_account_id: int
    import_batch_id: int | None
    external_tx_id: str
    reference_id: str | None
    transaction_date: date
    value_date: date | None
    amount: float
    signed_amount: float
    direction: TransactionDirection
    currency: str
    counterparty: str | None
    category: str | None
    description: str
    reconciliation_status: ReconItemStatus
    is_anomaly: bool
    created_at: datetime


class LedgerEntryOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    bank_account_id: int
    import_batch_id: int | None
    ledger_entry_id: str
    reference_id: str | None
    entry_date: date
    amount: float
    signed_amount: float
    direction: TransactionDirection
    currency: str
    account_code: str | None
    vendor_or_customer: str | None
    description: str
    reconciliation_status: ReconItemStatus
    created_at: datetime


# ---------------------------------------------------------------------------
# Reconciliation
# ---------------------------------------------------------------------------
class ReconciliationRunRequest(BaseModel):
    bank_account_id: int | None = None
    period_start: date | None = None
    period_end: date | None = None
    amount_tolerance: float = Field(default=0.05, ge=0.0, le=1000.0)
    date_tolerance_days: int = Field(default=3, ge=0, le=30)
    fuzzy_threshold: float = Field(default=0.78, ge=0.3, le=1.0)


class ReconciliationMatchOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    session_id: int
    bank_transaction_id: int | None
    ledger_entry_id: int | None
    match_type: MatchType
    confidence_score: float
    amount_difference: float
    date_difference_days: int | None
    explanation: str
    created_at: datetime


class ReconciliationSessionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    session_code: str
    bank_account_id: int | None
    period_start: date | None
    period_end: date | None
    amount_tolerance: float
    date_tolerance_days: int
    fuzzy_threshold: float
    status: ReconStatus
    total_bank_tx: int
    total_ledger_entries: int
    matched_count: int
    partial_count: int
    unmatched_bank_count: int
    unmatched_ledger_count: int
    matched_amount: float
    unmatched_amount: float
    match_rate: float
    summary_notes: str | None
    started_at: datetime
    completed_at: datetime | None


# ---------------------------------------------------------------------------
# Anomalies
# ---------------------------------------------------------------------------
class AnomalyDetectRequest(BaseModel):
    bank_account_id: int | None = None
    contamination: float = Field(default=0.05, gt=0.005, le=0.3)
    clear_existing: bool = True


class AnomalyRecordOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    transaction_id: int
    detector_type: str
    anomaly_score: float
    severity: AnomalySeverity
    reason_code: str
    explanation: str
    feature_snapshot: dict[str, Any] | None
    review_status: AnomalyReviewStatus
    reviewer_notes: str | None
    detected_at: datetime


class AnomalyReviewUpdate(BaseModel):
    review_status: AnomalyReviewStatus
    reviewer_notes: str | None = Field(default=None, max_length=1000)


# ---------------------------------------------------------------------------
# Reports
# ---------------------------------------------------------------------------
class ReportCreateRequest(BaseModel):
    title: str = Field(default="FinRecon AI Reconciliation Report", min_length=3, max_length=200)
    report_format: ReportFormat
    session_id: int | None = None


class GeneratedReportOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    report_code: str
    title: str
    report_format: ReportFormat
    session_id: int | None
    file_name: str
    file_size_bytes: int
    parameters: dict[str, Any] | None
    created_at: datetime


# ---------------------------------------------------------------------------
# AI Finance Assistant
# ---------------------------------------------------------------------------
class AssistantQueryRequest(BaseModel):
    question: str = Field(min_length=3, max_length=1000)
    bank_account_id: int | None = None
    use_ollama: bool = True


class AssistantQueryResponse(BaseModel):
    answer: str
    model_used: str
    used_ollama: bool
    context_summary: dict[str, Any]
    generated_at: datetime


# ---------------------------------------------------------------------------
# Audit Logs
# ---------------------------------------------------------------------------
class AuditLogOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    user_id: int | None
    action: str
    entity_type: str
    entity_id: str | None
    ip_address: str | None
    details: dict[str, Any] | None
    created_at: datetime
