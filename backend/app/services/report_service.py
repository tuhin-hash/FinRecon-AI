"""Automated Excel and PDF report generator."""
from __future__ import annotations

import uuid
from datetime import datetime, timezone
from pathlib import Path

from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill
from reportlab.lib import colors
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.models.entities import (
    AnomalyRecord,
    FinancialTransaction,
    GeneratedReport,
    ReconItemStatus,
    ReconciliationSession,
    ReportFormat,
)
from app.services.analytics_service import get_analytics_summary


def generate_excel_report(
    db: Session,
    *,
    title: str,
    output_path: Path,
    session_id: int | None = None,
) -> None:
    wb = Workbook()
    ws_summary = wb.active
    ws_summary.title = "Executive Summary"

    header_fill = PatternFill(start_color="0F172A", end_color="0F172A", fill_type="solid")
    header_font = Font(color="FFFFFF", bold=True)

    summary = get_analytics_summary(db)
    ws_summary.append([title])
    ws_summary["A1"].font = Font(size=14, bold=True)
    ws_summary.append(["Generated At (UTC)", datetime.now(timezone.utc).isoformat()])
    ws_summary.append([])
    ws_summary.append(["Metric", "Value"])
    for cell in ws_summary[4]:
        cell.fill = header_fill
        cell.font = header_font

    for k, v in summary.items():
        if isinstance(v, dict):
            for sk, sv in v.items():
                ws_summary.append([f"{k}.{sk}", sv])
        else:
            ws_summary.append([k, v])

    ws_unmatched = wb.create_sheet("Unmatched Transactions")
    headers = ["TX ID", "Date", "Amount", "Direction", "Reference", "Counterparty", "Category", "Description"]
    ws_unmatched.append(headers)
    for cell in ws_unmatched[1]:
        cell.fill = header_fill
        cell.font = header_font

    unmatched = list(
        db.scalars(
            select(FinancialTransaction).where(
                FinancialTransaction.reconciliation_status != ReconItemStatus.MATCHED
            )
        ).all()
    )
    for tx in unmatched:
        ws_unmatched.append([
            tx.external_tx_id,
            tx.transaction_date.isoformat(),
            float(tx.amount),
            tx.direction.value,
            tx.reference_id or "",
            tx.counterparty or "",
            tx.category or "",
            tx.description,
        ])

    ws_anom = wb.create_sheet("Anomalies")
    a_headers = ["Anomaly ID", "Transaction DB ID", "Detector", "Score", "Severity", "Reason", "Explanation", "Status"]
    ws_anom.append(a_headers)
    for cell in ws_anom[1]:
        cell.fill = header_fill
        cell.font = header_font

    anomalies = list(db.scalars(select(AnomalyRecord).order_by(AnomalyRecord.anomaly_score.desc())).all())
    for a in anomalies:
        ws_anom.append([
            a.id,
            a.transaction_id,
            a.detector_type,
            a.anomaly_score,
            a.severity.value,
            a.reason_code,
            a.explanation,
            a.review_status.value,
        ])

    if session_id is not None:
        session = db.get(ReconciliationSession, session_id)
        if session:
            ws_sess = wb.create_sheet("Reconciliation Session")
            ws_sess.append(["Field", "Value"])
            for cell in ws_sess[1]:
                cell.fill = header_fill
                cell.font = header_font
            for label, val in [
                ("Session Code", session.session_code),
                ("Status", session.status.value),
                ("Total Bank TX", session.total_bank_tx),
                ("Total Ledger Entries", session.total_ledger_entries),
                ("Matched Count", session.matched_count),
                ("Partial Count", session.partial_count),
                ("Unmatched Bank Count", session.unmatched_bank_count),
                ("Unmatched Ledger Count", session.unmatched_ledger_count),
                ("Match Rate (%)", session.match_rate),
                ("Summary", session.summary_notes or ""),
            ]:
                ws_sess.append([label, val])

    for ws in wb.worksheets:
        for col in ws.columns:
            max_len = max((len(str(c.value or "")) for c in col[:100]), default=10)
            ws.column_dimensions[col[0].column_letter].width = min(max_len + 3, 45)

    wb.save(output_path)


