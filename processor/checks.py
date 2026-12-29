"""Decide whether an invoice can be trusted, using normal code and no AI.

`find_problems` returns a list of (reason, explanation). An empty list means it can be final.
"""

import re
from datetime import date
from decimal import Decimal, ROUND_HALF_UP

FILS = Decimal("0.001")  # 1 dinar = 1000 fils
REQUIRED = ("number", "issue_date", "due_date", "currency", "subtotal", "vat_rate", "vat_amount", "total")
LINE_NUMBERS = ("quantity", "unit_price", "line_total")


def fils(value):
    """Decimal, not float: in floats, 0.1 + 0.2 is not exactly 0.3."""
    return value.quantize(FILS, rounding=ROUND_HALF_UP)


def to_number(text):
    """Return a Decimal, or None if this is not a plain number like 12.500."""
    return Decimal(text) if re.fullmatch(r"-?[0-9]{1,12}(\.[0-9]{1,6})?", text or "") else None


def to_date_parts(text):
    match = re.fullmatch(r"(\d{4})-(\d{2})-(\d{2})", text or "")
    parts = tuple(map(int, match.groups())) if match else None
    return parts if parts and 1 <= parts[1] <= 12 else None


def to_date(text):
    """Return a date, or None if that day is not in the calendar."""
    try:
        return date(*to_date_parts(text))
    except (TypeError, ValueError):
        return None


def names(invoice):
    return [name for name in (invoice.supplier_en, invoice.supplier_ar) if name]


def check_missing(invoice):
    missing = ["invoice number" if field == "number" else field
               for field in REQUIRED if not getattr(invoice, field)]
    if not names(invoice):
        missing.append("supplier")
    if not invoice.lines:
        missing.append("lines")
    for position, line in enumerate(invoice.lines, 1):
        missing += [f"{field} on line {position}" for field in LINE_NUMBERS if not getattr(line, field)]
        if not (line.description_en or line.description_ar):
            missing.append(f"description on line {position}")
    for field in missing:
        yield "missing_field", f"No {field.replace('_', ' ')} found."


def check_dates(invoice):
    issued, due = to_date(invoice.issue_date), to_date(invoice.due_date)
    for label, text, value in (("issue", invoice.issue_date, issued), ("due", invoice.due_date, due)):
        if text and value is None:
            yield "invalid_date", f"The {label} date {text} is not a real date."
    if issued and due and due < issued:
        yield "due_before_issue", f"Due on {due}, but issued on {issued}."


def check_sums(invoice):
    """Test each step by itself, so the reason points at the step that is wrong."""
    if invoice.currency and invoice.currency != "BHD":
        yield "other_currency", f"The sums are checked in BHD only, and this is {invoice.currency}."
        return
    totals = []
    for position, line in enumerate(invoice.lines, 1):
        quantity, price, total = (to_number(getattr(line, field)) for field in LINE_NUMBERS)
        totals.append(total)
        if None not in (quantity, price, total) and fils(quantity * price) != total:
            yield "line_total_mismatch", (f"Line {position}: {quantity} x {price} is "
                                          f"{fils(quantity * price)}, but it says {total}.")
    subtotal, rate, vat, total = (to_number(value) for value in (
        invoice.subtotal, invoice.vat_rate, invoice.vat_amount, invoice.total))
    if totals and None not in totals and subtotal is not None and sum(totals) != subtotal:
        yield "subtotal_mismatch", f"The lines add up to {sum(totals)}, but the subtotal says {subtotal}."
    if None not in (subtotal, rate, vat) and fils(subtotal * rate / 100) != vat:
        yield "vat_mismatch", (f"{rate}% of {subtotal} is {fils(subtotal * rate / 100)}, "
                               f"but the VAT says {vat}.")
    if None not in (subtotal, vat, total) and subtotal + vat != total:
        yield "total_mismatch", f"{subtotal} + {vat} is {subtotal + vat}, but the total says {total}."


def check_source(invoice, text):
    """Is everything the AI returned really in the PDF? This catches misread and made-up values."""
    amounts = [(field.replace("_", " "), getattr(invoice, field))
               for field in ("subtotal", "vat_rate", "vat_amount", "total")]
    for position, line in enumerate(invoice.lines, 1):
        amounts += [(f"{field.replace('_', ' ')} on line {position}", getattr(line, field))
                    for field in LINE_NUMBERS]
    words = [("supplier", name) for name in names(invoice)]
    words += [("supplier VAT number", invoice.supplier_vat_number), ("invoice number", invoice.number)]
    dates = [("issue date", invoice.issue_date), ("due date", invoice.due_date)]

    def found(kind, value):
        if kind == "amount":
            number = to_number(value)
            return number is not None and text.has_number(number)
        if kind == "date":
            parts = to_date_parts(value)
            return parts is not None and text.has_date(*parts)
        return text.has_words(value)

    for kind, items in (("amount", amounts), ("words", words), ("date", dates)):
        for label, value in items:
            if value and not found(kind, value):
                yield "not_in_pdf", f"The {label} was read as {value}, which is not in the PDF."


def same_supplier(a, b):
    """The VAT number identifies a supplier in both languages. Names are the fallback."""
    if a.supplier_vat_number and b.supplier_vat_number:
        return a.supplier_vat_number == b.supplier_vat_number
    return bool(set(names(a)) & set(names(b)))


def check_duplicate(invoice, earlier):
    for file, other in earlier:
        if invoice.number and invoice.number == other.number and same_supplier(invoice, other):
            yield "duplicate", f"{file} has the same supplier and invoice number."
            return


def find_problems(invoice, text, earlier):
    """`earlier` is a list of (file, invoice) that were stored before this one."""
    return [*check_missing(invoice), *check_dates(invoice), *check_sums(invoice),
            *check_source(invoice, text), *check_duplicate(invoice, earlier)]
