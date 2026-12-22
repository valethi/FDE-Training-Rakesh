"""Generate the synthetic 10-invoice test set and testdata/expected.json (T-011, Q-003).

6 text PDFs (one with a "15 March 2026" date and €, one without a tax line), 2 scans (PNG, JPEG) that need
vision, 1 invoice with a wrong total (AC-015.1) and 1 without a PO number (AC-016.1). All companies and
addresses are fictional. For each invoice expected.json holds:
  outcome  - valid / needs_review
  fields   - the normalised values a correct run must produce (valid invoices)
  raw      - what a correct extraction returns as printed (used by the offline fake client)

Usage: python scripts/make_testset.py [--out testdata]
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageFont

INVOICES = [
    {"file": "INV-1001-northwind.pdf", "vendor": "Northwind Office Supplies", "number": "INV-1001", "date": "2026-11-03",
     "date_iso": "2026-11-03", "po": "PO-45120", "currency": "USD", "symbol": "$",
     "lines": [("A4 paper (box of 5 reams)", 10, "25.00"), ("Toner cartridge", 2, "100.00")], "tax": "36.00"},
    {"file": "INV-1002-fabrikam.pdf", "vendor": "Fabrikam Industrial GmbH", "number": "FAB-2026-0388", "date": "15 March 2026",
     "date_iso": "2026-03-15", "po": "PO-77001", "currency": "€", "currency_code": "EUR", "symbol": "€",
     "lines": [("Hydraulic hose 2 m", 12, "18.50"), ("Pressure gauge", 3, "64.00")], "tax": "80.67"},
    {"file": "INV-1003-contoso.pdf", "vendor": "Contoso Catering Ltd", "number": "CC-5521", "date": "2026-10-28",
     "date_iso": "2026-10-28", "po": "PO-30944", "currency": "GBP", "symbol": "£",
     "lines": [("Conference lunch (40 guests)", 40, "12.75"), ("Coffee service", 2, "45.00")], "tax": "120.00"},
    {"file": "INV-1004-litware-notax.pdf", "vendor": "Litware Consulting", "number": "LW-0042", "date": "2026-12-01",
     "date_iso": "2026-12-01", "po": "PO-51200", "currency": "USD", "symbol": "$",
     "lines": [("Advisory services, November", 1, "4800.00")], "tax": None},
    {"file": "INV-1005-tailspin.pdf", "vendor": "Tailspin Logistics", "number": "TS-90817", "date": "2026-09-14",
     "date_iso": "2026-09-14", "po": "PO-88213", "currency": "USD", "symbol": "$",
     "lines": [("Freight Chicago to Denver", 1, "1250.00"), ("Fuel surcharge", 1, "87.50"), ("Liftgate delivery", 1, "65.00")],
     "tax": "0.00"},
    {"file": "INV-1006-adatum.pdf", "vendor": "Adatum Lab Equipment", "number": "ADT-3310", "date": "2026-11-19",
     "date_iso": "2026-11-19", "po": "PO-61017", "currency": "EUR", "symbol": "€",
     "lines": [("Pipette tips (rack of 96)", 30, "6.40"), ("Centrifuge tubes 50 ml (pack)", 15, "11.20")], "tax": "68.40"},
    {"file": "INV-1007-wingtip-scan.png", "vendor": "Wingtip Print Works", "number": "WPW-118", "date": "2026-12-04",
     "date_iso": "2026-12-04", "po": "PO-23077", "currency": "USD", "symbol": "$",
     "lines": [("Business cards (500)", 6, "38.00"), ("Letterhead (1000 sheets)", 2, "95.00")], "tax": "33.60", "scan": "PNG"},
    {"file": "INV-1008-proseware-scan.jpg", "vendor": "Proseware Cleaning Co", "number": "PCC-7781", "date": "2026-11-30",
     "date_iso": "2026-11-30", "po": "PO-40406", "currency": "USD", "symbol": "$",
     "lines": [("Office cleaning, November", 1, "1600.00"), ("Window cleaning", 1, "240.00")], "tax": "147.20", "scan": "JPEG"},
    {"file": "INV-1009-bad-total.pdf", "vendor": "Coho Vineyard Events", "number": "CVE-0909", "date": "2026-10-10",
     "date_iso": "2026-10-10", "po": "PO-19500", "currency": "USD", "symbol": "$",
     "lines": [("Event venue hire", 1, "250.00"), ("Wine tasting (10 guests)", 10, "5.00")], "tax": "24.00",
     "printed_total": "350.00", "faulty": "subtotal + tax does not equal total"},
    {"file": "INV-1010-missing-po.pdf", "vendor": "Blue Yonder Airlines Cargo", "number": "BYA-4410", "date": "2026-11-11",
     "date_iso": "2026-11-11", "po": None, "currency": "USD", "symbol": "$",
     "lines": [("Air freight, 120 kg", 1, "960.00")], "tax": "76.80", "faulty": "po_number is missing"},
]


def money(v: float) -> str:
    return f"{v:.2f}"


def totals(inv: dict) -> tuple[str, str, str | None, str]:
    amounts = [q * float(p) for _, q, p in inv["lines"]]
    subtotal = sum(amounts)
    tax = float(inv["tax"]) if inv["tax"] is not None else 0.0
    total = inv.get("printed_total") or money(subtotal + tax)
    return money(subtotal), money(tax), inv["tax"], total


def text_lines(inv: dict) -> list[str]:
    subtotal, _tax, tax_printed, total = totals(inv)
    sym = inv["symbol"]
    out = ["INVOICE", "", f"From: {inv['vendor']}", "Billing contact: accounts@example.com", "",
           f"Invoice number: {inv['number']}", f"Invoice date: {inv['date']}"]
    if inv["po"]:
        out.append(f"Purchase order: {inv['po']}")
    out += [f"Currency: {inv['currency']}", "", "Description | Qty | Unit price | Amount"]
    for desc, qty, price in inv["lines"]:
        out.append(f"{desc} | {qty} | {sym}{price} | {sym}{money(qty * float(price))}")
    out += ["", f"Subtotal: {sym}{subtotal}"]
    if tax_printed is not None:
        out.append(f"Tax: {sym}{tax_printed}")
    out += [f"Total due: {sym}{total}", "", "Payment terms: 30 days. Thank you for your business."]
    return out


def pdf_bytes(lines: list[str]) -> bytes:
    """Minimal single-page text PDF (WinAnsi encoding so € and £ render)."""
    def esc(s: str) -> str:
        return s.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")
    ops = ["BT", "/F1 11 Tf", "15 TL", "50 770 Td"] + [("" if i == 0 else "T* ") + f"({esc(t)}) Tj" for i, t in enumerate(lines)] + ["ET"]
    content = "\n".join(ops).encode("cp1252")
    objs = [b"<< /Type /Catalog /Pages 2 0 R >>", b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
            b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 842] /Resources << /Font << /F1 4 0 R >> >> /Contents 5 0 R >>",
            b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica /Encoding /WinAnsiEncoding >>",
            b"<< /Length " + str(len(content)).encode() + b" >>\nstream\n" + content + b"\nendstream"]
    out, offsets = bytearray(b"%PDF-1.4\n"), []
    for i, body in enumerate(objs, 1):
        offsets.append(len(out))
        out += f"{i} 0 obj\n".encode() + body + b"\nendobj\n"
    xref = len(out)
    out += f"xref\n0 {len(objs) + 1}\n0000000000 65535 f \n".encode() + b"".join(f"{o:010d} 00000 n \n".encode() for o in offsets)
    out += f"trailer\n<< /Size {len(objs) + 1} /Root 1 0 R >>\nstartxref\n{xref}\n%%EOF\n".encode()
    return bytes(out)


def scan_image(lines: list[str]) -> Image.Image:
    """A slightly rotated, blurred greyscale page: needs vision, no text layer."""
    try:
        font = ImageFont.truetype("DejaVuSans.ttf", 26)
    except OSError:
        try:
            font = ImageFont.truetype("arial.ttf", 26)
        except OSError:
            font = ImageFont.load_default(size=26)
    img = Image.new("L", (1240, 1754), 248)
    draw = ImageDraw.Draw(img)
    y = 90
    for line in lines:
        draw.text((90, y), line, fill=25, font=font)
        y += 44
    return img.rotate(0.8, fillcolor=248, expand=False).filter(ImageFilter.GaussianBlur(0.6))


def expected_entry(inv: dict) -> dict:
    subtotal, _tax, tax_printed, total = totals(inv)
    raw_lines = [{"description": d, "quantity": q, "unit_price": float(p), "amount": float(money(q * float(p)))}
                 for d, q, p in inv["lines"]]
    raw = {"vendor_name": inv["vendor"], "invoice_number": inv["number"], "invoice_date": inv["date"], "po_number": inv["po"],
           "currency": inv["currency"], "subtotal": float(subtotal), "tax": float(tax_printed) if tax_printed is not None else None,
           "total": float(total), "line_items": raw_lines}
    entry = {"file": inv["file"], "outcome": "needs_review" if inv.get("faulty") else "valid", "raw": raw}
    if inv.get("faulty"):
        entry["expected_error"] = inv["faulty"]
    else:
        entry["fields"] = {
            "vendor_name": inv["vendor"], "invoice_number": inv["number"], "invoice_date": inv["date_iso"],
            "po_number": inv["po"], "currency": inv.get("currency_code", inv["currency"]),
            "subtotal": subtotal, "tax": tax_printed, "total": total,
            "line_items": [{"amount": money(q * float(p))} for _, q, p in inv["lines"]],
        }
    return entry


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", type=Path, default=Path(__file__).resolve().parents[1] / "testdata")
    a = ap.parse_args()
    folder = a.out / "invoices"
    folder.mkdir(parents=True, exist_ok=True)
    for inv in INVOICES:
        lines = text_lines(inv)
        if inv.get("scan") == "PNG":
            scan_image(lines).save(folder / inv["file"], "PNG", optimize=True)
        elif inv.get("scan") == "JPEG":
            scan_image(lines).save(folder / inv["file"], "JPEG", quality=70)
        else:
            (folder / inv["file"]).write_bytes(pdf_bytes(lines))
    expected = {"_comment": "Golden values for the synthetic test set (Q-003). 'raw' is what a correct extraction returns as printed.",
                "invoices": [expected_entry(inv) for inv in INVOICES]}
    (a.out / "expected.json").write_text(json.dumps(expected, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"Wrote {len(INVOICES)} invoices to {folder} and expected.json")


if __name__ == "__main__":
    main()
