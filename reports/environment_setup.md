# Python environment setup | Step 3

Verified on 2026-12-12 for Windows x64. All requested checks passed. No remaining setup blockers.

The standalone interpreter created the project-local `.venv` with Python 3.14.7 and system site packages disabled. Commands used the explicit project interpreter without activating another environment. VS Code's workspace default resolves to this executable. A previously saved editor interpreter selection may override the default. The editor UI was not inspected.

[requirements.txt](../requirements.txt) pins 157 installed distributions including pip 26.2.1 for this platform. Only binary wheels were installed. [.env.example](../.env.example) provides local host and port defaults, planned database name bank_loan_analytics and empty credential fields.

## Verification results

| Check | Result |
| --- | --- |
| Environment checker | Passed interpreter isolation, all 157 version pins and 21 requested imports from the project environment. Jupyter uses jupyter_core for the import check. |
| pip check | No broken requirements found. |
| Ruff | Repository lint passed after fixes. |
| Temporary pytest suite | 3 passed, 1 warning in 9.50 seconds. Temporary test files removed automatically. |
| Synthetic ML | scikit-learn decision tree and three-tree XGBoost classifier reproduced all 40 artificial labels. SHAP TreeExplainer returned four rows by two features. Base values plus contributions matched raw XGBoost margins within numerical tolerance. No fitted artifacts saved. |
| Jupyter | A live python3 kernel returned the project interpreter path. ZeroMQ used a fallback selector thread for the Windows Proactor loop and emitted a nonblocking warning. |
| Streamlit | AppTest rendered the expected text without exceptions. |
| pip-audit --local | No known vulnerabilities found on the final environment. This reflects the advisory data available at inspection time. |
| MySQL | Client 26.10.0 available on PATH. No database connection attempted. |
| Git | Environment executable, .env, raw CSV, model, private screenshot and Power BI cache paths ignored. .env.example visible. |
| Dataset | SHA-256 matched Step 2 before and after setup. |

Verified SHA-256 for `data/raw/loan_approval_dataset.csv` was `4b5cd093d178378f4cfa8c107adb6e599b88be9d8a3b51f3b99c0d5914154e54`.

## Issues resolved

- The initial sandbox PyPI request failed with Windows socket error 10013. The approved network retry succeeded.
- Windows Application Control blocked SQLAlchemy 2.1.10 and scikit-learn 1.10.0 native imports, also preventing SHAP from loading. Compatible stable wheels for SQLAlchemy 2.0.59 and scikit-learn 1.9.1 resolved the failures without changing security policy. The checker, tests, dependency validation and audit passed on the revised versions.
- Ruff flagged SIM905 and PLW1510. The checker now uses a list literal and explicitly handles Git exit codes.

## Requested packages

| Distribution | Installed version |
| --- | --- |
| pandas | 3.1.2 |
| numpy | 2.5.5 |
| sqlalchemy | 2.0.59 |
| mysql-connector-python | 26.10.0 |
| python-dotenv | 1.2.4 |
| matplotlib | 3.11.2 |
| seaborn | 0.13.2 |
| plotly | 7.2.0 |
| scipy | 1.18.1 |
| scikit-learn | 1.9.1 |
| xgboost | 3.4.1 |
| shap | 0.54.1 |
| joblib | 1.6.0 |
| streamlit | 1.68.0 |
| jupyter | 1.1.1 |
| ipykernel | 7.4.0 |
| openpyxl | 3.1.5 |
| pytest | 9.2.0 |
| pytest-cov | 7.1.0 |
| ruff | 0.17.7 |
| pip-audit | 2.10.1 |

## Repeat core verification from the workspace root

```powershell
.\.venv\Scripts\python.exe -I scripts/check_environment.py
.\.venv\Scripts\python.exe -I -m ruff check .
.\.venv\Scripts\python.exe -I -m pip_audit --local
```

The audit requires advisory data access. The temporary smoke tests were separate from the reusable checker.
