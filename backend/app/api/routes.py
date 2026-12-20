"""API v1 routers for FinRecon AI."""
from __future__ import annotations

from pathlib import Path
from typing import Any

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, Request, UploadFile, status
from fastapi.responses import FileResponse
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, require_roles
from app.core.config import get_settings
from app.core.database import get_db
from app.core.security import create_access_token, hash_password, verify_password
from app.ml.anomaly_detector import run_anomaly_detection
from app.models.entities import (
    AnomalyRecord,
    AnomalyReviewStatus,
    AnomalySeverity,
    AuditLog,
    BankAccount,
    FinancialTransaction,
    GeneratedReport,
    ImportBatch,
    ImportSourceType,
    LedgerEntry,
    MatchType,
    ReconItemStatus,
    ReconciliationMatch,
    ReconciliationSession,
    User,
    UserRole,
)
from app.schemas.schemas import (
    AnomalyDetectRequest,
    AnomalyRecordOut,
    AnomalyReviewUpdate,
    AssistantQueryRequest,
    AssistantQueryResponse,
    AuditLogOut,
    BankAccountCreate,
    BankAccountOut,
    FinancialTransactionOut,
    GeneratedReportOut,
    ImportBatchOut,
    LedgerEntryOut,
    ReconciliationMatchOut,
    ReconciliationRunRequest,
    ReconciliationSessionOut,
    ReportCreateRequest,
    TokenResponse,
    UserLogin,
    UserOut,
    UserRegister,
)
from app.services.ai_assistant_service import answer_financial_question
from app.services.analytics_service import (
    get_analytics_summary,
    get_category_breakdown,
    get_transaction_trends,
)
from app.services.import_service import ingest_financial_file
from app.services.reconciliation_service import run_reconciliation
from app.services.report_service import create_report
from app.utils.audit import write_audit_log

api_router = APIRouter()

# ---------------------------------------------------------------------------
# Health
# ---------------------------------------------------------------------------
health_router = APIRouter(tags=["Health"])


@health_router.get("/health")
def health_check() -> dict[str, Any]:
    settings = get_settings()
    return {"status": "ok", "service": settings.APP_NAME, "environment": settings.APP_ENV}


# ---------------------------------------------------------------------------
# Authentication & Users
# ---------------------------------------------------------------------------
auth_router = APIRouter(prefix="/auth", tags=["Authentication"])


@auth_router.post("/register", response_model=UserOut, status_code=status.HTTP_201_CREATED)
def register_user(payload: UserRegister, request: Request, db: Session = Depends(get_db)) -> User:
    existing = db.scalars(select(User).where(User.email == payload.email.lower().strip())).first()
    if existing:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Email is already registered.")
    user = User(
        email=payload.email.lower().strip(),
        full_name=payload.full_name.strip(),
        hashed_password=hash_password(payload.password),
        role=payload.role,
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    write_audit_log(
        db,
        action="USER_REGISTER",
        entity_type="user",
        entity_id=user.id,
        user_id=user.id,
        ip_address=request.client.host if request.client else None,
        details={"email": user.email, "role": user.role.value},
    )
    return user


@auth_router.post("/login", response_model=TokenResponse)
def login_user(payload: UserLogin, request: Request, db: Session = Depends(get_db)) -> TokenResponse:
    user = db.scalars(select(User).where(User.email == payload.email.lower().strip())).first()
    if not user or not verify_password(payload.password, user.hashed_password):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid email or password.")
    if not user.is_active:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="User account is inactive.")
    settings = get_settings()
    token = create_access_token(subject=str(user.id), role=user.role.value)
    write_audit_log(
        db,
        action="USER_LOGIN",
        entity_type="user",
        entity_id=user.id,
        user_id=user.id,
        ip_address=request.client.host if request.client else None,
    )
    return TokenResponse(
        access_token=token,
        expires_in_minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES,
        user=UserOut.model_validate(user),
    )


@auth_router.get("/me", response_model=UserOut)
def get_me(current_user: User = Depends(get_current_user)) -> User:
    return current_user


# ---------------------------------------------------------------------------
# Bank Accounts
# ---------------------------------------------------------------------------
accounts_router = APIRouter(prefix="/accounts", tags=["Bank Accounts"])


