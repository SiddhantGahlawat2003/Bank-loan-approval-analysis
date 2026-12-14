# Step 5 | Data cleaning and ETL verification

**All 4,269 applications reconciled.** The second load wrote zero rows. No remaining ETL blockers.

## Extraction and preservation

The project Python 3.14.7 environment read the original bytes once per extraction, checked the Step 2 SHA-256 and decoded strict UTF-8. All 13 ordered fields and 4,269 rows passed width, type and domain validation. The cleaned CSV contains the same 13 source fields. Twelve headers and 12,807 categorical values lost surrounding whitespace. An independent CSV comparison ignoring source delimiter padding found every field equal in original row order. No exclusions, imputations, rescaling or currency or term-unit assumptions were made.

IDs are unique from 1 through 4,269. The six dimension values are Graduate, Not Graduate, No, Yes, Approved and Rejected. Each pair maps to keys 1 and 2 in that order. Counts, scores and terms are integers. Monetary values use Decimal and DECIMAL(20,2). Signed residential values are preserved. No duplicate IDs, unresolved foreign keys, invalid categories or flag mismatches were found.

## Persistent MySQL reconciliation

| Run | Dimension rows inserted | Facts inserted | Facts skipped | Final facts |
| --- | ---: | ---: | ---: | ---: |
| First | 6 | 4,269 | 0 | 4,269 |
| Second | 0 | 0 | 4,269 | 4,269 |

bank_etl compared every existing key and value before inserting dimensions then facts in batches of at most 500 in one transaction. Unexpected rows or conflicting values abort the snapshot. Every stored value including each generated flag was compared before commit. A separate bank_reader session confirmed identical contents, 4,269 distinct IDs after joining all dimensions, 2,656 approvals and 1,613 rejections. All six financial totals matched the source exactly.

| Field | Reconciled sum in stored units |
| --- | ---: |
| income_annum | 21,597,400,000.00 |
| loan_amount | 64,604,700,000.00 |
| residential_assets_value | 31,900,600,000.00 |
| commercial_assets_value | 21,230,400,000.00 |
| luxury_assets_value | 64,574,200,000.00 |
| bank_asset_value | 21,245,500,000.00 |

Both runs and the reader produced the same SHA-256 over sorted JSON of all four tables keyed by primary key, including decimal strings and generated flags.

- Database `dd33e516f13953e4dbfdb1da8014f88c6a1547a9f5edbd9bcdeb656bb9e7cf32`
- Original CSV `4b5cd093d178378f4cfa8c107adb6e599b88be9d8a3b51f3b99c0d5914154e54`
- Cleaned CSV `0ac8fdeb7c8d4a6432a5e0d5e6d36b33d68f511bd2cef06539bf56caaa3b3450`
- Outlier audit `67979797374d1bd7bb20c0d28521bece239aed2466c279aa05d345550c70241d`

Both processed file hashes repeated exactly. Files are staged before the database transaction and published after commit. If file publication fails, rerun to regenerate the outputs without duplicating rows.

## Anomaly investigation

All 28 residential values of -100,000 remain unchanged and carry the generated flag 1. The other 4,241 flags are 0. The cause of the negatives remains unknown. None overlaps with the statistical extremes.

Inclusive quartiles and 1.5 times the interquartile range reproduced 94 flagged cells across 91 applications. Every flagged value was above its upper fence and matched the raw value. The local, Git-ignored audit CSV (local file `data/processed/loan_approval_outliers.csv`) records each ID, field, value, both fences and negative flag.

| Asset field | Upper fence | Observed flagged range | Cells |
| --- | ---: | ---: | ---: |
| Residential | 24,950,000 | 25,000,000 to 29,100,000 | 52 |
| Commercial | 17,050,000 | 17,200,000 to 19,400,000 | 37 |
| Bank | 14,300,000 | 14,400,000 to 14,700,000 | 5 |

Of the 88 single-field cases, 50 were residential, 34 commercial and 4 bank. Two applications exceeded both residential and commercial fences. One exceeded commercial and bank fences. All 91 have recorded annual income of at least 8,500,000. Their large asset values warrant source review, but the available fields do not establish a recording error. All remain intact in the cleaned CSV (local file `data/processed/loan_approval_cleaned.csv`) and database.

## Testing and recovery

- Pytest passed all 19 tests. Invalid bytes, file structure, checksums, domains, precision and duplicate IDs were covered. Synthetic QA tests verified exact decimals, repeat skipping, conflict rejection, account isolation and rollback after a forced duplicate key error. Fresh reads confirmed unchanged empty QA tables.
- The Step 4 checker now compares main table counts across accounts while continuing to require empty QA tables. All 19 separate QA constraint rejections passed, with 12 cross-schema reads denied. The existing database default collation warning persists. All actual table and text collations match the DDL.
- The initial pytest temporary directory was inaccessible. The checksum test now uses an in-memory file mock. Ruff import and iteration issues were corrected. Pytest, Ruff, compilation and independent reconciliation passed on rerun.

## Repeat from project root

```powershell
.\.venv\Scripts\python.exe -I -m pytest -q
.\.venv\Scripts\python.exe -I -m ruff check .
.\.venv\Scripts\python.exe -I -m compileall -q src scripts tests
.\.venv\Scripts\python.exe -I scripts/run_etl.py
.\.venv\Scripts\python.exe -I scripts/validate_data.py
.\.venv\Scripts\python.exe -I scripts/check_database.py --all
```

Keep QA empty and idle for the rollback tests. The extractor is pinned to this snapshot. Any future source revision needs explicit review before ingestion.

