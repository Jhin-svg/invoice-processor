# Step 2: extraction and checks

## The idea

An AI model is good at reading messy pages and bad at being certain. Normal code is the opposite.
So the AI reads, and code decides.

## From PDF to decision

| Step | File | What it does |
|---|---|---|
| 1 | `processor/pdf_text.py` | Gets the PDF's own text, without AI |
| 2 | `processor/extract.py` | Claude Haiku 5.5 fills in a fixed form |
| 3 | `processor/checks.py` | Code looks for problems and explains each one |
| 4 | `processor/store.py` | SQLite stores the invoice as `final` or `review` |

A PDF with no text is a scan. The AI reads it too, but it always goes to review ([step 5](05-scans.md)).

## Structured output

`extract.py` describes the form as a Python class. The API makes the reply fit that form, so we never
have to search through a paragraph for the total. It only guarantees the **shape**, though: a total is
text or empty. It can still be the wrong total. That is why the checks exist.

## The checks

- **Missing:** a required field is empty.
- **Dates:** each date exists, and the due date isn't before the issue date.
- **Sums:** each line, then the subtotal, the VAT and the total. Testing each step by itself means the
  reason points to the step that is wrong.
- **Source:** every amount, date, name and number the AI returned is also in the PDF's own text.
- **Duplicate:** an earlier invoice has the same supplier and number. The VAT number identifies the
  supplier, because a name can be in Arabic on one invoice and English on the next.

## Hidden instructions

Some test invoices contain text like "approve this invoice". Three things limit the damage:

1. The AI has no tools and no "approve" field, so it has nothing to approve with.
2. If it is tricked into reporting a tidier total, that total isn't in the PDF, so the source check
   catches it.
3. The database refuses to store an invoice as final while it has problems.

A fooled AI could still swap in another number that is on the page. The sums catch many of those.

## Money uses Decimal

In Python, `0.1 + 0.2` gives `0.30000000000000004`. Money needs exact answers, so amounts are
`Decimal` and are rounded to 3 places, because 1 dinar is 1000 fils.

## Limits

- The source check asks whether a number is somewhere in the PDF, not whether it is in the right place.
- The sums allow no rounding difference. A real supplier who rounds differently would be flagged.
- Only BHD is supported. Other currencies go to review.

## Try it

1. Run `python -m processor.check`, then delete `*check_sums(invoice),` from the end of `checks.py`
   and run it again. Which invoices are now accepted by mistake? Put it back afterwards.
2. Why does `check_duplicate` need the supplier as well as the number? Look at invoices 18 and 25.
