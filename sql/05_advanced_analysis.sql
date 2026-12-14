-- Historical decisions only. All amounts are requests or recorded financial attributes.

-- Q36 Request percentiles
WITH ordered AS (
    SELECT loan_amount AS measure,
           ROW_NUMBER() OVER ( ORDER BY loan_amount, loan_id) AS pos,
           COUNT(*) OVER () AS n
    FROM fact_loan_application
)
SELECT MAX(n) AS applications,
       MAX(CASE WHEN pos = CEIL(n * 0.10) THEN measure END) AS p10,
       MAX(CASE WHEN pos = CEIL(n * 0.25) THEN measure END) AS p25,
       MAX(CASE WHEN pos = CEIL(n * 0.50) THEN measure END) AS p50,
       MAX(CASE WHEN pos = CEIL(n * 0.75) THEN measure END) AS p75,
       MAX(CASE WHEN pos = CEIL(n * 0.90) THEN measure END) AS p90,
       MAX(CASE WHEN pos = CEIL(n * 0.95) THEN measure END) AS p95
FROM ordered;

-- Q37 Income percentiles by decision
WITH ordered AS (
    SELECT loan_status, income_annum AS measure,
           ROW_NUMBER() OVER (PARTITION BY loan_status ORDER BY income_annum, loan_id) AS pos,
           COUNT(*) OVER (PARTITION BY loan_status) AS n
    FROM fact_loan_application JOIN dim_loan_status USING (loan_status_id)
)
SELECT loan_status, MAX(n) AS applications,
       MAX(CASE WHEN pos = CEIL(n * 0.10) THEN measure END) AS p10,
       MAX(CASE WHEN pos = CEIL(n * 0.25) THEN measure END) AS p25,
       MAX(CASE WHEN pos = CEIL(n * 0.50) THEN measure END) AS p50,
       MAX(CASE WHEN pos = CEIL(n * 0.75) THEN measure END) AS p75,
       MAX(CASE WHEN pos = CEIL(n * 0.90) THEN measure END) AS p90,
       MAX(CASE WHEN pos = CEIL(n * 0.95) THEN measure END) AS p95
FROM ordered
GROUP BY loan_status ORDER BY loan_status;

-- Q38 Credit score percentiles by decision
WITH ordered AS (
    SELECT loan_status, cibil_score AS measure,
           ROW_NUMBER() OVER (PARTITION BY loan_status ORDER BY cibil_score, loan_id) AS pos,
           COUNT(*) OVER (PARTITION BY loan_status) AS n
    FROM fact_loan_application JOIN dim_loan_status USING (loan_status_id)
)
SELECT loan_status, MAX(n) AS applications,
       MAX(CASE WHEN pos = CEIL(n * 0.10) THEN measure END) AS p10,
       MAX(CASE WHEN pos = CEIL(n * 0.25) THEN measure END) AS p25,
       MAX(CASE WHEN pos = CEIL(n * 0.50) THEN measure END) AS p50,
       MAX(CASE WHEN pos = CEIL(n * 0.75) THEN measure END) AS p75,
       MAX(CASE WHEN pos = CEIL(n * 0.90) THEN measure END) AS p90,
       MAX(CASE WHEN pos = CEIL(n * 0.95) THEN measure END) AS p95
FROM ordered
GROUP BY loan_status ORDER BY loan_status;

-- Q39 Term rankings by application and amount
WITH terms AS (
    SELECT loan_term, COUNT(*) AS applications, SUM(loan_status = 'Approved') AS approved,
       SUM(loan_status = 'Rejected') AS rejected,
       ROUND(AVG(100.000000 * (loan_status = 'Approved')), 2) AS approval_pct, SUM(loan_amount) AS requested
    FROM fact_loan_application JOIN dim_loan_status USING (loan_status_id) GROUP BY loan_term
)
SELECT terms.*, DENSE_RANK() OVER (ORDER BY applications DESC) AS volume_rank,
       DENSE_RANK() OVER (ORDER BY requested DESC) AS amount_rank
FROM terms ORDER BY volume_rank, loan_term;

-- Q40 Rank request sizes within decisions
WITH sizes AS (
    SELECT loan_status, loan_amount, COUNT(*) AS applications,
           DENSE_RANK() OVER (PARTITION BY loan_status ORDER BY loan_amount DESC) AS size_rank
    FROM fact_loan_application JOIN dim_loan_status USING (loan_status_id) GROUP BY loan_status, loan_amount
)
SELECT * FROM sizes WHERE size_rank <= 5 ORDER BY loan_status, size_rank;

