"""CSV and Excel ingestion service with validation, normalization, and deduplication."""
from __future__ import annotations

import io
import uuid
from decimal import Decimal
from pathlib import Path
from typing import Any

import pandas as pd
from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.models.entities import (
    BankAccount,
    FinancialTransaction,
    ImportBatch,
    ImportSourceType,
    ImportStatus,
    LedgerEntry,
    TransactionDirection,
)
from app.utils.normalization import (
    normalize_direction,
    normalize_reference,
    normalize_text,
    parse_amount,
    parse_date,
    sha256_bytes,
)

ALLOWED_EXTENSIONS = {".csv", ".xlsx", ".xls"}

BANK_COLUMN_ALIASES = {
    "external_tx_id": ["external_tx_id", "transaction_id", "tx_id", "id", "bank_tx_id"],
    "reference_id": ["reference_id", "reference", "ref_id", "ref", "invoice_ref"],
    "transaction_date": ["transaction_date", "tx_date", "date", "posting_date"],
    "value_date": ["value_date", "settlement_date"],
    "amount": ["amount", "amt", "value", "transaction_amount"],
    "direction": ["direction", "type", "dr_cr", "dc", "debit_credit"],
    "currency": ["currency", "ccy"],
    "counterparty": ["counterparty", "merchant", "vendor", "payee", "party"],
    "category": ["category", "cat"],
    "description": ["description", "memo", "narration", "details", "remarks"],
}

LEDGER_COLUMN_ALIASES = {
    "ledger_entry_id": ["ledger_entry_id", "entry_id", "id", "journal_id", "doc_id"],
    "reference_id": ["reference_id", "reference", "ref_id", "ref", "invoice_ref"],
    "entry_date": ["entry_date", "posting_date", "date", "journal_date"],
    "amount": ["amount", "amt", "value", "entry_amount"],
    "direction": ["direction", "type", "dr_cr", "dc", "debit_credit"],
    "currency": ["currency", "ccy"],
    "account_code": ["account_code", "gl_account", "account", "code"],
    "vendor_or_customer": ["vendor_or_customer", "vendor", "customer", "counterparty", "party"],
    "description": ["description", "memo", "narration", "details", "remarks"],
}


def _standardize_columns(df: pd.DataFrame, aliases: dict[str, list[str]]) -> pd.DataFrame:
    col_map: dict[str, str] = {}
    lower_cols = {str(c).strip().lower().replace(" ", "_"): c for c in df.columns}
    for target, candidates in aliases.items():
        for cand in candidates:
            if cand in lower_cols:
                col_map[lower_cols[cand]] = target
                break
    return df.rename(columns=col_map)


def _read_dataframe(content: bytes, filename: str) -> pd.DataFrame:
    ext = Path(filename).suffix.lower()
    if ext not in ALLOWED_EXTENSIONS:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Unsupported file type '{ext}'. Allowed: {', '.join(sorted(ALLOWED_EXTENSIONS))}",
        )
    try:
        if ext == ".csv":
            return pd.read_csv(io.BytesIO(content), dtype=str, keep_default_na=False)
        return pd.read_excel(io.BytesIO(content), dtype=str, keep_default_na=False)
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Unable to parse uploaded file: {exc}",
        ) from exc