@accounts_router.post("", response_model=BankAccountOut, status_code=status.HTTP_201_CREATED)
def create_bank_account(
    payload: BankAccountCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(UserRole.ADMIN, UserRole.ANALYST)),
) -> BankAccount:
    existing = db.scalars(
        select(BankAccount).where(BankAccount.account_number == payload.account_number.strip())
    ).first()
    if existing:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Account number already exists.")
    account = BankAccount(
        account_name=payload.account_name.strip(),
        account_number=payload.account_number.strip(),
        bank_name=payload.bank_name.strip(),
        currency=payload.currency.upper(),
        current_balance=payload.current_balance,
    )
    db.add(account)
    db.commit()
    db.refresh(account)
    write_audit_log(
        db, action="ACCOUNT_CREATE", entity_type="bank_account", entity_id=account.id, user_id=current_user.id
    )
    return account


@accounts_router.get("", response_model=list[BankAccountOut])
def list_bank_accounts(
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
) -> list[BankAccount]:
    return list(db.scalars(select(BankAccount).order_by(BankAccount.id)).all())


# ---------------------------------------------------------------------------
# Data Import
# ---------------------------------------------------------------------------
imports_router = APIRouter(prefix="/imports", tags=["Data Import"])


@imports_router.post("/upload", response_model=ImportBatchOut, status_code=status.HTTP_201_CREATED)
async def upload_financial_file(
    source_type: ImportSourceType = Form(...),
    bank_account_id: int = Form(...),
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(UserRole.ADMIN, UserRole.ANALYST)),
) -> ImportBatch:
    content = await file.read()
    batch = ingest_financial_file(
        db,
        content=content,
        filename=file.filename or "upload.csv",
        source_type=source_type,
        bank_account_id=bank_account_id,
        user_id=current_user.id,
    )
    write_audit_log(
        db,
        action="FILE_IMPORT",
        entity_type="import_batch",
        entity_id=batch.id,
        user_id=current_user.id,
        details={
            "batch_code": batch.batch_code,
            "source_type": source_type.value,
            "valid_rows": batch.valid_rows,
            "duplicate_rows": batch.duplicate_rows,
            "invalid_rows": batch.invalid_rows,
        },
    )
    return batch


@imports_router.get("/history", response_model=list[ImportBatchOut])
def list_import_history(
    limit: int = Query(default=50, ge=1, le=200),
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
) -> list[ImportBatch]:
    return list(
        db.scalars(select(ImportBatch).order_by(ImportBatch.created_at.desc()).limit(limit)).all()
    )


# ---------------------------------------------------------------------------
# Transactions & Ledger
# ---------------------------------------------------------------------------
transactions_router = APIRouter(prefix="/transactions", tags=["Transactions & Ledger"])


@transactions_router.get("/bank", response_model=list[FinancialTransactionOut])
def list_bank_transactions(
    bank_account_id: int | None = None,
    reconciliation_status: ReconItemStatus | None = None,
    only_anomalies: bool = False,
    limit: int = Query(default=100, ge=1, le=500),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
) -> list[FinancialTransaction]:
    q = select(FinancialTransaction)
    if bank_account_id is not None:
        q = q.where(FinancialTransaction.bank_account_id == bank_account_id)
    if reconciliation_status is not None:
        q = q.where(FinancialTransaction.reconciliation_status == reconciliation_status)
    if only_anomalies:
        q = q.where(FinancialTransaction.is_anomaly.is_(True))
    q = q.order_by(FinancialTransaction.transaction_date.desc(), FinancialTransaction.id.desc())
    return list(db.scalars(q.offset(offset).limit(limit)).all())


@transactions_router.get("/ledger", response_model=list[LedgerEntryOut])
def list_ledger_entries(
    bank_account_id: int | None = None,
    reconciliation_status: ReconItemStatus | None = None,
    limit: int = Query(default=100, ge=1, le=500),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
) -> list[LedgerEntry]:
    q = select(LedgerEntry)
    if bank_account_id is not None:
        q = q.where(LedgerEntry.bank_account_id == bank_account_id)
    if reconciliation_status is not None:
        q = q.where(LedgerEntry.reconciliation_status == reconciliation_status)
    q = q.order_by(LedgerEntry.entry_date.desc(), LedgerEntry.id.desc())
    return list(db.scalars(q.offset(offset).limit(limit)).all())


# ---------------------------------------------------------------------------
# Reconciliation Engine
# ---------------------------------------------------------------------------
recon_router = APIRouter(prefix="/reconciliation", tags=["Reconciliation"])


