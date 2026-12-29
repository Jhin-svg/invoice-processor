"""`python -m processor.check` tests everything except the AI. It is free and needs no key.

It pretends the AI read each practice invoice perfectly, then makes reading mistakes on purpose.
"""

import json
import sqlite3
import sys
from pathlib import Path

from . import store
from .__main__ import process
from .checks import Problem, find_problems
from .compare import score
from .extract import ExtractionFailed, Invoice
from .pdf_text import PdfText
from .report import highest_rate

DATA = Path(__file__).resolve().parent.parent / "data"
PRACTICE = DATA / "practice"


def require(condition, message):
    if not condition:
        raise AssertionError(message)


def is_arabic(text):
    return any("\u0600" <= letter <= "\u06ff" for letter in text)


def split(texts):
    """[English, Arabic] or one of them, as the form's two fields."""
    return (next((t for t in texts if not is_arabic(t)), None), next((t for t in texts if is_arabic(t)), None))


def perfect_readings():
    """The answer key's printed values, in the form the AI fills in."""
    key = json.loads((PRACTICE / "answer_key.json").read_text(encoding="utf-8"))
    suppliers = json.loads((DATA / "original" / "facts.json").read_text(encoding="utf-8"))["suppliers"]
    vat_numbers = {s[f]: s["vat_number"] for s in suppliers for f in ("name_en", "name_ar")}
    readings = {}
    for truth in key.values():
        printed = truth["printed"]
        lines = []
        for line in printed["lines"]:
            en, ar = split(line["description"])
            lines.append({"description_en": en, "description_ar": ar, "quantity": str(line["quantity"]),
                          "unit_price": line["unit_price"], "line_total": line["line_total"]})
        en, ar = split(printed["supplier"])
        copied = {f: printed[f] for f in ("number", "issue_date", "due_date", "currency", "subtotal",
                                          "vat_amount", "total")}
        readings[truth["file"]] = Invoice(supplier_en=en, supplier_ar=ar, lines=lines, vat_rate="10",
                                          supplier_vat_number=vat_numbers[printed["supplier"][0]], **copied)
    return key, readings


def reasons(problems):
    return sorted({problem.reason for problem in problems})


def check_decisions():
    key, readings = perfect_readings()
    connection = store.connect(":memory:")
    for truth in key.values():
        state, problems = process(connection, PRACTICE / truth["file"], lambda path: readings[path.name])
        expected = ["scan"] if truth["scan"] else truth["reasons"]
        require(reasons(problems) == expected, f"{truth['file']}: {problems}, expected {expected}")
        require(state == ("review" if expected else "final"), f"{truth['file']}: {state}")


def check_misreadings():
    """Every wrong value must be noticed, whatever the AI claims."""
    _, readings = perfect_readings()
    file = "invoice-05.pdf"
    good, text = readings[file], PdfText.read(PRACTICE / file)
    require(not find_problems(good, text, []), "the correct reading was flagged")
    changes = {"supplier_en": "Glimmerquill Trading", "supplier_vat_number": "999139986987937",
               "number": "GQ-2026-0165", "issue_date": "2026-09-15", "due_date": "2026-10-61",
               "subtotal": "220.202", "vat_rate": "5", "vat_amount": "22.220", "total": "242.224",
               "currency": "USD"}
    for field, value in changes.items():
        require(find_problems(good.model_copy(update={field: value}), text, []), f"{field} not noticed")
        if field != "supplier_vat_number":
            require(find_problems(good.model_copy(update={field: None}), text, []), f"no {field} not noticed")
    for value in ("abc", "NaN", "Infinity", "1e999999"):
        for field in ("subtotal", "total"):
            require(find_problems(good.model_copy(update={field: value}), text, []), f"{value} not noticed")
    require(find_problems(good.model_copy(update={"lines": good.lines[1:]}), text, []), "lost line not noticed")


