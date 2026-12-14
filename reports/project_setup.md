# Project setup verification

Checked on 2026-12-12 in Bank-loan-approval-analysis.

| Check | Result |
| --- | --- |
| Structure | All 15 requested directory paths present. Empty folders use .gitkeep for Git visibility. |
| Python | Standalone Python reported 3.14.7. Verified outside a virtual environment with isolated mode. |
| MySQL | MySQL Community client 26.10.0 for Win64. Server connectivity and server version were outside this check. |
| Git | 2.55.0.windows.5 on main with no local commits. |
| Remote | A remote named origin was configured. |
| Connectivity | Initial sandbox connection failed with exit 128. Read-only git ls-remote --symref origin succeeded on retry with exit 0 and no advertised refs. Write access was not tested. |
| Upstream | Git reports origin/main as gone because the configured upstream has no corresponding ref. Left tracking unchanged pending first publication. |
| Exclusions | Checked representative credentials, environment, dataset, model, screenshot, Power BI cache and temporary paths using git check-ignore. Placeholders and documentation are visible to Git. |

The shell resolves plain python to a different virtual environment. The standalone check used the absolute interpreter path to avoid that dependency. No persistent shell changes were made. Use a fresh shell and a dedicated environment during phase 02.

No packages, datasets, databases, commits or pushes were created by setup. All project files remain unstaged.
