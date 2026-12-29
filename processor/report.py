"""`python -m processor.report` writes docs/results.md from the stored results of both sets."""

import subprocess
from datetime import date
from math import comb

from .compare import DETAILS, score_folder
from .extract import MODEL
from .store import ROOT

PAGE = ROOT / "docs" / "results.md"
SETS = {"final": "Final set: not used while building", "practice": "Practice set: used while building"}
CASES = {
    "wrong_total": "Wrong total", "wrong_line_total": "Wrong line total", "wrong_vat": "Wrong VAT",
    "missing_field": "Missing field", "impossible_date": "Impossible date",
    "due_before_issue": "Due before it was issued", "duplicate": "Duplicate",
    "changed_duplicate": "Duplicate with new amounts", "hidden_instruction": "Hidden instruction to the AI",
    "plain": "Nothing unusual", "same_number": "Same number, different supplier",
    "arabic_digits": "Arabic digits",
}
SCANS = {"readable_scan": "Clear", "blurry_scan": "Blurry"}


def highest_rate(mistakes, total):
    """The highest true rate that still fits this result, with 95% confidence.

    With a true rate p, the chance of seeing this few mistakes is a binomial sum. We look for the
    p where that chance has dropped to 5%, by halving the range again and again.
    """
    if mistakes >= total:
        return 1.0
    low, high = 0.0, 1.0
    for _ in range(50):
        p = (low + high) / 2
        chance = sum(comb(total, k) * p**k * (1 - p)**(total - k) for k in range(mistakes + 1))
        low, high = (p, high) if chance > 0.05 else (low, p)
    return high


def git(*command):
    return subprocess.run(["git", *command], cwd=ROOT, check=True, capture_output=True, text=True).stdout.strip()


def rate_row(title, mistakes, total):
    return f"| {title} | {mistakes} of {total} | up to {highest_rate(mistakes, total):.0%} |"


def write_set(title, result):
    lines = [f"## {title}", "",
             "| | Result | True rate could be |", "|---|---|---|",
             rate_row("Bad invoices missed", len(result["missed"]), result["bad"]),
             rate_row("Good invoices flagged by mistake", len(result["flagged"]), result["good"]), "",
             f"Fields read correctly: {result['right']} of {result['fields']} "
             f"({result['right'] / result['fields']:.1%}).", "",
             "Scans are not part of these numbers.", "",
             "| Kind of invoice | Should be | Decided correctly |", "|---|---|---|"]
    for name, label in CASES.items():
        if case := result["cases"].get(name):
            lines.append(f"| {label} | {'flagged' if case['should_flag'] else 'accepted'} "
                         f"| {case['right']} of {case['count']} |")
    for name, label in DETAILS.items():
        if result[name]:
            lines += ["", f"{label}:", "", *(f"- `{item}`" for item in result[name])]
    return lines + [""] + write_scans(result["scans"])


def write_scans(scans):
    """Every scan goes to a person, so the question is how much they have to fix, and can they see it."""
    lines = ["### Scans", "", "Every scan goes to a person. \"Unnoticed\" counts scans with a wrong value that no "
             "check found, so only a careful person would see it.", "",
             "| | Scans | Fields right | Left empty | Wrong | Unnoticed |", "|---|---|---|---|---|---|"]
    for name, label in SCANS.items():
        if scan := scans.get(name):
            lines.append(f"| {label} | {scan['count']} | {scan['right']} of {scan['fields']} | {scan['empty']} "
                         f"| {len(scan['wrong'])} | {len(scan['unnoticed'])} of {scan['count']} |")
    for name, label in SCANS.items():
        scan = scans.get(name, {"wrong": [], "failed": []})
        if scan["failed"]:
            lines += ["", f"{label}, no reading at all:", "", *(f"- `{file}`" for file in scan["failed"])]
        if scan["wrong"]:
            lines += ["", f"{label}, wrong values:", "", *(f"- `{item}`" for item in scan["wrong"])]
    return lines + [""]


def main():
    if git("status", "--porcelain", "processor"):
        raise SystemExit("Commit your changes in processor/ first, so the score belongs to one version.")
    results = {name: score_folder(ROOT.joinpath("data", name).relative_to(ROOT)) for name in SETS}
    for name, result in results.items():
        if result["not_processed"]:
            raise SystemExit(f"{len(result['not_processed'])} invoices are not read yet. "
                             f"Run: python -m processor data/{name}")
    lines = ["# Results", "",
             f"Measured on {date.today()} with {MODEL}, code version `{git('rev-parse', '--short', 'HEAD')}`. "
             "Written by `python -m processor.report`.", "",
             "These are fake invoices with one layout, so expect lower numbers on real ones. The last "
             "column is the highest true rate that still fits the result, with 95% confidence. The more "
             "invoices are tested, the closer it gets to the result.", ""]
    for name, title in SETS.items():
        lines += write_set(title, results[name])
    PAGE.write_text("\n".join(lines).rstrip() + "\n", encoding="utf-8")
    final = results["final"]
    print(f"Final set: {len(final['missed'])} of {final['bad']} bad invoices missed, "
          f"{len(final['flagged'])} of {final['good']} good ones flagged, "
          f"{final['right']} of {final['fields']} fields right.")
    print(f"Wrote {PAGE.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
