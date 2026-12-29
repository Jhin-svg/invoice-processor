# Results

Measured on 2026-12-29 with claude-haiku-5-5, code version `8be2742`. Written by `python -m processor.report`.

These are fake invoices with one layout, so expect lower numbers on real ones. The last column is the highest true rate that still fits the result, with 95% confidence. The more invoices are tested, the closer it gets to the result.

## Final set: not used while building

| | Result | True rate could be |
|---|---|---|
| Bad invoices missed | 0 of 18 | up to 15% |
| Good invoices flagged by mistake | 0 of 8 | up to 31% |

Fields read correctly: 509 of 512 (99.4%).

4 scans went straight to review and are not part of these numbers.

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
- `invoice-48.pdf line 1 description: read ['Printed bottle labels (roll of 500)', 'ملصقات قوارير مطبوعة )لفة من 500('], printed ['Printed bottle labels (roll of 500)', 'ملصقات قوارير مطبوعة (لفة من 500)']`
- `invoice-48.pdf line 2 description: read ['Gift box stickers (sheet set)', 'ملصقات علب الهدايا )طقم('], printed ['Gift box stickers (sheet set)', 'ملصقات علب الهدايا (طقم)']`

## Practice set: used while building

| | Result | True rate could be |
|---|---|---|
| Bad invoices missed | 0 of 10 | up to 26% |
| Good invoices flagged by mistake | 0 of 17 | up to 16% |

Fields read correctly: 540 of 542 (99.6%).

3 scans went straight to review and are not part of these numbers.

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
