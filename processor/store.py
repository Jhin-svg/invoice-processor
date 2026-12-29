"""Keep every invoice in one SQLite file, with a history of what happened to it."""

import json
import sqlite3
from pathlib import Path

from .checks import Problem
from .extract import Invoice

ROOT = Path(__file__).resolve().parent.parent
DATABASE = ROOT / "invoices.db"
VERSION = 2

# The rules live in the database as well as in the code. Even if our code has a bug:
# - an invoice with problems can't become final without a person's note,
# - what the AI first read can't be changed,
# - the history can only grow.
SCHEMA = """
CREATE TABLE IF NOT EXISTS invoices (
    id          INTEGER PRIMARY KEY,
    file        TEXT NOT NULL UNIQUE,
    state       TEXT NOT NULL CHECK (state IN ('review', 'final', 'rejected')),
    ai_reading  TEXT,
    ai_problems TEXT NOT NULL,
    current     TEXT,
    problems    TEXT NOT NULL,
    note        TEXT,
    CHECK (state <> 'final' OR (current IS NOT NULL
           AND (problems = '[]' OR trim(coalesce(note, '')) <> ''))),
    CHECK (state <> 'rejected' OR trim(coalesce(note, '')) <> '')
);
CREATE TABLE IF NOT EXISTS history (
    id         INTEGER PRIMARY KEY,
    invoice_id INTEGER NOT NULL REFERENCES invoices (id),
    action     TEXT NOT NULL,
    note       TEXT,
    changes    TEXT NOT NULL,
    at         TEXT NOT NULL DEFAULT (datetime('now', 'localtime'))
);
CREATE TRIGGER IF NOT EXISTS keep_ai_reading BEFORE UPDATE OF file, ai_reading, ai_problems ON invoices
BEGIN SELECT RAISE(ABORT, 'what the AI read cannot be changed'); END;
CREATE TRIGGER IF NOT EXISTS keep_history BEFORE UPDATE ON history
BEGIN SELECT RAISE(ABORT, 'history cannot be changed'); END;
CREATE TRIGGER IF NOT EXISTS keep_history_rows BEFORE DELETE ON history
BEGIN SELECT RAISE(ABORT, 'history cannot be deleted'); END;
"""


class AlreadyDecided(Exception):
    """Someone changed this invoice after the page was opened."""


def connect(path=DATABASE):
    connection = sqlite3.connect(path)
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA foreign_keys = ON")
    version = connection.execute("PRAGMA user_version").fetchone()[0]
    is_new = connection.execute("SELECT count(*) FROM sqlite_master").fetchone()[0] == 0
    if not is_new and version != VERSION:
        raise SystemExit(f"{path} was made by an older version. Delete it and read the invoices again.")
    if is_new:
        connection.executescript(f"{SCHEMA} PRAGMA user_version = {VERSION};")
    return connection


def to_json(value):
    if isinstance(value, Invoice):
        return value.model_dump_json()
    return None if value is None else json.dumps(value, ensure_ascii=False)


def add(connection, file, invoice, problems):
    """Store what the AI read and what the checks said about it."""
    state = "review" if problems else "final"
    with connection:
        added = connection.execute(
            "INSERT INTO invoices (file, state, ai_reading, ai_problems, current, problems) "
            "VALUES (?, ?, ?, ?, ?, ?)", (file, state, to_json(invoice), to_json(problems),
                                          to_json(invoice), to_json(problems)))
        add_history(connection, added.lastrowid, "passed the checks" if state == "final" else "sent to review")
    return state


def add_history(connection, invoice_id, action, note=None, changes=()):
    connection.execute("INSERT INTO history (invoice_id, action, note, changes) VALUES (?, ?, ?, ?)",
                       (invoice_id, action, note, to_json(list(changes))))


def change(connection, invoice_id, before, state, action, invoice, problems, note=None, changes=()):
    """Move an invoice from the state `before` to `state`, and write down what happened."""
    with connection:
        updated = connection.execute(
            "UPDATE invoices SET state = ?, current = ?, problems = ?, note = ? WHERE id = ? AND state = ?",
            (state, to_json(invoice), to_json(problems), note, invoice_id, before))
        if updated.rowcount != 1:
            raise AlreadyDecided
        add_history(connection, invoice_id, action, note, changes)


def to_row(row):
    result = dict(row)
    for column in ("ai_reading", "current"):
        result[column] = Invoice.model_validate_json(row[column]) if row[column] else None
    for column in ("ai_problems", "problems"):
        result[column] = [Problem(*problem) for problem in json.loads(row[column])]
    return result


def load(connection):
    return [to_row(row) for row in connection.execute("SELECT * FROM invoices ORDER BY id")]


def load_one(connection, invoice_id):
    row = connection.execute("SELECT * FROM invoices WHERE id = ?", (invoice_id,)).fetchone()
    return to_row(row) if row else None


def load_history(connection, invoice_id):
    rows = connection.execute("SELECT * FROM history WHERE invoice_id = ? ORDER BY id", (invoice_id,))
    return [{**dict(row), "changes": json.loads(row["changes"])} for row in rows]


def others(connection, invoice_id=None):
    """(file, invoice) of every other invoice. A rejected one no longer counts as a duplicate."""
    return [(row["file"], row["current"]) for row in load(connection)
            if row["current"] and row["id"] != invoice_id and row["state"] != "rejected"]
