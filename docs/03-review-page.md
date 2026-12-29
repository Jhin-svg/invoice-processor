# Step 3: the review page

## The idea

This is called **human in the loop**: the program handles the easy cases, and a person decides the
doubtful ones. It fails if people click Approve without looking. So the page shows the reason first,
marks the box it is about, and keeps the original invoice beside the form.

## The three choices

| Button | What happens |
|---|---|
| Save corrections | The checks run again. The invoice becomes final only if they all pass |
| Approve anyway | Becomes final with its problems still listed. Needs a note |
| Reject | Kept, but not used. Needs a note |

Any decision can be sent back to review.

## A misreading is not a wrong invoice

- **The AI misread it.** The paper says 242.242 and the form says 242.224. Correct the form, and the
  checks pass.
- **The supplier made a mistake.** The paper says 180.583, but the sum is 170.583. If you type 170.583,
  the source check answers that this number is not in the PDF. The form must say what the paper says,
  so the honest choice is Approve anyway or Reject, with a note.

A scan has no text to compare with, so there the person is the only check on the reading. They have to
tick "I compared every value with the picture" first. The sums, dates and duplicates are still checked.

## Rules kept by the database

`store.py` puts the most important rules in SQLite, so a bug in the page can't break them:

- An invoice with problems can't be final without a note.
- What the AI first read never changes. That is why corrections don't improve the accuracy score.
- History rows can be added, but not changed or deleted.

Someone who has the file could still remove these rules. They protect against mistakes, not attackers.

## Safety

- It only accepts connections from this computer.
- Invoice text is always shown as text, so an invoice can't add code to the page.
- The original is shown as a picture, which can't run anything.
- A form sent from another website is refused.

## Limits

- There is no login, so the history says what happened and when, but not who did it.
- It is made for one person at a time.

## Try it

1. Open invoice 12 and type `170.583` as the total. Read the reason you get, and explain it in your own
   words.
2. Open invoices 6 and 21. Which one would you reject, and what would you write in the note?
