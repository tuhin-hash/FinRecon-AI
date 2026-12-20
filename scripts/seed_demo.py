"""Seed a local demonstration database using real FinRecon AI backend services.

NOTE: Creates purely synthetic data and processes it through the real ingestion,
reconciliation, ML anomaly detection, and reporting services.
"""
from __future__ import annotations

import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))
sys.path.insert(0, str(ROOT))

from sqlalchemy import select  # noqa: E402

from app.core.database import Base, SessionLocal, engine  # noqa: E402
from app.core.security import hash_password  # noqa: E402
from app.ml.anomaly_detector import run_anomaly_detection  # noqa: E402
from app.models.entities import (  # noqa: E402
    BankAccount,
    ImportSourceType,
    ReportFormat,
    User,
    UserRole,
)
from app.services.import_service import ingest_financial_file  # noqa: E402
from app.services.reconciliation_service import run_reconciliation  # noqa: E402
from app.services.report_service import create_report  # noqa: E402
from app.utils.audit import write_audit_log  # noqa: E402
from database.seed.generate_synthetic_data import generate_datasets  # noqa: E402


def seed() -> None:
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    try:
        demo_email = os.environ.get("FINRECON_DEMO_EMAIL", "demo@finrecon.local")
        demo_pass = os.environ.get("FINRECON_DEMO_PASSWORD", "FinReconDemo#2026")

        user = db.scalars(select(User).where(User.email == demo_email)).first()
        if not user:
            user = User(
                email=demo_email,
                full_name="Tuhin Paul (Admin)",
                hashed_password=hash_password(demo_pass),
                role=UserRole.ADMIN,
            )
            db.add(user)
            db.commit()
            db.refresh(user)
            write_audit_log(db, action="USER_REGISTER", entity_type="user", entity_id=user.id, user_id=user.id)

        account = db.scalars(select(BankAccount).where(BankAccount.account_number == "ACCT-2026-DEMO")).first()
        if not account:
            account = BankAccount(
                account_name="Primary Operating Account",
                account_number="ACCT-2026-DEMO",
                bank_name="First Enterprise Synthetic Bank",
                currency="USD",
                current_balance=1_485_250.00,
            )
            db.add(account)
            db.commit()
            db.refresh(account)
            write_audit_log(db, action="ACCOUNT_CREATE", entity_type="bank_account", entity_id=account.id, user_id=user.id)

        synth_dir = ROOT / "data" / "synthetic"
        bank_csv, ledger_csv = generate_datasets(synth_dir, count=240, seed=42)

        b_batch = ingest_financial_file(
            db,
            content=bank_csv.read_bytes(),
            filename=bank_csv.name,
            source_type=ImportSourceType.BANK_STATEMENT,
            bank_account_id=account.id,
            user_id=user.id,
        )
        l_batch = ingest_financial_file(
            db,
            content=ledger_csv.read_bytes(),
            filename=ledger_csv.name,
            source_type=ImportSourceType.INTERNAL_LEDGER,
            bank_account_id=account.id,
            user_id=user.id,
        )
        write_audit_log(
            db,
            action="FILE_IMPORT",
            entity_type="import_batch",
            entity_id=b_batch.id,
            user_id=user.id,
            details={"source": "bank_statement", "valid_rows": b_batch.valid_rows},
        )
        write_audit_log(
            db,
            action="FILE_IMPORT",
            entity_type="import_batch",
            entity_id=l_batch.id,
            user_id=user.id,
            details={"source": "internal_ledger", "valid_rows": l_batch.valid_rows},
        )

        session = run_reconciliation(db, bank_account_id=account.id, user_id=user.id)
        write_audit_log(
            db,
            action="RECONCILIATION_RUN",
            entity_type="reconciliation_session",
            entity_id=session.id,
            user_id=user.id,
            details={"session_code": session.session_code, "match_rate": session.match_rate},
        )

        anom = run_anomaly_detection(db, bank_account_id=account.id, contamination=0.05)
        write_audit_log(
            db,
            action="ANOMALY_DETECTION_RUN",
            entity_type="anomaly_records",
            user_id=user.id,
            details=anom,
        )

        r_xlsx = create_report(
            db,
            title="FinRecon AI Demo Reconciliation Workbook",
            report_format=ReportFormat.EXCEL,
            session_id=session.id,
            user_id=user.id,
        )
        r_pdf = create_report(
            db,
            title="FinRecon AI Demo Executive Summary",
            report_format=ReportFormat.PDF,
            session_id=session.id,
            user_id=user.id,
        )
        write_audit_log(
            db,
            action="REPORT_GENERATE",
            entity_type="generated_report",
            entity_id=r_xlsx.id,
            user_id=user.id,
            details={"format": "excel", "report_code": r_xlsx.report_code},
        )
        write_audit_log(
            db,
            action="REPORT_GENERATE",
            entity_type="generated_report",
            entity_id=r_pdf.id,
            user_id=user.id,
            details={"format": "pdf", "report_code": r_pdf.report_code},
        )

        print(f"Demo seeded: {demo_email}")
        print(f"Bank rows valid={b_batch.valid_rows}, Ledger rows valid={l_batch.valid_rows}")
        print(f"Recon session={session.session_code}, matched={session.matched_count}, rate={session.match_rate}%")
        print(f"Anomalies: {anom}")
        print(f"Reports: {r_xlsx.file_name}, {r_pdf.file_name}")
    finally:
        db.close()


if __name__ == "__main__":
    seed()
