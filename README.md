# FinRecon AI

**Intelligent Financial Reconciliation & Analytics Platform**

FinRecon AI is a production-oriented fintech backend built with **FastAPI**, **SQLAlchemy 2.0**, **PostgreSQL**, **Scikit-learn (Isolation Forest)**, **Pandas**, **OpenPyXL**, **ReportLab**, and local **Ollama** AI integration.

## Features
- **Financial Data Import**: CSV/Excel ingestion with column aliasing, normalization, validation, deduplication, and batch audit history.
- **Automated Reconciliation Engine**: Multi-stage matching (`exact`, `tolerance`, `reference`, `fuzzy`, `partial`, `unmatched`).
- **ML & Rule-Based Anomaly Detection**: Isolation Forest + duplicate payment, frequency spike, and extreme z-score outlier rules with explainable scores. Flagged records are explicitly presented for review, never as confirmed fraud.
- **Financial Analytics**: Real-time DB-backed volume, net cash flow, match rate, daily/monthly trends, and category breakdowns.
- **Automated Reporting**: Exportable Excel (`.xlsx`) and PDF (`.pdf`) reconciliation reports with generation history.
- **AI Finance Assistant**: Database-grounded natural-language Q&A via local Ollama (`llama3.2:3b`) with deterministic analytical fallback.
- **Security**: Argon2 password hashing, JWT authentication, RBAC (`admin`, `analyst`, `auditor`, `viewer`), CORS allowlist, file validation, and audit logging.

## Quickstart
```powershell
# 1. Activate virtual environment (on D: drive)
D:\FinRecon-AI\.venv\Scripts\Activate.ps1

# 2. Configure environment
Copy-Item .env.example .env
# Edit .env with your PostgreSQL DATABASE_URL and strong SECRET_KEY

# 3. Generate synthetic datasets
python database\seed\generate_synthetic_data.py --output-dir data\synthetic --count 240

# 4. Run tests
pytest

# 5. Start API server
uvicorn app.main:app --app-dir backend --reload
```

Interactive API docs are available at `http://localhost:8000/docs`.
