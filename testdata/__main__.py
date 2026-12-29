"""`python -m testdata` rebuilds the test invoices and their answer keys."""

import json

from .config import DATA, SETS
from .invoices import answer_key, build
from .render import render_all


def main():
    facts, invoices = build()
    render_all(facts, invoices)
    for name in SETS:
        chosen = [i for i in invoices if i["set"] == name]
        text = json.dumps(answer_key(facts, chosen), ensure_ascii=False, indent=2) + "\n"
        (DATA / name / "answer_key.json").write_text(text, encoding="utf-8")
        flagged = sum(bool(i["reasons"]) for i in chosen)
        print(f"{name}: {len(chosen)} invoices, {flagged} should go to review")


if __name__ == "__main__":
    main()
