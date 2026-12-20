"""Synthetic financial dataset generator for FinRecon AI.

Generates realistic, purely synthetic bank statement and internal ledger CSV files
covering:
- Exact matches
- Date/amount tolerance matches (small fee/FX drift, 1-3 day settlement lag)
- Reference-based matches with slightly different descriptions
- Fuzzy description matches (missing reference ID)
- Unmatched bank transactions (bank charges, unexpected wires)
- Unmatched ledger entries (in-transit checks, unposted deposits)
- Duplicate payments
- Unusual high-value outlier amounts
- High-frequency burst transactions (for ML & rule-based anomaly detection)
"""
from __future__ import annotations

import argparse
import csv
import random
from datetime import date, timedelta
from pathlib import Path

VENDORS = [
    ("Apex Cloud Services", "Software & Cloud", "credit"),
    ("Meridian Logistics Ltd", "Logistics", "debit"),
    ("Northstar Payroll Corp", "Payroll", "debit"),
    ("BluePeak Office Supplies", "Operations", "debit"),
    ("Helios Energy Group", "Utilities", "debit"),
    ("Summit Consulting LLP", "Professional Services", "debit"),
    ("Vanguard Telecom Inc", "Telecommunications", "debit"),
    ("Crestline Insurance Co", "Insurance", "debit"),
    ("Horizon Retail Partners", "Client Revenue", "credit"),
    ("Sterling Enterprise Corp", "Client Revenue", "credit"),
    ("Pacific SaaS Holdings", "Client Revenue", "credit"),
    ("Cobalt Freight Systems", "Logistics", "debit"),
    ("Metro Facilities Mgmt", "Facilities", "debit"),
    ("Kestrel Security Group", "Security", "debit"),
]


def _rand_amount(category: str, rng: random.Random) -> float:
    ranges = {
        "Payroll": (18000, 65000),
        "Client Revenue": (4500, 48000),
        "Software & Cloud": (800, 9500),
        "Logistics": (400, 7200),
        "Utilities": (300, 2800),
        "Insurance": (1200, 8500),
        "Professional Services": (1500, 15000),
    }
    low, high = ranges.get(category, (120, 4200))
    return round(rng.uniform(low, high), 2)


