# Data dictionary

One row appears to represent one application with a recorded decision. Definitions are inferred from names and observed values. The source schema is unverified. See the [inspection report](../reports/dataset_inspection.md) for provenance, statistics and quality checks.

Names below omit one leading ASCII space on every header except loan_id. Each quoted text value shows the exact leading space in the CSV. Types describe observed contents. All fields have 4,269 populated values. Currency and scale are unknown for all monetary fields.

| Field | Inferred type | Distinct | Observed range or category counts | Interpretation |
|---|---|---:|---|---|
| `loan_id` | Integer | 4269 | 1 to 4,269 | Sequential loan identifier for audit only |
| `no_of_dependents` | Integer | 6 | 0 to 5 | Dependent count |
| `education` | Categorical text | 2 | `' Graduate'` (2,144), `' Not Graduate'` (2,125) | Education category |
| `self_employed` | Categorical text | 2 | `' No'` (2,119), `' Yes'` (2,150) | Self-employment indicator |
| `income_annum` | Integer | 98 | 200,000 to 9,900,000 | Annual income, monetary |
| `loan_amount` | Integer | 378 | 300,000 to 39,500,000 | Presumed requested amount, monetary. Confirm pre-decision value |
| `loan_term` | Integer | 10 | 2 to 20 | Loan duration, even numbers only. Unit unverified |
| `cibil_score` | Integer | 601 | 300 to 900 | Recorded CIBIL score in points. Measurement date unknown |
| `residential_assets_value` | Integer | 278 | -100,000 to 29,100,000 | Residential asset value, monetary. Includes 28 negatives |
| `commercial_assets_value` | Integer | 188 | 0 to 19,400,000 | Commercial asset value, monetary |
| `luxury_assets_value` | Integer | 379 | 300,000 to 39,200,000 | Luxury asset value, monetary |
| `bank_asset_value` | Integer | 146 | 0 to 14,700,000 | Bank asset value, monetary. Composition unknown |
| `loan_status` | Categorical text | 2 | `' Approved'` (2,656), `' Rejected'` (1,613) | Historical approval decision, classification target only |
