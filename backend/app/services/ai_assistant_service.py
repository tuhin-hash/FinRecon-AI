"""Database-grounded AI Finance Assistant with local Ollama integration."""
from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

import httpx
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.models.entities import AnomalyRecord, FinancialTransaction, ReconItemStatus
from app.services.analytics_service import get_analytics_summary


def _build_grounded_context(db: Session, bank_account_id: int | None = None) -> dict[str, Any]:
    summary = get_analytics_summary(db, bank_account_id=bank_account_id)
    top_anomalies = list(
        db.scalars(
            select(AnomalyRecord).order_by(AnomalyRecord.anomaly_score.desc()).limit(5)
        ).all()
    )
    unmatched_txs = list(
        db.scalars(
            select(FinancialTransaction)
            .where(FinancialTransaction.reconciliation_status == ReconItemStatus.UNMATCHED)
            .order_by(FinancialTransaction.amount.desc())
            .limit(5)
        ).all()
    )
    return {
        "summary": summary,
        "top_anomalies": [
            {
                "id": a.id,
                "reason_code": a.reason_code,
                "severity": a.severity.value,
                "score": a.anomaly_score,
                "explanation": a.explanation,
            }
            for a in top_anomalies
        ],
        "largest_unmatched_count": len(unmatched_txs),
        "largest_unmatched_sample": [
            {
                "external_tx_id": tx.external_tx_id,
                "date": tx.transaction_date.isoformat(),
                "amount": float(tx.amount),
                "direction": tx.direction.value,
                "category": tx.category,
            }
            for tx in unmatched_txs
        ],
    }


def _deterministic_fallback(question: str, ctx: dict[str, Any]) -> str:
    s = ctx["summary"]
    q = question.lower()
    if "anomal" in q or "suspicious" in q or "duplicate" in q:
        lines = [
            f"Based on the current database, there are {s['total_anomalies']} flagged anomaly records "
            f"across {s['flagged_transactions']} transactions "
            f"(critical: {s['anomaly_severity_distribution'].get('critical', 0)}, "
            f"high: {s['anomaly_severity_distribution'].get('high', 0)}, "
            f"medium: {s['anomaly_severity_distribution'].get('medium', 0)}). "
            "These flags indicate statistical or pattern outliers for review, not confirmed fraud."
        ]
        for a in ctx["top_anomalies"][:3]:
            lines.append(f"- [{a['severity'].upper()}] {a['reason_code']} (score {a['score']:.2f}): {a['explanation']}")
        return "\n".join(lines)
    if "unmatched" in q or "discrepanc" in q or "recon" in q:
        lines = [
            f"Reconciliation status: {s['matched_count']} matched, {s['partially_matched_count']} partial, "
            f"and {s['unmatched_count']} unmatched out of {s['total_bank_transactions']} bank transactions "
            f"({s['reconciliation_success_rate']:.2f}% success rate). "
            f"Outstanding unmatched amount: ${s['unmatched_amount']:,.2f}."
        ]
        for tx in ctx["largest_unmatched_sample"][:3]:
            lines.append(
                f"- {tx['external_tx_id']} ({tx['date']}): ${tx['amount']:,.2f} {tx['direction']} [{tx['category'] or 'N/A'}]"
            )
        return "\n".join(lines)
    return (
        f"Financial Summary (grounded in DB): {s['total_bank_transactions']} bank transactions totaling "
        f"${s['total_transaction_volume']:,.2f} (credits: ${s['total_credits']:,.2f}, "
        f"debits: ${s['total_debits']:,.2f}, net: ${s['net_cash_flow']:,.2f}). "
        f"Reconciliation success rate is {s['reconciliation_success_rate']:.2f}% with "
        f"${s['unmatched_amount']:,.2f} unmatched and {s['total_anomalies']} anomaly records flagged for review."
    )


def answer_financial_question(
    db: Session,
    *,
    question: str,
    bank_account_id: int | None = None,
    use_ollama: bool = True,
) -> dict[str, Any]:
    settings = get_settings()
    ctx = _build_grounded_context(db, bank_account_id=bank_account_id)

    if use_ollama:
        prompt = (
            "You are FinRecon AI, a careful financial reconciliation analyst. "
            "Answer ONLY using the database metrics below. Do not invent numbers. "
            "Never call anomalies confirmed fraud; describe them as flagged for review.\n\n"
            f"Database context:\n{ctx}\n\n"
            f"User question: {question}\n\n"
            "Provide a concise, accurate response."
        )
        try:
            with httpx.Client(timeout=settings.OLLAMA_TIMEOUT_SECONDS) as client:
                resp = client.post(
                    f"{settings.OLLAMA_BASE_URL.rstrip('/')}/api/generate",
                    json={"model": settings.OLLAMA_MODEL, "prompt": prompt, "stream": False},
                )
                if resp.status_code == 200:
                    data = resp.json()
                    text = (data.get("response") or "").strip()
                    if text:
                        return {
                            "answer": text,
                            "model_used": settings.OLLAMA_MODEL,
                            "used_ollama": True,
                            "context_summary": ctx["summary"],
                            "generated_at": datetime.now(timezone.utc),
                        }
        except Exception:
            pass

    return {
        "answer": _deterministic_fallback(question, ctx),
        "model_used": "db-grounded-analytical-fallback",
        "used_ollama": False,
        "context_summary": ctx["summary"],
        "generated_at": datetime.now(timezone.utc),
    }
