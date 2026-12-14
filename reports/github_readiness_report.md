# GitHub readiness review | Step 14.1 | 14 December 2026

**Local source review completed. Release remains on hold.** The configured origin matches the requested Bank-loan-approval-analysis repository. No files were staged, committed or pushed. Visibility was unchanged. The local index was empty, with no local commits. This review does not attest to remote history.

## Recommended publication set

Review the exact candidate list again immediately before a future release. The inventory contains 105 files, including placeholder files. No bulk staging is recommended.

| Include after review | Scope |
| --- | --- |
| Portfolio | README.md, the data and feature dictionaries, the administrator runbook, the execution plan and reviewed aggregate summaries under reports |
| Implementation | Python files in src, scripts, dashboard and tests, plus the five SQL files covering DDL and all 50 analyses |
| Reproduction | requirements.txt, .env.example with blank credential fields, .gitignore, the loopback Streamlit configuration, workspace-relative editor settings and .github workflow and checker |
| Notebook source | Seven reviewed copies under docs/notebooks. Their outputs, execution counts, attachments, environment metadata and widget state are absent. Private inputs are still required. |
| Illustrations | Only the 19 reviewed PNGs in assets/previews. Eight Streamlit desktop captures and three mobile captures use synthetic fixtures. Eight Power BI images reconstruct layouts in a browser. |
| Empty folders | Zero-byte .gitkeep files only in private directories |

The [README](../README.md) links to the source-only notebook copies. These copies retain the analytical steps for review. The EDA copies reference cached charts. The development comparison reads saved summaries instead of rebuilding missing models. The evaluation copy checks cached scores and aggregate explanations without inference. The originals contain 94 output objects and remain private. All seven copies passed notebook schema and code syntax checks. They were not executed.

## Exclusions and security findings

- A normalized comparison against all 4,269 source rows found **two raw records** in the inspection report despite an earlier identifier-only review. The original report was retained under ignored temporary storage. The public candidate now links to the data dictionary. The repeat comparison found no full source record in the proposed text files.
- Scanned candidates for credential patterns, email addresses, local user paths, application identifiers, financial row patterns and embedded notebook images. A password lookup in src/db.py reads configuration. The numeric keys in the QA constraint checks and the ETL fixture are synthetic test inputs. No unresolved secret or applicant-record match remained. Pattern scans cannot guarantee absence of sensitive information.
- Verified the 19 image hashes against the prior review, PNG decoding, dimensions and metadata. The public images are separate from all original screenshots. Relative documentation targets, local sections and all 50 SQL line references were checked against the candidate tree.
- The standard 23 exclusion probes passed. Additional checks covered split manifests, cached scores, verification indexes, arrays, HTML charts, hidden caches, Power BI imports and the private inspection backup. Keep .env, secrets, virtual environments, raw and processed data, split IDs, exports, predictions, charts, private reports, executed notebooks, models, backups and scratch files out of Git.
- The workflow now checks publication candidates before dependency installation. It rejects tracked files covered by ignore rules, unexpected private-directory contents, notebook outputs or metadata, and recognizable single-line application records. This check also runs locally with the project interpreter and .github/check_publication.py. CI runs after a Git event, so it cannot prevent the first disclosure. Run the check locally before any future publication.
- The check is deliberately structural. It cannot detect every encoding, partial record, secret or replacement image. Inspect any subsequent changes separately.

## Isolated workflow and compatibility

The source-only check used a fresh temporary working tree containing only the Git-visible files. No private dataset, credential file, model, executed notebook, Power BI project or database settings were copied. The workflow commands ran under Git Bash on Windows using the project Python 3.14 environment. A Python audit hook denied outbound socket connections and address resolution. No MySQL service or model artifacts were required.

| Check | Result |
| --- | --- |
| Offline workflow | Publication check, pip check, Ruff, compilation and **40 of 40 synthetic tests passed**. The final Pytest run took 53.22 seconds. Two negative controls confirmed rejection of a notebook execution count and a synthetic application row embedded in a temporary README. |
| Dependencies | All 157 Windows pins matched installed versions. Removing pywinpty produced the 156 direct pins used by the Ubuntu installation step. |
| Installation | Prior verification created a clean Windows virtual environment and checked dependency resolution against installed packages. This run used existing dependencies. It did not download a fresh wheel set. |
| Ubuntu gap | Windows package metadata identifies additional Linux dependencies pexpect, ptyprocess and nvidia-nccl-cu13 on x86-64. They are transitive and not pinned by the Windows freeze. Verify Python 3.14 binary wheels, OpenMP, disk use and the job timeout on ubuntu-latest. No local Ubuntu distribution was available and the Docker Linux engine was unavailable. Hosted CI has not run. |
| Implementation | Reviewed schema and ETL entry points, analytical code, ML and dashboard sources. Earlier private QA passed 105 tests at 51.45% statement coverage, including the 40 offline tests. Earlier execution verified all 50 SQL exports and plans. No warehouse writes or reserved scoring were needed for this review. |

The prior advisory scan reported no known vulnerabilities among 157 installed packages at scan time. Refresh advisories before releasing. The environment template contains local connection defaults with blank credentials. Use the separate restricted reader, ETL and QA settings documented in the README.

## Private Power BI inspection and preservation

Inspected 224 Power BI definition and supporting files. The semantic model contains an absolute local path. All 14 table partitions reference staged CSV imports. The four warehouse partitions also support MySQL. No common inline table or compressed-data constructors were detected in the scanned text. That finding does not clear the project for release. The private import folder includes all 4,269 application records. Keep **the entire Power BI directory**, including definitions, data, screenshots and local state, private except for its empty placeholder.

The original CSV matched its pin and all 4,269 records remained present. The warehouse fingerprint matched the saved health report. All 33 fitted pipelines and 20 sealed evaluation files matched their pinned indexes. The 1,026-file preservation comparison covering private data, notebooks, dashboard sources, images, models, Power BI files and selected backups found no changed files.

## Release gates

1. **Provenance and rights** — Download metadata indicates Kaggle. The possible listing referenced in the inspection report could not be tied to this exact snapshot or a verified redistribution license. No permission is inferred. Keep private records and derived artifacts excluded and confirm authorization for public summaries and project code before publication.
2. **Hosted validation** — Confirm actual Ubuntu installation and execution, rendered Markdown, notebook display and Mermaid. Recheck the candidate inventory and any new files before release.
3. **Desktop acceptance** — Review pending Power Query changes on a backed-up duplicate and verify refresh, interaction, tooltips, rankings and save/reopen behavior before claiming Desktop acceptance. Native report distribution remains excluded.
4. **Model claims** — The README describes historical-label agreement, suspected rule generation, the maximum-confidence false positive, full-dataset EDA before splitting and lack of external validation. The consumed internal holdout cannot justify creditworthiness, default, repayment or lending claims. No retraining or reserved inference was performed.
