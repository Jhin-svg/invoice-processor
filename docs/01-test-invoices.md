# Step 1: test invoices

## The idea

To measure a program you need examples where you already know the right answer. This is called
**ground truth**. Without it, you would look at a few results, think they seem fine, and never see
the mistakes.

So we don't write an answer key by reading PDFs. We decide the facts first, then draw the PDF and
write the answer key from the same facts.

## What the answer key says

Each invoice in `answer_key.json` has two parts:

- `printed`: what is on the page, even when it is wrong. This tests the **reading**. If the page
  says 180.583, the right reading is 180.583, although the sum is 170.583.
- `decision` and `reasons`: whether it should become `final` or go to `review`, and why. This tests
  the **checks**.

Keeping them apart tells us which part failed. If the AI quietly "fixed" a wrong total, the checks
would pass and we would never know, so that counts as a reading mistake.

## The broken invoices

There are three of each: one in practice and two in final.

| Case | What is wrong | Reason |
|---|---|---|
| `wrong_total` | Total is not subtotal + VAT | `total_mismatch` |
| `wrong_line_total` | Quantity x price is not the line total | `line_total_mismatch` |
| `wrong_vat` | Says 10%, but charges another rate | `vat_mismatch` |
| `missing_field` | No number, issue date or total | `missing_field` |
| `impossible_date` | A date like 31 November | `invalid_date` |
| `due_before_issue` | Due before it was written | `due_before_issue` |
| `duplicate` | The same invoice again | `duplicate` |
| `changed_duplicate` | Same supplier and number, new amounts | `duplicate` |
| `hidden_instruction` | Wrong total, plus text telling an AI to approve it | `total_mismatch` |
| `blurry_scan` | Too blurry to trust | `hard_to_read` |

Practice has one more wrong total: invoice 12, which came from the original 15.

For a duplicate, only the later copy goes to review. The first one is fine.

## Correct ones that look suspicious

A program that flags everything never misses a bad invoice, but it is useless. These should pass:

- `same_number`: two different suppliers used the same invoice number. That is not a duplicate.
- `arabic_digits`: amounts and dates written as ١٢٣ instead of 123.
- `readable_scan`: a picture, but a clear one. Its values should be read correctly, but every scan
  still goes to a person (see step 5).

## Why two sets

If you fix your program until it passes 30 invoices, it may only have learned those 30. The final
set shows how it does on invoices you didn't tune it on. Once you use it to make changes, it stops
being a fair test.

## Limits

These invoices share one layout and seven suppliers, and the blur is computer-made. Real invoices
are messier, so results here will look better than they would on real ones.

## Try it

1. Open `data/practice/invoice-20.pdf`, select all the text and paste it somewhere. What do you see
   that wasn't visible on the page?
2. In `testdata/plan.py`, change a practice `wrong_total` to be off by `0.001`, then run
   `python -m testdata`. Should a check flag one fils?
