"""Unit tests for normalization, parsing, and fuzzy matching utilities."""
from datetime import date
from decimal import Decimal

from app.utils.normalization import (
    fuzzy_similarity,
    normalize_direction,
    normalize_reference,
    normalize_text,
    parse_amount,
    parse_date,
)


def test_normalize_text():
    assert normalize_text("  ACH - Apex Cloud!  #102 ") == "ach apex cloud 102"
    assert normalize_text(None) == ""


def test_normalize_reference():
    assert normalize_reference(" ref-2026-001 ") == "REF-2026-001"
    assert normalize_reference("N/A") is None
    assert normalize_reference("") is None


def test_parse_date_multiple_formats():
    assert parse_date("2026-12-01") == date(2026, 12, 1)
    assert parse_date("01/12/2026") == date(2026, 12, 1)
    assert parse_date("not-a-date") is None
    assert parse_date("") is None


def test_parse_amount_formats():
    assert parse_amount("$1,234.50") == Decimal("1234.50")
    assert parse_amount("(425.75)") == Decimal("425.75")
    assert parse_amount("-99.9") == Decimal("99.90")
    assert parse_amount("invalid") is None


def test_normalize_direction():
    assert normalize_direction("credit") == "credit"
    assert normalize_direction("CR") == "credit"
    assert normalize_direction("debit") == "debit"
    assert normalize_direction("", "-50.00") == "debit"


def test_fuzzy_similarity():
    assert fuzzy_similarity("Apex Cloud Invoice 101", "Apex Cloud Invoice 101") == 1.0
    sim = fuzzy_similarity("Apex Cloud Services Software Invoice 2001", "Apex Cloud Services Software INV 2001")
    assert sim >= 0.78
    assert fuzzy_similarity("Payroll Corp", "Energy Group") < 0.5
