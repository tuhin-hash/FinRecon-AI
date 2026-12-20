from datetime import datetime, timezone
import enum

from sqlalchemy import (
    Boolean,
    Date,
    DateTime,
    Enum,
    Float,
    ForeignKey,
    Index,
    Integer,
    JSON,
    Numeric,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class UserRole(str, enum.Enum):
    ADMIN = "admin"
    ANALYST = "analyst"
    AUDITOR = "auditor"
    VIEWER = "viewer"


class TransactionDirection(str, enum.Enum):
    DEBIT = "debit"
    CREDIT = "credit"


class ImportSourceType(str, enum.Enum):
    BANK_STATEMENT = "bank_statement"
    INTERNAL_LEDGER = "internal_ledger"


class ImportStatus(str, enum.Enum):
    PENDING = "pending"
    COMPLETED = "completed"
    PARTIAL = "partial"
    FAILED = "failed"


class ReconStatus(str, enum.Enum):
    PENDING = "pending"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"


class MatchType(str, enum.Enum):
    EXACT = "exact"
    TOLERANCE = "tolerance"
    REFERENCE = "reference"
    FUZZY = "fuzzy"
    PARTIAL = "partial"
    UNMATCHED_BANK = "unmatched_bank"
    UNMATCHED_LEDGER = "unmatched_ledger"


class ReconItemStatus(str, enum.Enum):
    UNMATCHED = "unmatched"
    MATCHED = "matched"
    PARTIALLY_MATCHED = "partially_matched"
    DISPUTED = "disputed"


class AnomalySeverity(str, enum.Enum):
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    CRITICAL = "critical"


class AnomalyReviewStatus(str, enum.Enum):
    OPEN = "open"
    UNDER_REVIEW = "under_review"
    RESOLVED = "resolved"
    DISMISSED = "dismissed"


class ReportFormat(str, enum.Enum):
    EXCEL = "excel"
    PDF = "pdf"


class User(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    email: Mapped[str] = mapped_column(String(255), unique=True, nullable=False, index=True)
    full_name: Mapped[str] = mapped_column(String(150), nullable=False)
    hashed_password: Mapped[str] = mapped_column(String(255), nullable=False)
    role: Mapped[UserRole] = mapped_column(
        Enum(UserRole, name="user_role", native_enum=False),
        default=UserRole.ANALYST,
        nullable=False,
    )
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False
    )

    import_batches: Mapped[list["ImportBatch"]] = relationship(back_populates="uploaded_by_user")
    reconciliation_sessions: Mapped[list["ReconciliationSession"]] = relationship(
        back_populates="created_by_user"
    )
    generated_reports: Mapped[list["GeneratedReport"]] = relationship(back_populates="generated_by_user")
    audit_logs: Mapped[list["AuditLog"]] = relationship(back_populates="user")


class BankAccount(Base):
    __tablename__ = "bank_accounts"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    account_name: Mapped[str] = mapped_column(String(150), nullable=False)
    account_number: Mapped[str] = mapped_column(String(64), unique=True, nullable=False, index=True)
    bank_name: Mapped[str] = mapped_column(String(150), nullable=False)
    currency: Mapped[str] = mapped_column(String(3), default="USD", nullable=False)
    current_balance: Mapped[float] = mapped_column(Numeric(16, 2), default=0.00, nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False
    )

    transactions: Mapped[list["FinancialTransaction"]] = relationship(back_populates="bank_account")
    ledger_entries: Mapped[list["LedgerEntry"]] = relationship(back_populates="bank_account")
    import_batches: Mapped[list["ImportBatch"]] = relationship(back_populates="bank_account")
    reconciliation_sessions: Mapped[list["ReconciliationSession"]] = relationship(
        back_populates="bank_account"
    )


class ImportBatch(Base):
    __tablename__ = "import_batches"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    batch_code: Mapped[str] = mapped_column(String(64), unique=True, nullable=False, index=True)
    source_type: Mapped[ImportSourceType] = mapped_column(
        Enum(ImportSourceType, name="import_source_type", native_enum=False),
        nullable=False,
    )
    bank_account_id: Mapped[int | None] = mapped_column(ForeignKey("bank_accounts.id"), nullable=True, index=True)
    uploaded_by: Mapped[int | None] = mapped_column(ForeignKey("users.id"), nullable=True, index=True)
    file_name: Mapped[str] = mapped_column(String(255), nullable=False)
    file_hash: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    stored_path: Mapped[str] = mapped_column(String(500), nullable=False)
    status: Mapped[ImportStatus] = mapped_column(
        Enum(ImportStatus, name="import_status", native_enum=False),
        default=ImportStatus.PENDING,
        nullable=False,
    )
    total_rows: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    valid_rows: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    duplicate_rows: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    invalid_rows: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    error_summary: Mapped[list | None] = mapped_column(JSON, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)

    bank_account: Mapped["BankAccount | None"] = relationship(back_populates="import_batches")
    uploaded_by_user: Mapped["User | None"] = relationship(back_populates="import_batches")
    transactions: Mapped[list["FinancialTransaction"]] = relationship(back_populates="import_batch")
    ledger_entries: Mapped[list["LedgerEntry"]] = relationship(back_populates="import_batch")


class FinancialTransaction(Base):
    __tablename__ = "financial_transactions"
    __table_args__ = (
        UniqueConstraint("external_tx_id", "bank_account_id", name="uq_fin_tx_external_account"),
        Index("ix_fin_tx_date_amount", "transaction_date", "amount"),
        Index("ix_fin_tx_ref_status", "reference_id", "reconciliation_status"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    bank_account_id: Mapped[int] = mapped_column(ForeignKey("bank_accounts.id"), nullable=False, index=True)
    import_batch_id: Mapped[int | None] = mapped_column(ForeignKey("import_batches.id"), nullable=True, index=True)
    external_tx_id: Mapped[str] = mapped_column(String(100), nullable=False, index=True)
    reference_id: Mapped[str | None] = mapped_column(String(100), nullable=True, index=True)
    transaction_date: Mapped[datetime] = mapped_column(Date, nullable=False, index=True)
    value_date: Mapped[datetime | None] = mapped_column(Date, nullable=True)
    amount: Mapped[float] = mapped_column(Numeric(16, 2), nullable=False)
    signed_amount: Mapped[float] = mapped_column(Numeric(16, 2), nullable=False)
    direction: Mapped[TransactionDirection] = mapped_column(
        Enum(TransactionDirection, name="tx_direction", native_enum=False),
        nullable=False,
    )
    currency: Mapped[str] = mapped_column(String(3), default="USD", nullable=False)
    counterparty: Mapped[str | None] = mapped_column(String(200), nullable=True)
    category: Mapped[str | None] = mapped_column(String(100), nullable=True, index=True)
    description: Mapped[str] = mapped_column(Text, default="", nullable=False)
    normalized_description: Mapped[str] = mapped_column(Text, default="", nullable=False)
    reconciliation_status: Mapped[ReconItemStatus] = mapped_column(
        Enum(ReconItemStatus, name="recon_item_status", native_enum=False),
        default=ReconItemStatus.UNMATCHED,
        nullable=False,
        index=True,
    )
    is_anomaly: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False, index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)

    bank_account: Mapped["BankAccount"] = relationship(back_populates="transactions")
    import_batch: Mapped["ImportBatch | None"] = relationship(back_populates="transactions")
    anomaly_records: Mapped[list["AnomalyRecord"]] = relationship(back_populates="transaction")
    reconciliation_matches: Mapped[list["ReconciliationMatch"]] = relationship(
        back_populates="bank_transaction"
    )


class LedgerEntry(Base):
    __tablename__ = "ledger_entries"
    __table_args__ = (
        UniqueConstraint("ledger_entry_id", "bank_account_id", name="uq_ledger_entry_account"),
        Index("ix_ledger_date_amount", "entry_date", "amount"),
        Index("ix_ledger_ref_status", "reference_id", "reconciliation_status"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    bank_account_id: Mapped[int] = mapped_column(ForeignKey("bank_accounts.id"), nullable=False, index=True)
    import_batch_id: Mapped[int | None] = mapped_column(ForeignKey("import_batches.id"), nullable=True, index=True)
    ledger_entry_id: Mapped[str] = mapped_column(String(100), nullable=False, index=True)
    reference_id: Mapped[str | None] = mapped_column(String(100), nullable=True, index=True)
    entry_date: Mapped[datetime] = mapped_column(Date, nullable=False, index=True)
    amount: Mapped[float] = mapped_column(Numeric(16, 2), nullable=False)
    signed_amount: Mapped[float] = mapped_column(Numeric(16, 2), nullable=False)
    direction: Mapped[TransactionDirection] = mapped_column(
        Enum(TransactionDirection, name="ledger_direction", native_enum=False),
        nullable=False,
    )
    currency: Mapped[str] = mapped_column(String(3), default="USD", nullable=False)
    account_code: Mapped[str | None] = mapped_column(String(50), nullable=True)
    vendor_or_customer: Mapped[str | None] = mapped_column(String(200), nullable=True)
    description: Mapped[str] = mapped_column(Text, default="", nullable=False)
    normalized_description: Mapped[str] = mapped_column(Text, default="", nullable=False)
    reconciliation_status: Mapped[ReconItemStatus] = mapped_column(
        Enum(ReconItemStatus, name="ledger_recon_status", native_enum=False),
        default=ReconItemStatus.UNMATCHED,
        nullable=False,
        index=True,
    )
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)

    bank_account: Mapped["BankAccount"] = relationship(back_populates="ledger_entries")
    import_batch: Mapped["ImportBatch | None"] = relationship(back_populates="ledger_entries")
    reconciliation_matches: Mapped[list["ReconciliationMatch"]] = relationship(
        back_populates="ledger_entry"
    )


class ReconciliationSession(Base):
    __tablename__ = "reconciliation_sessions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    session_code: Mapped[str] = mapped_column(String(64), unique=True, nullable=False, index=True)
    bank_account_id: Mapped[int | None] = mapped_column(ForeignKey("bank_accounts.id"), nullable=True, index=True)
    created_by: Mapped[int | None] = mapped_column(ForeignKey("users.id"), nullable=True, index=True)
    period_start: Mapped[datetime | None] = mapped_column(Date, nullable=True)
    period_end: Mapped[datetime | None] = mapped_column(Date, nullable=True)
    amount_tolerance: Mapped[float] = mapped_column(Float, default=0.05, nullable=False)
    date_tolerance_days: Mapped[int] = mapped_column(Integer, default=3, nullable=False)
    fuzzy_threshold: Mapped[float] = mapped_column(Float, default=0.78, nullable=False)
    status: Mapped[ReconStatus] = mapped_column(
        Enum(ReconStatus, name="recon_status", native_enum=False),
        default=ReconStatus.PENDING,
        nullable=False,
    )
    total_bank_tx: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    total_ledger_entries: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    matched_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    partial_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    unmatched_bank_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    unmatched_ledger_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    matched_amount: Mapped[float] = mapped_column(Numeric(16, 2), default=0.00, nullable=False)
    unmatched_amount: Mapped[float] = mapped_column(Numeric(16, 2), default=0.00, nullable=False)
    match_rate: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    summary_notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    bank_account: Mapped["BankAccount | None"] = relationship(back_populates="reconciliation_sessions")
    created_by_user: Mapped["User | None"] = relationship(back_populates="reconciliation_sessions")
    matches: Mapped[list["ReconciliationMatch"]] = relationship(
        back_populates="session", cascade="all, delete-orphan"
    )


class ReconciliationMatch(Base):
    __tablename__ = "reconciliation_matches"
    __table_args__ = (
        Index("ix_recon_match_session_type", "session_id", "match_type"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    session_id: Mapped[int] = mapped_column(
        ForeignKey("reconciliation_sessions.id", ondelete="CASCADE"), nullable=False, index=True
    )
    bank_transaction_id: Mapped[int | None] = mapped_column(
        ForeignKey("financial_transactions.id"), nullable=True, index=True
    )
    ledger_entry_id: Mapped[int | None] = mapped_column(
        ForeignKey("ledger_entries.id"), nullable=True, index=True
    )
    match_type: Mapped[MatchType] = mapped_column(
        Enum(MatchType, name="match_type", native_enum=False),
        nullable=False,
    )
    confidence_score: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    amount_difference: Mapped[float] = mapped_column(Numeric(16, 2), default=0.00, nullable=False)
    date_difference_days: Mapped[int | None] = mapped_column(Integer, nullable=True)
    explanation: Mapped[str] = mapped_column(Text, default="", nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)

    session: Mapped["ReconciliationSession"] = relationship(back_populates="matches")
    bank_transaction: Mapped["FinancialTransaction | None"] = relationship(
        back_populates="reconciliation_matches"
    )
    ledger_entry: Mapped["LedgerEntry | None"] = relationship(
        back_populates="reconciliation_matches"
    )


class AnomalyRecord(Base):
    __tablename__ = "anomaly_records"
    __table_args__ = (
        Index("ix_anomaly_severity_status", "severity", "review_status"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    transaction_id: Mapped[int] = mapped_column(
        ForeignKey("financial_transactions.id", ondelete="CASCADE"), nullable=False, index=True
    )
    detector_type: Mapped[str] = mapped_column(String(64), nullable=False)
    anomaly_score: Mapped[float] = mapped_column(Float, nullable=False)
    severity: Mapped[AnomalySeverity] = mapped_column(
        Enum(AnomalySeverity, name="anomaly_severity", native_enum=False),
        nullable=False,
        index=True,
    )
    reason_code: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    explanation: Mapped[str] = mapped_column(Text, nullable=False)
    feature_snapshot: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    review_status: Mapped[AnomalyReviewStatus] = mapped_column(
        Enum(AnomalyReviewStatus, name="anomaly_review_status", native_enum=False),
        default=AnomalyReviewStatus.OPEN,
        nullable=False,
    )
    reviewer_notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    detected_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)

    transaction: Mapped["FinancialTransaction"] = relationship(back_populates="anomaly_records")


class GeneratedReport(Base):
    __tablename__ = "generated_reports"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    report_code: Mapped[str] = mapped_column(String(64), unique=True, nullable=False, index=True)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    report_format: Mapped[ReportFormat] = mapped_column(
        Enum(ReportFormat, name="report_format", native_enum=False),
        nullable=False,
    )
    session_id: Mapped[int | None] = mapped_column(
        ForeignKey("reconciliation_sessions.id"), nullable=True, index=True
    )
    generated_by: Mapped[int | None] = mapped_column(ForeignKey("users.id"), nullable=True, index=True)
    file_name: Mapped[str] = mapped_column(String(255), nullable=False)
    file_path: Mapped[str] = mapped_column(String(500), nullable=False)
    file_size_bytes: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    parameters: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)

    generated_by_user: Mapped["User | None"] = relationship(back_populates="generated_reports")


class AuditLog(Base):
    __tablename__ = "audit_logs"
    __table_args__ = (
        Index("ix_audit_entity_action", "entity_type", "action"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    user_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"), nullable=True, index=True)
    action: Mapped[str] = mapped_column(String(100), nullable=False, index=True)
    entity_type: Mapped[str] = mapped_column(String(100), nullable=False)
    entity_id: Mapped[str | None] = mapped_column(String(100), nullable=True)
    ip_address: Mapped[str | None] = mapped_column(String(64), nullable=True)
    details: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False, index=True)

    user: Mapped["User | None"] = relationship(back_populates="audit_logs")
