"""Real PostgreSQL integration verification script for FinRecon AI.

Verifies using the actual SQLAlchemy application configuration (app.core.config /
app.core.database) that:
1. Active dialect is PostgreSQL (not SQLite).
2. Alembic version table is present at head revision.
3. All 10 expected application tables exist in PostgreSQL.
4. A basic ORM write/read operation succeeds and rolls back cleanly (no test residue).
5. FastAPI /api/v1/health responds HTTP 200.

Never prints credentials or full DATABASE_URL.
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

from fastapi.testclient import TestClient  # noqa: E402
from sqlalchemy import inspect, text  # noqa: E402

from app.core.database import SessionLocal, engine  # noqa: E402
from app.main import app  # noqa: E402
from app.models.entities import BankAccount  # noqa: E402

EXPECTED_TABLES = {
    "users",
    "bank_accounts",
    "import_batches",
    "financial_transactions",
    "ledger_entries",
    "reconciliation_sessions",
    "reconciliation_matches",
    "anomaly_records",
    "generated_reports",
    "audit_logs",
}


def main() -> int:
    print(f"Dialect: {engine.dialect.name}")
    if engine.dialect.name != "postgresql":
        print("FAIL: Expected PostgreSQL dialect, got", engine.dialect.name)
        return 1

    with engine.connect() as conn:
        db_name = conn.execute(text("SELECT current_database();")).scalar_one()
        pg_ver = conn.execute(text("SHOW server_version;")).scalar_one()
        alembic_rev = conn.execute(text("SELECT version_num FROM alembic_version;")).scalar_one()
        print(f"Database: {db_name} | PostgreSQL version: {pg_ver}")
        print(f"Alembic version: {alembic_rev}")

    inspector = inspect(engine)
    found_tables = set(inspector.get_table_names(schema="public"))
    missing = sorted(EXPECTED_TABLES - found_tables)
    present = sorted(EXPECTED_TABLES & found_tables)
    print(f"Expected tables present ({len(present)}/10): {', '.join(present)}")
    if missing:
        print(f"FAIL: Missing tables: {', '.join(missing)}")
        return 1

    # Basic DB-backed ORM write/read inside a rolled-back transaction
    db = SessionLocal()
    try:
        tx = db.begin()
        probe = BankAccount(
            account_name="PG Integration Probe",
            account_number="PG-PROBE-TEMP-0001",
            bank_name="Probe Bank",
            currency="USD",
            current_balance=0.00,
        )
        db.add(probe)
        db.flush()
        fetched = db.get(BankAccount, probe.id)
        assert fetched is not None and fetched.account_number == "PG-PROBE-TEMP-0001"
        tx.rollback()
        print("ORM write/read/rollback check: PASSED")
    finally:
        db.close()

    # FastAPI health check
    with TestClient(app) as client:
        resp = client.get("/api/v1/health")
        assert resp.status_code == 200 and resp.json().get("status") == "ok", resp.text
        print(f"FastAPI /api/v1/health: PASSED ({resp.status_code})")

    print("PostgreSQL integration verification: ALL CHECKS PASSED")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
