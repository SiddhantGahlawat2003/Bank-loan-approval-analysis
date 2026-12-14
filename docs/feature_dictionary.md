# Step 8 feature dictionary

The prediction target is the recorded historical decision. Approved maps to 1 and Rejected to 0. Invalid or absent labels stop processing. Decisions provide no evidence about repayment or default.

## Source attributes

The four-table reader join is reconciled against the cleaned CSV. See the [source dictionary](data_dictionary.md) for source definitions. The audit copy retains original unscaled values. Use only the explicit predictor matrices for estimation.

| Input | Definition and handling |
| --- | --- |
| income_annum | Recorded annual income, original monetary units |
| loan_amount | Amount treated as requested, original monetary units |
| loan_term | Recorded term, unit unknown |
| cibil_score | Recorded credit score in points |
| residential_assets_value | Signed residential valuation, including negative observations |
| commercial_assets_value | Recorded commercial valuation |
| luxury_assets_value | Recorded luxury valuation |
| bank_asset_value | Recorded bank assets |
| no_of_dependents | Nonnegative dependent count |
| self_employed | Self-employment label. One-hot encoded when included. Also retained for subgroup evaluation |
| education | Subgroup evaluation only. Excluded from all predictors |

The financial fields are treated as comparable for arithmetic only. Currency and scale are unverified. The recorded amount, term, valuations and score may reflect information unavailable at application time. Verify their timestamps and definitions before any future use.

## Row-level features and lineage

Let A denote the signed sum of the four asset fields, L the requested amount and I annual income. These features are calculated separately for each application without population statistics.

| Feature | Formula | Raw dependencies |
| --- | --- | --- |
| total_assets | A | All four asset values |
| loan_to_income | L / I | Request and income |
| loan_to_assets | L / A | Request and all asset values |
| asset_coverage | A / L | Request and all asset values |
| asset_surplus | A minus L | Request and all asset values |
| residential_share, commercial_share, luxury_share, bank_share | Individual signed component / A | All four asset values, including the numerator |
| negative_residential, negative_commercial, negative_luxury, negative_bank | 1 for a negative component, 0 otherwise, missing if unknown | Corresponding asset field only |

Missing components propagate to the total. Division by zero, negative, missing or nonfinite denominators yields a missing ratio. Undefined inputs stop production export for review. No values are clipped, filled or removed. Negative shares or shares above one are possible. Coverage and loan-to-assets are reciprocal for positive values. Total, surplus, composition and original components are mathematically dependent. Interpret coefficients or importance with caution. The ratios do not establish a payment burden or eligible collateral.

## Feature sets

| Name | Before preprocessing |
| --- | --- |
| original_financial | Eight source attributes from income_annum through bank_asset_value in the table above, including score and term |
| engineered | Primary set. The original eight, dependents, self-employment, total assets, three ratios, surplus, four shares and negative_residential |
| without_score | Primary set excluding the score and any score-dependent feature |
| without_rule_inputs | Dependents and self-employment only. Removes score, term, income, amount and every asset component plus all descendants |

The three nonresidential sign flags are audit-only because their source fields are constrained nonnegative. The raw-source whitelist in [feature_engineering.py](../src/feature_engineering.py) controls exclusions. The private metadata file records expanded lineage. Removing direct dependencies cannot remove all statistical proxies. The original and engineered sets also differ by context fields, so a future comparison cannot isolate the effect of ratios alone.

Never use loan ID, row position, assignment, target, status keys, decision summaries, full-sample outlier flags, exception groups, retrospective pattern outcomes or agreement indicators as inputs. The private report (local file `reports/feature_engineering_report.md`) describes the diagnostic separately. Prior full-dataset exploration limits internal test independence. No external validation is available.

## Private file contract

Run `.venv\Scripts\python.exe -I scripts/prepare_ml_data.py` from the workspace root, then run the local notebook. The generated directory `data/processed/ml/` is Git-ignored.

- `{split}_X_{view}.csv` contains transformed predictors only. Row i corresponds to row i in `{split}_y.csv` and zero-based position i in `{split}_manifest.csv`. Never sort one independently.
- `split_manifest.csv` contains the combined audit keys, subgroup labels, quality flags and positions. `source_audit.csv` contains loan ID and all original normalized source fields including status. `features_audit.csv` contains unscaled features and loan ID. Keep these files separate from model matrices.
- Each local joblib file contains a fitted preprocessing pipeline only. Load only trusted artifacts from this run in the pinned environment. `metadata.json` includes seed, source dependencies, feature sets, scikit-learn version, summary and SHA-256 hashes.
- Continuous and count inputs are centered and scaled with training means and population standard deviations. Binary flags pass through. Self-employment uses training categories and an all-zero block for unknown categories. Future cross-validation must fit a fresh pipeline on each training fold from unscaled inputs.

