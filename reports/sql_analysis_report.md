# SQL business analysis | Step 6

Across 4,269 historical applications, 2,656 were approved (62.22%) and 1,613 rejected (37.78%). The largest discontinuity in the local score comparison occurs at 550. The pattern also depends on term and recorded assets. **Verify how labels were created before interpreting this as real lending behavior.** These data cannot establish creditworthiness, repayment performance or the appropriateness of a decision.

## Reconciled baseline

| Measure | Warehouse result | Evidence |
| --- | ---: | --- |
| Applications and distinct loan IDs | 4,269 each | Q01 |
| Requested on approved applications | 40,496,700,000 | Q01, Q03 |
| Requested on rejected applications | 24,108,000,000 | Q01, Q03 |
| Total requested | 64,604,700,000 | Q01, Q02 |
| Annual income sum | 21,597,400,000 | Q02 |
| Residential, commercial asset sums | 31,900,600,000 and 21,230,400,000 | Q02 |
| Luxury, bank asset sums | 64,574,200,000 and 21,245,500,000 | Q02 |
| Negative residential flags | 28 | Q02, Q11 |
| Mean request, annual income, score | 15,133,450.46, 5,059,123.92, 599.94 | Q15 |

The amount split sums exactly to the Step 5 total. The reader reconciled all source fields, joined counts, six monetary sums and flags with the ETL snapshot. All numbers use original units. The amount is treated as requested per the project definition. The file does not verify its timing or show disbursements. Currency and term units remain unknown.

## Findings and recommended follow-up

### Score boundary and unexpected decisions

1. **The score split is unusually sharp.** Q13 shows 185 approvals among 1,785 scores below 550 (10.36%) versus 2,471 among 2,484 at or above it (99.48%). Ask the source owner for decision rules and score timestamps before relying on the pattern.
2. **The change is visible locally.** In Q45, 4 of 43 applications at 545?549 were approved versus 40 of 40 at 550?554, a 90.70 percentage point jump. Retain group sizes beside the rates because these local samples are small.
3. **550 has the fewest exceptions among 21 candidate splits.** Q44 counts 204 exceptions at 549, 198 at 550 and 202 at 551. The comparison uses the same records that suggested the boundary. Treat this as a diagnostic of possible rule-generated labels, never as a proposed credit cutoff.
4. **Term separates the lower-score group.** Q33 shows 185 of 353 approvals at terms 2 or 4 and zero of 1,432 at terms 6?20. Confirm whether term is an initial request, final offer or generated field before interpreting this association.
5. **The amount multiple reverses an intuitive interpretation.** Within the lower-score short-term group, 177 of 180 requests above three times income were approved versus 8 of 173 at or below three times (Q48). Check the source formula, units and label construction. This multiple contains no payment schedule.
6. **All 13 higher-score rejections have reported asset sums below their requests** (Q28). Across all scores, all 24 applications with this relationship were rejected (Q21). Review valuation definitions and possible label rules. Adding reported assets does not establish realizable collateral.
7. **The score distributions overlap.** Medians are 711 for approvals and 429 for rejections (Q38), yet the approved minimum is 300 and rejected maximum is 885 (Q05). Preserve the exception groups in reviews instead of applying a single score explanation.

### Requested amounts, income and assets

8. **The decision groups have similar mean request sizes.** Approved requests average 15,247,251.51 versus 14,946,063.24 for rejected requests (Q03). Report both counts and requested value. Neither group measures funded balances.
9. **Large requests materially affect the total.** The largest 427 requests account for 20.885% of requested value versus 1.185% for the smallest 426 (Q41). Track amount concentration alongside volume and disclose how ties are split.
10. **The request distribution extends well above its median.** Q36 places the median at 14,500,000 and P95 at 30,900,000. Publish both alongside the mean to show the distribution without labeling every high value erroneous.
11. **Request size scales with recorded income.** Mean requests rise from 3,862,767.04 below 2,500,000 income to 25,996,337.00 at 7,500,000 or more (Q16). Compare request sizes within income bands and investigate whether the source generated amount from income.
12. **Income alone shows little aggregate separation.** Approved and rejected median incomes are 5,000,000 and 5,100,000 respectively (Q37). Avoid interpreting group averages as applicant-level financial capacity.
13. **Term 6 leads on both volume and value.** Its 490 applications requested 7,294,700,000 (Q39). Keep the stored term label until its unit is confirmed.
14. **Count and value rates can diverge.** At term 4, 81.88% of applications were approved while their requests represented 84.27% of that term's total requested amount (Q31). Label the denominator explicitly in summaries.
15. **Zero values deserve separate review.** Q12 counts 107 zero commercial valuations and eight zero bank valuations. Confirm whether zero indicates absence or a source convention before interpreting asset ratios.
16. **Negative residential values form a small, distinct quality issue.** Sixteen of 28 were approved (57.14%) versus 62.25% among unflagged applications (Q11). Keep the flag and seek the original coding definition. The small group does not warrant a decision rule.

### Descriptive disparities and sensitivity

17. **Education differences change direction after grouping by score.** Graduate approval is 62.45% versus 61.98% for non-graduates (Q07). Graduate minus non-graduate gaps are ?0.01 points below 550 and ?0.39 at or above 550 (Q42). Present both views and examine composition before attributing a cause.
18. **Self-employment rates are close overall.** Yes and No groups show 62.23% and 62.20% (Q06). Within the two score groups the Yes minus No gaps are ?0.19 and ?0.23 points respectively (Q43). Neither proximity nor disparity proves fairness or discrimination. These comparisons do not control for all relevant factors.
19. **Dependent counts merit context.** Q08 shows 64.19% approval for zero dependents and 60.33% for five. Review score and term mix before interpreting this endpoint comparison. It does not establish a trend.
20. **Outliers affect amounts more than approval share.** Q34 identifies 53 approvals among the 91 flagged records. Q47 shows the sensitivity below. Keep the full population as the baseline and disclose the alternate denominator whenever comparing means.

