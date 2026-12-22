"""Validation and normalisation (FR-012 – FR-019a; AC-012 – AC-018)."""

from __future__ import annotations

from decimal import Decimal

import pytest

from invoice_extractor.rules import normalise_currency, normalise_date, validate
from tests.conftest import TODAY

TOL = Decimal("0.01")


def run(raw, locale=None):
    return validate(raw, tol=TOL, today=TODAY, locale=locale)


def test_valid_invoice_is_normalised(good_raw) -> None:
    inv, errors = run(good_raw)
    assert errors == []
    assert inv.total == Decimal("486.00") and inv.currency == "USD" and inv.invoice_date.isoformat() == "2026-11-03"
    assert inv.to_json()["total"] == "486.00"


def test_missing_invoice_number(good_raw) -> None:  # AC-012.1
    good_raw["invoice_number"] = None
    _, errors = run(good_raw)
    assert any("invoice_number" in e for e in errors)


def test_total_wrong_type(good_raw) -> None:  # AC-012.2
    good_raw["total"] = "N/A"
    _, errors = run(good_raw)
    assert errors and errors[0].startswith("total has the wrong type")


def test_line_items_sum_passes_and_fails(good_raw) -> None:  # AC-014.1, AC-014.2
    good_raw.update(line_items=[{"description": "x", "quantity": 1, "unit_price": 100, "amount": 100}], subtotal=100, tax=0, total=100)
    assert run(good_raw)[1] == []
    good_raw["line_items"][0]["amount"] = 90
    _, errors = run(good_raw)
    assert "line items do not sum to subtotal (90.00 != 100.00)" in errors


def test_subtotal_plus_tax_must_equal_total(good_raw) -> None:  # AC-015.1 (rule)
    good_raw["total"] = 490
    _, errors = run(good_raw)
    assert "subtotal + tax does not equal total (450.00 + 36.00 != 490.00)" in errors


def test_tolerance_allows_rounding(good_raw) -> None:
    good_raw["total"] = 486.01
    assert run(good_raw)[1] == []
    good_raw["total"] = 486.02
    assert run(good_raw)[1]


def test_missing_po_fails(good_raw) -> None:  # AC-016.1 (rule), BR-004
    good_raw["po_number"] = None
    _, errors = run(good_raw)
    assert any(e.startswith("po_number is missing") for e in errors)


def test_no_tax_line_counts_as_zero(good_raw) -> None:  # AC-010.1 (validation side)
    good_raw.update(tax=None, total=450)
    inv, errors = run(good_raw)
    assert errors == [] and inv.tax is None


def test_date_and_currency_normalisation() -> None:  # AC-017.1
    assert normalise_date("15 March 2025", None)[0].isoformat() == "2025-03-15"
    assert normalise_currency("€") == ("EUR", None)
    assert normalise_currency("usd") == ("USD", None)


def test_unmappable_currency(good_raw) -> None:  # AC-018.1
    good_raw["currency"] = "₿"
    _, errors = run(good_raw)
    assert any("cannot be mapped to an ISO 4217 code" in e for e in errors)


def test_ambiguous_date_flagged_unless_locale(good_raw) -> None:  # FR-019
    good_raw["invoice_date"] = "03/04/2026"
    _, errors = run(good_raw)
    assert any("ambiguous" in e for e in errors)
    inv, errors = run(good_raw, locale="DMY")
    assert errors == [] and inv.invoice_date.isoformat() == "2026-04-03"
    good_raw["invoice_date"] = "25/04/2026"
    assert run(good_raw)[0].invoice_date.isoformat() == "2026-04-25"


@pytest.mark.parametrize("field,value,needle", [
    ("invoice_date", "2027-01-05", "in the future"),
    ("total", 0, "greater than zero"),
])
def test_extra_rules(good_raw, field, value, needle) -> None:  # FR-019a, BR-009
    good_raw[field] = value
    if field == "total":
        good_raw.update(subtotal=0, tax=0, line_items=[])
    _, errors = run(good_raw)
    assert any(needle in e for e in errors)


def test_non_object_input() -> None:
    assert run("not a dict")[1] == ["the record_invoice input is not a JSON object"]
