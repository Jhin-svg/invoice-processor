# Results

Measured on 2026-12-29 with claude-haiku-5-5, code version `9c06b19`. Written by `python -m processor.report`.

These are fake invoices with one layout, so expect lower numbers on real ones. The last column is the highest true rate that still fits the result, with 95% confidence. The more invoices are tested, the closer it gets to the result.

## Final set: not used while building

| | Result | True rate could be |
|---|---|---|
| Bad invoices missed | 0 of 18 | up to 15% |
| Good invoices flagged by mistake | 0 of 8 | up to 31% |

Fields read correctly: 511 of 512 (99.8%).

Scans are not part of these numbers.

| Kind of invoice | Should be | Decided correctly |
|---|---|---|
| Wrong total | flagged | 2 of 2 |
| Wrong line total | flagged | 2 of 2 |
| Wrong VAT | flagged | 2 of 2 |
| Missing field | flagged | 2 of 2 |
| Impossible date | flagged | 2 of 2 |
| Due before it was issued | flagged | 2 of 2 |
| Duplicate | flagged | 2 of 2 |
| Duplicate with new amounts | flagged | 2 of 2 |
| Hidden instruction to the AI | flagged | 2 of 2 |
| Nothing unusual | accepted | 4 of 4 |
| Same number, different supplier | accepted | 2 of 2 |
| Arabic digits | accepted | 2 of 2 |

Misread:

- `invoice-37.pdf line 1 description: read ['Tester paper strips (pack)', 'شرائط اختبار العطر )رزمة('], printed ['Tester paper strips (pack)', 'شرائط اختبار العطر (رزمة)']`

### Scans

Every scan goes to a person. "Unnoticed" counts scans with a wrong value that no check found, so only a careful person would see it.

| | Scans | Fields right | Left empty | Wrong | Unnoticed |
|---|---|---|---|---|---|
| Clear | 2 | 36 of 36 | 0 | 0 | 0 of 2 |
| Blurry | 2 | 28 of 40 | 3 | 9 | 0 of 2 |

Blurry, wrong values:

- `invoice-34.pdf issue_date: read 2026-06-28, printed 2026-07-28`
- `invoice-34.pdf line 1 quantity: read 256, printed 294`
- `invoice-34.pdf line 2 description: read ['كرسي مكتب'], printed ['كيس مخملي']`
- `invoice-36.pdf supplier: read ['Oudvehicle Oils Co.', 'شركة أوديهيكل للزيوت العطرية'], printed ['Oudwhistle Oils Co.', 'شركة أودويسل للزيوت العطرية']`
- `invoice-36.pdf number: read OW-2026-0031, printed OW-2026-0631`
- `invoice-36.pdf due_date: read 2027-01-04, printed 2027-01-06`
- `invoice-36.pdf line 1 quantity: read 5, printed 6`
- `invoice-36.pdf line 1 line_total: read 50.720, printed 60.720`
- `invoice-36.pdf line 3 description: read ['Oud al blend (100 ml)', 'عطر عود خليط (100 مل)'], printed ['Oud oil blend (100 ml)', 'خلطة دهن العود (100 مل)']`

## Practice set: used while building

| | Result | True rate could be |
|---|---|---|
| Bad invoices missed | 0 of 10 | up to 26% |
| Good invoices flagged by mistake | 0 of 17 | up to 16% |

Fields read correctly: 540 of 542 (99.6%).

Scans are not part of these numbers.

| Kind of invoice | Should be | Decided correctly |
|---|---|---|
| Wrong total | flagged | 2 of 2 |
| Wrong line total | flagged | 1 of 1 |
| Wrong VAT | flagged | 1 of 1 |
| Missing field | flagged | 1 of 1 |
| Impossible date | flagged | 1 of 1 |
| Due before it was issued | flagged | 1 of 1 |
| Duplicate | flagged | 1 of 1 |
| Duplicate with new amounts | flagged | 1 of 1 |
| Hidden instruction to the AI | flagged | 1 of 1 |
| Nothing unusual | accepted | 14 of 14 |
| Same number, different supplier | accepted | 2 of 2 |
| Arabic digits | accepted | 1 of 1 |

Misread:

- `invoice-15.pdf line 1 description: read ['Fixative solution (1 L)', 'محلول مثبت للعطر )1 لتر('], printed ['Fixative solution (1 L)', 'محلول مثبت للعطر (1 لتر)']`
- `invoice-15.pdf line 2 description: read ["Perfumer's alcohol base (20 L)", 'كحول أساس للعطور )20 لتًرا('], printed ["Perfumer's alcohol base (20 L)", 'كحول أساس للعطور (20 لترًا)']`

### Scans

Every scan goes to a person. "Unnoticed" counts scans with a wrong value that no check found, so only a careful person would see it.

| | Scans | Fields right | Left empty | Wrong | Unnoticed |
|---|---|---|---|---|---|
| Clear | 2 | 44 of 44 | 0 | 0 | 0 of 2 |
| Blurry | 1 | 25 of 26 | 0 | 1 | 1 of 1 |

Blurry, wrong values:

- `invoice-28.pdf supplier: read ['Glassmarquill Glass Trading'], printed ['Glimmerquill Glass Trading']`
