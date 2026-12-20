# FinRecon AI

**Intelligent Financial Reconciliation & Analytics Platform**

FinRecon AI is a production-oriented fintech platform combining a **FastAPI** backend, **SQLAlchemy 2.0 + Alembic** migrations, **PostgreSQL**, **Scikit-learn (Isolation Forest)** anomaly detection, **OpenPyXL / ReportLab** automated reporting, local **Ollama (`llama3.2:3b`)** AI assistance, and a **React + TypeScript + Vite + Tailwind CSS + Recharts + Framer Motion** enterprise dashboard.

## Quickstart (All on D: Drive)

### 1. Backend
```powershell
Set-Location D:\FinRecon-AI
Copy-Item .env.example .env
# Edit .env with your PostgreSQL port (13 -> 5433, 14 -> 5434), password, and strong SECRET_KEY

# Activate virtual environment
.\.venv\Scripts\Activate.ps1

# Apply Alembic migration to PostgreSQL
alembic upgrade head

# Generate synthetic bank/ledger datasets
python database\seed\generate_synthetic_data.py --output-dir data\synthetic --count 240

# Run tests
pytest

# Start FastAPI server
uvicorn app.main:app --app-dir backend --reload --port 8000
```

### 2. Local AI (Ollama)
```powershell
D:\Ollama\ollama.exe serve
# Uses already-cached llama3.2:3b on http://127.0.0.1:11434
```

### 3. Frontend
```powershell
Set-Location D:\FinRecon-AI\frontend
$env:npm_config_cache = "D:\npm-cache"
npm install
npm run dev   # http://localhost:5173 (proxies /api -> http://127.0.0.1:8000)
```

## Application Views
1. **Login / Register** — Argon2 + JWT authentication with role selection
2. **Executive Overview** — Live KPIs, daily/monthly cash-flow trends, anomaly severity ring, category bar chart
3. **Data Imports** — Bank account creation, CSV/Excel upload, validation & duplicate history
4. **Reconciliation Console** — Tolerance controls, session runs, filterable match/unmatched table
5. **Anomaly Investigation** — Isolation Forest + rule-based outlier queue with review workflow
6. **Reports Center** — Generate & download Excel (`.xlsx`) and PDF (`.pdf`) reports
7. **AI Finance Assistant** — Database-grounded Q&A via Ollama `llama3.2:3b` with analytical fallback
8. **Audit Trail** — Immutable activity log (Admin/Auditor)
