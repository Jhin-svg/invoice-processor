"""`python -m processor.compare data/practice` scores the AI and the checks.

It uses what the AI first read, so correcting an invoice on the review page doesn't change the score.
"""

import json
import sys
from decimal import Decimal
from pathlib import Path

from . import store
from .checks import LINE_NUMBERS, names, to_number
from .extract import Line
from .pdf_text import squeeze


NO_LINE = Line(**dict.fromkeys(Line.model_fields))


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
    for position, truth in enumerate(printed["lines"], 1):
        line = invoice.lines[position - 1] if position <= count[0] else NO_LINE
        read = [text for text in (line.description_en, line.description_ar) if text]
        yield f"line {position} description", same_name(read, truth["description"]), read, truth["description"]
        for field in LINE_NUMBERS:
            value = str(truth[field])
            yield f"line {position} {field}", same_amount(getattr(line, field), value), getattr(line, field), value


def score_scan(scans, truth, row):
    """Scans are scored apart. Leaving a value empty is honest, and a wrong value is a guess."""
    total = scans.setdefault(truth["case"], {"count": 0, "fields": 0, "right": 0, "empty": 0, "wrong": [],
                                             "unnoticed": [], "failed": []})
    total["count"] += 1
    if not row["ai_reading"]:
        total["failed"].append(truth["file"])
        return
    wrong = []
    for field, correct, read, printed in compare_fields(row["ai_reading"], truth["printed"]):
        total["fields"] += 1
        if correct:
            total["right"] += 1
        elif not read:
            total["empty"] += 1
        else:
            wrong.append(f"{truth['file']} {field}: read {read}, printed {printed}")
    total["wrong"] += wrong
    if wrong and {problem.reason for problem in row["ai_problems"]} == {"scan"}:
        total["unnoticed"].append(truth["file"])


def score(key, folder, rows):
    """Compare what the AI read and what the checks decided with the answer key."""
    stored = {row["file"]: row for row in rows}
    result = {"fields": 0, "right": 0, "bad": 0, "good": 0, "scans": {}, "cases": {},
              "misread": [], "missed": [], "flagged": [], "other_reason": [], "not_processed": []}
    for truth in key.values():
        file, row = truth["file"], stored.get(str(folder / truth["file"]))
        if row is None:
            result["not_processed"].append(file)
            continue
        if truth["scan"]:
            score_scan(result["scans"], truth, row)
            continue
        if row["ai_reading"]:
            for field, correct, read, printed in compare_fields(row["ai_reading"], truth["printed"]):
                result["fields"] += 1
                result["right"] += correct
                if not correct:
                    result["misread"].append(f"{file} {field}: read {read}, printed {printed}")
        reasons = sorted({problem.reason for problem in row["ai_problems"]})
        should_flag = truth["decision"] == "review"
        result["bad" if should_flag else "good"] += 1
        if should_flag and not reasons:
            result["missed"].append(f"{file} ({truth['case']})")
        elif not should_flag and reasons:
            result["flagged"].append(f"{file} ({truth['case']}): {', '.join(reasons)}")
        elif reasons != sorted(truth["reasons"]):
            result["other_reason"].append(f"{file} ({truth['case']}): {', '.join(reasons)}, "
                                          f"expected {', '.join(truth['reasons'])}")
        case = result["cases"].setdefault(truth["case"], {"count": 0, "should_flag": should_flag, "right": 0})
        case["count"] += 1
        case["right"] += bool(reasons) == should_flag
    return result


DETAILS = {"misread": "Misread", "missed": "Bad invoices missed", "flagged": "Good invoices flagged",
           "other_reason": "Flagged for a different reason than expected", "not_processed": "Not processed"}


def score_folder(folder):
    key = json.loads((folder / "answer_key.json").read_text(encoding="utf-8"))
    return score(key, folder, store.load(store.connect()))


def main():
    if len(sys.argv) != 2:
        raise SystemExit("Usage: python -m processor.compare data/practice")
    result = score_folder(Path(sys.argv[1]))
    print(f"Fields read correctly:      {result['right']} of {result['fields']}")
    print(f"Bad invoices missed:        {len(result['missed'])} of {result['bad']}")
    print(f"Good invoices flagged:      {len(result['flagged'])} of {result['good']}")
    for case, scan in result["scans"].items():
        print(f"{case.replace('_', ' ').capitalize()}, {scan['count']}:".ljust(28)
              + f"{scan['right']} of {scan['fields']} fields right, {scan['empty']} left empty, "
              f"{len(scan['wrong'])} wrong")
    for name, title in DETAILS.items():
        if result[name]:
            print(f"\n{title}:", *result[name], sep="\n  ")
    for case, scan in result["scans"].items():
        if scan["wrong"]:
            print(f"\nWrong on a {case.replace('_', ' ')}:", *scan["wrong"], sep="\n  ")


if __name__ == "__main__":
    main()
