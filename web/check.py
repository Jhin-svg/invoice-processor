"""`python -m web.check` tests the review pages. It is free and needs no key.

It uses a temporary database, filled as if the AI had read every practice invoice perfectly.
"""

import sqlite3
import sys
import tempfile
from pathlib import Path

from processor import store
from processor.__main__ import process
from processor.check import PRACTICE, perfect_readings, require

from . import review
from .app import app

ORIGIN = {"Origin": "http://127.0.0.1"}
key, readings = perfect_readings()


def fill(path):
    """Process the practice invoices into a new database."""
    path.unlink(missing_ok=True)
    connection = store.connect(path)
    for truth in key.values():
        file = PRACTICE.relative_to(store.ROOT) / truth["file"]
        process(connection, file, lambda path: readings[path.name])
    return connection


class Site:
    """A pretend browser, plus a direct look at the database."""

    def __init__(self, path):
        self.connection = fill(path)
        app.config["DATABASE"] = path
        self.browser = app.test_client()

    def row(self, number):
        return store.load_one(self.connection, number)

    def get(self, address, **options):
        return self.browser.get(address, base_url="http://127.0.0.1", **options)

    def send(self, number, action, invoice=None, note="", headers=ORIGIN, **extra):
        """Submit the form with this invoice in it."""
        invoice = invoice or self.row(number)["current"]
        form = {"action": action, "note": note, **extra}
        if invoice:
            form |= {field: getattr(invoice, field) or "" for field in review.FIELDS}
            form |= {f"line_{field}": [getattr(line, field) or "" for line in invoice.lines]
                     for field in review.LINE_FIELDS}
        return self.browser.post(f"/invoice/{number}", data=form, headers=headers, base_url="http://127.0.0.1")


def edit(invoice, **changes):
    return invoice.model_copy(update=changes)


def check_pages(site):
    page = site.get("/").text
    waiting = [row for row in store.load(site.connection) if row["state"] == "review"]
    require(len(waiting) == 13 and all(row["file"].split("/")[-1] in page for row in waiting), "list is incomplete")
    for number in range(1, 31):
        page = site.get(f"/invoice/{number}")
        require(page.status_code == 200, f"invoice {number}: {page.status_code}")
        for problem in site.row(number)["problems"]:
            require(problem.explanation in page.text, f"invoice {number}: reason not shown")
    picture = site.get("/invoice/8/page/1.png")
    require(picture.data.startswith(b"\x89PNG"), "no picture of the original")
    for address in ("/invoice/99", "/invoice/8/page/2.png", "/?state=x", "/fonts/../../.env"):
        require(site.get(address).status_code == 404, f"{address} should not exist")


def check_correction(site):
    """The AI misread a digit. A person fixes it, and it becomes final."""
    right = site.row(5)["current"]
    review.reopen(site.connection, site.row(5))
    site.send(5, "save", edit(right, total="242.224"))
    require(site.row(5)["state"] == "review", "a wrong total was accepted")
    site.send(5, "save", edit(right, total="٢٤٢٫٢٤٢"))
    row = site.row(5)
    require(row["state"] == "final" and row["current"].total == "242.242", "the correction was not accepted")
    require(row["ai_reading"] == right, "what the AI read has changed")
    changes = [event["changes"] for event in store.load_history(site.connection, 5)]
    require(changes[-1] == [["total", "242.224", "242.242"]], f"history says {changes[-1]}")


def check_wrong_invoice(site):
    """Invoice 12 really has a wrong total. Typing a tidy one is not a correction."""
    site.send(12, "save", edit(site.row(12)["current"], total="170.583"))
    row = site.row(12)
    require(row["state"] == "review" and row["problems"][0].reason == "not_in_pdf", "a made-up total was accepted")
    site.send(12, "save", edit(row["current"], total="180.583"))
    for note in ("", "   "):
        require(site.send(12, "approve", note=note).status_code == 400, "approved without a note")
        require(site.row(12)["state"] == "review", "approved without a note")
    site.send(12, "approve", note="Supplier confirmed the total")
    row = site.row(12)
    require(row["state"] == "final" and row["problems"] and row["note"], "the approval was not stored")


