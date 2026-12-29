# Invoice processor

Reads Arabic and English invoices, checks them with normal code, and sends doubtful ones to a
person. Nothing doubtful is saved as final.

**Status:** step 1 of 4 is done. The test invoices exist. Nothing reads them yet.

1. **Test invoices** (done): 60 fake invoices with an answer key
2. Extraction and checks
3. Review page
4. Accuracy tests, then scans

## How it will work

```mermaid
flowchart LR
    PDF[Invoice PDF] --> AI[AI reads the page<br>and fills in a form]
    AI --> C{Checks in<br>normal code}
    C -->|all pass| F[(Final)]
    C -->|any fail| R[Review page<br>with the reason]
    R -->|corrected or approved| F
```

The AI only reads. It never decides whether an invoice is correct.

## The test invoices

| Set | Invoices | Should go to review | Use |
|---|---|---|---|
| `data/practice` | 30 | 11 | Look at these while building |
| `data/final` | 30 | 20 | Leave alone until the accuracy test |

Every company, person and number is invented. [What is in them and why](docs/01-test-invoices.md).

## Run it on a Mac

You only need this to rebuild or check the invoices. The PDFs are already in `data/`.

```sh
brew install python@3.13 poppler
python3.13 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
playwright install chromium

python -m testdata.check   # test the files against the answer keys
python -m testdata         # rebuild the files
```

The fonts in `assets/fonts/` (Amiri and Noto Sans) come with their OFL licences.
