"""Database-backed financial analytics calculations."""
from __future__ import annotations

from collections import defaultdict
from decimal import Decimal
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models.entities import (
    AnomalyRecord,
    AnomalySeverity,
    FinancialTransaction,
    LedgerEntry,
    ReconItemStatus,
    ReconciliationSession,
    TransactionDirection,
)


def get_analytics_summary(db: Session, bank_account_id: int | None = None) -> dict[str, Any]:
    tx_q = select(FinancialTransaction)
    le_q = select(LedgerEntry)
    if bank_account_id is not None:
        tx_q = tx_q.where(FinancialTransaction.bank_account_id == bank_account_id)
        le_q = le_q.where(LedgerEntry.bank_account_id == bank_account_id)

    txs = list(db.scalars(tx_q).all())
    les = list(db.scalars(le_q).all())

    total_volume = sum((Decimal(str(tx.amount)) for tx in txs), Decimal("0.00"))
    total_credits = sum(
        (Decimal(str(tx.amount)) for tx in txs if tx.direction == TransactionDirection.CREDIT),
        Decimal("0.00"),
    )
    total_debits = sum(
        (Decimal(str(tx.amount)) for tx in txs if tx.direction == TransactionDirection.DEBIT),
        Decimal("0.00"),
    )

    matched_txs = [tx for tx in txs if tx.reconciliation_status == ReconItemStatus.MATCHED]
    partial_txs = [tx for tx in txs if tx.reconciliation_status == ReconItemStatus.PARTIALLY_MATCHED]
    unmatched_txs = [tx for tx in txs if tx.reconciliation_status == ReconItemStatus.UNMATCHED]

    matched_amount = sum((Decimal(str(tx.amount)) for tx in matched_txs), Decimal("0.00"))
    unmatched_amount = sum(
        (Decimal(str(tx.amount)) for tx in unmatched_txs + partial_txs),
        Decimal("0.00"),
    )

    recon_rate = round((len(matched_txs) / len(txs)) * 100.0, 2) if txs else 0.0

    anom_q = select(AnomalyRecord)
    if bank_account_id is not None:
        anom_q = anom_q.join(FinancialTransaction).where(
            FinancialTransaction.bank_account_id == bank_account_id
        )
    anomalies = list(db.scalars(anom_q).all())
    severity_counts = {sev.value: 0 for sev in AnomalySeverity}
    for a in anomalies:
        severity_counts[a.severity.value] = severity_counts.get(a.severity.value, 0) + 1

    latest_session = db.scalars(
        select(ReconciliationSession).order_by(ReconciliationSession.started_at.desc()).limit(1)
    ).first()

    return {
        "total_bank_transactions": len(txs),
        "total_ledger_entries": len(les),
        "total_transaction_volume": float(total_volume),
        "total_credits": float(total_credits),
        "total_debits": float(total_debits),
        "net_cash_flow": float(total_credits - total_debits),
        "matched_count": len(matched_txs),
        "partially_matched_count": len(partial_txs),
        "unmatched_count": len(unmatched_txs),
        "matched_amount": float(matched_amount),
        "unmatched_amount": float(unmatched_amount),
        "reconciliation_success_rate": recon_rate,
        "total_anomalies": len(anomalies),
        "flagged_transactions": sum(1 for tx in txs if tx.is_anomaly),
        "anomaly_severity_distribution": severity_counts,
        "latest_session_code": latest_session.session_code if latest_session else None,
        "latest_session_date": latest_session.started_at.isoformat() if latest_session else None,
    }


def get_transaction_trends(
    db: Session,
    *,
    granularity: str = "daily",
    bank_account_id: int | None = None,
) -> list[dict[str, Any]]:
    tx_q = select(FinancialTransaction)
    if bank_account_id is not None:
        tx_q = tx_q.where(FinancialTransaction.bank_account_id == bank_account_id)
    txs = list(db.scalars(tx_q.order_by(FinancialTransaction.transaction_date)).all())

    buckets: dict[str, dict[str, Any]] = defaultdict(
        lambda: {"period": "", "count": 0, "credits": 0.0, "debits": 0.0, "volume": 0.0, "anomalies": 0}
    )
    for tx in txs:
        key = (
            tx.transaction_date.strftime("%Y-%m")
            if granularity == "monthly"
            else tx.transaction_date.isoformat()
        )
        b = buckets[key]
        b["period"] = key
        b["count"] += 1
        amt = float(tx.amount)
        b["volume"] = round(b["volume"] + amt, 2)
        if tx.direction == TransactionDirection.CREDIT:
            b["credits"] = round(b["credits"] + amt, 2)
        else:
            b["debits"] = round(b["debits"] + amt, 2)
        if tx.is_anomaly:
            b["anomalies"] += 1

    return [buckets[k] for k in sorted(buckets.keys())]


def get_category_breakdown(db: Session, bank_account_id: int | None = None) -> list[dict[str, Any]]:
    tx_q = select(FinancialTransaction)
    if bank_account_id is not None:
        tx_q = tx_q.where(FinancialTransaction.bank_account_id == bank_account_id)
    txs = list(db.scalars(tx_q).all())

    buckets: dict[str, dict[str, Any]] = defaultdict(
        lambda: {"category": "", "count": 0, "total_amount": 0.0, "unmatched_count": 0}
    )
    for tx in txs:
        cat = tx.category or "Uncategorized"
        b = buckets[cat]
        b["category"] = cat
        b["count"] += 1
        b["total_amount"] = round(b["total_amount"] + float(tx.amount), 2)
        if tx.reconciliation_status != ReconItemStatus.MATCHED:
            b["unmatched_count"] += 1

    return sorted(buckets.values(), key=lambda x: x["total_amount"], reverse=True)
