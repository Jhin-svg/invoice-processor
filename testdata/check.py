"""`python -m testdata.check` re-reads the files and tests them against the answer keys.

It imports nothing from the generator, so a bug there cannot hide itself here.
Needs the `pdftotext` program (part of poppler).
"""

import json
import re
import subprocess
import sys
import unicodedata
from collections import Counter
from datetime import date
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path

DATA = Path(__file__).resolve().parent.parent / "data"
MONTHS = {"en": "January February March April May June July August "
                "September October November December".split(),
          "ar": "يناير فبراير مارس أبريل مايو يونيو يوليو أغسطس سبتمبر أكتوبر نوفمبر ديسمبر".split()}
ARABIC_DIGITS = str.maketrans("٠١٢٣٤٥٦٧٨٩٫٬", "0123456789.,")


def require(condition, message):
    if not condition:
        raise AssertionError(message)


def fils(value):
    return Decimal(value).quantize(Decimal("0.001"), rounding=ROUND_HALF_UP)


def read(path):
    """The PDF's text without spaces or invisible marks. Extraction can split Arabic words."""
    text = subprocess.run(["pdftotext", str(path), "-"], check=True,
                          capture_output=True, text=True).stdout
    return squeeze(text.translate(ARABIC_DIGITS))


def squeeze(text):
    text = unicodedata.normalize("NFKC", text)
    return re.sub("[\\s\u200e\u200f\u202a-\u202e\u2066-\u2069\u064b-\u0652]", "", text)


def squeeze_marks(text):
    return re.sub("[\u064b-\u0652]", "", text)


def real_date(text):
    try:
        return date.fromisoformat(text)
    except ValueError:
        return None


def find_problems(printed):
    """Work out what is wrong using only the printed values."""
    found = set()
    if any(printed[f] is None for f in ("number", "issue_date", "due_date", "total")):
        found.add("missing_field")
    dates = [real_date(printed[f]) for f in ("issue_date", "due_date") if printed[f]]
    if None in dates:
        found.add("invalid_date")
    elif len(dates) == 2 and dates[1] < dates[0]:
        found.add("due_before_issue")
    for line in printed["lines"]:
        if fils(line["quantity"] * Decimal(line["unit_price"])) != Decimal(line["line_total"]):
            found.add("line_total_mismatch")
    subtotal, vat = Decimal(printed["subtotal"]), Decimal(printed["vat_amount"])
    if sum(Decimal(line["line_total"]) for line in printed["lines"]) != subtotal:
        found.add("subtotal_mismatch")
    if fils(subtotal * Decimal(printed["vat_rate"])) != vat:
        found.add("vat_mismatch")
    if printed["total"] and subtotal + vat != Decimal(printed["total"]):
        found.add("total_mismatch")
    return found


def load():
    return {name: json.loads((DATA / name / "answer_key.json").read_text(encoding="utf-8"))
            for name in ("practice", "final")}


def check_files(keys):
    for name, key in keys.items():
        files = {p.name for p in (DATA / name).glob("*.pdf")}
        require(files == {i["file"] for i in key.values()}, f"{name}: files and key differ")
        require(len(files) == 30, f"{name}: {len(files)} files")
    for path in (DATA / "original").glob("*.pdf"):
        require(path.read_bytes() == (DATA / "practice" / path.name).read_bytes(), f"{path.name} changed")


def check_decisions(keys):
    for name, key in keys.items():
        seen = {}
        for doc, invoice in key.items():
            printed = invoice["printed"]
            expected = find_problems(printed)
            # Bilingual invoices print two supplier names, so look for any name in common.
            earlier = [d for d, (names, number) in seen.items()
                       if number and number == printed["number"] and names & set(printed["supplier"])]
            if earlier:
                expected.add("duplicate")
                require(earlier[0] == invoice["duplicate_of"], f"{doc}: wrong original")
            seen[doc] = (set(printed["supplier"]), printed["number"])
            if invoice["case"] == "blurry_scan":
                expected.add("hard_to_read")
            require(expected == set(invoice["reasons"]), f"{doc}: found {expected}")
            require(invoice["decision"] == ("review" if expected else "final"), f"{doc}: decision")


def check_printed(keys):
    for name, key in keys.items():
        for doc, invoice in key.items():
            text, printed = read(DATA / name / invoice["file"]), invoice["printed"]
            if invoice["scan"]:
                require(not text, f"{doc}: a scan should have no text")
                continue
            amounts = [printed[f] for f in ("subtotal", "vat_amount", "total")]
            amounts += [line[f] for line in printed["lines"] for f in ("unit_price", "line_total")]
            shown = [f"{Decimal(a):,.3f}" for a in amounts if a]
            shown += [printed["number"]] if printed["number"] else []
            shown += printed["supplier"]
            # Word by word, because numbers and brackets change places inside Arabic text.
            shown += [word for line in printed["lines"] for d in line["description"]
                      for word in re.findall(r"[\w']+", squeeze_marks(d))]
            for value in shown:
                require(squeeze(value) in text, f"{doc}: {value} is not in the PDF")
            for iso in filter(None, (printed["issue_date"], printed["due_date"])):
                year, month, day = map(int, iso.split("-"))
                word = MONTHS["ar" if invoice["language"] == "ar" else "en"][month - 1]
                # In Arabic lines the colon after the label can land next to the day.
                require(re.search(rf"(?<!\d){day}:?{word}{year}", text), f"{doc}: {iso} is not in the PDF")


def check_balance(keys):
    practice, final = (Counter(i["case"] for i in keys[n].values()) for n in ("practice", "final"))
    require(set(practice) == set(final), "a case appears in only one set")
    for case, count in final.items():
        if case not in ("plain", "same_number", "arabic_digits", "readable_scan"):
            require(count == 2, f"{case}: {count} in final")


CHECKS = [
    ("60 files, and the 15 originals are unchanged", check_files),
    ("each decision and reason follows from the printed values", check_decisions),
    ("printed values are really in the PDFs, and scans have no text", check_printed),
    ("every kind of problem is in both sets", check_balance),
]


def main():
    keys, failures = load(), 0
    for title, check in CHECKS:
        try:
            check(keys)
            print(f"PASS  {title}")
        except AssertionError as error:
            failures += 1
            print(f"FAIL  {title}: {error}")
    print(f"{len(CHECKS) - failures}/{len(CHECKS)} checks passed")
    sys.exit(1 if failures else 0)


if __name__ == "__main__":
    main()
