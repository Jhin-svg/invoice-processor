"""What a person can do with an invoice. The web page only calls these functions."""

from processor import store
from processor.checks import AMOUNTS, LINE_NUMBERS, find_problems
from processor.extract import Invoice, Line
from processor.pdf_text import ARABIC_DIGITS, PdfText

FIELDS = [field for field in Invoice.model_fields if field != "lines"]
LINE_FIELDS = list(Line.model_fields)


class NotAllowed(Exception):
    """The person has to do something else first. The message says what."""


def clean(field, text):
    """Tidy up typed text. An empty box means the value is missing."""
    text = " ".join((text or "").split())
    if field in (*AMOUNTS, *LINE_NUMBERS):
        text = text.translate(ARABIC_DIGITS).replace(",", "").replace("%", "").strip()
    elif field in ("issue_date", "due_date"):
        text = text.translate(ARABIC_DIGITS)
    elif field == "currency":
        text = text.upper()
    return text or None


def read_form(form):
    """Turn the submitted form into an Invoice, or None if every box is empty."""
    values = {field: clean(field, form.get(field)) for field in FIELDS}
    columns = [[clean(field, text) for text in form.getlist(f"line_{field}")] for field in LINE_FIELDS]
    lines = [dict(zip(LINE_FIELDS, line)) for line in zip(*columns) if any(line)]
    return Invoice(**values, lines=lines) if lines or any(values.values()) else None


def list_changes(before, after):
    """[[field, old, new], ...] for the history."""
    def flat(invoice):
        if invoice is None:
            return {}
        values = {field.replace("_", " "): getattr(invoice, field) for field in FIELDS}
        for number, line in enumerate(invoice.lines, 1):
            values |= {f"line {number} {field.replace('_', ' ')}": getattr(line, field) for field in LINE_FIELDS}
        return values
    old, new = flat(before), flat(after)
    return [[field, old.get(field), new.get(field)] for field in {**old, **new} if old.get(field) != new.get(field)]


def is_scan(row):
    return PdfText.read(store.ROOT / row["file"]).is_empty()


def submit(connection, row, action, invoice, note, compared=False):
    """Carry out one of the three buttons. Checks run again on whatever is in the form.

    `compared` says that the person ticked the box about comparing a scan with its picture.
    """
    note = (note or "").strip() or None
    if action == "reject":
        if not note:
            raise NotAllowed("Write a note saying why you reject this invoice.")
        # The form is ignored, so rejecting never changes the values.
        return store.change(connection, row["id"], "review", "rejected", "rejected",
                            row["current"], row["problems"], note)
    if invoice is None:
        raise NotAllowed("Type in the values from the invoice first.")
    changes = list_changes(row["current"], invoice)
    text = PdfText.read(store.ROOT / row["file"])
    problems = find_problems(invoice, text, store.others(connection, row["id"]))
    if text.is_empty() and not compared and (not problems or action == "approve"):
        raise NotAllowed("This is a scan. Compare every value with the picture, then tick the box.")
    if not problems:
        return store.change(connection, row["id"], "review", "final", "passed the checks",
                            invoice, problems, note, changes)
    if action == "approve":
        if not note:
            raise NotAllowed("This invoice still has problems. Write a note saying why you approve it anyway.")
        return store.change(connection, row["id"], "review", "final", "approved with problems",
                            invoice, problems, note, changes)
    if changes:
        store.change(connection, row["id"], "review", "review", "corrected, still has problems",
                     invoice, problems, None, changes)


def reopen(connection, row):
    """Undo a decision. The note stays in the history."""
    if row["state"] == "review":
        raise store.AlreadyDecided
    store.change(connection, row["id"], row["state"], "review", "sent back to review",
                 row["current"], row["problems"])
