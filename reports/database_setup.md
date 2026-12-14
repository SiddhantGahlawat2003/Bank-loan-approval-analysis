# Step 4 | Persistent MySQL verification

**Passed with one database-default warning.** Both persistent schemas on MySQL 26.10.0 are accessible. No account provisioning or additional privileges are needed.

## Access checks

| Account | Allowed database | Exact grants on each of four tables | Reads denied on opposite database |
| --- | --- | --- | --- |
| bank_reader | bank_loan_analytics | SELECT | 4 of 4 |
| bank_etl | bank_loan_analytics | SELECT, INSERT | 4 of 4 |
| bank_qa | bank_loan_analytics_qa | SELECT, INSERT | 4 of 4 |

SQLAlchemy authenticated each expected local identity from the project .venv. SHOW GRANTS matched the table grants plus USAGE only. No active roles or grant options appeared. Each account read all four permitted tables. MySQL denied all 12 cross-schema SELECT probes. ETL insert permission was verified from grants without writing to the main database.

## Configuration and fixes

The initial .env contained ten human-readable labels that dotenv could not parse. Converted them to valid keys after checking the values in memory and testing each login. Quoting preserved the parsed values. Reader settings use DB_* in the project file. ETL uses BANK_ETL_DB_USER and BANK_ETL_DB_PASSWORD. QA uses BANK_QA_DB_NAME, BANK_QA_DB_USER and BANK_QA_DB_PASSWORD. Host and port are shared unless overridden. Generic shell DB_* values are ignored. Git ignored .env, .env.local and credentials.json. The project .env is untracked.

The initial strict database-default check failed. Both databases use utf8mb4_unicode_ci while 01_create_database.sql specifies utf8mb4_0900_bin. The checker now explicitly warns for this existing default and continues to require utf8mb4_0900_bin on every table and text column. All current definitions passed. Future objects that omit explicit collation could inherit different comparison rules. No persistent DDL was executed. Exact database-default alignment would require administrator action only if desired.

## Verification evidence

- Per schema, 4 InnoDB tables, 20 columns, 11 indexes, 4 primary keys, 3 unique keys, 3 foreign keys and 11 enforced CHECK constraints matched. SHOW CREATE TABLE results matched across schemas and remained unchanged after QA.
- Idempotency was tested on disposable MySQL 26.10.0 with the observed persistent database defaults. Both scripts ran twice for each schema with QA name substitution. The repeated table definitions were identical and matched both persistent schemas. SHA-256 of the ordered table definition list was `d62f2ee3af1d4754c4b278497509a10923e3ce4d8a15d4a5039c0549d30b3309`. The disposable instance was shut down and removed.
- Persistent QA rejected 19 invalid inserts as expected. These covered three duplicate labels, three blank labels, a duplicate application key, three invalid foreign keys and nine numeric violations. Scores 300 and 900 were accepted. Residential values -100000 and 0 retained their values with flags 1 and 0.
- The QA transaction rolled back. All four QA tables were empty afterward. Fresh connections confirmed zero fact rows in each database. No main-schema writes were attempted.
- Raw CSV SHA-256 matched Step 2 at `4b5cd093d178378f4cfa8c107adb6e599b88be9d8a3b51f3b99c0d5914154e54`. Ruff passed.

## Repeat verification

Run `.\.venv\Scripts\python.exe -I scripts/check_database.py --all` from the workspace root while both schemas are empty and QA is idle. This checks the persistent accounts and schema and runs QA rollback tests. Disposable DDL replay and file integrity checks were separate. No remaining blockers for Step 4 verification.