def generate_pdf_report(
    db: Session,
    *,
    title: str,
    output_path: Path,
    session_id: int | None = None,
) -> None:
    doc = SimpleDocTemplate(str(output_path), pagesize=letter)
    styles = getSampleStyleSheet()
    elements = [
        Paragraph(title, styles["Title"]),
        Paragraph(
            f"Generated at: {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M UTC')}",
            styles["Normal"],
        ),
        Spacer(1, 14),
    ]

    summary = get_analytics_summary(db)
    summary_rows = [
        ["Metric", "Value"],
        ["Total Bank Transactions", str(summary["total_bank_transactions"])],
        ["Total Ledger Entries", str(summary["total_ledger_entries"])],
        ["Total Transaction Volume", f"${summary['total_transaction_volume']:,.2f}"],
        ["Matched Amount", f"${summary['matched_amount']:,.2f}"],
        ["Unmatched Amount", f"${summary['unmatched_amount']:,.2f}"],
        ["Reconciliation Success Rate", f"{summary['reconciliation_success_rate']:.2f}%"],
        ["Flagged Anomalies", str(summary["total_anomalies"])],
    ]
    tbl = Table(summary_rows, colWidths=[240, 220])
    tbl.setStyle(
        TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#0F172A")),
            ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
            ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
            ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
            ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#F1F5F9")]),
            ("PADDING", (0, 0), (-1, -1), 6),
        ])
    )
    elements.append(Paragraph("Financial Summary", styles["Heading2"]))
    elements.append(tbl)
    elements.append(Spacer(1, 16))

    unmatched = list(
        db.scalars(
            select(FinancialTransaction)
            .where(FinancialTransaction.reconciliation_status != ReconItemStatus.MATCHED)
            .limit(20)
        ).all()
    )
    elements.append(Paragraph(f"Unmatched Transactions (showing up to {len(unmatched)})", styles["Heading2"]))
    if unmatched:
        u_rows = [["TX ID", "Date", "Amount", "Direction", "Counterparty"]]
        for tx in unmatched:
            u_rows.append([
                tx.external_tx_id,
                tx.transaction_date.isoformat(),
                f"${float(tx.amount):,.2f}",
                tx.direction.value,
                (tx.counterparty or "")[:28],
            ])
        u_tbl = Table(u_rows, colWidths=[90, 80, 90, 65, 165])
        u_tbl.setStyle(
            TableStyle([
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#0F766E")),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("GRID", (0, 0), (-1, -1), 0.4, colors.grey),
                ("FONTSIZE", (0, 0), (-1, -1), 8),
                ("PADDING", (0, 0), (-1, -1), 4),
            ])
        )
        elements.append(u_tbl)
    else:
        elements.append(Paragraph("No unmatched transactions found.", styles["Normal"]))

    elements.append(Spacer(1, 16))
    anomalies = list(
        db.scalars(
            select(AnomalyRecord).order_by(AnomalyRecord.anomaly_score.desc()).limit(15)
        ).all()
    )
    elements.append(Paragraph(f"Top Flagged Anomalies (showing up to {len(anomalies)})", styles["Heading2"]))
    if anomalies:
        a_rows = [["ID", "TX DB ID", "Severity", "Reason", "Score"]]
        for a in anomalies:
            a_rows.append([str(a.id), str(a.transaction_id), a.severity.value, a.reason_code, f"{a.anomaly_score:.2f}"])
        a_tbl = Table(a_rows, colWidths=[50, 70, 90, 170, 80])
        a_tbl.setStyle(
            TableStyle([
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#C2410C")),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("GRID", (0, 0), (-1, -1), 0.4, colors.grey),
                ("FONTSIZE", (0, 0), (-1, -1), 8),
                ("PADDING", (0, 0), (-1, -1), 4),
            ])
        )
        elements.append(a_tbl)
    else:
        elements.append(Paragraph("No anomalies currently flagged.", styles["Normal"]))

    doc.build(elements)


def create_report(
    db: Session,
    *,
    title: str,
    report_format: ReportFormat,
    session_id: int | None = None,
    user_id: int | None = None,
) -> GeneratedReport:
    settings = get_settings()
    settings.REPORT_DIR.mkdir(parents=True, exist_ok=True)
    report_code = f"RPT-{uuid.uuid4().hex[:10].upper()}"
    ext = ".xlsx" if report_format == ReportFormat.EXCEL else ".pdf"
    file_name = f"{report_code}{ext}"
    file_path = settings.REPORT_DIR / file_name

    if report_format == ReportFormat.EXCEL:
        generate_excel_report(db, title=title, output_path=file_path, session_id=session_id)
    else:
        generate_pdf_report(db, title=title, output_path=file_path, session_id=session_id)

    record = GeneratedReport(
        report_code=report_code,
        title=title,
        report_format=report_format,
        session_id=session_id,
        generated_by=user_id,
        file_name=file_name,
        file_path=str(file_path),
        file_size_bytes=file_path.stat().st_size,
        parameters={"session_id": session_id},
    )
    db.add(record)
    db.commit()
    db.refresh(record)
    return record
