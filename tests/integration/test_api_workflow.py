"""End-to-end backend API integration tests."""
from __future__ import annotations

from pathlib import Path

from fastapi.testclient import TestClient

from database.seed.generate_synthetic_data import generate_datasets


def _register_and_login(client: TestClient, email: str, password: str, role: str = "admin") -> str:
    reg = client.post(
        "/api/v1/auth/register",
        json={"email": email, "full_name": "Test User", "password": password, "role": role},
    )
    assert reg.status_code == 201, reg.text
    login = client.post("/api/v1/auth/login", json={"email": email, "password": password})
    assert login.status_code == 200, login.text
    return login.json()["access_token"]


def test_health_and_root(client: TestClient):
    r_root = client.get("/")
    assert r_root.status_code == 200
    assert r_root.json()["service"] == "FinRecon AI"

    r_health = client.get("/api/v1/health")
    assert r_health.status_code == 200
    assert r_health.json()["status"] == "ok"


def test_auth_rbac_and_unauthorized(client: TestClient):
    assert client.get("/api/v1/accounts").status_code == 401

    viewer_token = _register_and_login(client, "viewer@finrecon.local", "ViewerPass123!", role="viewer")
    viewer_headers = {"Authorization": f"Bearer {viewer_token}"}

    # Viewer can read /me and /accounts
    assert client.get("/api/v1/auth/me", headers=viewer_headers).status_code == 200
    assert client.get("/api/v1/accounts", headers=viewer_headers).status_code == 200

    # Viewer cannot create accounts or view audit logs
    denied = client.post(
        "/api/v1/accounts",
        headers=viewer_headers,
        json={"account_name": "Ops", "account_number": "12345678", "bank_name": "Demo Bank"},
    )
    assert denied.status_code == 403
    assert client.get("/api/v1/audit/logs", headers=viewer_headers).status_code == 403