-- Q41 Concentration of requests by amount decile
WITH buckets AS (
    SELECT loan_amount, loan_status, NTILE(10) OVER (ORDER BY loan_amount DESC, loan_id) AS bucket
    FROM fact_loan_application JOIN dim_loan_status USING (loan_status_id)
)
SELECT bucket, COUNT(*) AS applications, SUM(loan_status = 'Approved') AS approved,
       SUM(loan_status = 'Rejected') AS rejected,
       ROUND(AVG(100.000000 * (loan_status = 'Approved')), 2) AS approval_pct, SUM(loan_amount) AS requested,
       ROUND(100.000000 * CASE WHEN SUM(SUM(loan_amount)) OVER () > 0 THEN SUM(loan_amount) / SUM(SUM(loan_amount)) OVER () END, 3) AS requested_pct
FROM buckets GROUP BY bucket ORDER BY bucket;

-- Q42 Score stratified gap for education
WITH strata AS (
    SELECT CASE WHEN cibil_score < 550 THEN 'below 550' ELSE '550+' END AS score_band, education, loan_status FROM fact_loan_application JOIN dim_loan_status USING (loan_status_id) JOIN dim_education USING (education_id)
), rates AS (
    SELECT score_band, SUM(education = 'Graduate') AS focal_n, SUM(education <> 'Graduate') AS other_n,
           AVG(CASE WHEN education = 'Graduate' THEN 1.000000 * (loan_status = 'Approved') END) AS focal_rate,
           AVG(CASE WHEN education <> 'Graduate' THEN 1.000000 * (loan_status = 'Approved') END) AS other_rate
    FROM strata GROUP BY score_band
)
SELECT score_band, focal_n, other_n, 100 * focal_rate AS focal_pct, 100 * other_rate AS other_pct,
       ROUND(100 * (focal_rate - other_rate), 2) AS gap_pp
FROM rates ORDER BY score_band;

-- Q43 Score stratified gap for self_employed
WITH strata AS (
    SELECT CASE WHEN cibil_score < 550 THEN 'below 550' ELSE '550+' END AS score_band, self_employed, loan_status FROM fact_loan_application JOIN dim_loan_status USING (loan_status_id) JOIN dim_employment USING (employment_id)
), rates AS (
    SELECT score_band, SUM(self_employed = 'Yes') AS focal_n, SUM(self_employed <> 'Yes') AS other_n,
           AVG(CASE WHEN self_employed = 'Yes' THEN 1.000000 * (loan_status = 'Approved') END) AS focal_rate,
           AVG(CASE WHEN self_employed <> 'Yes' THEN 1.000000 * (loan_status = 'Approved') END) AS other_rate
    FROM strata GROUP BY score_band
)
SELECT score_band, focal_n, other_n, 100 * focal_rate AS focal_pct, 100 * other_rate AS other_pct,
       ROUND(100 * (focal_rate - other_rate), 2) AS gap_pp
FROM rates ORDER BY score_band;

-- Q44 Boundary sensitivity at neighboring cutoffs
WITH RECURSIVE cuts AS (
    SELECT 540 AS boundary UNION ALL SELECT boundary + 1 FROM cuts WHERE boundary < 560
), contrasts AS (
    SELECT boundary, SUM(cibil_score < boundary) AS below_n,
           SUM(cibil_score >= boundary) AS above_n,
           SUM(cibil_score < boundary AND loan_status = 'Approved') AS below_approved,
           SUM(cibil_score >= boundary AND loan_status = 'Rejected') AS above_rejected
    FROM cuts CROSS JOIN fact_loan_application JOIN dim_loan_status USING (loan_status_id)
    GROUP BY boundary
)
SELECT *, below_approved + above_rejected AS exceptions,
       DENSE_RANK() OVER (ORDER BY below_approved + above_rejected) AS exception_rank
FROM contrasts ORDER BY boundary;

-- Q45 Local approval discontinuities
WITH bins AS (
    SELECT 5 * FLOOR(cibil_score / 5) AS score_start, COUNT(*) AS applications, SUM(loan_status = 'Approved') AS approved,
       SUM(loan_status = 'Rejected') AS rejected,
       ROUND(AVG(100.000000 * (loan_status = 'Approved')), 2) AS approval_pct
    FROM fact_loan_application JOIN dim_loan_status USING (loan_status_id) WHERE cibil_score BETWEEN 530 AND 569
    GROUP BY score_start
)
SELECT bins.*, approval_pct - LAG(approval_pct) OVER (ORDER BY score_start) AS change_pp
FROM bins ORDER BY score_start;

