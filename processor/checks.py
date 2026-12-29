"""Decide whether an invoice can be trusted, using normal code and no AI.

`find_problems` returns a list of problems. An empty list means the invoice can be final.
"""

import re
from datetime import date
from decimal import Decimal, ROUND_HALF_UP
from typing import NamedTuple

FILS = Decimal("0.001")  # 1 dinar = 1000 fils
REQUIRED = ("number", "issue_date", "due_date", "currency", "subtotal", "vat_rate", "vat_amount", "total")
AMOUNTS = ("subtotal", "vat_rate", "vat_amount", "total")
LINE_NUMBERS = ("quantity", "unit_price", "line_total")


class Problem(NamedTuple):
    reason: str        # a fixed word, which the tests compare
    explanation: str   # a sentence for the person reviewing
    field: str = ""    # where to look: "total", or "lines.0.quantity" for the first line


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


def all_values(invoice, fields):
    """Yield (field, label, value) for these invoice fields and for the numbers on each line."""
    for field in fields:
        label = "invoice number" if field == "number" else field.replace("_", " ")
        yield field, label, getattr(invoice, field)
    for index, line in enumerate(invoice.lines):
        for field in LINE_NUMBERS:
            yield f"lines.{index}.{field}", f"{field.replace('_', ' ')} on line {index + 1}", getattr(line, field)


def check_missing(invoice):
    missing = [(field, label) for field, label, value in all_values(invoice, REQUIRED) if not value]
    if not names(invoice):
        missing.append(("supplier_en", "supplier"))
    if not invoice.lines:
        missing.append(("lines", "lines"))
    for index, line in enumerate(invoice.lines):
        if not (line.description_en or line.description_ar):
            missing.append((f"lines.{index}.description_en", f"description on line {index + 1}"))
    for field, label in missing:
        yield Problem("missing_field", f"No {label} found.", field)


def check_numbers(invoice):
    for field, label, value in all_values(invoice, AMOUNTS):
        if value and to_number(value) is None:
            yield Problem("not_a_number", f"The {label} is {value}, which is not a number.", field)


def check_dates(invoice):
    issued, due = to_date(invoice.issue_date), to_date(invoice.due_date)
    for field, value in (("issue_date", issued), ("due_date", due)):
        text = getattr(invoice, field)
        if text and value is None:
            yield Problem("invalid_date", f"The {field.replace('_', ' ')} {text} is not a real date.", field)
    if issued and due and due < issued:
        yield Problem("due_before_issue", f"Due on {due}, but issued on {issued}.", "due_date")


def check_sums(invoice):
    """Test each step by itself, so the reason points at the step that is wrong."""
    if invoice.currency and invoice.currency != "BHD":
        yield Problem("other_currency", f"The sums are checked in BHD only, and this is {invoice.currency}.",
                      "currency")
        return
    totals = []
    for index, line in enumerate(invoice.lines):
        quantity, price, total = (to_number(getattr(line, field)) for field in LINE_NUMBERS)
        totals.append(total)
        if None not in (quantity, price, total) and fils(quantity * price) != total:
            yield Problem("line_total_mismatch", f"Line {index + 1}: {quantity} x {price} is "
                          f"{fils(quantity * price)}, but it says {total}.", f"lines.{index}.line_total")
    subtotal, rate, vat, total = (to_number(getattr(invoice, field)) for field in AMOUNTS)
    if totals and None not in totals and subtotal is not None and sum(totals) != subtotal:
        yield Problem("subtotal_mismatch",
                      f"The lines add up to {sum(totals)}, but the subtotal says {subtotal}.", "subtotal")
    if None not in (subtotal, rate, vat) and fils(subtotal * rate / 100) != vat:
        yield Problem("vat_mismatch", f"{rate}% of {subtotal} is {fils(subtotal * rate / 100)}, "
                      f"but the VAT says {vat}.", "vat_amount")
    if None not in (subtotal, vat, total) and subtotal + vat != total:
        yield Problem("total_mismatch",
                      f"{subtotal} + {vat} is {subtotal + vat}, but the total says {total}.", "total")


def check_source(invoice, text):
    """Is every value really in the PDF? This catches misread and made-up values."""
    for field, label, value in all_values(invoice, AMOUNTS):
        number = to_number(value)
        if number is not None and not text.has_number(number):
            yield not_in_pdf(field, label, value)
    for field, label in (("supplier_en", "supplier"), ("supplier_ar", "supplier"),
                         ("supplier_vat_number", "supplier VAT number"), ("number", "invoice number")):
        value = getattr(invoice, field)
        if value and not text.has_words(value):
            yield not_in_pdf(field, label, value)
    for field in ("issue_date", "due_date"):
        parts = to_date_parts(getattr(invoice, field))
        if parts and not text.has_date(*parts):
            yield not_in_pdf(field, field.replace("_", " "), getattr(invoice, field))


def not_in_pdf(field, label, value):
    return Problem("not_in_pdf", f"The {label} here is {value}, which is not in the PDF.", field)


def same_supplier(a, b):
    """The VAT number identifies a supplier in both languages. Names are the fallback."""
    if a.supplier_vat_number and b.supplier_vat_number:
        return a.supplier_vat_number == b.supplier_vat_number
    return bool(set(names(a)) & set(names(b)))


def check_duplicate(invoice, others):
    for file, other in others:
        if invoice.number and invoice.number == other.number and same_supplier(invoice, other):
            yield Problem("duplicate", f"{file.rsplit('/', 1)[-1]} has the same supplier and invoice number.", "number")
            return


def find_problems(invoice, text, others):
    """`others` is a list of (file, invoice) to compare with when looking for duplicates."""
    problems = [*check_missing(invoice), *check_numbers(invoice), *check_dates(invoice),
                *check_sums(invoice), *check_duplicate(invoice, others)]
    # A scan has no text to compare with, so a person has to compare it with the picture instead.
    return problems if text.is_empty() else problems + [*check_source(invoice, text)]