def ingest_financial_file(
    db: Session,
    *,
    content: bytes,
    filename: str,
    source_type: ImportSourceType,
    bank_account_id: int,
    user_id: int | None = None,
) -> ImportBatch:
    settings = get_settings()
    if not content:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Uploaded file is empty.")
    if len(content) > settings.max_upload_bytes:
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail=f"File exceeds maximum allowed size of {settings.MAX_UPLOAD_SIZE_MB} MB.",
        )

    account = db.get(BankAccount, bank_account_id)
    if not account:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Bank account not found.")

    ext = Path(filename).suffix.lower()
    file_hash = sha256_bytes(content)
    batch_code = f"IMP-{uuid.uuid4().hex[:10].upper()}"
    safe_name = f"{batch_code}{ext}"
    stored_path = settings.UPLOAD_DIR / safe_name
    settings.UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
    stored_path.write_bytes(content)

    df = _read_dataframe(content, filename)
    aliases = (
        BANK_COLUMN_ALIASES
        if source_type == ImportSourceType.BANK_STATEMENT
        else LEDGER_COLUMN_ALIASES
    )
    df = _standardize_columns(df, aliases)

    id_col = "external_tx_id" if source_type == ImportSourceType.BANK_STATEMENT else "ledger_entry_id"
    date_col = "transaction_date" if source_type == ImportSourceType.BANK_STATEMENT else "entry_date"
    required = {id_col, date_col, "amount"}
    missing = sorted(required - set(df.columns))
    if missing:
        batch = ImportBatch(
            batch_code=batch_code,
            source_type=source_type,
            bank_account_id=bank_account_id,
            uploaded_by=user_id,
            file_name=Path(filename).name,
            file_hash=file_hash,
            stored_path=str(stored_path),
            status=ImportStatus.FAILED,
            total_rows=len(df),
            invalid_rows=len(df),
            error_summary=[{"row": 0, "error": f"Missing required columns: {', '.join(missing)}"}],
        )
        db.add(batch)
        db.commit()
        db.refresh(batch)
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=f"Missing required columns: {', '.join(missing)}",
        )

    batch = ImportBatch(
        batch_code=batch_code,
        source_type=source_type,
        bank_account_id=bank_account_id,
        uploaded_by=user_id,
        file_name=Path(filename).name,
        file_hash=file_hash,
        stored_path=str(stored_path),
        status=ImportStatus.PENDING,
        total_rows=len(df),
    )
    db.add(batch)
    db.flush()

    if source_type == ImportSourceType.BANK_STATEMENT:
        existing_ids = set(
            db.scalars(
                select(FinancialTransaction.external_tx_id).where(
                    FinancialTransaction.bank_account_id == bank_account_id
                )
            ).all()
        )
    else:
        existing_ids = set(
            db.scalars(
                select(LedgerEntry.ledger_entry_id).where(
                    LedgerEntry.bank_account_id == bank_account_id
                )
            ).all()
        )

    seen_in_file: set[str] = set()
    errors: list[dict[str, Any]] = []
    valid_count = 0
    dup_count = 0
    invalid_count = 0

    for idx, row in df.iterrows():
        row_num = int(idx) + 2  # CSV header is row 1
        rec_id = str(row.get(id_col, "")).strip()
        if not rec_id:
            invalid_count += 1
            errors.append({"row": row_num, "error": f"Missing {id_col}"})
            continue

        if rec_id in existing_ids or rec_id in seen_in_file:
            dup_count += 1
            continue

        parsed_date = parse_date(row.get(date_col))
        if parsed_date is None:
            invalid_count += 1
            errors.append({"row": row_num, "error": f"Invalid {date_col}: {row.get(date_col)}"})
            continue

        raw_amt = row.get("amount")
        parsed_amt = parse_amount(raw_amt)
        if parsed_amt is None or parsed_amt <= Decimal("0.00"):
            invalid_count += 1
            errors.append({"row": row_num, "error": f"Invalid amount: {raw_amt}"})
            continue

        direction_str = normalize_direction(row.get("direction"), raw_amt)
        direction = TransactionDirection(direction_str)
        signed_amt = parsed_amt if direction == TransactionDirection.CREDIT else -parsed_amt
        currency = str(row.get("currency", account.currency) or account.currency).strip().upper()[:3]
        ref_id = normalize_reference(row.get("reference_id"))
        desc = str(row.get("description", "") or "").strip()
        norm_desc = normalize_text(desc)

        if source_type == ImportSourceType.BANK_STATEMENT:
            val_date = parse_date(row.get("value_date")) or parsed_date
            tx = FinancialTransaction(
                bank_account_id=bank_account_id,
                import_batch_id=batch.id,
                external_tx_id=rec_id,
                reference_id=ref_id,
                transaction_date=parsed_date,
                value_date=val_date,
                amount=float(parsed_amt),
                signed_amount=float(signed_amt),
                direction=direction,
                currency=currency,
                counterparty=str(row.get("counterparty", "") or "").strip() or None,
                category=str(row.get("category", "") or "").strip() or None,
                description=desc,
                normalized_description=norm_desc,
            )
            db.add(tx)
        else:
            le = LedgerEntry(
                bank_account_id=bank_account_id,
                import_batch_id=batch.id,
                ledger_entry_id=rec_id,
                reference_id=ref_id,
                entry_date=parsed_date,
                amount=float(parsed_amt),
                signed_amount=float(signed_amt),
                direction=direction,
                currency=currency,
                account_code=str(row.get("account_code", "") or "").strip() or None,
                vendor_or_customer=str(row.get("vendor_or_customer", "") or "").strip() or None,
                description=desc,
                normalized_description=norm_desc,
            )
            db.add(le)

        seen_in_file.add(rec_id)
        valid_count += 1

    batch.valid_rows = valid_count
    batch.duplicate_rows = dup_count
    batch.invalid_rows = invalid_count
    batch.error_summary = errors[:100] if errors else None
    if valid_count == 0 and invalid_count > 0:
        batch.status = ImportStatus.FAILED
    elif invalid_count > 0 or dup_count > 0:
        batch.status = ImportStatus.PARTIAL if valid_count > 0 else ImportStatus.COMPLETED
    else:
        batch.status = ImportStatus.COMPLETED

    db.commit()
    db.refresh(batch)
    return batch
