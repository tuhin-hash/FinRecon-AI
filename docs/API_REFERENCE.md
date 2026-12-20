# FinRecon AI — API Reference (`/api/v1`)

| Group | Method | Endpoint | Roles | Description |
|---|---|---|---|---|
| Health | `GET` | `/api/v1/health` | Public | Service health check |
| Auth | `POST` | `/api/v1/auth/register` | Public | Register a new user account |
| Auth | `POST` | `/api/v1/auth/login` | Public | Authenticate and receive JWT bearer token |
| Auth | `GET` | `/api/v1/auth/me` | Authenticated | Current authenticated user profile |
| Accounts | `POST` | `/api/v1/accounts` | Admin, Analyst | Create bank account |
| Accounts | `GET` | `/api/v1/accounts` | Authenticated | List bank accounts |
| Imports | `POST` | `/api/v1/imports/upload` | Admin, Analyst | Upload CSV/Excel bank statement or ledger |
| Imports | `GET` | `/api/v1/imports/history` | Authenticated | List import batch history |
| Transactions | `GET` | `/api/v1/transactions/bank` | Authenticated | Filterable bank transactions |
| Transactions | `GET` | `/api/v1/transactions/ledger` | Authenticated | Filterable ledger entries |
| Reconciliation | `POST` | `/api/v1/reconciliation/run` | Admin, Analyst | Execute multi-stage reconciliation session |
| Reconciliation | `GET` | `/api/v1/reconciliation/sessions` | Authenticated | List reconciliation sessions |
| Reconciliation | `GET` | `/api/v1/reconciliation/sessions/{id}` | Authenticated | Session details and KPIs |
| Reconciliation | `GET` | `/api/v1/reconciliation/sessions/{id}/matches` | Authenticated | Detailed match/unmatched records |
| Anomalies | `POST` | `/api/v1/anomalies/detect` | Admin, Analyst | Train Isolation Forest + run rule-based detectors |
| Anomalies | `GET` | `/api/v1/anomalies` | Authenticated | List flagged anomalies |
| Anomalies | `PATCH` | `/api/v1/anomalies/{id}` | Admin, Analyst, Auditor | Update review status & notes |
| Analytics | `GET` | `/api/v1/analytics/summary` | Authenticated | DB-computed financial KPIs |
| Analytics | `GET` | `/api/v1/analytics/trends` | Authenticated | Daily/monthly transaction & anomaly trends |
| Analytics | `GET` | `/api/v1/analytics/categories` | Authenticated | Category volume & unmatched breakdown |
| Reports | `POST` | `/api/v1/reports/generate` | Admin, Analyst, Auditor | Generate Excel or PDF report |
| Reports | `GET` | `/api/v1/reports` | Authenticated | List generated report history |
| Reports | `GET` | `/api/v1/reports/{id}/download` | Authenticated | Download report file |
| Assistant | `POST` | `/api/v1/assistant/query` | Authenticated | DB-grounded AI Q&A (Ollama + fallback) |
| Audit | `GET` | `/api/v1/audit/logs` | Admin, Auditor | View system audit trail |