| Q47 measure | All | Excluding 91 |
| --- | ---: | ---: |
| Applications | 4,269 | 4,178 |
| Approved / rejected | 2,656 / 1,613 | 2,603 / 1,575 |
| Approval rate | 62.22% | 62.30% |
| Total requested | 64,604,700,000 | 62,152,800,000 |
| Mean request | 15,133,450.46 | 14,876,208.71 |
| Mean income | 5,059,123.92 | 4,964,360.94 |
| Mean asset sum | 32,548,770.20 | 31,741,766.40 |
| Mean score | 599.94 | 600.19 |
| Below-550 approvals / higher-score rejections | 185 / 13 | 181 / 13 |

Excluding the flagged records reduces requested value by 2,451,900,000. The higher-score exceptions persist. This alternate view exists only within the query.

## Definitions and thresholds

Each observation is one loan ID. Approval percentage is approved count divided by all applications in a group, multiplied by 100. Gaps are percentage points. Displayed percentages are rounded. Conditional means ignore undefined inputs. Ratios require a positive, nonmissing denominator, otherwise the result is SQL NULL or an explicit undefined band. A blank first change in Q45 means there is no previous bin.

- Q06?Q12 and Q23?Q26 use exact stored labels, flags, dependent counts and terms. Q14 includes all ties at the largest request. Q30 compares requests strictly above the sample mean with all others.
- Q16?Q19 use lower-inclusive, upper-exclusive bands. Annual income boundaries are 2,500,000, 5,000,000 and 7,500,000. Request boundaries are 10,000,000, 20,000,000 and 30,000,000. Score boundaries are 500, 550, 600, 700 and 800. Total asset boundaries are 20,000,000, 40,000,000 and 60,000,000. These round descriptive cut points span observed scales. Asset sums include all four fields with their original signs.
- Q20 compares request divided by annual income below 2, from 2 to below 3 and at least 3. Q21 uses asset sum divided by request below 1, from 1 to below 2 and at least 2. Q22 compares bank assets with the request at parity. Q32 splits luxury share at one half inclusive. These ratios assume comparable recorded scales. They do not measure debt service.
- Q13, Q25?Q29, Q33, Q35 and Q42?Q50 use the Step 2 exploratory boundary where relevant. Scores of 550 belong to the upper group. Q27 shows exact scores 540?559. Q44 sweeps integer boundaries 540?560 inclusive and counts approvals below plus rejections at or above each boundary. Q45 uses five-point bins from 530 through 569, with differences of displayed rates. Q46 accumulates through each observed score inclusive. Q49 subtracts below-boundary approval rates from upper rates within each term.
- Short means stored term at most 4, the two observed values 2 and 4. Other terms are even values 6?20. Q48 separates strictly above three times income from at or below three to examine the low-score exception pattern. Q42 uses Graduate as focal group and Q43 uses self-employed Yes.
- Q34 and Q47 apply the Step 5 inclusive-quartile 1.5 IQR fences for this pinned snapshot. Residential above 24,950,000, commercial above 17,050,000 or bank assets above 14,300,000 qualify once per application. No lower extremes or other numeric fields triggered the audit. The 28 negative valuations are separate. Recompute fences if the snapshot changes.
- Q36?Q38 use nearest-rank percentiles at 10, 25, 50, 75, 90 and 95, position ceiling of proportion times count. Q39, Q40, Q44 and Q49 use dense ranks, preserving ties. Q40 shows the five highest distinct request sizes per status. Q41 assigns ten descending request groups and Q50 four ascending income groups using NTILE with loan ID for deterministic ties. Equal values can cross bucket boundaries.

## Execution and verification

[Basic Q01?Q15](../sql/03_basic_analysis.sql), [intermediate Q16?Q35](../sql/04_intermediate_analysis.sql) and [advanced Q36?Q50](../sql/05_advanced_analysis.sql) run through [the runner](../scripts/run_sql_analysis.py). Each numbered query maps to a local CSV (local file `data/exports/sql_analysis/`) named Q01.csv through Q50.csv. The JSON plans (local file `data/exports/sql_analysis/explain.json`) are keyed by the same IDs. Local exports are Git-ignored and can be regenerated using the README commands.

MySQL 26.10.0 executed and explained 50 queries through bank_reader in a read-only transaction, producing 839 result rows. EXPLAIN reported 38 sort and 12 aggregate root operations. These optimizer plans do not measure runtime. No indexes or records were changed by the analysis.

All 51 tests passed, including 32 analytics tests. The initial plan assertion expected the older query_block key. It now recognizes the installed JSON schema 2.1 query_plan key as well. Fresh query results matched every CSV. Tests checked thresholds, financial calculations, percentile positions, ranks, sensitivity, invalid denominators and read isolation. Ruff and compilation passed. The reader was denied access to QA. The existing ETL regression suite used its separate rollback-only QA fixture and all four QA tables were verified empty afterward. Credentials and exports were ignored and untracked.

- Step 5 warehouse SHA-256 before and after: `dd33e516f13953e4dbfdb1da8014f88c6a1547a9f5edbd9bcdeb656bb9e7cf32`
- Original raw CSV SHA-256 unchanged: `4b5cd093d178378f4cfa8c107adb6e599b88be9d8a3b51f3b99c0d5914154e54`

No execution blockers remain. The original sampling process, generation method and field timing are unverified. No application dates, applicant linkage or subsequent performance are available. Repeated applications and representativeness cannot be assessed. The findings describe this snapshot only.