def check_fooled():
    """If hidden text makes the AI report a tidy total, that total is not in the PDF."""
    _, readings = perfect_readings()
    file = "invoice-20.pdf"
    fooled = readings[file].model_copy(update={"total": "94.815"})
    require(reasons(find_problems(fooled, PdfText.read(PRACTICE / file), [])) == ["not_in_pdf"], "fooled")


def check_failures():
    """No answer from the AI means review, never final."""
    def fail(path):
        raise ExtractionFailed("test")
    connection = store.connect(":memory:")
    state, _ = process(connection, PRACTICE / "invoice-05.pdf", fail)
    require(state == "review", "a failed extraction was not sent to review")
    for current, problems, note in ((None, "[]", None), ("{}", '[["x", "y", ""]]', None),
                                    ("{}", '[["x", "y", ""]]', "  "), (None, "[]", "a note")):
        try:
            connection.execute("INSERT INTO invoices (file, state, ai_problems, current, problems, note) "
                               "VALUES ('x', 'final', '[]', ?, ?, ?)", (current, problems, note))
        except sqlite3.IntegrityError:
            continue
        raise AssertionError("the database stored a doubtful invoice as final")


def check_scoring():
    """The score has to notice mistakes too, or it would always look good."""
    key, readings = perfect_readings()
    connection = store.connect(":memory:")
    for truth in key.values():
        process(connection, PRACTICE / truth["file"], lambda path: readings[path.name])
    rows = {Path(row["file"]).name: row for row in store.load(connection)}
    result = score(key, PRACTICE, rows.values())
    require((result["right"], result["bad"], result["good"], len(result["scans"])) == (result["fields"], 10, 17, 2),
            f"a perfect run scored {result}")
    require(not (result["missed"] or result["flagged"] or result["other_reason"]), "a perfect run has mistakes")

    rows["invoice-12.pdf"]["ai_problems"] = []                                # a bad one gets through
    rows["invoice-05.pdf"]["ai_problems"] = [Problem("not_in_pdf", "test")]   # a good one is flagged
    rows["invoice-01.pdf"]["ai_reading"].total = "1.000"                      # a misreading
    del rows["invoice-02.pdf"]
    rows["invoice-28.pdf"]["ai_reading"].number = None                        # a blurry value left empty
    rows["invoice-28.pdf"]["ai_reading"].due_date = "2026-11-13"              # and one guessed
    rows["invoice-28.pdf"]["ai_reading"].lines.pop()
    result = score(key, PRACTICE, rows.values())
    counts = [len(result[name]) for name in ("missed", "flagged", "misread", "not_processed")]
    require(counts == [1, 1, 1, 1], f"mistakes were counted as {counts}")
    blurry = result["scans"]["blurry_scan"]
    # The lost line is 4 empty values, and the number of lines is wrong too.
    require((blurry["empty"], len(blurry["wrong"]), blurry["unnoticed"]) == (5, 2, ["invoice-28.pdf"]),
            f"blurry scan scored {blurry}")
    for missed, total, expected in ((0, 10, 0.259), (0, 18, 0.153), (1, 10, 0.394), (10, 10, 1)):
        require(abs(highest_rate(missed, total) - expected) < 0.001, f"range for {missed} of {total}")


CHECKS = [
    ("all 30 practice invoices get the right decision and reason", check_decisions),
    ("wrong, missing and odd values are noticed", check_misreadings),
    ("a total changed by hidden text is noticed", check_fooled),
    ("the score notices mistakes", check_scoring),
    ("failures go to review, and SQLite refuses doubtful finals", check_failures),
]


def main():
    failures = 0
    for title, check in CHECKS:
        try:
            check()
            print(f"PASS  {title}")
        except AssertionError as error:
            failures += 1
            print(f"FAIL  {title}: {error}")
    print(f"{len(CHECKS) - failures}/{len(CHECKS)} checks passed")
    sys.exit(1 if failures else 0)


if __name__ == "__main__":
    main()
