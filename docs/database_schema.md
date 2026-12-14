# Bank loan schema and administrator runbook

One row in `fact_loan_application` represents one application. The source `loan_id` is its primary key. It does not identify a person. There are no dates, repayment events or default labels. Status records a historical decision only.

## Mapping all 13 source fields

| Source | Storage and validation |
| --- | --- |
| loan_id | Positive unsigned BIGINT, unique by primary key |
| no_of_dependents | Unsigned SMALLINT, zero permitted |
| education | education_id references dim_education.education_id, label in education |
| self_employed | employment_id references dim_employment.employment_id, label in self_employed |
| income_annum | Nonnegative DECIMAL(20,2) |
| loan_amount | Positive DECIMAL(20,2) |
| loan_term | Positive unsigned INT, unit unknown |
| cibil_score | Unsigned SMALLINT, inclusive 300 to 900 |
| residential_assets_value | Signed DECIMAL(20,2). Stored generated negative_residential is 1 below zero and 0 otherwise |
| commercial_assets_value, luxury_assets_value, bank_asset_value | Three nonnegative DECIMAL(20,2) fields |
| loan_status | loan_status_id references dim_loan_status.loan_status_id, label in loan_status |

All source-backed columns are required. Monetary units and currency are unknown. Decimal capacity does not imply a currency conversion. Each dimension uses an explicitly assigned unsigned SMALLINT primary key and unique VARCHAR(64) value. The utf8mb4_0900_bin collation distinguishes case and padding. TRIM only checks for empty or space-only labels. It does not rewrite stored values. Use strict SQL mode and never use INSERT IGNORE. Investigate rejected inputs separately without silently altering them.

All tables use InnoDB. Each dimension relates to many applications. The foreign keys have restrictive default actions. Fact indexes cover education, employment, status with score, and score alone. Primary and unique keys are indexed. Neither script seeds rows. Reapplying CREATE IF NOT EXISTS leaves existing objects in place. It cannot repair schema drift.

## Administrator provisioning

Use an existing authorized local administrator in a private session. Do not give application accounts global privileges. First inspect existing objects and account names. Stop if they belong to another workload. MySQL DDL commits independently of transactions.

```sql
SELECT VERSION(), @@port, @@sql_mode;
SELECT TABLE_SCHEMA, TABLE_NAME FROM information_schema.tables
WHERE TABLE_SCHEMA IN ('bank_loan_analytics','bank_loan_analytics_qa');
SELECT User, Host FROM mysql.user WHERE User IN ('bank_reader','bank_etl','bank_qa');
```

From the project root, open the MySQL command line with your administrator login and a password prompt. Run these mysql client commands twice to check repeatability. The linked files contain the exact [database SQL](../sql/01_create_database.sql) and [table SQL](../sql/02_create_schema.sql).

```text
SOURCE sql/01_create_database.sql
SOURCE sql/02_create_schema.sql
```

For QA, run the following PowerShell command from the same directory with the authorized administrator username in `$env:BANK_ADMIN_USER`. It targets only the separate QA database by substituting the fixed identifier in both scripts. The client prompts for the password. Use the same local server and port as above.

```powershell
if (-not $env:BANK_ADMIN_USER) { throw 'Set BANK_ADMIN_USER first' }
Get-Content sql/01_create_database.sql,sql/02_create_schema.sql |
    ForEach-Object { $_.Replace('bank_loan_analytics','bank_loan_analytics_qa') } |
    mysql --host=localhost --port=3306 --user=$env:BANK_ADMIN_USER --password
```

Run the following SQL once for new accounts only. Each CREATE USER returns a generated secret once. Save it privately in a password manager. Do not share output, record it in project reports or pass passwords on the command line. The reader can query, the future ETL account can query and append, and QA can only query and insert in QA. No account needs UPDATE, DELETE, DDL or grant rights.

```sql
CREATE USER 'bank_reader'@'localhost' IDENTIFIED BY RANDOM PASSWORD;
GRANT SELECT ON bank_loan_analytics.dim_education TO 'bank_reader'@'localhost';
GRANT SELECT ON bank_loan_analytics.dim_employment TO 'bank_reader'@'localhost';
GRANT SELECT ON bank_loan_analytics.dim_loan_status TO 'bank_reader'@'localhost';
GRANT SELECT ON bank_loan_analytics.fact_loan_application TO 'bank_reader'@'localhost';

CREATE USER 'bank_etl'@'localhost' IDENTIFIED BY RANDOM PASSWORD;
GRANT SELECT, INSERT ON bank_loan_analytics.dim_education TO 'bank_etl'@'localhost';
GRANT SELECT, INSERT ON bank_loan_analytics.dim_employment TO 'bank_etl'@'localhost';
GRANT SELECT, INSERT ON bank_loan_analytics.dim_loan_status TO 'bank_etl'@'localhost';
GRANT SELECT, INSERT ON bank_loan_analytics.fact_loan_application TO 'bank_etl'@'localhost';

CREATE USER 'bank_qa'@'localhost' IDENTIFIED BY RANDOM PASSWORD;
GRANT SELECT, INSERT ON bank_loan_analytics_qa.dim_education TO 'bank_qa'@'localhost';
GRANT SELECT, INSERT ON bank_loan_analytics_qa.dim_employment TO 'bank_qa'@'localhost';
GRANT SELECT, INSERT ON bank_loan_analytics_qa.dim_loan_status TO 'bank_qa'@'localhost';
GRANT SELECT, INSERT ON bank_loan_analytics_qa.fact_loan_application TO 'bank_qa'@'localhost';
```

## Connection and verification

Copy .env.example to the ignored project .env only if .env does not already exist. Fill DB_USER with bank_reader and DB_PASSWORD with its private secret. Quote dotenv values as needed. Do not edit shared shell DB_* settings. The helper ignores generic process DB_* variables to prevent cross-project connections.

Project-specific environment variables BANK_DB_HOST, BANK_DB_PORT, BANK_DB_NAME, BANK_DB_USER and BANK_DB_PASSWORD override file values. QA uses only BANK_QA_DB_HOST, BANK_QA_DB_PORT, BANK_QA_DB_NAME, BANK_QA_DB_USER and BANK_QA_DB_PASSWORD in the environment or project .env. Set QA user to bank_qa and supply its own secret. QA defaults to 127.0.0.1, port 3306 and bank_loan_analytics_qa. Connections are local only.

```powershell
.\.venv\Scripts\python.exe -I scripts/check_database.py
.\.venv\Scripts\python.exe -I scripts/check_database.py --qa
```

The default check reads metadata only. QA requires empty tables and exclusive use during testing. It compares metadata first, inserts synthetic fixtures inside a transaction, rolls back and verifies emptiness. Run the checker again after any administrator DDL rerun. Stop on mismatches and review existing definitions before making changes.

