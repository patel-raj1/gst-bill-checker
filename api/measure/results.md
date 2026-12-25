# How well the AI reads bills

Model gemini-3.5-flash-lite, 2026-12-23, 45 bills. All bills are invented and have known answers.
1774 of 1775 values were read correctly (99.9%).

| Kind of bill | Bills | Read with no mistake |
|---|---|---|
| clean | 20 | 19 |
| mistake | 5 | 5 |
| tilted | 10 | 10 |
| unclear | 10 | 10 |

| Field | Read correctly |
|---|---|
| supplier_name | 45 of 45 |
| supplier_gstin | 44 of 45 |
| buyer_gstin | 45 of 45 |
| place_of_supply | 45 of 45 |
| bill_number | 45 of 45 |
| bill_date | 45 of 45 |
| taxable | 45 of 45 |
| cgst | 45 of 45 |
| sgst | 45 of 45 |
| igst | 45 of 45 |
| round_off | 45 of 45 |
| total | 45 of 45 |
| line_count | 45 of 45 |
| description (items) | 170 of 170 |
| hsn (items) | 170 of 170 |
| quantity (items) | 170 of 170 |
| rate (items) | 170 of 170 |
| discount (items) | 170 of 170 |
| taxable (items) | 170 of 170 |
| tax_rate (items) | 170 of 170 |

## Every failure

- clean-01: supplier_gstin. Printed: 07TPGPC1606O1ZG. Read: 07TPGPC160601ZG.
