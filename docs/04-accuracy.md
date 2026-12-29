# Step 4: accuracy tests

## A held-out test

While building, we looked at the practice invoices and fixed what went wrong. A good score there only
shows that we fixed what we saw. The final set was kept aside, so it is closer to meeting new invoices.

It works once. After you change the code because of a final result, that set is practice too, and you
need new invoices for a fair score.

## Two kinds of mistake

| | It was flagged | It was accepted |
|---|---|---|
| **Bad invoice** | Right | **Missed**: it could be paid |
| **Good invoice** | Flagged by mistake: costs a minute | Right |

In textbooks, the share of bad invoices that were flagged is called **recall**. We report the opposite,
the share that was missed, because that is the number that costs money.

You can always get zero missed by flagging everything. That is why both numbers are shown together.

## How sure can we be?

Missing 0 of 10 does not mean the program never misses. If it really missed 1 in 10, you would still
see 0 of 10 about a third of the time (0.9 to the power of 10 is 0.35). So the results show the
highest true rate that still fits.

## What the score is based on

It uses what the AI first read and what the checks first said. Corrections on the review page are not
counted, or a person's work would make the AI look better.

## Try it

1. How many bad invoices would you need to test, with none missed, before "up to 5%" is fair? Try
   `highest_rate(0, n)` in Python with different numbers.
2. A friend says their program is 97% accurate on 100 invoices, and 3 of those are bad. How could it
   get that score without checking anything?
