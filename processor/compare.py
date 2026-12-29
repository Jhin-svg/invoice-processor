"""`python -m processor.compare data/practice` scores the AI and the checks.

It uses what the AI first read, so correcting an invoice on the review page doesn't change the score.
"""

import json
import sys
from decimal import Decimal
from pathlib import Path

from . import store
from .checks import LINE_NUMBERS, names, to_number
from .pdf_text import squeeze


def same_amount(read, printed):
    if read is None or printed is None:
        return read is printed
    return to_number(read) == Decimal(printed)


def same_name(read, accepted):
    """At least one name was read, and every name read is one of the printed ones."""
    return bool(read) and {squeeze(name) for name in read} <= {squeeze(name) for name in accepted}


def compare_fields(invoice, printed):
    """Yield (field, correct?, read, printed) for everything on the page."""
    yield "supplier", same_name(names(invoice), printed["supplier"]), names(invoice), printed["supplier"]
    for field in ("number", "issue_date", "due_date", "currency"):
        yield field, getattr(invoice, field) == printed[field], getattr(invoice, field), printed[field]
    rate = str(Decimal(printed["vat_rate"]) * 100)
    for field, value in (("subtotal", printed["subtotal"]), ("vat_rate", rate),
                         ("vat_amount", printed["vat_amount"]), ("total", printed["total"])):
        yield field, same_amount(getattr(invoice, field), value), getattr(invoice, field), value
    count = len(invoice.lines), len(printed["lines"])
    yield "number of lines", count[0] == count[1], *count
    for position, (line, truth) in enumerate(zip(invoice.lines, printed["lines"]), 1):
        read = [text for text in (line.description_en, line.description_ar) if text]
        yield f"line {position} description", same_name(read, truth["description"]), read, truth["description"]
        for field in LINE_NUMBERS:
            value = str(truth[field])
            yield f"line {position} {field}", same_amount(getattr(line, field), value), getattr(line, field), value


def main():
    if len(sys.argv) != 2:
        raise SystemExit("Usage: python -m processor.compare data/practice")
    folder = Path(sys.argv[1])
    key = json.loads((folder / "answer_key.json").read_text(encoding="utf-8"))
    rows = {row["file"]: row for row in store.load(store.connect())}
    right = fields = scans = 0
    misread, missed, false_alarms, other_reasons, not_run = [], [], [], [], []
    bad = good = 0
    for truth in key.values():
        row = rows.get(str(folder / truth["file"]))
        if row is None:
            not_run.append(truth["file"])
            continue
        if truth["scan"]:
            scans += 1
            continue
        if row["ai_reading"]:
            for field, correct, read, printed in compare_fields(row["ai_reading"], truth["printed"]):
                fields += 1
                right += correct
                if not correct:
                    misread.append(f"{truth['file']} {field}: read {read}, printed {printed}")
        reasons = sorted({problem.reason for problem in row["ai_problems"]})
        if truth["decision"] == "review":
            bad += 1
            if not reasons:
                missed.append(f"{truth['file']} ({truth['case']})")
            elif reasons != sorted(truth["reasons"]):
                other_reasons.append(f"{truth['file']}: {reasons}, expected {truth['reasons']}")
        else:
            good += 1
            if reasons:
                false_alarms.append(f"{truth['file']}: {reasons}")

    print(f"Fields read correctly:      {right} of {fields}")
    print(f"Bad invoices missed:        {len(missed)} of {bad}")
    print(f"Good invoices flagged:      {len(false_alarms)} of {good}")
    print(f"Scans sent to review:       {scans} (not scored yet)")
    for title, items in (("Misread", misread), ("Missed", missed), ("Flagged by mistake", false_alarms),
                         ("Flagged for a different reason", other_reasons), ("Not processed", not_run)):
        if items:
            print(f"\n{title}:", *items, sep="\n  ")


if __name__ == "__main__":
    main()
