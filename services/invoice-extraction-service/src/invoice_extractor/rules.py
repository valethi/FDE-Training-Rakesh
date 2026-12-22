"""Validation and normalisation (FR-012 – FR-019a, BR-001 – BR-009).

`validate()` never trusts the model's output: it type-checks with Pydantic, checks required fields
explicitly, then applies the business rules with Decimal arithmetic. Error messages name the field or
rule and show the numbers, because they are sent back to the model on the retry and to the reviewer.
"""

from __future__ import annotations

import re
from datetime import date, datetime
from decimal import Decimal

from pydantic import ValidationError

from invoice_extractor.schema import ExtractedInvoice, Invoice, LineItem

CURRENCY_SYMBOLS = {"€": "EUR", "$": "USD", "US$": "USD", "£": "GBP", "¥": "JPY", "₹": "INR", "C$": "CAD", "A$": "AUD",
                    "CHF": "CHF", "Fr.": "CHF", "kr": "SEK", "R$": "BRL", "₩": "KRW", "zł": "PLN"}
ISO_4217 = {"USD", "EUR", "GBP", "JPY", "INR", "CAD", "AUD", "CHF", "SEK", "NOK", "DKK", "BRL", "KRW", "PLN", "CNY",
            "HKD", "SGD", "NZD", "ZAR", "MXN", "AED", "SAR", "CZK", "HUF", "TRY", "ILS", "THB", "MYR", "IDR", "PHP"}

_TEXT_DATE_FORMATS = ("%d %B %Y", "%d %b %Y", "%B %d, %Y", "%b %d, %Y", "%B %d %Y", "%d-%b-%Y", "%d %B, %Y")
_NUMERIC_DATE = re.compile(r"^(\d{1,2})[/.\-](\d{1,2})[/.\-](\d{4})$")


def _money(v: Decimal) -> str:
    return f"{v:.2f}"


def _q(v: Decimal | None) -> Decimal | None:
    """Money with at least two decimal places (486.0 -> 486.00); finer precision is kept."""
    if v is None:
        return None
    exp = v.as_tuple().exponent
    return v.quantize(Decimal("0.01")) if isinstance(exp, int) and exp >= -2 else v


def normalise_currency(value: str | None) -> tuple[str | None, str | None]:
    if value is None or not value.strip():
        return None, "currency is missing: it must be printed on the invoice"
    v = value.strip()
    if v.upper() in ISO_4217:
        return v.upper(), None
    if v in CURRENCY_SYMBOLS:
        return CURRENCY_SYMBOLS[v], None
    return None, f"currency {value!r} cannot be mapped to an ISO 4217 code"


def normalise_date(value: str | None, locale: str | None) -> tuple[date | None, str | None]:
    if value is None or not value.strip():
        return None, None  # invoice_date is optional
    v = value.strip()
    try:
        return date.fromisoformat(v), None
    except ValueError:
        pass
    for fmt in _TEXT_DATE_FORMATS:
        try:
            return datetime.strptime(v, fmt).date(), None
        except ValueError:
            continue
    m = _NUMERIC_DATE.match(v)
    if m:
        a, b, year = int(m.group(1)), int(m.group(2)), int(m.group(3))
        if a > 12 and b <= 12:
            day, month = a, b
        elif b > 12 and a <= 12:
            day, month = b, a
        elif a == b:
            day, month = a, b
        elif locale == "DMY":
            day, month = a, b
        elif locale == "MDY":
            day, month = b, a
        else:
            return None, f"invoice_date {value!r} is ambiguous (day/month order unknown); set INVOICE_DATE_LOCALE or review"
        try:
            return date(year, month, day), None
        except ValueError:
            pass
    return None, f"invoice_date {value!r} is not a recognisable date"


def validate(raw: object, *, tol: Decimal, today: date, locale: str | None = None) -> tuple[Invoice | None, list[str]]:
    """Return (Invoice, []) when valid, else (None, errors)."""
    if not isinstance(raw, dict):
        return None, ["the record_invoice input is not a JSON object"]
    try:
        ex = ExtractedInvoice.model_validate(raw)
    except ValidationError as exc:
        errors = []
        for err in exc.errors(include_url=False):
            field = ".".join(str(p) for p in err["loc"])
            errors.append(f"{field} has the wrong type ({err['msg']}; got {err.get('input')!r})")
        return None, errors

    errors: list[str] = []
    # Required fields (FR-013, BR-003): checked here, not left to the schema request.
    if not (ex.vendor_name and ex.vendor_name.strip()):
        errors.append("vendor_name is missing")
    if not (ex.invoice_number and ex.invoice_number.strip()):
        errors.append("invoice_number is missing")
    if ex.total is None:
        errors.append("total is missing")
    if ex.subtotal is None:
        errors.append("subtotal is missing")

    currency, err = normalise_currency(ex.currency)
    if err:
        errors.append(err)
    inv_date, err = normalise_date(ex.invoice_date, locale)
    if err:
        errors.append(err)
    if inv_date and inv_date > today:
        errors.append(f"invoice_date {inv_date.isoformat()} is in the future")

    if not (ex.po_number and ex.po_number.strip()):
        errors.append("po_number is missing: an invoice without a purchase order number needs human review")

    missing_amounts = [i for i, li in enumerate(ex.line_items, 1) if li.amount is None]
    if missing_amounts:
        errors.append(f"line item(s) {missing_amounts} have no amount")
    elif ex.line_items and ex.subtotal is not None:
        line_sum = sum((li.amount for li in ex.line_items), Decimal(0))  # type: ignore[misc]
        if abs(line_sum - ex.subtotal) > tol:
            errors.append(f"line items do not sum to subtotal ({_money(line_sum)} != {_money(ex.subtotal)})")

    if ex.subtotal is not None and ex.total is not None:
        tax = ex.tax if ex.tax is not None else Decimal(0)
        if abs(ex.subtotal + tax - ex.total) > tol:
            errors.append(
                f"subtotal + tax does not equal total ({_money(ex.subtotal)} + {_money(tax)} != {_money(ex.total)})"
            )
    if ex.total is not None and ex.total <= 0:
        errors.append(f"total must be greater than zero (got {_money(ex.total)})")

    if errors:
        return None, errors
    invoice = Invoice(
        vendor_name=ex.vendor_name.strip(),  # type: ignore[union-attr]
        invoice_number=ex.invoice_number.strip(),  # type: ignore[union-attr]
        invoice_date=inv_date,
        po_number=ex.po_number.strip(),  # type: ignore[union-attr]
        currency=currency,  # type: ignore[arg-type]
        subtotal=_q(ex.subtotal),  # type: ignore[arg-type]
        tax=_q(ex.tax),
        total=_q(ex.total),  # type: ignore[arg-type]
        line_items=[LineItem(description=li.description, quantity=li.quantity,
                             unit_price=_q(li.unit_price), amount=_q(li.amount)) for li in ex.line_items],  # type: ignore[arg-type]
    )
    return invoice, []
