# Dataset inspection | Step 2

**4,269 records, 13 columns, 62.22% approved.** Labels describe recorded decisions only. This is an educational classification dataset. It provides no repayment, default or creditworthiness outcome.

## File verification

- File `data/raw/loan_approval_dataset.csv` contains 384,337 bytes. SHA-256 is `4b5cd093d178378f4cfa8c107adb6e599b88be9d8a3b51f3b99c0d5914154e54`.
- Strict ASCII decoding succeeded. The bytes are valid UTF-8 without a BOM. The original encoding declaration is unknown.
- Standalone Python 3.14.7 parsed comma-delimited records using the standard CSV reader with spaces preserved. Every record has 13 fields. The count excludes one header.
- Git confirmed exclusion with `git check-ignore -v` under `.gitignore` line 34, `/data/raw/**`.

## Origin and units

Windows download metadata records `https://www.kaggle.com/` as the host. The exact source URL is **unverified**. A [possible Kaggle listing](https://www.kaggle.com/datasets/architsharma01/loan-approval-prediction-dataset) could not be matched to this file by version or checksum. The original collector, generation method, institution, geography, dates, sampling frame and license are unverified. Keep the CSV private pending permission checks.

Currency, monetary scale and loan-term units are unverified. Amounts below use stored numbers. The field names suggest annual income and requested amount, but the timing and meaning of the amount and term require source confirmation.

## Class distribution and totals

| Recorded status | Count | Share |
|---|---:|---:|
| Approved | 2,656 | 62.22% |
| Rejected | 1,613 | 37.78% |

Across all rows, requested loan amounts total **64,604,700,000** and average **15,133,450.46**. Mean annual income is **5,059,123.92** and mean CIBIL score is **599.94**.

## Source fields

See the [data dictionary](../docs/data_dictionary.md) for all 13 fields. Application rows are private.

## Numeric profile

Types and category counts appear in the [data dictionary](../docs/data_dictionary.md). SD is sample standard deviation. Quartiles use inclusive linear interpolation. Flags count observations outside Q1 minus 1.5 times the interquartile range or Q3 plus 1.5 times that range.

| Field | Mean | SD | Min | Q1 | Median | Q3 | Max | Flags |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| loan_id | 2,135.00 | 1,232.50 | 1 | 1,068.0 | 2,135.0 | 3,202.0 | 4,269 | 0 |
| no_of_dependents | 2.50 | 1.70 | 0 | 1.0 | 3.0 | 4.0 | 5 | 0 |
| income_annum | 5,059,123.92 | 2,806,839.83 | 200,000 | 2,700,000.0 | 5,100,000.0 | 7,500,000.0 | 9,900,000 | 0 |
| loan_amount | 15,133,450.46 | 9,043,362.98 | 300,000 | 7,700,000.0 | 14,500,000.0 | 21,500,000.0 | 39,500,000 | 0 |
| loan_term | 10.90 | 5.71 | 2 | 6.0 | 10.0 | 16.0 | 20 | 0 |
| cibil_score | 599.94 | 172.43 | 300 | 453.0 | 600.0 | 748.0 | 900 | 0 |
| residential_assets_value | 7,472,616.54 | 6,503,636.59 | -100,000 | 2,200,000.0 | 5,600,000.0 | 11,300,000.0 | 29,100,000 | 52 |
| commercial_assets_value | 4,973,155.31 | 4,388,966.09 | 0 | 1,300,000.0 | 3,700,000.0 | 7,600,000.0 | 19,400,000 | 37 |
| luxury_assets_value | 15,126,305.93 | 9,103,753.67 | 300,000 | 7,500,000.0 | 14,600,000.0 | 21,700,000.0 | 39,200,000 | 0 |
| bank_asset_value | 4,976,692.43 | 3,250,185.31 | 0 | 2,300,000.0 | 4,600,000.0 | 7,100,000.0 | 14,700,000 | 5 |

## Quality checks

- Found 0 empty, whitespace-only or common missing markers (NA, N/A, null, none, NaN, ?), ignoring case and surrounding spaces. Undocumented sentinel values remain possible.
- Duplicate rows beyond the first occurrence numbered 0. Excluding IDs also yielded 0 duplicates. IDs run consecutively from 1 to 4,269 with no repeats. Repeat applicants cannot be checked.
- Twelve headers and all 12,807 categorical cells have one leading space. No trailing whitespace or numeric padding appeared. Each categorical field has two consistent spellings with no case variants. Literal comparisons against unpadded labels would miss every row.
- All 28 negative cells are residential asset values of -100,000. Their meaning is unknown. Review possible coding or valuation issues before interpreting them.
- 0 scores fall outside the inclusive 300-900 range in the [CIBIL FAQ](https://www.cibil.com/faq/credit-score-and-loan-basics). Range validity does not establish authenticity.
- The asset flags above span 91 distinct records. These are statistical extremes, not confirmed errors. No records were changed or discarded.

## Target relationships and leakage risks

| Score | Term as stored | Approved | Rejected | Approval rate |
|---|---|---:|---:|---:|
| Below 550 | 2 or 4 | 185 | 168 | 52.41% |
| Below 550 | 6 to 20 | 0 | 1,432 | 0.00% |
| 550 or higher | All | 2,471 | 13 | 99.48% |

Only 185 of 1,785 records below 550 were approved, all at terms of 2 or 4. At or above 550, only 13 of 2,484 were rejected. These exploratory groups were identified in this file. The sharp split, even terms and monetary values in multiples of 100,000 suggest possible rules or synthetic generation. Neither is verified. Strong association alone does not prove leakage.

Exclude loan_status and its derivatives from predictors. Keep loan_id for auditing only. Confirm that scores, amounts, terms and valuations were available before the decision. Final negotiated terms could reveal the outcome. No timestamps support temporal validation, and no applicant key supports grouping by person. Limited demographic coverage constrains fairness analysis. Historical labels may reflect bias, and generalization to other populations is unknown.
