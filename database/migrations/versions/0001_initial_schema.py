"""initial finrecon ai schema

Revision ID: 0001_initial_schema
Revises:
Create Date: 2026-12-20 11:35:00
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "0001_initial_schema"
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "users",
        sa.Column("id", sa.Integer(), primary_key=True, nullable=False),
        sa.Column("email", sa.String(length=255), nullable=False),
        sa.Column("full_name", sa.String(length=150), nullable=False),
        sa.Column("hashed_password", sa.String(length=255), nullable=False),
        sa.Column("role", sa.Enum("admin", "analyst", "auditor", "viewer", name="user_role", native_enum=False), nullable=False),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_users_id", "users", ["id"])
    op.create_index("ix_users_email", "users", ["email"], unique=True)

    op.create_table(
        "bank_accounts",
        sa.Column("id", sa.Integer(), primary_key=True, nullable=False),
        sa.Column("account_name", sa.String(length=150), nullable=False),
        sa.Column("account_number", sa.String(length=64), nullable=False),
        sa.Column("bank_name", sa.String(length=150), nullable=False),
        sa.Column("currency", sa.String(length=3), nullable=False, server_default="USD"),
        sa.Column("current_balance", sa.Numeric(16, 2), nullable=False, server_default="0.00"),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_bank_accounts_id", "bank_accounts", ["id"])
    op.create_index("ix_bank_accounts_account_number", "bank_accounts", ["account_number"], unique=True)

    op.create_table(
        "import_batches",
        sa.Column("id", sa.Integer(), primary_key=True, nullable=False),
        sa.Column("batch_code", sa.String(length=64), nullable=False),
        sa.Column("source_type", sa.Enum("bank_statement", "internal_ledger", name="import_source_type", native_enum=False), nullable=False),
        sa.Column("bank_account_id", sa.Integer(), sa.ForeignKey("bank_accounts.id"), nullable=True),
        sa.Column("uploaded_by", sa.Integer(), sa.ForeignKey("users.id"), nullable=True),
        sa.Column("file_name", sa.String(length=255), nullable=False),
        sa.Column("file_hash", sa.String(length=64), nullable=False),
        sa.Column("stored_path", sa.String(length=500), nullable=False),
        sa.Column("status", sa.Enum("pending", "completed", "partial", "failed", name="import_status", native_enum=False), nullable=False),
        sa.Column("total_rows", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("valid_rows", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("duplicate_rows", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("invalid_rows", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("error_summary", sa.JSON(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_import_batches_id", "import_batches", ["id"])
    op.create_index("ix_import_batches_batch_code", "import_batches", ["batch_code"], unique=True)
    op.create_index("ix_import_batches_bank_account_id", "import_batches", ["bank_account_id"])
    op.create_index("ix_import_batches_uploaded_by", "import_batches", ["uploaded_by"])
    op.create_index("ix_import_batches_file_hash", "import_batches", ["file_hash"])

    op.create_table(
        "financial_transactions",
        sa.Column("id", sa.Integer(), primary_key=True, nullable=False),
        sa.Column("bank_account_id", sa.Integer(), sa.ForeignKey("bank_accounts.id"), nullable=False),
        sa.Column("import_batch_id", sa.Integer(), sa.ForeignKey("import_batches.id"), nullable=True),
        sa.Column("external_tx_id", sa.String(length=100), nullable=False),
        sa.Column("reference_id", sa.String(length=100), nullable=True),
        sa.Column("transaction_date", sa.Date(), nullable=False),
        sa.Column("value_date", sa.Date(), nullable=True),
        sa.Column("amount", sa.Numeric(16, 2), nullable=False),
        sa.Column("signed_amount", sa.Numeric(16, 2), nullable=False),
        sa.Column("direction", sa.Enum("debit", "credit", name="tx_direction", native_enum=False), nullable=False),
        sa.Column("currency", sa.String(length=3), nullable=False, server_default="USD"),
        sa.Column("counterparty", sa.String(length=200), nullable=True),
        sa.Column("category", sa.String(length=100), nullable=True),
        sa.Column("description", sa.Text(), nullable=False, server_default=""),
        sa.Column("normalized_description", sa.Text(), nullable=False, server_default=""),
        sa.Column("reconciliation_status", sa.Enum("unmatched", "matched", "partially_matched", "disputed", name="recon_item_status", native_enum=False), nullable=False),
        sa.Column("is_anomaly", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("external_tx_id", "bank_account_id", name="uq_fin_tx_external_account"),
    )
    op.create_index("ix_financial_transactions_id", "financial_transactions", ["id"])
    op.create_index("ix_financial_transactions_bank_account_id", "financial_transactions", ["bank_account_id"])
    op.create_index("ix_financial_transactions_external_tx_id", "financial_transactions", ["external_tx_id"])
    op.create_index("ix_financial_transactions_reference_id", "financial_transactions", ["reference_id"])
    op.create_index("ix_financial_transactions_transaction_date", "financial_transactions", ["transaction_date"])
    op.create_index("ix_financial_transactions_category", "financial_transactions", ["category"])
    op.create_index("ix_financial_transactions_reconciliation_status", "financial_transactions", ["reconciliation_status"])
    op.create_index("ix_financial_transactions_is_anomaly", "financial_transactions", ["is_anomaly"])
    op.create_index("ix_fin_tx_date_amount", "financial_transactions", ["transaction_date", "amount"])
    op.create_index("ix_fin_tx_ref_status", "financial_transactions", ["reference_id", "reconciliation_status"])

    op.create_table(
        "ledger_entries",
        sa.Column("id", sa.Integer(), primary_key=True, nullable=False),
        sa.Column("bank_account_id", sa.Integer(), sa.ForeignKey("bank_accounts.id"), nullable=False),
        sa.Column("import_batch_id", sa.Integer(), sa.ForeignKey("import_batches.id"), nullable=True),
        sa.Column("ledger_entry_id", sa.String(length=100), nullable=False),
        sa.Column("reference_id", sa.String(length=100), nullable=True),
        sa.Column("entry_date", sa.Date(), nullable=False),
        sa.Column("amount", sa.Numeric(16, 2), nullable=False),
        sa.Column("signed_amount", sa.Numeric(16, 2), nullable=False),
        sa.Column("direction", sa.Enum("debit", "credit", name="ledger_direction", native_enum=False), nullable=False),
        sa.Column("currency", sa.String(length=3), nullable=False, server_default="USD"),
        sa.Column("account_code", sa.String(length=50), nullable=True),
        sa.Column("vendor_or_customer", sa.String(length=200), nullable=True),
        sa.Column("description", sa.Text(), nullable=False, server_default=""),
        sa.Column("normalized_description", sa.Text(), nullable=False, server_default=""),
        sa.Column("reconciliation_status", sa.Enum("unmatched", "matched", "partially_matched", "disputed", name="ledger_recon_status", native_enum=False), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("ledger_entry_id", "bank_account_id", name="uq_ledger_entry_account"),
    )
    op.create_index("ix_ledger_entries_id", "ledger_entries", ["id"])
    op.create_index("ix_ledger_entries_bank_account_id", "ledger_entries", ["bank_account_id"])
    op.create_index("ix_ledger_entries_ledger_entry_id", "ledger_entries", ["ledger_entry_id"])
    op.create_index("ix_ledger_entries_reference_id", "ledger_entries", ["reference_id"])
    op.create_index("ix_ledger_entries_entry_date", "ledger_entries", ["entry_date"])
    op.create_index("ix_ledger_entries_reconciliation_status", "ledger_entries", ["reconciliation_status"])
    op.create_index("ix_ledger_date_amount", "ledger_entries", ["entry_date", "amount"])
    op.create_index("ix_ledger_ref_status", "ledger_entries", ["reference_id", "reconciliation_status"])

    op.create_table(
        "reconciliation_sessions",
        sa.Column("id", sa.Integer(), primary_key=True, nullable=False),
        sa.Column("session_code", sa.String(length=64), nullable=False),
        sa.Column("bank_account_id", sa.Integer(), sa.ForeignKey("bank_accounts.id"), nullable=True),
        sa.Column("created_by", sa.Integer(), sa.ForeignKey("users.id"), nullable=True),
        sa.Column("period_start", sa.Date(), nullable=True),
        sa.Column("period_end", sa.Date(), nullable=True),
        sa.Column("amount_tolerance", sa.Float(), nullable=False, server_default="0.05"),
        sa.Column("date_tolerance_days", sa.Integer(), nullable=False, server_default="3"),
        sa.Column("fuzzy_threshold", sa.Float(), nullable=False, server_default="0.78"),
        sa.Column("status", sa.Enum("pending", "running", "completed", "failed", name="recon_status", native_enum=False), nullable=False),
        sa.Column("total_bank_tx", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("total_ledger_entries", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("matched_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("partial_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("unmatched_bank_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("unmatched_ledger_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("matched_amount", sa.Numeric(16, 2), nullable=False, server_default="0.00"),
        sa.Column("unmatched_amount", sa.Numeric(16, 2), nullable=False, server_default="0.00"),
        sa.Column("match_rate", sa.Float(), nullable=False, server_default="0.0"),
        sa.Column("summary_notes", sa.Text(), nullable=True),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.create_index("ix_reconciliation_sessions_id", "reconciliation_sessions", ["id"])
    op.create_index("ix_reconciliation_sessions_session_code", "reconciliation_sessions", ["session_code"], unique=True)

    op.create_table(
        "reconciliation_matches",
        sa.Column("id", sa.Integer(), primary_key=True, nullable=False),
        sa.Column("session_id", sa.Integer(), sa.ForeignKey("reconciliation_sessions.id", ondelete="CASCADE"), nullable=False),
        sa.Column("bank_transaction_id", sa.Integer(), sa.ForeignKey("financial_transactions.id"), nullable=True),
        sa.Column("ledger_entry_id", sa.Integer(), sa.ForeignKey("ledger_entries.id"), nullable=True),
        sa.Column("match_type", sa.Enum("exact", "tolerance", "reference", "fuzzy", "partial", "unmatched_bank", "unmatched_ledger", name="match_type", native_enum=False), nullable=False),
        sa.Column("confidence_score", sa.Float(), nullable=False, server_default="0.0"),
        sa.Column("amount_difference", sa.Numeric(16, 2), nullable=False, server_default="0.00"),
        sa.Column("date_difference_days", sa.Integer(), nullable=True),
        sa.Column("explanation", sa.Text(), nullable=False, server_default=""),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_reconciliation_matches_id", "reconciliation_matches", ["id"])
    op.create_index("ix_recon_match_session_type", "reconciliation_matches", ["session_id", "match_type"])

    op.create_table(
        "anomaly_records",
        sa.Column("id", sa.Integer(), primary_key=True, nullable=False),
        sa.Column("transaction_id", sa.Integer(), sa.ForeignKey("financial_transactions.id", ondelete="CASCADE"), nullable=False),
        sa.Column("detector_type", sa.String(length=64), nullable=False),
        sa.Column("anomaly_score", sa.Float(), nullable=False),
        sa.Column("severity", sa.Enum("low", "medium", "high", "critical", name="anomaly_severity", native_enum=False), nullable=False),
        sa.Column("reason_code", sa.String(length=64), nullable=False),
        sa.Column("explanation", sa.Text(), nullable=False),
        sa.Column("feature_snapshot", sa.JSON(), nullable=True),
        sa.Column("review_status", sa.Enum("open", "under_review", "resolved", "dismissed", name="anomaly_review_status", native_enum=False), nullable=False),
        sa.Column("reviewer_notes", sa.Text(), nullable=True),
        sa.Column("detected_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_anomaly_records_id", "anomaly_records", ["id"])
    op.create_index("ix_anomaly_severity_status", "anomaly_records", ["severity", "review_status"])

    op.create_table(
        "generated_reports",
        sa.Column("id", sa.Integer(), primary_key=True, nullable=False),
        sa.Column("report_code", sa.String(length=64), nullable=False),
        sa.Column("title", sa.String(length=200), nullable=False),
        sa.Column("report_format", sa.Enum("excel", "pdf", name="report_format", native_enum=False), nullable=False),
        sa.Column("session_id", sa.Integer(), sa.ForeignKey("reconciliation_sessions.id"), nullable=True),
        sa.Column("generated_by", sa.Integer(), sa.ForeignKey("users.id"), nullable=True),
        sa.Column("file_name", sa.String(length=255), nullable=False),
        sa.Column("file_path", sa.String(length=500), nullable=False),
        sa.Column("file_size_bytes", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("parameters", sa.JSON(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_generated_reports_id", "generated_reports", ["id"])
    op.create_index("ix_generated_reports_report_code", "generated_reports", ["report_code"], unique=True)

    op.create_table(
        "audit_logs",
        sa.Column("id", sa.Integer(), primary_key=True, nullable=False),
        sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id"), nullable=True),
        sa.Column("action", sa.String(length=100), nullable=False),
        sa.Column("entity_type", sa.String(length=100), nullable=False),
        sa.Column("entity_id", sa.String(length=100), nullable=True),
        sa.Column("ip_address", sa.String(length=64), nullable=True),
        sa.Column("details", sa.JSON(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_audit_logs_id", "audit_logs", ["id"])
    op.create_index("ix_audit_entity_action", "audit_logs", ["entity_type", "action"])


def downgrade() -> None:
    op.drop_table("audit_logs")
    op.drop_table("generated_reports")
    op.drop_table("anomaly_records")
    op.drop_table("reconciliation_matches")
    op.drop_table("reconciliation_sessions")
    op.drop_table("ledger_entries")
    op.drop_table("financial_transactions")
    op.drop_table("import_batches")
    op.drop_table("bank_accounts")
    op.drop_table("users")
