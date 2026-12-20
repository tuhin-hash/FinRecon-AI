"""Hybrid ML (Isolation Forest) + rule-based financial anomaly detector.

IMPORTANT: Flagged records indicate statistical or pattern-based anomalies that warrant
review. They are NOT confirmed fraud.
"""
from __future__ import annotations

from collections import Counter, defaultdict
from datetime import date
from pathlib import Path
from typing import Any

import joblib
import numpy as np
import pandas as pd
from sklearn.ensemble import IsolationForest
from sklearn.preprocessing import StandardScaler
from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.models.entities import (
    AnomalyRecord,
    AnomalySeverity,
    FinancialTransaction,
    TransactionDirection,
)


def _score_to_severity(score: float) -> AnomalySeverity:
    if score >= 0.85:
        return AnomalySeverity.CRITICAL
    if score >= 0.70:
        return AnomalySeverity.HIGH
    if score >= 0.50:
        return AnomalySeverity.MEDIUM
    return AnomalySeverity.LOW


def _build_feature_frame(txs: list[FinancialTransaction]) -> pd.DataFrame:
    daily_counts: Counter[date] = Counter(tx.transaction_date for tx in txs)
    cp_amounts: dict[str, list[float]] = defaultdict(list)
    for tx in txs:
        key = (tx.counterparty or "unknown").strip().lower()
        cp_amounts[key].append(float(tx.amount))

    rows: list[dict[str, Any]] = []
    all_amounts = np.array([float(tx.amount) for tx in txs], dtype=float)
    global_mean = float(np.mean(all_amounts)) if len(all_amounts) else 0.0
    global_std = float(np.std(all_amounts)) if len(all_amounts) else 1.0
    if global_std == 0.0:
        global_std = 1.0

    for tx in txs:
        amt = float(tx.amount)
        cp_key = (tx.counterparty or "unknown").strip().lower()
        cp_vals = cp_amounts[cp_key]
        cp_mean = float(np.mean(cp_vals)) if cp_vals else amt
        ratio_to_cp = amt / cp_mean if cp_mean > 0 else 1.0
        rows.append(
            {
                "tx_id": tx.id,
                "amount": amt,
                "log_amount": float(np.log1p(amt)),
                "z_score": (amt - global_mean) / global_std,
                "is_debit": 1.0 if tx.direction == TransactionDirection.DEBIT else 0.0,
                "day_of_week": float(tx.transaction_date.weekday()),
                "daily_tx_count": float(daily_counts[tx.transaction_date]),
                "cp_tx_count": float(len(cp_vals)),
                "amount_ratio_to_cp": float(ratio_to_cp),
                "is_round_large": 1.0 if (amt >= 1000 and amt % 500 == 0) else 0.0,
            }
        )
    return pd.DataFrame(rows)


