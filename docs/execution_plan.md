# Execution plan

All phases below are pending. The target is the historical approval decision. Predictions cannot establish creditworthiness or default probability. Keep the work educational and separate from lending operations.

| Phase | Work and completion criteria |
| --- | --- |
| 01 Dataset verification | Record provenance, license, checksum, population, dates and row grain. Confirm label codes against documentation. Audit missing values, duplicates, identifiers and field availability at decision time. Stop if the label or usage rights are unclear. |
| 02 Python environment | Choose a supported interpreter after checking dependency compatibility. Create a project-local virtual environment, pin dependencies and verify imports from a clean shell. Keep configuration secrets local. |
| 03 MySQL schema | Define staging and curated application tables, keys, types, null rules, label constraints and indexes. Document relationships and verify that joins preserve application counts. |
| 04 ETL | Preserve raw inputs. Validate, normalize and load records reproducibly. Quarantine invalid rows with reasons. Reconcile source, accepted and rejected counts and verify repeat loads produce no duplicates. |
| 05 SQL business analytics | Calculate application volumes, approval rates and segment comparisons. Define denominators, report unknown decisions separately and reconcile totals with curated data. |
| 06 EDA | Reserve a holdout before exploratory modeling. Prefer chronological splits when possible and prevent repeated applicants crossing splits. Profile training distributions, missingness, imbalance and potential leakage. |
| 07 Feature engineering | Exclude identifiers, post-decision fields and label proxies. Separate audit attributes. Fit imputation, encoding and scaling inside training folds. Document feature definitions and inference-time availability. |
| 08 Classification models | Compare a majority baseline, logistic regression and a tree ensemble on identical training folds. Record seeds, parameters and validation scores. Keep fitted pipelines local. |
| 09 Model evaluation | Define approval as positive. Select thresholds on validation data and evaluate once on the holdout. Report precision, recall, F1, ROC AUC, PR AUC, confusion matrix and calibration with sample counts. |
| 10 Explainability | Inspect coefficient direction, permutation importance and representative errors. Check stability across folds and describe associations without causal claims. |
| 11 Fairness analysis | Where permitted, compare observed and predicted approval rates and false positive and negative rates across documented groups. Include uncertainty, suppress small cells and disclose missing attributes and historical bias. Agreement with past decisions cannot prove fairness. |
| 12 Streamlit | Build aggregate overview, model evaluation and fairness pages. Show filters, denominators and limitations. Verify privacy and empty states. Exclude individual lending recommendations. |
| 13 Power BI | Build measures and visuals from reviewed aggregate exports. Reconcile totals and filtered rates with SQL and Streamlit. Inspect cached data and connection settings before sharing. |
| 14 Automated testing | Add tests alongside each phase using synthetic fixtures. Cover schema, ETL repeatability, SQL totals, split isolation, preprocessing, metrics and dashboard smoke tests. Require a clean full run before release. |
| 15 GitHub publication | Document reproduction steps, dataset access terms and model limitations. Review tracked files, notebook output, assets and history for secrets and personal data. Publish only reviewed materials after authorization. |
