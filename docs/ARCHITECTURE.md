# FinRecon AI — Backend Architecture

## Overview
FinRecon AI is a modular, production-oriented financial reconciliation and analytics platform built with **FastAPI**, **SQLAlchemy 2.0**, **PostgreSQL**, **Scikit-learn**, **Pandas**, and local **Ollama** AI.

## Directory Layout
```
FinRecon-AI/
├── backend/
│   └── app/
│       ├── api/            # FastAPI routers (v1 endpoints)
│       ├── core/           # Config, security (JWT/RBAC/Argon2), database, logging
│       ├── models/         # SQLAlchemy ORM models (10 normalized entities)
│       ├── schemas/        # Pydantic v2 request/response schemas
│       ├── repositories/   # Database access helpers
│       ├── services/       # Business logic (import, recon, anomaly, analytics, reports, AI)
│       ├── ml/             # Isolation Forest + rule-based anomaly detector
│       ├── utils/          # Normalization, fuzzy matching, audit helpers
│       └── main.py         # Application factory and router registration
├── database/
│   ├── migrations/         # Alembic migrations
│   └── seed/               # Synthetic data generator & DB seeder
├── data/
│   ├── raw/                # Uploaded CSV/Excel statements
│   ├── processed/          # Normalized/processed files
│   ├── synthetic/          # Generated synthetic datasets
│   ├── reports/            # Generated Excel/PDF reports
│   └── models/             # Serialized ML models (.joblib)
├── tests/
│   ├── unit/               # Unit tests (normalizers, recon, ML, security)
│   └── integration/        # FastAPI + DB integration tests
├── docs/                   # Architecture and API docs
└── scripts/                # Utility scripts
```

## Database Entities
1. `users` — Authenticated users with role-based access (`admin`, `analyst`, `auditor`, `viewer`).
2. `bank_accounts` — Tracked bank accounts with account number, bank name, currency, and balance.
3. `import_batches` — Audit history of uploaded CSV/Excel files (row counts, status, SHA-256 hash).
4. `financial_transactions` — Bank statement transactions (normalized dates, amounts, reference IDs).
5. `ledger_entries` — Internal accounting ledger entries for reconciliation.
6. `reconciliation_sessions` — Reconciliation run records with tolerances, summary stats, and status.
7. `reconciliation_matches` — Individual match records (exact, tolerance, reference, fuzzy, partial, unmatched).
8. `anomaly_records` — ML + rule-based anomaly flags with scores, severity, explanations, and review status.
9. `generated_reports` — History of generated Excel/PDF reports and file paths.
10. `audit_logs` — Immutable audit trail of user and system actions.

## Security Controls
- Argon2 password hashing via `pwdlib` (fallback-free modern standard).
- Signed JWT access tokens (`HS256`) with configurable expiry.
- Role-based access control dependencies (`require_roles`).
- Upload size limits, extension allowlist (`.csv`, `.xlsx`, `.xls`), SHA-256 deduplication.
- Parameterized SQLAlchemy ORM queries (no raw string SQL interpolation).
- CORS allowlist from environment configuration.
- Structured error handling and audit logging.
