"""Multi-stage automated bank-to-ledger reconciliation engine.

Matching stages (in priority order):
1. EXACT      — Same direction, exact amount, exact date, matching reference (or exact description).
2. TOLERANCE  — Same direction, amount diff <= amount_tolerance, date diff <= date_tolerance_days, matching ref (or close desc).
3. REFERENCE  — Same direction, exact reference ID match (handles slight description/date variance or partial amount diff).
4. FUZZY      — Same direction, close amount, date within tolerance + 2 days, high fuzzy description similarity.
5. UNMATCHED  — Remaining unmatched bank transactions and ledger entries explicitly recorded.
"""
from __future__ import annotations

import uuid
from datetime import date, datetime, timezone
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.entities import (
    FinancialTransaction,
    LedgerEntry,
    MatchType,
    ReconItemStatus,
    ReconStatus,
    ReconciliationMatch,
    ReconciliationSession,
)
from app.utils.normalization import fuzzy_similarity


def run_reconciliation(
    db: Session,
    *,
    bank_account_id: int | None = None,
    period_start: date | None = None,
    period_end: date | None = None,
    amount_tolerance: float = 0.05,
    date_tolerance_days: int = 3,
    fuzzy_threshold: float = 0.78,
    user_id: int | None = None,
) -> ReconciliationSession:
    tx_query = select(FinancialTransaction)
    le_query = select(LedgerEntry)

    if bank_account_id is not None:
        tx_query = tx_query.where(FinancialTransaction.bank_account_id == bank_account_id)
        le_query = le_query.where(LedgerEntry.bank_account_id == bank_account_id)
    if period_start is not None:
        tx_query = tx_query.where(FinancialTransaction.transaction_date >= period_start)
        le_query = le_query.where(LedgerEntry.entry_date >= period_start)
    if period_end is not None:
        tx_query = tx_query.where(FinancialTransaction.transaction_date <= period_end)
        le_query = le_query.where(LedgerEntry.entry_date <= period_end)

    bank_txs = list(db.scalars(tx_query.order_by(FinancialTransaction.transaction_date)).all())
    ledger_entries = list(db.scalars(le_query.order_by(LedgerEntry.entry_date)).all())

    session = ReconciliationSession(
        session_code=f"REC-{uuid.uuid4().hex[:10].upper()}",
        bank_account_id=bank_account_id,
        created_by=user_id,
        period_start=period_start,
        period_end=period_end,
        amount_tolerance=amount_tolerance,
        date_tolerance_days=date_tolerance_days,
        fuzzy_threshold=fuzzy_threshold,
        status=ReconStatus.RUNNING,
        total_bank_tx=len(bank_txs),
        total_ledger_entries=len(ledger_entries),
    )
    db.add(session)
    db.flush()

    matched_tx_ids: set[int] = set()
    matched_le_ids: set[int] = set()
    matches_to_add: list[ReconciliationMatch] = []

    matched_amount = Decimal("0.00")
    partial_count = 0
    matched_count = 0

    def _record_match(
        tx: FinancialTransaction,
        le: LedgerEntry,
        m_type: MatchType,
        score: float,
        explanation: str,
        is_partial: bool = False,
    ) -> None:
        nonlocal matched_amount, partial_count, matched_count
        amt_diff = abs(Decimal(str(tx.amount)) - Decimal(str(le.amount)))
        date_diff = abs((tx.transaction_date - le.entry_date).days)
        matched_tx_ids.add(tx.id)
        matched_le_ids.add(le.id)
        tx.reconciliation_status = (
            ReconItemStatus.PARTIALLY_MATCHED if is_partial else ReconItemStatus.MATCHED
        )
        le.reconciliation_status = (
            ReconItemStatus.PARTIALLY_MATCHED if is_partial else ReconItemStatus.MATCHED
        )
        if is_partial:
            partial_count += 1
        else:
            matched_count += 1
            matched_amount += Decimal(str(tx.amount))
        matches_to_add.append(
            ReconciliationMatch(
                session_id=session.id,
                bank_transaction_id=tx.id,
                ledger_entry_id=le.id,
                match_type=m_type,
                confidence_score=round(score, 4),
                amount_difference=float(amt_diff),
                date_difference_days=date_diff,
                explanation=explanation,
            )
        )

    # Index unmatched ledger entries by reference ID for fast lookup
    le_by_ref: dict[str, list[LedgerEntry]] = {}
    for le in ledger_entries:
        if le.reference_id:
            le_by_ref.setdefault(le.reference_id, []).append(le)

    # Stage 1: EXACT matches
    for tx in bank_txs:
        if tx.id in matched_tx_ids:
            continue
        tx_amt = Decimal(str(tx.amount))
        candidates = le_by_ref.get(tx.reference_id, []) if tx.reference_id else []
        for le in candidates:
            if le.id in matched_le_ids or le.direction != tx.direction:
                continue
            if Decimal(str(le.amount)) == tx_amt and le.entry_date == tx.transaction_date:
                _record_match(
                    tx, le, MatchType.EXACT, 1.0,
                    f"Exact match on reference {tx.reference_id}, amount {tx_amt}, and date {tx.transaction_date}."
                )
                break

    # Stage 2: TOLERANCE matches (same ref, small amount/date variance)
    tol = Decimal(str(amount_tolerance))
    for tx in bank_txs:
        if tx.id in matched_tx_ids or not tx.reference_id:
            continue
        tx_amt = Decimal(str(tx.amount))
        for le in le_by_ref.get(tx.reference_id, []):
            if le.id in matched_le_ids or le.direction != tx.direction:
                continue
            amt_diff = abs(tx_amt - Decimal(str(le.amount)))
            date_diff = abs((tx.transaction_date - le.entry_date).days)
            if amt_diff <= tol and date_diff <= date_tolerance_days:
                score = 0.96 - (0.02 * date_diff) - float(amt_diff) * 0.1
                _record_match(
                    tx, le, MatchType.TOLERANCE, max(0.80, score),
                    f"Tolerance match on ref {tx.reference_id}: amount diff {amt_diff:.2f}, date diff {date_diff}d."
                )
                break

    # Stage 3: REFERENCE matches (same ref, wider date/amount variance -> partial if amt > tol)
    for tx in bank_txs:
        if tx.id in matched_tx_ids or not tx.reference_id:
            continue
        tx_amt = Decimal(str(tx.amount))
        for le in le_by_ref.get(tx.reference_id, []):
            if le.id in matched_le_ids or le.direction != tx.direction:
                continue
            amt_diff = abs(tx_amt - Decimal(str(le.amount)))
            date_diff = abs((tx.transaction_date - le.entry_date).days)
            is_partial = amt_diff > tol
            m_type = MatchType.PARTIAL if is_partial else MatchType.REFERENCE
            score = 0.72 if is_partial else 0.89
            _record_match(
                tx, le, m_type, score,
                f"Reference match on {tx.reference_id}: amount diff {amt_diff:.2f}, date diff {date_diff}d.",
                is_partial=is_partial,
            )
            break

    # Stage 4: FUZZY matches (amount within tolerance, close date, description similarity)
    remaining_le = [le for le in ledger_entries if le.id not in matched_le_ids]
    for tx in bank_txs:
        if tx.id in matched_tx_ids:
            continue
        tx_amt = Decimal(str(tx.amount))
        best_le: LedgerEntry | None = None
        best_score = 0.0
        for le in remaining_le:
            if le.id in matched_le_ids or le.direction != tx.direction:
                continue
            amt_diff = abs(tx_amt - Decimal(str(le.amount)))
            date_diff = abs((tx.transaction_date - le.entry_date).days)
            if amt_diff > tol or date_diff > (date_tolerance_days + 2):
                continue
            sim = fuzzy_similarity(tx.description, le.description)
            if sim >= fuzzy_threshold and sim > best_score:
                best_score = sim
                best_le = le
        if best_le is not None:
            _record_match(
                tx, best_le, MatchType.FUZZY, best_score,
                f"Fuzzy description match (similarity {best_score:.2f}) within tolerance window."
            )

    # Stage 5: Record UNMATCHED bank transactions and ledger entries
    unmatched_bank = [tx for tx in bank_txs if tx.id not in matched_tx_ids]
    unmatched_ledger = [le for le in ledger_entries if le.id not in matched_le_ids]
    unmatched_amount = Decimal("0.00")

    for tx in unmatched_bank:
        tx.reconciliation_status = ReconItemStatus.UNMATCHED
        unmatched_amount += Decimal(str(tx.amount))
        matches_to_add.append(
            ReconciliationMatch(
                session_id=session.id,
                bank_transaction_id=tx.id,
                ledger_entry_id=None,
                match_type=MatchType.UNMATCHED_BANK,
                confidence_score=0.0,
                amount_difference=float(tx.amount),
                date_difference_days=None,
                explanation=f"No matching ledger entry found for bank tx {tx.external_tx_id}.",
            )
        )

    for le in unmatched_ledger:
        le.reconciliation_status = ReconItemStatus.UNMATCHED
        matches_to_add.append(
            ReconciliationMatch(
                session_id=session.id,
                bank_transaction_id=None,
                ledger_entry_id=le.id,
                match_type=MatchType.UNMATCHED_LEDGER,
                confidence_score=0.0,
                amount_difference=float(le.amount),
                date_difference_days=None,
                explanation=f"No matching bank transaction found for ledger entry {le.ledger_entry_id}.",
            )
        )

    db.add_all(matches_to_add)

    denom = len(bank_txs) if len(bank_txs) > 0 else 1
    match_rate = round((matched_count / denom) * 100.0, 2) if bank_txs else 0.0

    session.matched_count = matched_count
    session.partial_count = partial_count
    session.unmatched_bank_count = len(unmatched_bank)
    session.unmatched_ledger_count = len(unmatched_ledger)
    session.matched_amount = float(matched_amount)
    session.unmatched_amount = float(unmatched_amount)
    session.match_rate = match_rate
    session.status = ReconStatus.COMPLETED
    session.completed_at = datetime.now(timezone.utc)
    session.summary_notes = (
        f"Processed {len(bank_txs)} bank transactions vs {len(ledger_entries)} ledger entries. "
        f"Matched: {matched_count} ({match_rate}%), Partial: {partial_count}, "
        f"Unmatched bank: {len(unmatched_bank)}, Unmatched ledger: {len(unmatched_ledger)}."
    )

    db.commit()
    db.refresh(session)
    return session
