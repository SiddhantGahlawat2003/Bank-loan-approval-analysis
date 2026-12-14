-- Historical decisions only. All amounts are requests or recorded financial attributes.

-- Q16 Annual income bands
SELECT CASE
           WHEN income_annum < 2500000 THEN '1: below 2500000'
           WHEN income_annum < 5000000 THEN '2: 2500000 to below 5000000'
           WHEN income_annum < 7500000 THEN '3: 5000000 to below 7500000'
           ELSE '4: 7500000+' END AS segment,
       COUNT(*) AS applications, SUM(loan_status = 'Approved') AS approved,
       SUM(loan_status = 'Rejected') AS rejected,
       ROUND(AVG(100.000000 * (loan_status = 'Approved')), 2) AS approval_pct, AVG(loan_amount) AS mean_request
FROM fact_loan_application JOIN dim_loan_status USING (loan_status_id)
GROUP BY segment
ORDER BY segment;

-- Q17 Requested size bands
SELECT CASE
           WHEN loan_amount < 10000000 THEN '1: below 10000000'
           WHEN loan_amount < 20000000 THEN '2: 10000000 to below 20000000'
           WHEN loan_amount < 30000000 THEN '3: 20000000 to below 30000000'
           ELSE '4: 30000000+' END AS segment,
       COUNT(*) AS applications, SUM(loan_status = 'Approved') AS approved,
       SUM(loan_status = 'Rejected') AS rejected,
       ROUND(AVG(100.000000 * (loan_status = 'Approved')), 2) AS approval_pct, SUM(loan_amount) AS requested
FROM fact_loan_application JOIN dim_loan_status USING (loan_status_id)
GROUP BY segment
ORDER BY segment;

-- Q18 Score distribution and decisions
SELECT CASE
           WHEN cibil_score < 500 THEN '1: below 500'
           WHEN cibil_score < 550 THEN '2: 500 to below 550'
           WHEN cibil_score < 600 THEN '3: 550 to below 600'
           WHEN cibil_score < 700 THEN '4: 600 to below 700'
           WHEN cibil_score < 800 THEN '5: 700 to below 800'
           ELSE '6: 800+' END AS segment,
       COUNT(*) AS applications, SUM(loan_status = 'Approved') AS approved,
       SUM(loan_status = 'Rejected') AS rejected,
       ROUND(AVG(100.000000 * (loan_status = 'Approved')), 2) AS approval_pct, SUM(loan_amount) AS requested
FROM fact_loan_application JOIN dim_loan_status USING (loan_status_id)
GROUP BY segment
ORDER BY segment;

-- Q19 Asset sum bands
SELECT CASE
           WHEN (residential_assets_value + commercial_assets_value + luxury_assets_value + bank_asset_value) < 20000000 THEN '1: below 20000000'
           WHEN (residential_assets_value + commercial_assets_value + luxury_assets_value + bank_asset_value) < 40000000 THEN '2: 20000000 to below 40000000'
           WHEN (residential_assets_value + commercial_assets_value + luxury_assets_value + bank_asset_value) < 60000000 THEN '3: 40000000 to below 60000000'
           ELSE '4: 60000000+' END AS segment,
       COUNT(*) AS applications, SUM(loan_status = 'Approved') AS approved,
       SUM(loan_status = 'Rejected') AS rejected,
       ROUND(AVG(100.000000 * (loan_status = 'Approved')), 2) AS approval_pct, SUM(loan_amount) AS requested
FROM fact_loan_application JOIN dim_loan_status USING (loan_status_id)
GROUP BY segment
ORDER BY segment;

-- Q20 Request to annual income multiples
SELECT CASE WHEN income_annum IS NULL OR income_annum <= 0 THEN 'undefined'
           WHEN loan_amount < 2 * income_annum THEN '1: below 2'
           WHEN loan_amount < 3 * income_annum THEN '2: 2 to below 3'
           ELSE '3: 3+' END AS segment,
       COUNT(*) AS applications, SUM(loan_status = 'Approved') AS approved,
       SUM(loan_status = 'Rejected') AS rejected,
       ROUND(AVG(100.000000 * (loan_status = 'Approved')), 2) AS approval_pct, AVG(CASE WHEN income_annum > 0 THEN loan_amount / income_annum END) AS mean_multiple
FROM fact_loan_application JOIN dim_loan_status USING (loan_status_id)
GROUP BY segment
ORDER BY segment;