def generate_datasets(
    output_dir: Path,
    count: int = 240,
    seed: int = 42,
    start_date: date | None = None,
) -> tuple[Path, Path]:
    rng = random.Random(seed)
    output_dir.mkdir(parents=True, exist_ok=True)
    if start_date is None:
        start_date = date.today() - timedelta(days=90)

    bank_rows: list[dict[str, str | float]] = []
    ledger_rows: list[dict[str, str | float]] = []

    tx_idx = 1
    le_idx = 1

    # 1. Generate paired transactions with varied reconciliation difficulty
    for i in range(count):
        vendor, category, direction = rng.choice(VENDORS)
        base_date = start_date + timedelta(days=rng.randint(0, 85))
        amount = _rand_amount(category, rng)
        ref_id = f"REF-{base_date.strftime('%Y%m')}-{1000 + i}"
        desc = f"{vendor} - {category} Invoice #{2000 + i}"

        roll = rng.random()
        if roll < 0.62:
            # Exact match
            b_date, b_amount, b_ref, b_desc = base_date, amount, ref_id, desc
            l_date, l_amount, l_ref, l_desc = base_date, amount, ref_id, desc
        elif roll < 0.77:
            # Tolerance match (1-3 day lag and tiny rounding/FX diff <= 0.04)
            b_date = base_date + timedelta(days=rng.randint(1, 3))
            b_amount = round(amount + rng.choice([-0.03, -0.02, 0.01, 0.03]), 2)
            b_ref, b_desc = ref_id, desc
            l_date, l_amount, l_ref, l_desc = base_date, amount, ref_id, desc
        elif roll < 0.87:
            # Reference match (slightly altered description)
            b_date = base_date + timedelta(days=rng.randint(0, 2))
            b_amount = amount
            b_ref = ref_id
            b_desc = f"ACH {vendor.upper()} PMT {ref_id}"
            l_date, l_amount, l_ref, l_desc = base_date, amount, ref_id, desc
        else:
            # Fuzzy match (missing reference on bank side, similar description)
            b_date = base_date + timedelta(days=rng.randint(0, 2))
            b_amount = amount
            b_ref = ""
            b_desc = f"{vendor} {category} INV {2000 + i}"
            l_date, l_amount, l_ref, l_desc = base_date, amount, ref_id, desc

        bank_rows.append(
            {
                "external_tx_id": f"BNK-{tx_idx:05d}",
                "reference_id": b_ref,
                "transaction_date": b_date.isoformat(),
                "value_date": b_date.isoformat(),
                "amount": f"{b_amount:.2f}",
                "direction": direction,
                "currency": "USD",
                "counterparty": vendor,
                "category": category,
                "description": b_desc,
            }
        )
        tx_idx += 1

        ledger_rows.append(
            {
                "ledger_entry_id": f"LDG-{le_idx:05d}",
                "reference_id": l_ref,
                "entry_date": l_date.isoformat(),
                "amount": f"{l_amount:.2f}",
                "direction": direction,
                "currency": "USD",
                "account_code": "4000" if direction == "credit" else "6100",
                "vendor_or_customer": vendor,
                "description": l_desc,
            }
        )
        le_idx += 1

    # 2. Unmatched bank items (fees, unexpected wire charges)
    for i in range(12):
        d = start_date + timedelta(days=rng.randint(5, 88))
        amt = round(rng.uniform(35.0, 2400.0), 2)
        bank_rows.append(
            {
                "external_tx_id": f"BNK-{tx_idx:05d}",
                "reference_id": f"FEE-{900 + i}",
                "transaction_date": d.isoformat(),
                "value_date": d.isoformat(),
                "amount": f"{amt:.2f}",
                "direction": "debit",
                "currency": "USD",
                "counterparty": "Global Bank Corp",
                "category": "Bank Fees",
                "description": f"Unposted bank wire/maintenance fee #{i + 1}",
            }
        )
        tx_idx += 1

    # 3. Unmatched ledger entries (in-transit payments / unposted checks)
    for i in range(10):
        vendor, category, direction = rng.choice(VENDORS)
        d = start_date + timedelta(days=rng.randint(60, 89))
        amt = round(rng.uniform(500.0, 9800.0), 2)
        ledger_rows.append(
            {
                "ledger_entry_id": f"LDG-{le_idx:05d}",
                "reference_id": f"TRN-{800 + i}",
                "entry_date": d.isoformat(),
                "amount": f"{amt:.2f}",
                "direction": direction,
                "currency": "USD",
                "account_code": "4000" if direction == "credit" else "6100",
                "vendor_or_customer": vendor,
                "description": f"In-transit {category.lower()} payment to {vendor}",
            }
        )
        le_idx += 1

    # 4. Inject anomalous bank transactions (duplicates, high outliers, burst)
    # 4a. Duplicate payment anomaly
    dup_source = bank_rows[5].copy()
    dup_source["external_tx_id"] = f"BNK-{tx_idx:05d}"
    dup_source["description"] = f"{dup_source['description']} (duplicate settlement)"
    bank_rows.append(dup_source)
    tx_idx += 1

    dup_source2 = bank_rows[18].copy()
    dup_source2["external_tx_id"] = f"BNK-{tx_idx:05d}"
    dup_source2["description"] = f"{dup_source2['description']} (repeat debit)"
    bank_rows.append(dup_source2)
    tx_idx += 1

    # 4b. Extreme amount outliers
    for amt, label in [(245000.00, "Unusual offshore wire transfer"), (189500.50, "Large unscheduled equipment payout")]:
        d = start_date + timedelta(days=rng.randint(20, 80))
        bank_rows.append(
            {
                "external_tx_id": f"BNK-{tx_idx:05d}",
                "reference_id": f"OUT-{tx_idx}",
                "transaction_date": d.isoformat(),
                "value_date": d.isoformat(),
                "amount": f"{amt:.2f}",
                "direction": "debit",
                "currency": "USD",
                "counterparty": "Unverified Overseas Vendor",
                "category": "Wire Transfer",
                "description": label,
            }
        )
        tx_idx += 1

    # 4c. High-frequency burst on a single day (7 same-day debits)
    burst_date = start_date + timedelta(days=72)
    for b in range(7):
        bank_rows.append(
            {
                "external_tx_id": f"BNK-{tx_idx:05d}",
                "reference_id": f"BST-{b + 1:03d}",
                "transaction_date": burst_date.isoformat(),
                "value_date": burst_date.isoformat(),
                "amount": f"{round(rng.uniform(4800.0, 5200.0), 2):.2f}",
                "direction": "debit",
                "currency": "USD",
                "counterparty": "Rapid Pay Vendor LLC",
                "category": "Operations",
                "description": f"Same-day burst transfer #{b + 1}",
            }
        )
        tx_idx += 1

    bank_path = output_dir / "synthetic_bank_statements.csv"
    ledger_path = output_dir / "synthetic_ledger_entries.csv"

    with bank_path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=list(bank_rows[0].keys()))
        writer.writeheader()
        writer.writerows(bank_rows)

    with ledger_path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=list(ledger_rows[0].keys()))
        writer.writeheader()
        writer.writerows(ledger_rows)

    return bank_path, ledger_path


def main() -> None:
    parser = argparse.ArgumentParser(description="Generate synthetic FinRecon AI CSV datasets.")
    parser.add_argument("--output-dir", type=Path, default=Path("D:/FinRecon-AI/data/synthetic"))
    parser.add_argument("--count", type=int, default=240)
    parser.add_argument("--seed", type=int, default=42)
    args = parser.parse_args()
    bank_path, ledger_path = generate_datasets(args.output_dir, count=args.count, seed=args.seed)
    print(f"Generated bank statements: {bank_path}")
    print(f"Generated ledger entries:  {ledger_path}")


if __name__ == "__main__":
    main()
