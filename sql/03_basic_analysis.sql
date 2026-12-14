-- Historical decisions only. All amounts are requests or recorded financial attributes.

-- Q01 Application and decision totals
SELECT COUNT(*) AS applications, SUM(loan_status = 'Approved') AS approved,
       SUM(loan_status = 'Rejected') AS rejected,
       ROUND(AVG(100.000000 * (loan_status = 'Approved')), 2) AS approval_pct, COUNT(DISTINCT loan_id) AS unique_ids,
       SUM(loan_amount) AS requested, SUM(CASE WHEN loan_status = 'Approved' THEN loan_amount ELSE 0 END) AS approved_requested,
       SUM(CASE WHEN loan_status = 'Rejected' THEN loan_amount ELSE 0 END) AS rejected_requested
FROM fact_loan_application JOIN dim_loan_status USING (loan_status_id);

-- Q02 Financial controls and quality flags
SELECT SUM(income_annum) AS income_annum, SUM(loan_amount) AS requested,
       SUM(residential_assets_value) AS residential, SUM(commercial_assets_value) AS commercial,
       SUM(luxury_assets_value) AS luxury, SUM(bank_asset_value) AS bank_assets,
       SUM(negative_residential) AS flagged
FROM fact_loan_application;

-- Q03 Request size by decision
SELECT loan_status, SUM(loan_amount) AS requested, MIN(loan_amount) AS smallest, AVG(loan_amount) AS mean_request, MAX(loan_amount) AS largest
FROM fact_loan_application JOIN dim_loan_status USING (loan_status_id)
GROUP BY loan_status
ORDER BY loan_status;

-- Q04 Income spread by decision
SELECT loan_status, AVG(income_annum) AS mean_income, STDDEV_POP(income_annum) AS income_sd
FROM fact_loan_application JOIN dim_loan_status USING (loan_status_id)
GROUP BY loan_status
ORDER BY loan_status;

-- Q05 Score extremes and means
SELECT loan_status, MIN(cibil_score) AS lowest, AVG(cibil_score) AS mean_score, MAX(cibil_score) AS highest
FROM fact_loan_application JOIN dim_loan_status USING (loan_status_id)
GROUP BY loan_status
ORDER BY loan_status;

-- Q06 Self employment profile
SELECT self_employed, COUNT(*) AS applications, SUM(loan_status = 'Approved') AS approved,
       SUM(loan_status = 'Rejected') AS rejected,
       ROUND(AVG(100.000000 * (loan_status = 'Approved')), 2) AS approval_pct,
       SUM(loan_amount) AS requested, AVG(income_annum) AS mean_income
FROM fact_loan_application JOIN dim_loan_status USING (loan_status_id) JOIN dim_employment USING (employment_id)
GROUP BY self_employed
ORDER BY self_employed;

-- Q07 Education profile
SELECT education, COUNT(*) AS applications, SUM(loan_status = 'Approved') AS approved,
       SUM(loan_status = 'Rejected') AS rejected,
       ROUND(AVG(100.000000 * (loan_status = 'Approved')), 2) AS approval_pct,
       SUM(loan_amount) AS requested, AVG(cibil_score) AS mean_score
FROM fact_loan_application JOIN dim_loan_status USING (loan_status_id) JOIN dim_education USING (education_id)
GROUP BY education
ORDER BY education;

-- Q08 Dependent counts
SELECT no_of_dependents, COUNT(*) AS applications, SUM(loan_status = 'Approved') AS approved,
       SUM(loan_status = 'Rejected') AS rejected,
       ROUND(AVG(100.000000 * (loan_status = 'Approved')), 2) AS approval_pct,
       AVG(income_annum) AS mean_income
FROM fact_loan_application JOIN dim_loan_status USING (loan_status_id)
GROUP BY no_of_dependents
ORDER BY no_of_dependents;

-- Q09 Exact term profile
SELECT loan_term, COUNT(*) AS applications, SUM(loan_status = 'Approved') AS approved,
       SUM(loan_status = 'Rejected') AS rejected,
       ROUND(AVG(100.000000 * (loan_status = 'Approved')), 2) AS approval_pct,
       SUM(loan_amount) AS requested, AVG(loan_amount) AS mean_request
FROM fact_loan_application JOIN dim_loan_status USING (loan_status_id)
GROUP BY loan_term
ORDER BY loan_term;

-- Q10 Mean asset components
SELECT loan_status, AVG(residential_assets_value) AS residential, AVG(commercial_assets_value) AS commercial,
       AVG(luxury_assets_value) AS luxury, AVG(bank_asset_value) AS bank_assets
FROM fact_loan_application JOIN dim_loan_status USING (loan_status_id)
GROUP BY loan_status
ORDER BY loan_status;

-- Q11 Negative valuation comparison
SELECT negative_residential, COUNT(*) AS applications, SUM(loan_status = 'Approved') AS approved,
       SUM(loan_status = 'Rejected') AS rejected,
       ROUND(AVG(100.000000 * (loan_status = 'Approved')), 2) AS approval_pct,
       SUM(loan_amount) AS requested
FROM fact_loan_application JOIN dim_loan_status USING (loan_status_id)
GROUP BY negative_residential
ORDER BY negative_residential;

-- Q12 Zero asset prevalence
SELECT SUM(bank_asset_value = 0) AS zero_bank, SUM(commercial_assets_value = 0) AS zero_commercial,
       SUM(residential_assets_value = 0) AS zero_residential, SUM(luxury_assets_value = 0) AS zero_luxury
FROM fact_loan_application;

-- Q13 Recorded decisions around 550
SELECT CASE WHEN cibil_score < 550 THEN 'below 550' ELSE '550+' END AS segment,
       COUNT(*) AS applications, SUM(loan_status = 'Approved') AS approved,
       SUM(loan_status = 'Rejected') AS rejected,
       ROUND(AVG(100.000000 * (loan_status = 'Approved')), 2) AS approval_pct, SUM(loan_amount) AS requested
FROM fact_loan_application JOIN dim_loan_status USING (loan_status_id)
GROUP BY segment
ORDER BY segment;

-- Q14 Largest requests including ties
SELECT loan_status, COUNT(*) AS applications, MAX(loan_amount) AS max_request
FROM fact_loan_application JOIN dim_loan_status USING (loan_status_id)
WHERE loan_amount = (SELECT MAX(loan_amount) FROM fact_loan_application)
GROUP BY loan_status ORDER BY loan_status;

-- Q15 Portfolio means and dispersion
SELECT AVG(loan_amount) AS mean_request, AVG(income_annum) AS mean_income,
       AVG(cibil_score) AS mean_score, STDDEV_POP(loan_amount) AS request_sd
FROM fact_loan_application;