def test_full_reconciliation_anomaly_analytics_reports_and_ai_flow(client: TestClient, tmp_path: Path):
    token = _register_and_login(client, "admin@finrecon.local", "AdminPass123!", role="admin")
    headers = {"Authorization": f"Bearer {token}"}

    # 1. Create bank account
    acc_resp = client.post(
        "/api/v1/accounts",
        headers=headers,
        json={
            "account_name": "Primary Operating Account",
            "account_number": "ACCT-9001-SYN",
            "bank_name": "First Synthetic Bank",
            "currency": "USD",
            "current_balance": 250000.00,
        },
    )
    assert acc_resp.status_code == 201, acc_resp.text
    account_id = acc_resp.json()["id"]

    # 2. Generate synthetic bank & ledger datasets
    bank_csv, ledger_csv = generate_datasets(tmp_path, count=60, seed=7)

    # 3. Upload bank statement CSV
    with bank_csv.open("rb") as f:
        imp_b = client.post(
            "/api/v1/imports/upload",
            headers=headers,
            data={"source_type": "bank_statement", "bank_account_id": str(account_id)},
            files={"file": (bank_csv.name, f, "text/csv")},
        )
    assert imp_b.status_code == 201, imp_b.text
    assert imp_b.json()["valid_rows"] > 60

    # 4. Upload internal ledger CSV
    with ledger_csv.open("rb") as f:
        imp_l = client.post(
            "/api/v1/imports/upload",
            headers=headers,
            data={"source_type": "internal_ledger", "bank_account_id": str(account_id)},
            files={"file": (ledger_csv.name, f, "text/csv")},
        )
    assert imp_l.status_code == 201, imp_l.text
    assert imp_l.json()["valid_rows"] > 50

    # 5. Reject invalid file extension & missing columns
    bad_ext = client.post(
        "/api/v1/imports/upload",
        headers=headers,
        data={"source_type": "bank_statement", "bank_account_id": str(account_id)},
        files={"file": ("malware.exe", b"binary", "application/octet-stream")},
    )
    assert bad_ext.status_code == 400

    bad_cols = client.post(
        "/api/v1/imports/upload",
        headers=headers,
        data={"source_type": "bank_statement", "bank_account_id": str(account_id)},
        files={"file": ("bad.csv", b"col1,col2\n1,2\n", "text/csv")},
    )
    assert bad_cols.status_code == 422

    # 6. Duplicate upload should count duplicates rather than crashing
    with bank_csv.open("rb") as f:
        dup_imp = client.post(
            "/api/v1/imports/upload",
            headers=headers,
            data={"source_type": "bank_statement", "bank_account_id": str(account_id)},
            files={"file": (bank_csv.name, f, "text/csv")},
        )
    assert dup_imp.status_code == 201
    assert dup_imp.json()["valid_rows"] == 0
    assert dup_imp.json()["duplicate_rows"] == imp_b.json()["valid_rows"]

    # 7. Run automated reconciliation
    rec = client.post(
        "/api/v1/reconciliation/run",
        headers=headers,
        json={"bank_account_id": account_id, "amount_tolerance": 0.05, "date_tolerance_days": 3},
    )
    assert rec.status_code == 201, rec.text
    session_data = rec.json()
    assert session_data["status"] == "completed"
    assert session_data["matched_count"] >= 50
    assert session_data["unmatched_bank_count"] > 0
    assert session_data["match_rate"] > 60.0

    matches = client.get(f"/api/v1/reconciliation/sessions/{session_data['id']}/matches", headers=headers)
    assert matches.status_code == 200
    assert len(matches.json()) > 0

    # 8. Run ML + rule-based anomaly detection
    anom_run = client.post(
        "/api/v1/anomalies/detect",
        headers=headers,
        json={"bank_account_id": account_id, "contamination": 0.06},
    )
    assert anom_run.status_code == 200, anom_run.text
    assert anom_run.json()["flagged_records"] > 0

    anomalies = client.get("/api/v1/anomalies", headers=headers)
    assert anomalies.status_code == 200
    anom_list = anomalies.json()
    assert len(anom_list) > 0

    # Update anomaly review status
    first_id = anom_list[0]["id"]
    upd = client.patch(
        f"/api/v1/anomalies/{first_id}",
        headers=headers,
        json={"review_status": "under_review", "reviewer_notes": "Checking invoice."},
    )
    assert upd.status_code == 200
    assert upd.json()["review_status"] == "under_review"

    # 9. Verify analytics APIs
    summary = client.get("/api/v1/analytics/summary", headers=headers)
    assert summary.status_code == 200
    assert summary.json()["total_bank_transactions"] == imp_b.json()["valid_rows"]

    trends = client.get("/api/v1/analytics/trends?granularity=monthly", headers=headers)
    assert trends.status_code == 200
    assert len(trends.json()) >= 1

    cats = client.get("/api/v1/analytics/categories", headers=headers)
    assert cats.status_code == 200
    assert len(cats.json()) >= 1

    # 10. Generate Excel and PDF reports & download
    for fmt in ("excel", "pdf"):
        rpt = client.post(
            "/api/v1/reports/generate",
            headers=headers,
            json={"title": f"Test {fmt.upper()} Report", "report_format": fmt, "session_id": session_data["id"]},
        )
        assert rpt.status_code == 201, rpt.text
        rpt_id = rpt.json()["id"]
        assert rpt.json()["file_size_bytes"] > 0
        dl = client.get(f"/api/v1/reports/{rpt_id}/download", headers=headers)
        assert dl.status_code == 200
        assert len(dl.content) > 100

    # 11. Query AI Finance Assistant (deterministic fallback so test does not require running Ollama)
    ai_resp = client.post(
        "/api/v1/assistant/query",
        headers=headers,
        json={"question": "Summarize the flagged anomalies", "use_ollama": False},
    )
    assert ai_resp.status_code == 200, ai_resp.text
    assert "not confirmed fraud" in ai_resp.json()["answer"].lower()

    # 12. Verify audit logs recorded actions
    logs = client.get("/api/v1/audit/logs", headers=headers)
    assert logs.status_code == 200
    actions = {entry["action"] for entry in logs.json()}
    assert {"USER_REGISTER", "USER_LOGIN", "ACCOUNT_CREATE", "FILE_IMPORT", "RECONCILIATION_RUN", "ANOMALY_DETECTION_RUN", "REPORT_GENERATE"}.issubset(actions)
