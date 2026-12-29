"""`python -m processor data/practice` reads, checks and stores every PDF in a folder."""

import sys
from pathlib import Path

import anthropic

from . import store
from .checks import Problem, find_problems
from .extract import ExtractionFailed, extract, make_client
from .pdf_text import PdfText

PRICE_IN, PRICE_OUT = 0.10, 0.50  # dollars per million tokens, Claude Haiku 5.5, December 2026

SCAN = Problem("scan", "This is a scan. Compare every value with the picture, because no check can do that.")


def process(connection, path, read):
    """Take one PDF from start to finish. `read` is the function that returns the form."""
    text = PdfText.read(path)
    # A scan never becomes final by itself, even if every other check passes: there is no text to
    # compare with, so a misread name or date would go unnoticed.
    problems = [SCAN] if text.is_empty() else []
    try:
        invoice = read(path)
    except ExtractionFailed as error:
        problems.append(Problem("extraction_failed", str(error)))
        return store.add(connection, str(path), None, problems), problems
    problems += find_problems(invoice, text, store.others(connection))
    return store.add(connection, str(path), invoice, problems), problems


def main():
    if len(sys.argv) != 2 or not Path(sys.argv[1]).is_dir():
        raise SystemExit("Usage: python -m processor data/practice")
    paths = sorted(Path(sys.argv[1]).glob("*.pdf"))
    client, connection = make_client(), store.connect()
    done = {row["file"] for row in store.load(connection)}
    tokens = [0, 0]

    def read(path):
        invoice, usage = extract(client, path)
        tokens[0] += usage.input_tokens
        tokens[1] += usage.output_tokens
        return invoice

    try:
        for path in paths:
            if str(path) in done:
                print(f"{path.name}  already stored, skipped")
                continue
            state, problems = process(connection, path, read)
            print(f"{path.name}  {state}")
            for problem in problems:
                print(f"    {problem.explanation}")
    except anthropic.AuthenticationError:
        raise SystemExit("The API key in .env was not accepted.")
    except anthropic.APIStatusError as error:
        raise SystemExit(f"The API refused the request ({error.status_code}): {error.message}\n"
                         "Finished invoices are saved. Run the same command to continue.")
    except anthropic.APIConnectionError:
        raise SystemExit("No connection to the API. Run the same command again to continue.")
    finally:
        cost = (tokens[0] * PRICE_IN + tokens[1] * PRICE_OUT) / 1_000_000
        print(f"\n{tokens[0]:,} tokens in, {tokens[1]:,} out: about ${cost:.3f}")


if __name__ == "__main__":
    main()
