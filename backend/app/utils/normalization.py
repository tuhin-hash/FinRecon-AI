"""Normalization, hashing, and fuzzy string similarity utilities."""
from __future__ import annotations

import hashlib
import re
from datetime import date, datetime
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
from difflib import SequenceMatcher
from typing import Any


def normalize_text(value: Any) -> str:
    """Lowercase, strip punctuation, and collapse whitespace for matching."""
    if value is None:
        return ""
    text = str(value).lower().strip()
    text = re.sub(r"[^a-z0-9\s]", " ", text)
    text = re.sub(r"\s+", " ", text)
    return text.strip()


def normalize_reference(value: Any) -> str | None:
    if value is None:
        return None
    text = str(value).strip().upper()
    if not text or text in {"NAN", "NONE", "NULL", "N/A", "-"}:
        return None
    return re.sub(r"\s+", "", text)


def parse_date(value: Any) -> date | None:
    if value is None or value == "":
        return None
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    raw = str(value).strip()
    if not raw or raw.lower() in {"nan", "nat", "none", "null"}:
        return None
    for fmt in ("%Y-%m-%d", "%d/%m/%Y", "%m/%d/%Y", "%Y/%m/%d", "%d-%m-%Y", "%Y-%m-%d %H:%M:%S"):
        try:
            return datetime.strptime(raw, fmt).date()
        except ValueError:
            continue
    return None


def parse_amount(value: Any) -> Decimal | None:
    if value is None:
        return None
    if isinstance(value, Decimal):
        return abs(value).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    raw = str(value).strip()
    if not raw or raw.lower() in {"nan", "none", "null"}:
        return None
    cleaned = raw.replace(",", "").replace("$", "").replace("€", "").replace("£", "").replace("₹", "").strip()
    if cleaned.startswith("(") and cleaned.endswith(")"):
        cleaned = "-" + cleaned[1:-1]
    try:
        dec = Decimal(cleaned)
    except InvalidOperation:
        return None
    if not dec.is_finite():
        return None
    return abs(dec).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def normalize_direction(value: Any, raw_amount: Any = None) -> str:
    if value is not None:
        v = str(value).strip().lower()
        if v in {"credit", "cr", "c", "inflow", "deposit", "income", "+"}:
            return "credit"
        if v in {"debit", "dr", "d", "outflow", "withdrawal", "expense", "payment", "-"}:
            return "debit"
    if raw_amount is not None:
        raw_str = str(raw_amount).strip()
        if raw_str.startswith("-") or (raw_str.startswith("(") and raw_str.endswith(")")):
            return "debit"
    return "debit"


def fuzzy_similarity(a: str, b: str) -> float:
    na = normalize_text(a)
    nb = normalize_text(b)
    if not na or not nb:
        return 0.0
    if na == nb:
        return 1.0
    ratio = SequenceMatcher(None, na, nb).ratio()
    tokens_a = set(na.split())
    tokens_b = set(nb.split())
    if tokens_a and tokens_b:
        jaccard = len(tokens_a & tokens_b) / len(tokens_a | tokens_b)
        return round(max(ratio, 0.55 * ratio + 0.45 * jaccard), 4)
    return round(ratio, 4)


def sha256_bytes(content: bytes) -> str:
    return hashlib.sha256(content).hexdigest()
