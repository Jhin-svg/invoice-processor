# Invoice processor

Reads Arabic and English invoices, checks them with normal code, and sends doubtful ones to a
person. Nothing doubtful is saved as final.

**Status:** all five steps are built.

1. **Test invoices** (done): 60 fake invoices with an answer key
2. **Extraction and checks** (done): the AI reads, code checks
3. **Review page** (done): correct, approve or reject, with a history
4. **Accuracy tests** (done): scored on invoices kept aside while building
5. **Scans** (done): the AI fills in the form, and a person always compares it

## How it will work

```mermaid
flowchart LR
    PDF[Invoice PDF] --> AI[AI reads the page<br>and fills in a form]
    AI --> C{Checks in<br>normal code}
    C -->|all pass| F[(Final)]
    C -->|any fail,<br>or it is a scan| R[Review page<br>with the reason]
    R -->|corrected or approved| F
```

The AI only reads. It never decides whether an invoice is correct.
[How the checks work](docs/02-extraction-and-checks.md) and
[how reviewing works](docs/03-review-page.md).

## Results

The first run on 26 text invoices that were kept aside while building (code version `8be2742`):

| | Result | True rate could be |
|---|---|---|
| Bad invoices missed | 0 of 18 | up to 15% |
| Good invoices flagged by mistake | 0 of 8 | up to 31% |
| Fields read correctly | 509 of 512 | |

Scans always go to a person, so they are scored apart. Over all 7 scans (code version `9c06b19`):

| | Fields right | Left empty | Wrong |
|---|---|---|---|
| 4 clear scans | 80 of 80 | 0 | 0 |
| 3 blurry scans | 53 of 66 | 3 | 10 |

On blurry scans the AI usually guessed instead of leaving a field empty. On one of them, a wrong
supplier name passed every check.

The invoices are fake, share one layout, and only contain kinds of problem that we planned for, so
expect lower numbers on real ones. [The latest results](docs/results.md) include scans and everything
that was misread. [How they are measured](docs/04-accuracy.md), and [why scans always go to a
person](docs/05-scans.md).

## The test invoices

| Set | Invoices | Should go to review | Use |
|---|---|---|---|
| `data/practice` | 30 | 11 | Look at these while building |
| `data/final` | 30 | 20 | Leave alone until the accuracy test |

Every company, person and number is invented. [What is in them and why](docs/01-test-invoices.md).

## Run it on a Mac

```sh
brew install python@3.13 poppler
python3.13 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt

python -m processor.check                    # test the checks: free, no key needed
python -m web.check                          # test the review pages: free too
```

Reading invoices needs an [Anthropic API key](https://platform.claude.com/settings/keys) in a file
called `.env`, as `ANTHROPIC_API_KEY=your-key`. Git ignores that file.

```sh
python -m processor data/practice            # read, check and store each invoice
python -m processor.compare data/practice    # score the results against the answer key
python -m processor.report                   # score both sets and write docs/results.md
python -m web                                # then open http://127.0.0.1:8001
```

Results are kept in `invoices.db`. Invoices that are already stored are skipped, so delete that
file to start again. That also deletes your review decisions.

To rebuild the test invoices, run `playwright install chromium`, then `python -m testdata` and
`python -m testdata.check`.

The fonts in `assets/fonts/` (Amiri and Noto Sans) come with their OFL licences.