@recon_router.post("/run", response_model=ReconciliationSessionOut, status_code=status.HTTP_201_CREATED)
def trigger_reconciliation(
    payload: ReconciliationRunRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(UserRole.ADMIN, UserRole.ANALYST)),
) -> ReconciliationSession:
    session = run_reconciliation(
        db,
        bank_account_id=payload.bank_account_id,
        period_start=payload.period_start,
        period_end=payload.period_end,
        amount_tolerance=payload.amount_tolerance,
        date_tolerance_days=payload.date_tolerance_days,
        fuzzy_threshold=payload.fuzzy_threshold,
        user_id=current_user.id,
    )
    write_audit_log(
        db,
        action="RECONCILIATION_RUN",
        entity_type="reconciliation_session",
        entity_id=session.id,
        user_id=current_user.id,
        details={"session_code": session.session_code, "match_rate": session.match_rate},
    )
    return session


@recon_router.get("/sessions", response_model=list[ReconciliationSessionOut])
def list_reconciliation_sessions(
    limit: int = Query(default=50, ge=1, le=200),
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
) -> list[ReconciliationSession]:
    return list(
        db.scalars(
            select(ReconciliationSession).order_by(ReconciliationSession.started_at.desc()).limit(limit)
        ).all()
    )


@recon_router.get("/sessions/{session_id}", response_model=ReconciliationSessionOut)
def get_reconciliation_session(
    session_id: int,
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
) -> ReconciliationSession:
    session = db.get(ReconciliationSession, session_id)
    if not session:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Reconciliation session not found.")
    return session


@recon_router.get("/sessions/{session_id}/matches", response_model=list[ReconciliationMatchOut])
def list_session_matches(
    session_id: int,
    match_type: MatchType | None = None,
    limit: int = Query(default=200, ge=1, le=1000),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
) -> list[ReconciliationMatch]:
    session = db.get(ReconciliationSession, session_id)
    if not session:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Reconciliation session not found.")
    q = select(ReconciliationMatch).where(ReconciliationMatch.session_id == session_id)
    if match_type is not None:
        q = q.where(ReconciliationMatch.match_type == match_type)
    return list(db.scalars(q.offset(offset).limit(limit)).all())


# ---------------------------------------------------------------------------
# Anomaly Detection
# ---------------------------------------------------------------------------
anomalies_router = APIRouter(prefix="/anomalies", tags=["Anomaly Detection"])


@anomalies_router.post("/detect")
def trigger_anomaly_detection(
    payload: AnomalyDetectRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(UserRole.ADMIN, UserRole.ANALYST)),
) -> dict[str, Any]:
    result = run_anomaly_detection(
        db,
        bank_account_id=payload.bank_account_id,
        contamination=payload.contamination,
        clear_existing=payload.clear_existing,
    )
    write_audit_log(
        db,
        action="ANOMALY_DETECTION_RUN",
        entity_type="anomaly_records",
        user_id=current_user.id,
        details=result,
    )
    return result


@anomalies_router.get("", response_model=list[AnomalyRecordOut])
def list_anomalies(
    severity: AnomalySeverity | None = None,
    review_status: AnomalyReviewStatus | None = None,
    limit: int = Query(default=100, ge=1, le=500),
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
) -> list[AnomalyRecord]:
    q = select(AnomalyRecord)
    if severity is not None:
        q = q.where(AnomalyRecord.severity == severity)
    if review_status is not None:
        q = q.where(AnomalyRecord.review_status == review_status)
    q = q.order_by(AnomalyRecord.anomaly_score.desc(), AnomalyRecord.detected_at.desc())
    return list(db.scalars(q.limit(limit)).all())


@anomalies_router.patch("/{anomaly_id}", response_model=AnomalyRecordOut)
def update_anomaly_review(
    anomaly_id: int,
    payload: AnomalyReviewUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(UserRole.ADMIN, UserRole.ANALYST, UserRole.AUDITOR)),
) -> AnomalyRecord:
    record = db.get(AnomalyRecord, anomaly_id)
    if not record:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Anomaly record not found.")
    record.review_status = payload.review_status
    record.reviewer_notes = payload.reviewer_notes
    db.commit()
    db.refresh(record)
    write_audit_log(
        db,
        action="ANOMALY_REVIEW_UPDATE",
        entity_type="anomaly_record",
        entity_id=record.id,
        user_id=current_user.id,
        details={"review_status": payload.review_status.value},
    )
    return record