-- Q21 Asset sum versus request
SELECT CASE WHEN loan_amount IS NULL OR loan_amount <= 0 THEN 'undefined'
           WHEN (residential_assets_value + commercial_assets_value + luxury_assets_value + bank_asset_value) < loan_amount THEN '1: below request'
           WHEN (residential_assets_value + commercial_assets_value + luxury_assets_value + bank_asset_value) < 2 * loan_amount THEN '2: one to below two'
           ELSE '3: double or more' END AS segment,
       COUNT(*) AS applications, SUM(loan_status = 'Approved') AS approved,
       SUM(loan_status = 'Rejected') AS rejected,
       ROUND(AVG(100.000000 * (loan_status = 'Approved')), 2) AS approval_pct, AVG(CASE WHEN loan_amount > 0 THEN (residential_assets_value + commercial_assets_value + luxury_assets_value + bank_asset_value) / loan_amount END) AS mean_multiple
FROM fact_loan_application JOIN dim_loan_status USING (loan_status_id)
GROUP BY segment
ORDER BY segment;

-- Q22 Bank assets relative to request
SELECT loan_status, AVG(CASE WHEN loan_amount > 0 THEN bank_asset_value / loan_amount END) AS mean_bank_multiple,
       SUM(bank_asset_value >= loan_amount) AS bank_at_least_request
FROM fact_loan_application JOIN dim_loan_status USING (loan_status_id)
GROUP BY loan_status
ORDER BY loan_status;

-- Q23 Education and self employment intersections
SELECT education, self_employed, COUNT(*) AS applications, SUM(loan_status = 'Approved') AS approved,
       SUM(loan_status = 'Rejected') AS rejected,
       ROUND(AVG(100.000000 * (loan_status = 'Approved')), 2) AS approval_pct,
       AVG(cibil_score) AS mean_score
FROM fact_loan_application JOIN dim_loan_status USING (loan_status_id) JOIN dim_education USING (education_id) JOIN dim_employment USING (employment_id)
GROUP BY education, self_employed
ORDER BY education, self_employed;

-- Q24 Dependent counts within self employment
SELECT self_employed, no_of_dependents, COUNT(*) AS applications, SUM(loan_status = 'Approved') AS approved,
       SUM(loan_status = 'Rejected') AS rejected,
       ROUND(AVG(100.000000 * (loan_status = 'Approved')), 2) AS approval_pct,
       SUM(loan_amount) AS requested
FROM fact_loan_application JOIN dim_loan_status USING (loan_status_id) JOIN dim_employment USING (employment_id)
GROUP BY self_employed, no_of_dependents
ORDER BY self_employed, no_of_dependents;

-- Q25 Term patterns below 550
SELECT loan_term, COUNT(*) AS applications, SUM(loan_status = 'Approved') AS approved,
       SUM(loan_status = 'Rejected') AS rejected,
       ROUND(AVG(100.000000 * (loan_status = 'Approved')), 2) AS approval_pct,
       AVG(cibil_score) AS mean_score
FROM fact_loan_application JOIN dim_loan_status USING (loan_status_id)
WHERE cibil_score < 550
GROUP BY loan_term
ORDER BY loan_term;

-- Q26 Term patterns at or above 550
SELECT loan_term, COUNT(*) AS applications, SUM(loan_status = 'Approved') AS approved,
       SUM(loan_status = 'Rejected') AS rejected,
       ROUND(AVG(100.000000 * (loan_status = 'Approved')), 2) AS approval_pct,
       SUM(loan_amount) AS requested
FROM fact_loan_application JOIN dim_loan_status USING (loan_status_id)
WHERE cibil_score >= 550
GROUP BY loan_term
ORDER BY loan_term;

-- Q27 Local score changes from 540 to 559
SELECT cibil_score, COUNT(*) AS applications, SUM(loan_status = 'Approved') AS approved,
       SUM(loan_status = 'Rejected') AS rejected,
       ROUND(AVG(100.000000 * (loan_status = 'Approved')), 2) AS approval_pct,
       AVG(loan_term) AS mean_term
FROM fact_loan_application JOIN dim_loan_status USING (loan_status_id)
WHERE cibil_score BETWEEN 540 AND 559
GROUP BY cibil_score
ORDER BY cibil_score;

-- Q28 Rejected high score exceptions by term
SELECT loan_term, COUNT(*) AS applications, SUM((residential_assets_value + commercial_assets_value
       + luxury_assets_value + bank_asset_value) < loan_amount) AS assets_below_request,
       SUM(loan_amount) AS requested, MIN(cibil_score) AS min_score, MAX(cibil_score) AS max_score
FROM fact_loan_application JOIN dim_loan_status USING (loan_status_id)
WHERE cibil_score >= 550 AND loan_status = 'Rejected'
GROUP BY loan_term
ORDER BY loan_term;

-- Q29 Approved low score exceptions by term
SELECT loan_term, COUNT(*) AS applications, SUM((residential_assets_value + commercial_assets_value
       + luxury_assets_value + bank_asset_value) < loan_amount) AS assets_below_request,
       SUM(loan_amount) AS requested, AVG(CASE WHEN income_annum > 0 THEN loan_amount / income_annum END) AS mean_multiple
