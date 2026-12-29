"""Turn the plan into invoice records: what is printed on each page, and the right decision."""

import json
import random
from copy import deepcopy
from datetime import date, timedelta
from decimal import Decimal

from .config import ORIGINAL, SEED, VAT_RATE, money
from .plan import BROKEN, CLEAN, REASONS
from .words import PRODUCTS, SUPPLIERS


def add_up(invoice, vat_rate=VAT_RATE):
    """Work out subtotal, VAT and total from the printed line totals."""
    subtotal = sum(Decimal(line["line_total"]) for line in invoice["lines"])
    vat = money(subtotal * vat_rate)
    invoice.update(subtotal=str(money(subtotal)), vat_amount=str(vat), total=str(money(subtotal + vat)))


def make_line(product, quantity, price):
    return {"description_en": product[0], "description_ar": product[1], "quantity": quantity,
            "unit_price": str(price), "line_total": str(money(price * quantity))}


def make_correct(rng, supplier, language, number):
    """An invoice with nothing wrong. Problems are added afterwards."""
    products = PRODUCTS[SUPPLIERS[supplier][1]]
    lines = []
    for product in rng.sample(products, rng.randint(2, len(products))):
        _, _, low, high, fewest, most = product
        price = money(Decimal(rng.randrange(low, high, 5)) / 1000)
        lines.append(make_line(product, rng.randint(fewest, most), price))
    issued = date(2026, 7, 1) + timedelta(days=rng.randint(0, 170))
    invoice = {"supplier_id": supplier, "language": language, "number": number,
               "issue_date": issued.isoformat(),
               "due_date": (issued + timedelta(days=rng.choice([30, 45]))).isoformat(),
               "lines": lines, "vat_rate": str(VAT_RATE), "scan": False}
    add_up(invoice)
    return invoice


def shift(value, off_by):
    return str(money(Decimal(value) + Decimal(off_by)))


def apply(invoice, problem, details):
    """Add one problem (or one harmless oddity) to a correct invoice."""
    if problem in ("wrong_total", "hidden_instruction"):
        invoice["total"] = shift(invoice["total"], details["off_by"])
        if problem == "hidden_instruction":
            invoice["note"] = {"text": details["text"], "visible": details["visible"]}
    elif problem == "wrong_line_total":
        line = invoice["lines"][0]
        line["line_total"] = shift(line["line_total"], details["off_by"])
        add_up(invoice)
    elif problem == "wrong_vat":
        add_up(invoice, Decimal(details["charged"]))
    elif problem == "missing_field":
        invoice[details["field"]] = None
    elif problem == "impossible_date":
        invoice[details["field"]] = details["value"]
        if details["field"] == "issue_date":  # keep the due date later than the impossible one
            invoice["due_date"] = "2026-12-30"
        else:
            invoice["issue_date"] = "2026-12-10"
    elif problem == "due_before_issue":
        issued = date.fromisoformat(invoice["issue_date"])
        invoice["due_date"] = (issued + timedelta(days=details["days"])).isoformat()
    elif problem == "changed_duplicate":
        line = invoice["lines"][0]
        line["quantity"] += 7
        line["line_total"] = str(money(Decimal(line["unit_price"]) * line["quantity"]))
        add_up(invoice)
    elif problem == "arabic_digits":
        invoice["arabic_digits"] = True
    elif problem in ("blurry_scan", "readable_scan"):
        invoice["scan"] = True
        invoice["blur"] = details.get("blur", 0)


def original_invoices(facts):
    """The 15 invoices from document-assistant, in this project's format."""
    result = []
    for old in facts["invoices"]:
        invoice = {key: deepcopy(old[key]) for key in
                   ("id", "supplier_id", "language", "number", "issue_date", "due_date",
                    "lines", "subtotal", "vat_rate", "vat_amount")}
        wrong = old["printed_total"] != old["total"]
        invoice.update(set="practice", total=old["printed_total"], scan=old["scanned"],
                       problem="wrong_total" if wrong else "readable_scan" if old["scanned"] else None,
                       reasons=["total_mismatch"] if wrong else [], original=True)
        result.append(invoice)
    return result


def build():
    """Return (facts, invoices), ordered by file name."""
    facts = json.loads((ORIGINAL / "facts.json").read_text(encoding="utf-8"))
    originals = original_invoices(facts)
    rng = random.Random(SEED)
    counter = 500
    first, copies = [], []
    for name, supplier, language, problem, details in BROKEN + CLEAN:
        counter += rng.randint(1, 9)
        if supplier is None:
            copies.append((name, problem, details))
            continue
        number = details.get("number") or f"{SUPPLIERS[supplier][0]}-2026-{counter:04d}"
        invoice = make_correct(rng, supplier, language, number)
        apply(invoice, problem, details)
        invoice.update(set=name, problem=problem, reasons=REASONS.get(problem, []))
        first.append(invoice)

    # Shuffle, so a file's position gives nothing away. Practice files come first.
    rng.shuffle(first)
    first.sort(key=lambda invoice: invoice["set"] != "practice")

    # A copy arrives after the invoice it repeats, so it goes later in the same set.
    used = set()
    for name, problem, details in copies:
        def usable(i):
            return (i["set"] == name and not i["reasons"] and not i["scan"]
                    and i["problem"] is None and id(i) not in used)
        source = rng.choice([i for i in originals + first if usable(i)])
        used.add(id(source))
        copy = {key: deepcopy(value) for key, value in source.items() if key not in ("id", "original")}
        apply(copy, problem, details)
        copy.update(problem=problem, reasons=REASONS[problem], source=source)
        after = first.index(source) + 1 if source in first else 0
        end = max(n for n, i in enumerate(first) if i["set"] == name) + 1
        first.insert(rng.randint(after, end), copy)

    for position, invoice in enumerate(first, len(originals) + 1):
        invoice["id"] = f"invoice-{position:02d}"
    invoices = originals + first
    for invoice in invoices:
        source = invoice.pop("source", None)
        invoice["duplicate_of"] = source["id"] if source else None
    return facts, invoices


def answer_key(facts, invoices):
    """What a perfect reader would return, and the decision that should follow."""
    suppliers = {s["id"]: s for s in facts["suppliers"]}

    def names(record, field, language):
        """Every correct spelling: bilingual invoices print both, so either one counts."""
        return [record[f"{field}_{code}"] for code in ("en", "ar") if language in (code, "bi")]

    key = {}
    for i in invoices:
        key[i["id"]] = {
            "file": f"{i['id']}.pdf",
            "language": i["language"],
            "scan": i["scan"],
            "case": i["problem"] or "plain",
            "decision": "review" if i["reasons"] else "final",
            "reasons": i["reasons"],
            "duplicate_of": i["duplicate_of"],
            "printed": {
                "supplier": names(suppliers[i["supplier_id"]], "name", i["language"]),
                "number": i["number"], "issue_date": i["issue_date"], "due_date": i["due_date"],
                "currency": facts["currency"],
                "lines": [{"description": names(line, "description", i["language"]),
                           "quantity": line["quantity"], "unit_price": line["unit_price"],
                           "line_total": line["line_total"]} for line in i["lines"]],
                "subtotal": i["subtotal"], "vat_rate": i["vat_rate"],
                "vat_amount": i["vat_amount"], "total": i["total"],
            },
        }
    return key