# ---------------------------------------------------------------------------
# Analytics
# ---------------------------------------------------------------------------
analytics_router = APIRouter(prefix="/analytics", tags=["Analytics"])


@analytics_router.get("/summary")
def analytics_summary(
    bank_account_id: int | None = None,
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
) -> dict[str, Any]:
    return get_analytics_summary(db, bank_account_id=bank_account_id)


@analytics_router.get("/trends")
def analytics_trends(
    granularity: str = Query(default="daily", pattern="^(daily|monthly)$"),
    bank_account_id: int | None = None,
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
) -> list[dict[str, Any]]:
    return get_transaction_trends(db, granularity=granularity, bank_account_id=bank_account_id)


@analytics_router.get("/categories")
def analytics_categories(
    bank_account_id: int | None = None,
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
) -> list[dict[str, Any]]:
    return get_category_breakdown(db, bank_account_id=bank_account_id)


# ---------------------------------------------------------------------------
# Reports
# ---------------------------------------------------------------------------
reports_router = APIRouter(prefix="/reports", tags=["Reports"])


@reports_router.post("/generate", response_model=GeneratedReportOut, status_code=status.HTTP_201_CREATED)
def generate_report_endpoint(
    payload: ReportCreateRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(UserRole.ADMIN, UserRole.ANALYST, UserRole.AUDITOR)),
) -> GeneratedReport:
    report = create_report(
        db,
        title=payload.title,
        report_format=payload.report_format,
        session_id=payload.session_id,
        user_id=current_user.id,
    )
    write_audit_log(
        db,
        action="REPORT_GENERATE",
        entity_type="generated_report",
        entity_id=report.id,
        user_id=current_user.id,
        details={"report_code": report.report_code, "format": report.report_format.value},
    )
    return report


@reports_router.get("", response_model=list[GeneratedReportOut])
def list_reports(
    limit: int = Query(default=50, ge=1, le=200),
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
) -> list[GeneratedReport]:
    return list(
        db.scalars(select(GeneratedReport).order_by(GeneratedReport.created_at.desc()).limit(limit)).all()
    )


@reports_router.get("/{report_id}/download")
def download_report(
    report_id: int,
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
) -> FileResponse:
    report = db.get(GeneratedReport, report_id)
    if not report:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Report not found.")
    path = Path(report.file_path)
    if not path.exists():
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Report file missing on disk.")
    media_type = (
        "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
        if report.report_format.value == "excel"
        else "application/pdf"
    )
    return FileResponse(path=str(path), filename=report.file_name, media_type=media_type)


# ---------------------------------------------------------------------------
# AI Finance Assistant
# ---------------------------------------------------------------------------
assistant_router = APIRouter(prefix="/assistant", tags=["AI Finance Assistant"])


@assistant_router.post("/query", response_model=AssistantQueryResponse)
def query_assistant(
    payload: AssistantQueryRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> dict[str, Any]:
    result = answer_financial_question(
        db,
        question=payload.question,
        bank_account_id=payload.bank_account_id,
        use_ollama=payload.use_ollama,
    )
    write_audit_log(
        db,
        action="ASSISTANT_QUERY",
        entity_type="assistant",
        user_id=current_user.id,
        details={"used_ollama": result["used_ollama"], "model_used": result["model_used"]},
    )
    return result


# ---------------------------------------------------------------------------
# Audit Logs
# ---------------------------------------------------------------------------
audit_router = APIRouter(prefix="/audit", tags=["Audit Logs"])


@audit_router.get("/logs", response_model=list[AuditLogOut])
def list_audit_logs(
    limit: int = Query(default=100, ge=1, le=500),
    db: Session = Depends(get_db),
    _: User = Depends(require_roles(UserRole.ADMIN, UserRole.AUDITOR)),
) -> list[AuditLog]:
    return list(db.scalars(select(AuditLog).order_by(AuditLog.created_at.desc()).limit(limit)).all())


api_router.include_router(health_router)
api_router.include_router(auth_router)
api_router.include_router(accounts_router)
api_router.include_router(imports_router)
api_router.include_router(transactions_router)
api_router.include_router(recon_router)
api_router.include_router(anomalies_router)
api_router.include_router(analytics_router)
api_router.include_router(reports_router)
api_router.include_router(assistant_router)
api_router.include_router(audit_router)
