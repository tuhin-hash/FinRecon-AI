# FinRecon AI — System Architecture & Technical Design

FinRecon AI is a modular, production-oriented financial reconciliation and analytics platform built for automated bank-to-ledger matching, explainable anomaly detection, operational reporting, and database-grounded local AI assistance.

---

## 1. Overall System Architecture

```mermaid
flowchart LR
    User["Finance Analyst / Auditor / Admin"] --> UI["React 18 + TypeScript + Vite<br/>(Tailwind CSS · Recharts · Framer Motion)"]
    UI -->|"JWT Bearer / REST (/api/v1)"| API["FastAPI Backend<br/>(Pydantic v2 · RBAC · CORS)"]

    subgraph Services["Core Service Layer"]
        IMP["Import Service<br/>(CSV/Excel · Normalization · Dedup)"]
        REC["Reconciliation Engine<br/>(5-Stage Matcher)"]
        ML["Anomaly Detector<br/>(Isolation Forest + Rules)"]
        ANL["Analytics Service<br/>(DB Aggregations)"]
        RPT["Report Generator<br/>(OpenPyXL · ReportLab)"]
        AI["AI Finance Assistant<br/>(Grounded Context + Fallback)"]
    end

    API --> IMP
    API --> REC
    API --> ML
    API --> ANL
    API --> RPT
    API --> AI

    IMP --> DB[("PostgreSQL 14<br/>(SQLAlchemy 2.0 + Alembic)")]
    REC --> DB
    ML --> DB
    ANL --> DB
    RPT --> DB
    AI --> DB

    ML --> Artifacts["D:/FinRecon-AI/data/models<br/>(isolation_forest_latest.joblib)"]
    RPT --> Reports["D:/FinRecon-AI/data/reports<br/>(.xlsx / .pdf)"]
    IMP --> Raw["D:/FinRecon-AI/data/raw<br/>(SHA-256 archived uploads)"]
    AI --> Ollama["Local Ollama Runtime<br/>(llama3.2:3b · 127.0.0.1:11434)"]
```

---

## 2. Transaction Import & Reconciliation Workflow

```mermaid
flowchart TD
    Upload["Upload CSV / Excel<br/>(Bank Statement or Internal Ledger)"] --> Validate["Validate Extension, Size (&le;25 MB)<br/>and Required Columns"]
    Validate --> Alias["Standardize Column Aliases<br/>& Normalize Dates / Amounts / Refs"]
    Alias --> Dedup{"Duplicate ID?<br/>(In-file or DB)"}
    Dedup -->|"Yes"| Skip["Count as Duplicate<br/>(Skip Insert)"]
    Dedup -->|"No"| Insert["Insert into financial_transactions<br/>or ledger_entries"]
    Skip --> Batch["Record ImportBatch Status<br/>(valid / duplicate / invalid counts)"]
    Insert --> Batch

    Batch --> S1["Stage 1: EXACT<br/>(Same ref, amount, date, direction)"]
    S1 --> S2["Stage 2: TOLERANCE<br/>(Same ref, |&Delta;amt| &le; tol, |&Delta;date| &le; days)"]
    S2 --> S3["Stage 3: REFERENCE / PARTIAL<br/>(Same ref, wider variance)"]
    S3 --> S4["Stage 4: FUZZY<br/>(SequenceMatcher + Jaccard &ge; threshold)"]
    S4 --> S5["Stage 5: UNMATCHED<br/>(Explicit bank & ledger exceptions)"]
    S5 --> Save["Persist ReconciliationSession &<br/>ReconciliationMatch Audit Rows"]
```

---

## 3. Hybrid Anomaly Detection Workflow

> **Important:** Flagged transactions represent statistical or pattern-based outliers requiring analyst review. They are **not** presented as confirmed fraud.

```mermaid
flowchart TD
    TX["Bank Transactions<br/>(financial_transactions)"] --> FE["Feature Engineering<br/>(log_amount, z_score, is_debit,<br/>day_of_week, daily_tx_count,<br/>cp_tx_count, amount_ratio_to_cp, is_round_large)"]

    FE --> ISO["Isolation Forest (Scikit-learn)<br/>150 estimators · StandardScaler"]
    TX --> R1["Rule: Potential Duplicate Payment<br/>(same date + amount + direction + counterparty)"]
    TX --> R2["Rule: Frequency Spike<br/>(&ge; 7 transactions on same date)"]
    FE --> R3["Rule: Extreme Amount Outlier<br/>(z-score &ge; 3.5&sigma;)"]

    ISO --> Score["Normalize Score (0.0–1.0)<br/>Map Severity (low / medium / high / critical)"]
    R1 --> Score
    R2 --> Score
    R3 --> Score

    Score --> Store["Persist AnomalyRecord with<br/>reason_code, explanation & feature_snapshot"]
    Store --> Review["Analyst Review Workflow<br/>(open &rarr; under_review &rarr; resolved / dismissed)"]
```

---

## 4. AI Finance Assistant Data Flow

```mermaid
flowchart LR
    Q["User Natural-Language Question<br/>(POST /api/v1/assistant/query)"] --> Ctx["Build Grounded DB Context<br/>(KPIs, top 5 anomalies,<br/>largest unmatched sample)"]
    Ctx --> Toggle{"use_ollama=true &<br/>Ollama reachable?"}
    Toggle -->|"Yes"| LLM["Local Ollama (llama3.2:3b)<br/>Strict DB-grounded prompt"]
    Toggle -->|"No / Timeout"| FB["Deterministic Analytical Fallback<br/>(Template grounded in live metrics)"]
    LLM --> Resp["JSON Response + model_used + used_ollama"]
    FB --> Resp
    Resp --> Audit["Write AuditLog Entry<br/>(ASSISTANT_QUERY)"]
```

