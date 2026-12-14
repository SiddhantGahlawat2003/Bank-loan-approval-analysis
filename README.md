# Bank Loan Approval Analysis

**How much of a historical loan decision can be explained by the recorded application fields?** This project traces 4,269 applications from a CSV through a MySQL warehouse, 50 SQL analyses, statistical exploration and two dashboards. A Decision Tree reproduced 639 of 640 internal test decisions. The strongest finding is how closely the labels follow a small set of rules.

| Applications | Approved | Rejected | Approval rate | Total requested¹ |
| ---: | ---: | ---: | ---: | ---: |
| **4,269** | **2,656** | **1,613** | **62.22%** | **64,604,700,000** |

¹ Requests associated with approved applications totaled 40,496,700,000. Rejected requests totaled 24,108,000,000. Currency, scale and term units are unverified. The dataset contains no disbursement or repayment outcomes.

> **Interpretation limit** · The 99.8438% internal test accuracy measures agreement with historical decisions. Suspected rule-generated labels, prior full-dataset exploration and unavailable external validation limit what the result means. Never use the model to make lending decisions.

[Dashboard Preview](#dashboard-preview) · [SQL portfolio](#sql-portfolio) · [Model comparison](#model-comparison) · [Run the project](#run-the-project) · [Publication review](reports/github_readiness_report.md)

## Business objectives

- Quantify demand and compare recorded decisions across score ranges, terms and financial profiles.
- Investigate exceptions around the score boundary and measure how unusual asset values affect totals.
- Test whether classifiers recover a decision rule, examine errors and show where subgroup evidence is weak.

## Dashboard Preview

Every preview below uses **synthetic demonstration data**. The figures, model scores and explanations are illustrative. The original screenshots stay private while dataset redistribution rights remain unverified.

### Streamlit

**01 · Executive Overview** · Explore the decision mix and compare approval rates across loan terms.

![Executive Overview in Streamlit with synthetic data](assets/previews/streamlit-01.png)

<details>
<summary>View Streamlit pages 02–08</summary>

**02 · Loan Approval Analysis** — Decision counts and approval shares by education.

![Loan Approval Analysis in Streamlit with synthetic data](assets/previews/streamlit-02.png)

**03 · Credit Score Analysis** — Score distributions and the area around 550.

![Credit Score Analysis in Streamlit with synthetic data](assets/previews/streamlit-03.png)

**04 · Applicant Financial Analysis** — Requested amounts, income and asset composition.

![Applicant Financial Analysis in Streamlit with synthetic data](assets/previews/streamlit-04.png)

**05 · Data Quality and Statistical Analysis** — Outliers, correlations and sensitivity checks.

![Data Quality and Statistical Analysis in Streamlit with synthetic data](assets/previews/streamlit-05.png)

**06 · Machine Learning Performance** — Confusion matrix and calibration.

![Machine Learning Performance in Streamlit with synthetic data](assets/previews/streamlit-06.png)

**07 · Explainability and Fairness** — Feature contributions and subgroup differences.

![Explainability and Fairness in Streamlit with synthetic data](assets/previews/streamlit-07.png)

**08 · Educational Model Simulator** — Fictional inputs and an illustrative label.

![Educational Model Simulator in Streamlit with synthetic data](assets/previews/streamlit-08.png)

</details>

#### Mobile previews

At 390 px, the navigation collapses and charts stack beneath the summary cards.

| Executive Overview | Credit Score Analysis | Educational Model Simulator |
| --- | --- | --- |
| ![Executive Overview in Streamlit at 390 px with synthetic data](assets/previews/mobile-01.png) | ![Credit Score Analysis in Streamlit at 390 px with synthetic data](assets/previews/mobile-03.png) | ![Educational Model Simulator in Streamlit at 390 px with synthetic data](assets/previews/mobile-08.png) |

### Power BI

These browser-rendered previews follow the report’s page layouts and visual titles. Each image shows a synthetic reconstruction of the report canvas. Native Desktop screenshots remain private.

<details>
<summary>View all eight Power BI layouts</summary>

**01 · Executive Overview** — Application totals, term trends and income bands.

![Executive Overview in the Power BI layout with synthetic data](assets/previews/powerbi-01.png)

**02 · Loan Approval Analysis** — Decision shares and term rankings.

![Loan Approval Analysis in the Power BI layout with synthetic data](assets/previews/powerbi-02.png)

**03 · Credit Score Analysis** — Score ranges and exceptions by term.

![Credit Score Analysis in the Power BI layout with synthetic data](assets/previews/powerbi-03.png)

**04 · Applicant Financial Analysis** — Income bands and asset coverage.

![Applicant Financial Analysis in the Power BI layout with synthetic data](assets/previews/powerbi-04.png)

**05 · Data Quality and Statistical Analysis** — Outlier flags and sensitivity comparisons.

![Data Quality and Statistical Analysis in the Power BI layout with synthetic data](assets/previews/powerbi-05.png)

**06 · Machine Learning Performance** — Validation, classification errors and calibration.

![Machine Learning Performance in the Power BI layout with synthetic data](assets/previews/powerbi-06.png)

**07 · Explainability and Fairness** — Feature contributions and selection gaps.

![Explainability and Fairness in the Power BI layout with synthetic data](assets/previews/powerbi-07.png)

**08 · Model Insights and Limitations** — An incorrect prediction and the limits of the model.

![Model Insights and Limitations in the Power BI layout with synthetic data](assets/previews/powerbi-08.png)

</details>

## Architecture and technology

```mermaid
flowchart LR
    A["Private CSV"] --> B["Python validation and ETL"]
    B --> C[("MySQL star schema")]
    C --> D["50 SQL analyses"]
    C --> E["Python and Jupyter EDA"]
    D --> E
    E --> F["Feature engineering and stratified splits"]
    F --> G["Training folds and validation ranking"]
    G --> H["Locked tree and sealed evaluation"]
    C --> I["Streamlit"]
    C --> J["Staged Power BI imports"]
    H --> K["Saved metrics and SHAP tables"]
    K --> I
    K --> J
    J --> L["Power BI Desktop"]
```

| Layer | Tools and responsibilities |
| --- | --- |
| Data engineering | Python 3.14, MySQL, SQLAlchemy, MySQL Connector/Python, decimal arithmetic and SHA-256 checks |
| Analytics | pandas, NumPy, SciPy, Jupyter, Matplotlib, seaborn and Plotly |
| Machine learning | scikit-learn pipelines, XGBoost, joblib and SHAP |
| Reporting | Streamlit, Power BI Desktop, Power Query and DAX |
| Quality | Pytest, coverage.py, Ruff, pip-audit, Git and GitHub Actions |

## Dataset and provenance

The [13-field data dictionary](docs/data_dictionary.md) covers an application key, dependents, education, employment, income, requested amount, term, credit score, four asset values and the historical decision. Local download metadata points to Kaggle. The [source inspection](reports/dataset_inspection.md) identifies a possible listing, but the exact version, original collector, sampling process, geography, dates and license remain unverified.

There are no verified borrower identifiers or timestamps. Distinct applications may belong to the same person. It is unclear whether scores, terms and valuations were available before decisions. **Redistribution rights remain unresolved.** The source file, row-level exports, executed notebooks, fitted models, native reports and original screenshots stay private.

## MySQL star schema and ETL

One row in `fact_loan_application` represents one application. Its primary key is `loan_id`. Foreign keys connect it to `dim_education`, `dim_employment` and `dim_loan_status` in three many-to-one relationships. Measures stay at application grain to avoid double counting.

1. **Extract** — verify the original checksum, header and field count before parsing.
2. **Transform** — normalize whitespace, validate domains and unique keys, preserve decimal amounts and flag unusual values.
3. **Load** — insert dimensions before facts in one transaction. Skip exact matches and abort on conflicts. The repeat load inserted zero rows.
4. **Reconcile** — compare stored rows, joined counts, sums and fingerprints with the validated source through a separate reader connection.

[Database definition](sql/01_create_database.sql) · [Table definitions](sql/02_create_schema.sql) · [Administrator runbook](docs/database_schema.md) · [ETL evidence](reports/etl_report.md)

## SQL portfolio

All **50 queries** ran with JSON EXPLAIN plans. The audit compared 839 result rows across 50 regenerated exports with saved results. See the [SQL findings](reports/sql_analysis_report.md). Expand each group for the complete index.

<details>
<summary>Basic · 15 analyses · Q01–Q15</summary>

- [Q01](sql/03_basic_analysis.sql#L3) Application and decision totals
- [Q02](sql/03_basic_analysis.sql#L11) Financial controls and quality flags
- [Q03](sql/03_basic_analysis.sql#L18) Request size by decision
- [Q04](sql/03_basic_analysis.sql#L24) Income spread by decision
- [Q05](sql/03_basic_analysis.sql#L30) Score extremes and means
- [Q06](sql/03_basic_analysis.sql#L36) Self employment profile
- [Q07](sql/03_basic_analysis.sql#L45) Education profile
- [Q08](sql/03_basic_analysis.sql#L54) Dependent counts
- [Q09](sql/03_basic_analysis.sql#L63) Exact term profile
- [Q10](sql/03_basic_analysis.sql#L72) Mean asset components
- [Q11](sql/03_basic_analysis.sql#L79) Negative valuation comparison
- [Q12](sql/03_basic_analysis.sql#L88) Zero asset prevalence
- [Q13](sql/03_basic_analysis.sql#L93) Recorded decisions around 550
- [Q14](sql/03_basic_analysis.sql#L102) Largest requests including ties
- [Q15](sql/03_basic_analysis.sql#L108) Portfolio means and dispersion

</details>

<details>
<summary>Intermediate · 20 analyses · Q16–Q35</summary>

- [Q16](sql/04_intermediate_analysis.sql#L3) Annual income bands
- [Q17](sql/04_intermediate_analysis.sql#L16) Requested size bands
- [Q18](sql/04_intermediate_analysis.sql#L29) Score distribution and decisions
- [Q19](sql/04_intermediate_analysis.sql#L44) Asset sum bands
- [Q20](sql/04_intermediate_analysis.sql#L57) Request to annual income multiples
- [Q21](sql/04_intermediate_analysis.sql#L69) Asset sum versus request
- [Q22](sql/04_intermediate_analysis.sql#L81) Bank assets relative to request
- [Q23](sql/04_intermediate_analysis.sql#L88) Education and self employment intersections
- [Q24](sql/04_intermediate_analysis.sql#L97) Dependent counts within self employment
- [Q25](sql/04_intermediate_analysis.sql#L106) Term patterns below 550
- [Q26](sql/04_intermediate_analysis.sql#L116) Term patterns at or above 550
- [Q27](sql/04_intermediate_analysis.sql#L126) Local score changes from 540 to 559
- [Q28](sql/04_intermediate_analysis.sql#L136) Rejected high score exceptions by term
- [Q29](sql/04_intermediate_analysis.sql#L145) Approved low score exceptions by term
- [Q30](sql/04_intermediate_analysis.sql#L154) Requests above the sample mean
- [Q31](sql/04_intermediate_analysis.sql#L163) Share of requested value approved by term
- [Q32](sql/04_intermediate_analysis.sql#L170) High luxury component share
- [Q33](sql/04_intermediate_analysis.sql#L180) Short terms by score boundary
- [Q34](sql/04_intermediate_analysis.sql#L189) Outlier population profile
- [Q35](sql/04_intermediate_analysis.sql#L198) Self employment among short term low scores

</details>

<details>
<summary>Advanced · 15 analyses · Q36–Q50</summary>

- [Q36](sql/05_advanced_analysis.sql#L3) Request percentiles
- [Q37](sql/05_advanced_analysis.sql#L19) Income percentiles by decision
- [Q38](sql/05_advanced_analysis.sql#L36) Credit score percentiles by decision
- [Q39](sql/05_advanced_analysis.sql#L53) Term rankings by application and amount
- [Q40](sql/05_advanced_analysis.sql#L64) Rank request sizes within decisions
- [Q41](sql/05_advanced_analysis.sql#L72) Concentration of requests by amount decile
- [Q42](sql/05_advanced_analysis.sql#L83) Score stratified gap for education
- [Q43](sql/05_advanced_analysis.sql#L96) Score stratified gap for self-employment
- [Q44](sql/05_advanced_analysis.sql#L109) Boundary sensitivity at neighboring cutoffs
- [Q45](sql/05_advanced_analysis.sql#L124) Local approval discontinuities
- [Q46](sql/05_advanced_analysis.sql#L135) Cumulative decisions by observed score
- [Q47](sql/05_advanced_analysis.sql#L146) Asset outlier sensitivity
- [Q48](sql/05_advanced_analysis.sql#L162) Score boundary exceptions by request multiple and term
- [Q49](sql/05_advanced_analysis.sql#L174) Largest within term score group gaps
- [Q50](sql/05_advanced_analysis.sql#L185) Income quartiles and exception concentration

</details>

## Exploratory analysis and feature engineering

Browse the [seven output-free notebook copies](docs/notebooks) for exploration, features, training comparisons and evaluation. They require private inputs to run. The executed originals stay private. The public training comparison reads cached fold summaries and the evaluation uses sealed predictions. The exploratory phase produced 31 PNG charts, six interactive Plotly charts and 19 tables.

| Question | Finding | Interpretation |
| --- | --- | --- |
| How precise is the recorded approval rate? | Nominal 95% Wilson interval of 60.75%–63.66% | Unknown sampling and borrower overlap limit population inference. |
| Where is the sharpest local change? | 4 of 43 approved at scores 545–549 versus 40 of 40 at 550–554 | A 90.70 percentage point jump warrants a label-generation audit. |
| Does the score explain every decision? | 185 approvals below 550 and 13 rejections at or above 550 | All lower-score approvals occurred at terms 2 or 4. The score alone misses exceptions. |
| How strong is the association? | Score and approval had Spearman ρ of 0.7717 and point-biserial r of 0.7705 | Association cannot establish cause or feature timing. |
| Do unusual records drive the overall rate? | 28 negative residential valuations and 91 applications with IQR outliers were retained. Excluding the 91 leaves 4,178 applications and 62.30% approved. | The rate moved only 0.08 percentage points. Total requests fell to 62,152,800,000. |

The [feature pipeline](src/feature_engineering.py) constructs total assets, asset surplus, component shares, loan-to-income, loan-to-assets, asset coverage and a negative residential flag. It guards undefined ratios and excludes identifiers, education, decision-derived fields and retrospective diagnostics. The [feature dictionary](docs/feature_dictionary.md) traces dependencies. Scaling and one-hot encoding were fitted inside training folds. The engineered view expands 20 inputs to 21 transformed columns.

## Model comparison

A fixed stratified split allocated **2,988 training**, **641 validation** and **640 internal test** applications. Six classifier families across four feature sets produced 24 baselines. Five-fold training-only cross-validation evaluated 64 configurations in 320 fits. The audit verified 33 distinct saved pipelines.

**Validation macro F1** for the 24 cross-validation finalists, rounded to four decimals. Each class receives equal weight.

| Classifier | Original financial | Engineered | Without score | Without rule inputs |
| --- | ---: | ---: | ---: | ---: |
| Dummy (prior) | 0.3837 | 0.3837 | 0.3837 | 0.3837 |
| Logistic Regression | 0.9115 | 0.9043 | 0.4291 | 0.3837 |
| Decision Tree | 0.9783 | 1.0000 | 0.5118 | 0.3837 |
| Random Forest | 0.9817 | 0.9983 | 0.5089 | 0.3837 |
| Gradient Boosting | 0.9884 | 1.0000 | 0.4562 | 0.3837 |
| XGBoost | 0.9850 | 0.9983 | 0.5792 | 0.3837 |

The original view contains eight financial, score and term fields. The engineered view adds context and derived values. Removing score reduced the best validation macro F1 to **0.5792**. Removing all suspected rule inputs and their derivatives left only dependents and self-employment. All classifiers then matched the dummy baseline.

The engineered tree and gradient boosting both classified every validation example correctly. The tree won on lower Brier score after ties on macro F1, balanced accuracy and ROC-AUC. Its classification threshold remained 0.5.

## Final Decision Tree evaluation

The locked tree was evaluated once. Cached predictions give **639 correct out of 640**, **99.8438% accuracy**, **0.99834 macro F1** and **0.99793 balanced accuracy**. The stratified bootstrap 95% accuracy interval was 99.53125%–100%.

| Recorded decision | Predicted approval | Predicted rejection |
| --- | ---: | ---: |
| Approved | 398 true positives | 0 false negatives |
| Rejected | **1 false positive** | 241 true negatives |

**The false positive received an approval score of 1.0.** The tree produced only 0 and 1, so intermediate probability reliability cannot be evaluated. Zero observed false negatives gives no guarantee about future cases.

### Explanation, fairness and limitations

- **SHAP** — Interventional TreeExplainer used 2,988 training rows as background. Mean absolute contributions in probability units were 0.4322 for score, 0.0688 for term, 0.0410 for loan-to-income, 0.0054 for loan-to-assets and 0.0004 for asset surplus. Shared inputs can shift attribution between correlated features.
- **Selection gaps** — Predicted approval differed by −0.16 percentage points for graduates versus non-graduates (95% interval −7.63 to +7.31) and −3.12 points for self-employed versus other applications (−10.55 to +4.40). Both intervals include zero. Only five test cases had negative residential valuations. Sparse groups and possible proxies prevent a fairness conclusion.
- **Independence** — Full-dataset EDA preceded splitting and informed feature design. A retrospective pattern matched every recorded label, suggesting possible rule generation. The holdout is consumed. No external validation is available.

[Training design](src/model_training.py) · [Evaluation logic](src/final_evaluation.py) · [SHAP implementation](src/shap_explainability.py) · [Subgroup diagnostics](src/fairness_analysis.py)

## Dashboard implementation

**Streamlit** shares business filters across pages 1–5. Pages 6–7 read frozen evaluation results independently of those filters. Page 8 accepts only preset fictional examples. The app supports search, pagination, downloads and safe error messages.

**Power BI** has eight pages, 79 DAX measures, 196 visuals, 14 imported tables and three relationships. Static checks verified bindings, navigation targets and synchronized slicer definitions. **Desktop acceptance is pending** for unapplied Power Query changes, refresh, slicer and reset behavior, tooltips, rankings and save/reopen persistence.

## Quality, security and performance

| Check | Recorded result |
| --- | --- |
| Full local suite | **105 passed**, zero failures, **51.45% statement coverage** across `src`, `scripts` and `dashboard` (1,080/2,099) |
| Source-only checks | 40 synthetic tests passed on Windows, included in the 105. Hosted Ubuntu execution remains unverified. |
| Browser | Eight pages at 1440, 1280, 768 and 390 px passed 32 viewport checks. |
| Integrity | 33 fitted pipelines checked against the training manifest, plus 20 sealed outputs. All 640 SHAP reconstructions reconciled. |
| Security | Three restricted accounts, 12 denied cross-schema reads and rollback-only QA tests. Ruff, compilation and pip check passed. The audit reported no known vulnerabilities among 157 dependencies at scan time. |
| Performance | Seven local trials gave a median of 42.00 ms for full CSV serialization and 1.01 ms for an identical session-cache hit. Verified warehouse retrieval took 1,081.03 ms cold versus 1.37 ms warm across three trials. |

The download cache retains one exact table per session and invalidates on changed contents or ordering. These timings measure individual operations on one machine. Secrets stay in ignored local configuration. Only load trusted artifacts after checksum verification. Git exclusions do not encrypt private files.

## Project structure

```text
assets/previews/    19 public synthetic images
dashboard/          Streamlit application, filters and page components
docs/               Dictionaries, schema runbook and output-free notebook copies
sql/                Database DDL and 50 analytical queries
src/                ETL, statistics, features, models and evaluation
scripts/            Command-line runners and integrity checks
tests/              Synthetic and private integration tests
reports/            Reviewed summaries and private local evidence
.github/workflows/  Source-only QA
data/               Private raw, processed and export files
notebooks/          Seven private executed notebooks
models/             Private fitted artifacts
powerbi/            Private Desktop project, staged data and cache
```

## Run the project

### Source-only review on Windows

Use Git and 64-bit Python 3.14 with the Windows launcher. Open PowerShell at the repository root. Create the environment only on a fresh checkout. Installation needs package access. No activation or execution-policy change is required.

```powershell
py -3.14 -m venv .venv
$py = '.\.venv\Scripts\python.exe'
& $py -I -m pip install -r requirements.txt
& $py -I -m pip check
& $py -I -m ruff check src scripts dashboard tests
& $py -I -m compileall -q src scripts dashboard tests
& $py -I -m pytest -q tests/test_project.py tests/test_feature_engineering.py tests/test_model_training.py tests/test_final_evaluation.py
```

The last command runs offline after installation. It uses synthetic fixtures without MySQL, credentials, Power BI or private files. The [CI workflow](.github/workflows/offline-qa.yml) excludes the Windows-only pywinpty pin on Ubuntu. Linux wheel availability and the hosted run remain unverified.

### Authorized local warehouse

The public source does not include a runnable copy of the private analytics environment. Continue only with authorized access to the original snapshot. Keep the same PowerShell session and install MySQL with its command-line client on PATH.

1. Place the exact pinned file at `data/raw/loan_approval_dataset.csv`. A similarly named download may fail checksum validation.
2. Follow the [administrator runbook](docs/database_schema.md) to initialize the primary schema and an empty, isolated QA schema on localhost. Use the reader for analytics, the append-only writer with read access for ETL and the separate QA account for rollback tests.
3. Copy [.env.example](.env.example) to `.env` only if absent. Set the reader's `DB_USER` and `DB_PASSWORD` locally. Add `BANK_ETL_DB_USER`, `BANK_ETL_DB_PASSWORD`, `BANK_QA_DB_USER` and `BANK_QA_DB_PASSWORD` for their respective accounts. Keep credentials out of source and logs.
4. Reserve QA for this run. The database checker performs rollback-only inserts there. The ETL command below writes missing records to the primary warehouse and refreshes processed files. The SQL runner replaces local analysis exports.

```powershell
& $py -I scripts/check_environment.py
& $py -I scripts/check_database.py --all
& $py -I scripts/run_etl.py
& $py -I scripts/validate_data.py
& $py -I scripts/run_sql_analysis.py
```

### Full private workspace

Restore the trusted private notebook, EDA, prepared-data, model, sealed evaluation and Power BI directories from the matching snapshot. The public repository cannot reconstruct these from source alone. Use the existing results. Do not rerun training or reserved inference.

```powershell
& $py -I -m pytest -q --cov=src --cov=dashboard --cov=scripts
& $py -I scripts/check_project.py
& $py -I -X utf8 -m streamlit run dashboard/app.py --server.address 127.0.0.1
```

Open the loopback URL printed by Streamlit. Stop it with Ctrl+C. The checker refreshes the local health JSON. For Desktop, back up the complete private project including hidden cache files, open a duplicate of `powerbi/LoanIntelligence.pbip`, verify the local snapshot parameter and review pending queries before applying changes. Refresh with one concurrent import job, reconcile the KPI table above, test interactions and reopen the saved duplicate before acceptance.

## Skills demonstrated

Relational modeling, transactional ETL, query planning, statistical reasoning, leakage checks, model comparison, explainability, dashboard design, automated testing and publication review.

## Future improvements

1. Establish dataset provenance, licensing, label-generation rules, units and field timestamps.
2. Validate the frozen approach on a separately collected cohort with borrower and time separation. Expand calibration and subgroup uncertainty checks.
3. Complete Desktop acceptance, run Ubuntu CI and increase coverage of CLI failure paths using synthetic data.
