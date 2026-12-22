-- 1. Which scheme-level snapshots report the largest assets under management?
SELECT f.amfi_code, f.scheme_name, a.aum_crore
FROM fact_aum AS a
JOIN dim_fund AS f ON f.fund_key = a.fund_key
WHERE a.reporting_grain = 'scheme_snapshot'
ORDER BY a.aum_crore DESC
LIMIT 5;

-- 2. What is the average observed NAV per month for each scheme?
SELECT f.scheme_name, substr(d.full_date, 1, 7) AS nav_month, AVG(n.nav) AS average_nav
FROM fact_nav AS n
JOIN dim_fund AS f ON f.fund_key = n.fund_key
JOIN dim_date AS d ON d.date_key = n.date_key
GROUP BY f.fund_key, nav_month
ORDER BY f.scheme_name, nav_month;

-- 3. How did industry SIP inflows change from the same month one year earlier?
WITH sip_with_prior_year AS (
    SELECT d.full_date, s.sip_inflow_crore,
           LAG(s.sip_inflow_crore, 12) OVER (ORDER BY d.full_date) AS prior_year_inflow
    FROM fact_sip_inflows AS s
    JOIN dim_date AS d ON d.date_key = s.date_key
)
SELECT full_date AS month, sip_inflow_crore, prior_year_inflow,
       ROUND(100.0 * (sip_inflow_crore - prior_year_inflow) / NULLIF(prior_year_inflow, 0), 2)
           AS calculated_yoy_growth_pct
FROM sip_with_prior_year
ORDER BY full_date;

-- 4. How many transactions and how much value were recorded by state?
SELECT state, COUNT(*) AS transaction_count, SUM(amount_inr) AS total_amount_inr
FROM fact_transactions
GROUP BY state
ORDER BY total_amount_inr DESC;

-- 5. Which schemes have a master expense ratio below one percent?
SELECT amfi_code, scheme_name, expense_ratio_pct
FROM dim_fund
WHERE expense_ratio_pct < 1.0
ORDER BY expense_ratio_pct, scheme_name;

-- 6. Which schemes have the highest available five-year return?
SELECT f.scheme_name, p.return_5yr_pct, p.benchmark_3yr_pct, p.alpha
FROM fact_performance AS p
JOIN dim_fund AS f ON f.fund_key = p.fund_key
ORDER BY p.return_5yr_pct DESC
LIMIT 10;

-- 7. What are monthly transaction counts and amounts by transaction type?
SELECT substr(d.full_date, 1, 7) AS transaction_month, t.transaction_type,
       COUNT(*) AS transaction_count, SUM(t.amount_inr) AS total_amount_inr
FROM fact_transactions AS t
JOIN dim_date AS d ON d.date_key = t.transaction_date_key
GROUP BY transaction_month, t.transaction_type
ORDER BY transaction_month, t.transaction_type;

-- 8. Which schemes have the greatest number of investor transactions?
SELECT f.scheme_name, COUNT(*) AS transaction_count,
       SUM(t.amount_inr) AS total_amount_inr
FROM fact_transactions AS t
JOIN dim_fund AS f ON f.fund_key = t.fund_key
GROUP BY f.fund_key
ORDER BY transaction_count DESC, total_amount_inr DESC
LIMIT 10;

-- 9. What is the observed first-to-last NAV change for each scheme?
WITH ordered_nav AS (
    SELECT n.fund_key, d.full_date, n.nav,
           FIRST_VALUE(n.nav) OVER (
               PARTITION BY n.fund_key ORDER BY d.full_date
               ROWS BETWEEN UNBOUNDED PRECEDING AND UNBOUNDED FOLLOWING
           ) AS first_nav,
           LAST_VALUE(n.nav) OVER (
               PARTITION BY n.fund_key ORDER BY d.full_date
               ROWS BETWEEN UNBOUNDED PRECEDING AND UNBOUNDED FOLLOWING
           ) AS last_nav
    FROM fact_nav AS n
    JOIN dim_date AS d ON d.date_key = n.date_key
)
SELECT f.scheme_name, MIN(full_date) AS first_observation,
       MAX(full_date) AS last_observation, MAX(first_nav) AS first_nav,
       MAX(last_nav) AS last_nav,
       ROUND(100.0 * (MAX(last_nav) - MAX(first_nav)) / NULLIF(MAX(first_nav), 0), 2)
           AS observed_nav_change_pct
FROM ordered_nav AS o
JOIN dim_fund AS f ON f.fund_key = o.fund_key
GROUP BY f.fund_key
ORDER BY observed_nav_change_pct DESC;

-- 10. How do SIP, Lumpsum, and Redemption activity compare by amount and KYC status?
SELECT transaction_type, kyc_status, COUNT(*) AS transaction_count,
       SUM(amount_inr) AS total_amount_inr,
       AVG(amount_inr) AS average_amount_inr
FROM fact_transactions
GROUP BY transaction_type, kyc_status
ORDER BY transaction_type, kyc_status;
