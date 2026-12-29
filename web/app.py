"""The review pages: a list of invoices, and one invoice beside its original."""

import re
import subprocess
from functools import lru_cache

from flask import Flask, Response, abort, g, redirect, render_template, request, send_file, send_from_directory, url_for

from processor import store
from processor.extract import Invoice, Line

from . import review

STATES = {"review": "To review", "final": "Final", "rejected": "Rejected"}
EMPTY_LINE = Line(**dict.fromkeys(Line.model_fields))

app = Flask(__name__)
app.config.update(DATABASE=store.DATABASE, MAX_CONTENT_LENGTH=200_000,
                  # Refuse other host names, so a website can't point its own name at this app.
                  TRUSTED_HOSTS=["127.0.0.1", "localhost"])


@app.before_request
def refuse_forged_forms():
    """Browsers say which site a form came from. Accept only our own pages."""
    if request.method == "POST" and request.headers.get("Origin") != request.host_url.rstrip("/"):
        abort(403)


@app.after_request
def add_safety_headers(response):
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["Cache-Control"] = "no-store"
    if response.mimetype == "text/html":
        # Invoice text is shown as text. If some of it ever got through as code, only the script
        # file in our own static folder is allowed to run.
        response.headers["Content-Security-Policy"] = (
            "default-src 'none'; style-src 'self'; script-src 'self'; img-src 'self'; font-src 'self'; "
            "form-action 'self'; base-uri 'none'; frame-ancestors 'none'")
    return response


def database():
    if "database" not in g:
        g.database = store.connect(app.config["DATABASE"])
    return g.database


@app.teardown_appcontext
def close_database(_):
    if "database" in g:
        g.database.close()


@app.template_filter("direction")
def direction(text):
    return "rtl" if re.search("[\u0600-\u06ff]", text or "") else "ltr"


@app.template_filter("name")
def name(file):
    return file.rsplit("/", 1)[-1]


def find(invoice_id):
    return store.load_one(database(), invoice_id) or abort(404)


def pdf_path(invoice_id):
    """Only files inside data/ can be shown, whatever the database says."""
    path = (store.ROOT / find(invoice_id)["file"]).resolve()
    if not path.is_relative_to(store.ROOT / "data") or not path.is_file():
        abort(404)
    return path


@lru_cache(maxsize=64)
def draw_page(path, page):
    """Turn a PDF page into a picture. A picture can't run scripts or hide text."""
    result = subprocess.run(["pdftoppm", "-r", "130", "-png", "-f", str(page), "-l", str(page), str(path)],
                            capture_output=True, check=True)
    return result.stdout


@lru_cache(maxsize=64)
def count_pages(path):
    info = subprocess.run(["pdfinfo", str(path)], capture_output=True, text=True, check=True).stdout
    return int(re.search(r"Pages:\s+(\d+)", info)[1])


@app.get("/")
def invoices():
    state = request.args.get("state", "review")
    if state not in STATES:
        abort(404)
    rows = store.load(database())
    counts = {key: sum(row["state"] == key for row in rows) for key in STATES}
    return render_template("list.html", rows=[row for row in rows if row["state"] == state],
                           state=state, states=STATES, counts=counts)


def show(row, invoice, note="", error=None, status=200):
    waiting = [r["id"] for r in store.load(database()) if r["state"] == "review" and r["id"] != row["id"]]
    after = [i for i in waiting if i > row["id"]]
    empty = Invoice(**dict.fromkeys(review.FIELDS), lines=[EMPTY_LINE] * 2)
    problems = row["problems"]
    return render_template(
        "invoice.html", row=row, invoice=invoice or empty, note=note, error=error, states=STATES,
        marked={problem.field for problem in problems}, empty_line=EMPTY_LINE,
        is_scan=review.is_scan(row), pages=count_pages(pdf_path(row["id"])), history=store.load_history(database(), row["id"]),
        next_id=(after or waiting or [None])[0]), status


@app.get("/invoice/<int:invoice_id>")
def invoice(invoice_id):
    row = find(invoice_id)
    return show(row, row["current"])


@app.post("/invoice/<int:invoice_id>")
def submit(invoice_id):
    row, action = find(invoice_id), request.form.get("action")
    try:
        if action == "reopen":
            review.reopen(database(), row)
        elif action in ("save", "approve", "reject"):
            typed = review.read_form(request.form)
            try:
                review.submit(database(), row, action, typed, request.form.get("note"),
                              compared="compared" in request.form)
            except review.NotAllowed as reason:
                return show(row, typed, request.form.get("note"), str(reason), 400)
        else:
            abort(400)
    except store.AlreadyDecided:
        row = find(invoice_id)
        return show(row, row["current"], error="This invoice was already decided. Nothing was changed.", status=409)
    return redirect(url_for("invoice", invoice_id=invoice_id), code=303)


@app.get("/invoice/<int:invoice_id>/page/<int:page>.png")
def page_picture(invoice_id, page):
    path = pdf_path(invoice_id)
    if not 1 <= page <= count_pages(path):
        abort(404)
    return Response(draw_page(path, page), mimetype="image/png")


@app.get("/invoice/<int:invoice_id>/original.pdf")
def original(invoice_id):
    return send_file(pdf_path(invoice_id), mimetype="application/pdf")


@app.get("/fonts/<path:file>")
def fonts(file):
    return send_from_directory(store.ROOT / "assets" / "fonts", file)