FROM fact_loan_application JOIN dim_loan_status USING (loan_status_id)
WHERE cibil_score < 550 AND loan_status = 'Approved'
GROUP BY loan_term
ORDER BY loan_term;

-- Q30 Requests above the sample mean
SELECT CASE WHEN loan_amount > (SELECT AVG(loan_amount) FROM fact_loan_application) THEN 'above' ELSE 'at or below' END AS segment,
       COUNT(*) AS applications, SUM(loan_status = 'Approved') AS approved,
       SUM(loan_status = 'Rejected') AS rejected,
       ROUND(AVG(100.000000 * (loan_status = 'Approved')), 2) AS approval_pct, SUM(loan_amount) AS requested
FROM fact_loan_application JOIN dim_loan_status USING (loan_status_id)
GROUP BY segment
ORDER BY segment;

-- Q31 Share of requested value approved by term
SELECT loan_term, SUM(loan_amount) AS requested, SUM(CASE WHEN loan_status = 'Approved' THEN loan_amount ELSE 0 END) AS approved_requested,
       ROUND(100.000000 * CASE WHEN SUM(loan_amount) > 0 THEN SUM(CASE WHEN loan_status = 'Approved' THEN loan_amount ELSE 0 END) / SUM(loan_amount) END, 2) AS value_pct,
       ROUND(AVG(100.000000 * (loan_status = 'Approved')), 2) AS count_pct
FROM fact_loan_application JOIN dim_loan_status USING (loan_status_id)
GROUP BY loan_term ORDER BY loan_term;

-- Q32 High luxury component share
SELECT CASE WHEN (residential_assets_value + commercial_assets_value + luxury_assets_value + bank_asset_value) IS NULL OR (residential_assets_value + commercial_assets_value + luxury_assets_value + bank_asset_value) <= 0 THEN 'undefined'
           WHEN 2 * luxury_assets_value >= (residential_assets_value + commercial_assets_value + luxury_assets_value + bank_asset_value) THEN 'half or more' ELSE 'under half' END AS segment,
       COUNT(*) AS applications, SUM(loan_status = 'Approved') AS approved,
       SUM(loan_status = 'Rejected') AS rejected,
       ROUND(AVG(100.000000 * (loan_status = 'Approved')), 2) AS approval_pct, AVG(CASE WHEN (residential_assets_value + commercial_assets_value + luxury_assets_value + bank_asset_value) > 0 THEN luxury_assets_value / (residential_assets_value + commercial_assets_value + luxury_assets_value + bank_asset_value) END) AS mean_share
FROM fact_loan_application JOIN dim_loan_status USING (loan_status_id)
GROUP BY segment
ORDER BY segment;

-- Q33 Short terms by score boundary
SELECT CONCAT(CASE WHEN cibil_score < 550 THEN 'below 550' ELSE '550+' END, ' / ', CASE WHEN loan_term <= 4 THEN '2-4' ELSE '6-20' END) AS segment,
       COUNT(*) AS applications, SUM(loan_status = 'Approved') AS approved,
       SUM(loan_status = 'Rejected') AS rejected,
       ROUND(AVG(100.000000 * (loan_status = 'Approved')), 2) AS approval_pct, SUM(loan_amount) AS requested
FROM fact_loan_application JOIN dim_loan_status USING (loan_status_id)
GROUP BY segment
ORDER BY segment;

-- Q34 Outlier population profile
SELECT CASE WHEN (residential_assets_value > 24950000 OR commercial_assets_value > 17050000 OR bank_asset_value > 14300000) THEN 'flagged' ELSE 'other' END AS segment,
       COUNT(*) AS applications, SUM(loan_status = 'Approved') AS approved,
       SUM(loan_status = 'Rejected') AS rejected,
       ROUND(AVG(100.000000 * (loan_status = 'Approved')), 2) AS approval_pct, SUM(loan_amount) AS requested, AVG(income_annum) AS mean_income
FROM fact_loan_application JOIN dim_loan_status USING (loan_status_id)
GROUP BY segment
ORDER BY segment;

-- Q35 Self employment among short term low scores
SELECT self_employed, COUNT(*) AS applications, SUM(loan_status = 'Approved') AS approved,
       SUM(loan_status = 'Rejected') AS rejected,
       ROUND(AVG(100.000000 * (loan_status = 'Approved')), 2) AS approval_pct,
       AVG(CASE WHEN income_annum > 0 THEN loan_amount / income_annum END) AS mean_multiple
FROM fact_loan_application JOIN dim_loan_status USING (loan_status_id) JOIN dim_employment USING (employment_id)
WHERE loan_term <= 4 AND cibil_score < 550
GROUP BY self_employed
ORDER BY self_employed;