---

## 5. Database Entity-Relationship Diagram (10 Tables)

```mermaid
erDiagram
    USERS ||--o{ IMPORT_BATCHES : uploads
    USERS ||--o{ RECONCILIATION_SESSIONS : runs
    USERS ||--o{ GENERATED_REPORTS : generates
    USERS ||--o{ AUDIT_LOGS : triggers

    BANK_ACCOUNTS ||--o{ IMPORT_BATCHES : receives
    BANK_ACCOUNTS ||--o{ FINANCIAL_TRANSACTIONS : owns
    BANK_ACCOUNTS ||--o{ LEDGER_ENTRIES : tracks
    BANK_ACCOUNTS ||--o{ RECONCILIATION_SESSIONS : scopes

    IMPORT_BATCHES ||--o{ FINANCIAL_TRANSACTIONS : creates
    IMPORT_BATCHES ||--o{ LEDGER_ENTRIES : creates

    RECONCILIATION_SESSIONS ||--o{ RECONCILIATION_MATCHES : contains
    RECONCILIATION_SESSIONS ||--o{ GENERATED_REPORTS : summarizes

    FINANCIAL_TRANSACTIONS ||--o{ RECONCILIATION_MATCHES : matched_as
    LEDGER_ENTRIES ||--o{ RECONCILIATION_MATCHES : matched_against
    FINANCIAL_TRANSACTIONS ||--o{ ANOMALY_RECORDS : flagged_with

    USERS {
        int id PK
        string email UK
        string full_name
        string hashed_password
        enum role
        bool is_active
    }
    BANK_ACCOUNTS {
        int id PK
        string account_name
        string account_number UK
        string bank_name
        string currency
        numeric current_balance
    }
    IMPORT_BATCHES {
        int id PK
        string batch_code UK
        enum source_type
        int bank_account_id FK
        int uploaded_by FK
        string file_hash
        enum status
        int valid_rows
        int duplicate_rows
        int invalid_rows
    }
    FINANCIAL_TRANSACTIONS {
        int id PK
        int bank_account_id FK
        int import_batch_id FK
        string external_tx_id
        string reference_id
        date transaction_date
        numeric amount
        enum direction
        enum reconciliation_status
        bool is_anomaly
    }
    LEDGER_ENTRIES {
        int id PK
        int bank_account_id FK
        int import_batch_id FK
        string ledger_entry_id
        string reference_id
        date entry_date
        numeric amount
        enum direction
        enum reconciliation_status
    }
    RECONCILIATION_SESSIONS {
        int id PK
        string session_code UK
        int bank_account_id FK
        int created_by FK
        float amount_tolerance
        int date_tolerance_days
        float fuzzy_threshold
        float match_rate
        enum status
    }
    RECONCILIATION_MATCHES {
        int id PK
        int session_id FK
        int bank_transaction_id FK
        int ledger_entry_id FK
        enum match_type
        float confidence_score
        numeric amount_difference
        int date_difference_days
    }
    ANOMALY_RECORDS {
        int id PK
        int transaction_id FK
        string detector_type
        float anomaly_score
        enum severity
        string reason_code
        enum review_status
    }
    GENERATED_REPORTS {
        int id PK
        string report_code UK
        string title
        enum report_format
        int session_id FK
        int generated_by FK
        string file_name
        int file_size_bytes
    }
    AUDIT_LOGS {
        int id PK
        int user_id FK
        string action
        string entity_type
        string entity_id
        json details
    }
```

---

## 6. Module Layout

```text
FinRecon-AI/
├── backend/app/
│   ├── api/            # FastAPI routers (25 endpoints) & RBAC deps
│   ├── core/           # Config, SQLAlchemy engine, Argon2/JWT security, logging
│   ├── ml/             # Isolation Forest + rule-based anomaly detector
│   ├── models/         # 10 normalized SQLAlchemy ORM entities
│   ├── schemas/        # Pydantic v2 request/response schemas
│   ├── services/       # Import, reconciliation, analytics, reporting, AI assistant
│   ├── utils/          # Normalization, fuzzy matching, audit logging
│   └── main.py         # Application factory & CORS/error middleware
├── database/
│   ├── migrations/     # Alembic config & 0001_initial_schema.py
│   └── seed/           # Reproducible synthetic financial data generator
├── docs/
│   ├── ARCHITECTURE.md # Mermaid system, workflow & ER diagrams
│   ├── API_REFERENCE.md# Complete /api/v1 endpoint reference
│   └── screenshots/    # Verified browser QA screenshots of all 8 views
├── frontend/src/
│   ├── components/     # Layout shell & status Badge components
│   ├── pages/          # 8 lazy-loaded enterprise fintech views
│   ├── services/       # Typed Axios API client
│   └── types/          # Shared TypeScript interfaces
├── scripts/
│   ├── setup_postgres.ps1  # Secure local PG14 setup (no echoed/hardcoded secrets)
│   ├── verify_postgres.py  # Dedicated PostgreSQL integration check
│   └── seed_demo.py        # End-to-end synthetic demo pipeline runner
└── tests/
    ├── unit/           # Normalization, parsing, fuzzy & security tests
    └── integration/    # Full API lifecycle tests
```