def check_reject(site):
    require(site.send(21, "reject").status_code == 400, "rejected without a note")
    site.send(21, "reject", edit(site.row(21)["current"], total="1"), note="Duplicate of invoice 6")
    row = site.row(21)
    require(row["state"] == "rejected" and row["current"].total == "267.432", "reject changed the values")
    require(site.send(21, "approve", note="late click").status_code == 409, "a decided invoice was changed")
    require(site.row(21)["state"] == "rejected", "a decided invoice was changed")
    site.send(21, "reopen")
    require(site.row(21)["state"] == "review", "could not undo")


def check_scan(site):
    """Claude fills in a scan, but only a person who compared it can make it final."""
    right = site.row(8)["current"]
    require(site.row(8)["state"] == "review" and right == readings["invoice-08.pdf"], "the scan is not filled in")
    require("I compared every value" in site.get("/invoice/8").text, "no box to tick on a scan")
    require("I compared every value" not in site.get("/invoice/12").text, "a box to tick on a normal invoice")
    for action in ("save", "approve"):
        require(site.send(8, action, note="fine").status_code == 400, f"{action} without comparing")
    empty = edit(right, lines=[], **dict.fromkeys(review.FIELDS))
    require(site.send(8, "approve", empty, note="fine", compared="on").status_code == 400, "approved an empty form")
    for total in ("1.000", "abc"):
        site.send(8, "save", edit(right, total=total), compared="on")
        require(site.row(8)["state"] == "review", f"{total} was accepted as the total")
    site.send(8, "save", right, compared="on")
    require(site.row(8)["state"] == "final", "a correct scan was not accepted")
    copy = edit(readings["invoice-26.pdf"], number=right.number, supplier_vat_number=right.supplier_vat_number)
    site.send(26, "save", copy, compared="on")
    require(site.row(26)["problems"][0].reason == "duplicate", "a duplicate scan was accepted")


def check_safety(site):
    attack = '"><script>alert(1)</script>'
    site.send(23, "save", edit(site.row(23)["current"], supplier_en=attack))
    require("<script>alert" not in site.get("/invoice/23").text + site.get("/").text, "invoice text ran as code")
    for headers in ({}, {"Origin": "https://example.com"}):
        require(site.send(23, "approve", note="x", headers=headers).status_code == 403, "forged form accepted")
    require(site.browser.get("/", base_url="http://example.com").status_code == 400, "other host accepted")
    for command in ("UPDATE invoices SET ai_reading = NULL", "UPDATE history SET note = 'x'", "DELETE FROM history",
                    "UPDATE invoices SET state = 'final', note = NULL WHERE id = 23"):
        try:
            with site.connection:
                site.connection.execute(command)
        except sqlite3.IntegrityError:
            continue
        raise AssertionError(f"the database allowed: {command}")


CHECKS = [
    ("every page opens and shows its reasons", check_pages),
    ("a corrected misreading becomes final", check_correction),
    ("a wrong invoice needs a note to be approved", check_wrong_invoice),
    ("rejecting, late clicks and undo", check_reject),
    ("a scan needs a person who compared it", check_scan),
    ("invoice text, forged forms and history are safe", check_safety),
]


def main():
    failures = 0
    with tempfile.TemporaryDirectory() as folder:
        for title, check in CHECKS:
            try:
                check(Site(Path(folder) / "test.db"))
                print(f"PASS  {title}")
            except AssertionError as error:
                failures += 1
                print(f"FAIL  {title}: {error}")
    print(f"{len(CHECKS) - failures}/{len(CHECKS)} checks passed")
    sys.exit(1 if failures else 0)


if __name__ == "__main__":
    main()
