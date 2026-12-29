"""Keep every invoice in one SQLite file, as either `final` or `review`."""

import json
import sqlite3
from pathlib import Path

from .extract import Invoice

DATABASE = Path(__file__).resolve().parent.parent / "invoices.db"

# The last rule is a safety net: even if our code has a bug, SQLite refuses to store an invoice
# as final while it still has problems or no data.
SCHEMA = """
CREATE TABLE IF NOT EXISTS invoices (
    id        INTEGER PRIMARY KEY,
    file      TEXT NOT NULL UNIQUE,
    state     TEXT NOT NULL CHECK (state IN ('final', 'review')),
    extracted TEXT,
    problems  TEXT NOT NULL,
    added_at  TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CHECK (state = 'review' OR (problems = '[]' AND extracted IS NOT NULL))
)"""


def connect(path=DATABASE):
    connection = sqlite3.connect(path)
    connection.row_factory = sqlite3.Row
    connection.execute(SCHEMA)
    return connection


def save(connection, file, invoice, problems):
    state = "review" if problems else "final"
    with connection:
        connection.execute(
            "INSERT INTO invoices (file, state, extracted, problems) VALUES (?, ?, ?, ?)",
            (file, state, invoice.model_dump_json() if invoice else None,
             json.dumps(problems, ensure_ascii=False)))
    return state


def load(connection):
    """Return every row, with its invoice and problems turned back into Python."""
    return [{"file": row["file"], "state": row["state"],
             "invoice": Invoice.model_validate_json(row["extracted"]) if row["extracted"] else None,
             "problems": [tuple(problem) for problem in json.loads(row["problems"])]}
            for row in connection.execute("SELECT * FROM invoices ORDER BY id")]