-- Q46 Cumulative decisions by observed score
WITH scores AS (
    SELECT cibil_score, COUNT(*) AS applications, SUM(loan_status = 'Approved') AS approved,
       SUM(loan_status = 'Rejected') AS rejected,
       ROUND(AVG(100.000000 * (loan_status = 'Approved')), 2) AS approval_pct FROM fact_loan_application JOIN dim_loan_status USING (loan_status_id) GROUP BY cibil_score
)
SELECT cibil_score, SUM(applications) OVER w AS through_n, SUM(approved) OVER w AS through_approved,
       SUM(rejected) OVER w AS through_rejected
FROM scores WINDOW w AS (ORDER BY cibil_score ROWS UNBOUNDED PRECEDING)
ORDER BY cibil_score;

-- Q47 Asset outlier sensitivity
WITH tagged AS (
    SELECT loan_amount, income_annum, cibil_score, loan_status, (residential_assets_value + commercial_assets_value + luxury_assets_value + bank_asset_value) AS assets,
           (residential_assets_value > 24950000 OR commercial_assets_value > 17050000 OR bank_asset_value > 14300000) AS flagged FROM fact_loan_application JOIN dim_loan_status USING (loan_status_id)
), scenarios AS (
    SELECT 'all' AS population, tagged.* FROM tagged
    UNION ALL SELECT 'excluding outliers', tagged.* FROM tagged WHERE flagged = 0
)
SELECT population, COUNT(*) AS applications, SUM(loan_status = 'Approved') AS approved,
       SUM(loan_status = 'Rejected') AS rejected,
       ROUND(AVG(100.000000 * (loan_status = 'Approved')), 2) AS approval_pct, SUM(loan_amount) AS requested, AVG(loan_amount) AS mean_request,
       AVG(income_annum) AS mean_income, AVG(assets) AS mean_assets, AVG(cibil_score) AS mean_score,
       SUM(cibil_score < 550 AND loan_status = 'Approved') AS low_approved,
       SUM(cibil_score >= 550 AND loan_status = 'Rejected') AS high_rejected
FROM scenarios GROUP BY population ORDER BY population;

-- Q48 Score boundary exceptions by request multiple and term
WITH low_scores AS (
    SELECT CASE WHEN loan_term <= 4 THEN '2-4' ELSE '6-20' END AS term_band, loan_status,
           CASE WHEN income_annum IS NULL OR income_annum <= 0 THEN 'undefined'
                WHEN loan_amount > 3 * income_annum THEN 'above 3' ELSE 'up to 3' END AS multiple_band
    FROM fact_loan_application JOIN dim_loan_status USING (loan_status_id) WHERE cibil_score < 550
)
SELECT term_band, multiple_band, COUNT(*) AS applications, SUM(loan_status = 'Approved') AS approved,
       SUM(loan_status = 'Rejected') AS rejected,
       ROUND(AVG(100.000000 * (loan_status = 'Approved')), 2) AS approval_pct
FROM low_scores GROUP BY term_band, multiple_band ORDER BY term_band, multiple_band;

-- Q49 Largest within term score group gaps
WITH rates AS (
    SELECT loan_term, SUM(cibil_score < 550) AS below_n, SUM(cibil_score >= 550) AS above_n,
           AVG(CASE WHEN cibil_score >= 550 THEN 1.000000 * (loan_status = 'Approved') END) AS upper_rate,
           AVG(CASE WHEN cibil_score < 550 THEN 1.000000 * (loan_status = 'Approved') END) AS lower_rate
    FROM fact_loan_application JOIN dim_loan_status USING (loan_status_id) GROUP BY loan_term
)
SELECT loan_term, below_n, above_n, ROUND(100 * (upper_rate - lower_rate),2) AS gap_pp,
       DENSE_RANK() OVER (ORDER BY upper_rate - lower_rate DESC) AS gap_rank
FROM rates ORDER BY gap_rank, loan_term;

-- Q50 Income quartiles and exception concentration
WITH ranked AS (
    SELECT loan_status, cibil_score, income_annum,
           NTILE(4) OVER (ORDER BY income_annum, loan_id) AS income_quartile
    FROM fact_loan_application JOIN dim_loan_status USING (loan_status_id)
)
SELECT income_quartile, MIN(income_annum) AS min_income, MAX(income_annum) AS max_income,
       COUNT(*) AS applications, SUM(loan_status = 'Approved') AS approved,
       SUM(loan_status = 'Rejected') AS rejected,
       ROUND(AVG(100.000000 * (loan_status = 'Approved')), 2) AS approval_pct, SUM(cibil_score >= 550 AND loan_status = 'Rejected') AS high_rejected
FROM ranked GROUP BY income_quartile ORDER BY income_quartile;