def run_anomaly_detection(
    db: Session,
    *,
    bank_account_id: int | None = None,
    contamination: float = 0.05,
    clear_existing: bool = True,
) -> dict[str, Any]:
    query = select(FinancialTransaction)
    if bank_account_id is not None:
        query = query.where(FinancialTransaction.bank_account_id == bank_account_id)
    txs = list(db.scalars(query.order_by(FinancialTransaction.transaction_date, FinancialTransaction.id)).all())

    if not txs:
        return {"scanned": 0, "flagged_records": 0, "flagged_transactions": 0, "model_path": None}

    tx_by_id = {tx.id: tx for tx in txs}

    if clear_existing:
        tx_ids = [tx.id for tx in txs]
        db.execute(delete(AnomalyRecord).where(AnomalyRecord.transaction_id.in_(tx_ids)))
        for tx in txs:
            tx.is_anomaly = False

    df = _build_feature_frame(txs)
    feature_cols = [
        "log_amount",
        "z_score",
        "is_debit",
        "day_of_week",
        "daily_tx_count",
        "cp_tx_count",
        "amount_ratio_to_cp",
        "is_round_large",
    ]

    records: list[AnomalyRecord] = []
    flagged_tx_ids: set[int] = set()
    model_path: str | None = None

    # 1. Isolation Forest ML anomaly detection (requires >= 15 transactions)
    if len(txs) >= 15:
        X = df[feature_cols].fillna(0.0).to_numpy(dtype=float)
        scaler = StandardScaler()
        X_scaled = scaler.fit_transform(X)

        iso = IsolationForest(
            n_estimators=150,
            contamination=min(max(contamination, 0.01), 0.25),
            random_state=42,
        )
        preds = iso.fit_predict(X_scaled)
        raw_scores = -iso.decision_function(X_scaled)  # higher => more anomalous
        min_s, max_s = float(np.min(raw_scores)), float(np.max(raw_scores))
        denom = (max_s - min_s) if (max_s - min_s) > 1e-9 else 1.0
        norm_scores = (raw_scores - min_s) / denom

        settings = get_settings()
        settings.MODEL_DIR.mkdir(parents=True, exist_ok=True)
        artifact_path = settings.MODEL_DIR / "isolation_forest_latest.joblib"
        joblib.dump({"model": iso, "scaler": scaler, "features": feature_cols}, artifact_path)
        model_path = str(artifact_path)

        for idx, pred in enumerate(preds):
            if pred == -1:
                row = df.iloc[idx]
                tx = tx_by_id[int(row["tx_id"])]
                score = round(float(norm_scores[idx]), 4)
                reasons = []
                if abs(float(row["z_score"])) >= 2.2:
                    reasons.append(f"amount deviates sharply from baseline (z={row['z_score']:.2f})")
                if float(row["daily_tx_count"]) >= 6:
                    reasons.append(f"unusual same-day transaction volume ({int(row['daily_tx_count'])} txs)")
                if float(row["amount_ratio_to_cp"]) >= 2.5:
                    reasons.append(f"amount is {row['amount_ratio_to_cp']:.1f}x counterparty average")
                if not reasons:
                    reasons.append("multivariate pattern diverges from historical transaction cluster")

                records.append(
                    AnomalyRecord(
                        transaction_id=tx.id,
                        detector_type="isolation_forest",
                        anomaly_score=score,
                        severity=_score_to_severity(score),
                        reason_code="ML_OUTLIER",
                        explanation=(
                            f"Potential anomaly flagged for review (not confirmed fraud): "
                            + "; ".join(reasons) + "."
                        ),
                        feature_snapshot={
                            "amount": float(tx.amount),
                            "z_score": round(float(row["z_score"]), 3),
                            "daily_tx_count": int(row["daily_tx_count"]),
                            "amount_ratio_to_cp": round(float(row["amount_ratio_to_cp"]), 2),
                        },
                    )
                )
                flagged_tx_ids.add(tx.id)

    # 2. Rule-based: Potential duplicate payment detection
    seen_signatures: dict[tuple[Any, ...], list[FinancialTransaction]] = defaultdict(list)
    for tx in txs:
        sig = (
            tx.transaction_date,
            float(tx.amount),
            tx.direction,
            (tx.counterparty or "").strip().lower(),
        )
        seen_signatures[sig].append(tx)

    for sig, group in seen_signatures.items():
        if len(group) > 1:
            for tx in group[1:]:
                records.append(
                    AnomalyRecord(
                        transaction_id=tx.id,
                        detector_type="rule_based",
                        anomaly_score=0.88,
                        severity=AnomalySeverity.HIGH,
                        reason_code="POTENTIAL_DUPLICATE",
                        explanation=(
                            f"Potential duplicate payment detected for review: matches date {tx.transaction_date}, "
                            f"amount {float(tx.amount):.2f}, direction {tx.direction.value}, and counterparty "
                            f"'{tx.counterparty or 'unknown'}' ({len(group)} identical occurrences)."
                        ),
                        feature_snapshot={"duplicate_group_size": len(group), "amount": float(tx.amount)},
                    )
                )
                flagged_tx_ids.add(tx.id)

    # 3. Rule-based: High-frequency same-day burst
    daily_groups: dict[date, list[FinancialTransaction]] = defaultdict(list)
    for tx in txs:
        daily_groups[tx.transaction_date].append(tx)

    for d, group in daily_groups.items():
        if len(group) >= 7:
            for tx in group:
                records.append(
                    AnomalyRecord(
                        transaction_id=tx.id,
                        detector_type="rule_based",
                        anomaly_score=0.72,
                        severity=AnomalySeverity.HIGH,
                        reason_code="FREQUENCY_SPIKE",
                        explanation=(
                            f"Unusual transaction frequency on {d}: {len(group)} bank transactions recorded "
                            f"on a single day. Flagged for operational review."
                        ),
                        feature_snapshot={"daily_tx_count": len(group), "date": d.isoformat()},
                    )
                )
                flagged_tx_ids.add(tx.id)

    # 4. Rule-based: High-value z-score outlier (>= 3.5 sigma)
    for _, row in df.iterrows():
        z = float(row["z_score"])
        if z >= 3.5:
            tx = tx_by_id[int(row["tx_id"])]
            records.append(
                AnomalyRecord(
                    transaction_id=tx.id,
                    detector_type="rule_based",
                    anomaly_score=0.92,
                    severity=AnomalySeverity.CRITICAL,
                    reason_code="EXTREME_AMOUNT",
                    explanation=(
                        f"Extreme transaction amount (${float(tx.amount):,.2f}, z-score={z:.2f}) significantly "
                        f"exceeds normal distribution. Flagged for verification."
                    ),
                    feature_snapshot={"amount": float(tx.amount), "z_score": round(z, 3)},
                )
            )
            flagged_tx_ids.add(tx.id)

    for tx_id in flagged_tx_ids:
        tx_by_id[tx_id].is_anomaly = True

    db.add_all(records)
    db.commit()

    return {
        "scanned": len(txs),
        "flagged_records": len(records),
        "flagged_transactions": len(flagged_tx_ids),
        "model_path": model_path,
    }
