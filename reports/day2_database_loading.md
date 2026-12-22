# Day 2 — SQLite Loading Report

The database was rebuilt from the processed CSV outputs in one transaction. Re-running the loader replaces the schema/data from those same clean inputs rather than appending duplicates.

## Source-to-table row reconciliation

| Source file | Raw rows | Cleaned rows | Rejected rows | Primary rows loaded | Grain |
| --- | --- | --- | --- | --- | --- |
| 01_fund_master.csv | 40 | 40 | 0 | 40 | one row per AMFI scheme code |
| 02_nav_history.csv | 46000 | 46000 | 0 | 46000 | one scheme/date NAV observation |
| 03_aum_by_fund_house.csv | 90 | 90 | 0 | 90 | one fund-house/date AUM observation |
| 04_monthly_sip_inflows.csv | 48 | 48 | 0 | 48 | one industry/month SIP summary |
| 05_category_inflows.csv | 144 | 144 | 0 | 144 | one category/month net-inflow observation |
| 06_industry_folio_count.csv | 21 | 21 | 0 | 21 | one industry/month folio summary |
| 07_scheme_performance.csv | 40 | 40 | 0 | 40 | one undated performance snapshot per scheme |
| 08_investor_transactions.csv | 32778 | 32778 | 0 | 32778 | one source transaction row; no source transaction ID |
| 09_portfolio_holdings.csv | 322 | 322 | 0 | 322 | one scheme/date/stock holding |
| 10_benchmark_indices.csv | 8050 | 8050 | 0 | 8050 | one index/date closing value |

The performance source additionally contributes its undated `aum_crore` snapshot to `fact_aum`; fund-house AUM contributes only its dated fund-house grain there. Those are reported separately below.

## Database tables

| Table | Rows |
| --- | --- |
| dim_date | 1340 |
| dim_fund | 40 |
| dim_fund_house | 10 |
| fact_aum | 130 |
| fact_benchmark_index | 8050 |
| fact_category_inflows | 144 |
| fact_industry_folios | 21 |
| fact_nav | 46000 |
| fact_performance | 40 |
| fact_portfolio_holdings | 322 |
| fact_sip_inflows | 48 |
| fact_transactions | 32778 |

- `fact_aum` total rows: 130; fund-house/date observations: 90; undated scheme snapshots: 40.
- Foreign-key check: **PASS (no violations)**.
- No transaction natural key is present in the source; `transaction_key` is a database surrogate key, and repeated transaction attributes are not deduplicated.
- The database contains investor-level fields. It is intentionally excluded from Git; use only in the local workspace unless publishing is approved.

## Analytical query execution

| Query | Status | Rows returned |
| --- | --- | --- |
| Query 1 | PASS | 5 |
| Query 2 | PASS | 2120 |
| Query 3 | PASS | 48 |
| Query 4 | PASS | 12 |
| Query 5 | PASS | 14 |
| Query 6 | PASS | 10 |
| Query 7 | PASS | 51 |
| Query 8 | PASS | 10 |
| Query 9 | PASS | 40 |
| Query 10 | PASS | 6 |
