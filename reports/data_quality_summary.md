# Day 1 — Data Quality Summary


## Dataset inventory

| Dataset file | Rows | Columns | Missing cells | Duplicate rows |
| --- | --- | --- | --- | --- |
| 01_fund_master.csv | 40 | 15 | 0 | 0 |
| 02_nav_history.csv | 46000 | 3 | 0 | 0 |
| 03_aum_by_fund_house.csv | 90 | 5 | 0 | 0 |
| 04_monthly_sip_inflows.csv | 48 | 6 | 12 | 0 |
| 05_category_inflows.csv | 144 | 3 | 0 | 0 |
| 06_industry_folio_count.csv | 21 | 6 | 0 | 0 |
| 07_scheme_performance.csv | 40 | 19 | 0 | 0 |
| 08_investor_transactions.csv | 32778 | 13 | 0 | 0 |
| 09_portfolio_holdings.csv | 322 | 8 | 0 | 0 |
| 10_benchmark_indices.csv | 8050 | 3 | 0 | 0 |

## Missing values

- **monthly_sip_inflows:** `yoy_growth_pct`: 12

## Duplicate key checks

- Duplicate full rows in each file are listed above.
- Duplicate `(amfi_code, date)` rows in `nav_history`: **0**.

## Scheme-code coverage across supplied tables

| Table | Unique codes | Master codes absent here | Codes absent from master |
| --- | --- | --- | --- |
| nav_history | 40 | 0 | 0 |
| scheme_performance | 40 | 0 | 0 |
| investor_transactions | 40 | 0 | 0 |
| portfolio_holdings | 34 | 6 | 0 |

- `fund_master` codes missing from `nav_history`: **0** (none).
- `nav_history` codes absent from `fund_master`: **0** (none).
- This checks internal CSV referential consistency only; live scheme identity is in `reports/scheme_code_validation.md`.

## Fund-master classifications

- **fund_house (10):** `Aditya Birla Sun Life MF`, `Axis Mutual Fund`, `DSP Mutual Fund`, `HDFC Mutual Fund`, `ICICI Prudential MF`, `Kotak Mahindra MF`, `Mirae Asset MF`, `Nippon India MF`, `SBI Mutual Fund`, `UTI Mutual Fund`
- **category (2):** `Debt`, `Equity`
- **sub_category (12):** `ELSS`, `Flexi Cap`, `Gilt`, `Index`, `Index/ETF`, `Large & Mid Cap`, `Large Cap`, `Liquid`, `Mid Cap`, `Short Duration`, `Small Cap`, `Value`
- **risk_category (5):** `High`, `Low`, `Moderate`, `Moderately High`, `Very High`

## Date coverage and parsing

| Dataset | Column | Earliest parsed date | Latest parsed date | Unparseable non-empty values |
| --- | --- | --- | --- | --- |
| fund_master | launch_date | 1996-09-11 | 2015-12-28 | 0 |
| nav_history | date | 2022-01-03 | 2026-05-29 | 0 |
| aum_by_fund_house | date | 2022-03-31 | 2025-12-31 | 0 |
| monthly_sip_inflows | month | 2022-01-01 | 2025-12-01 | 0 |
| category_inflows | month | 2024-04-01 | 2025-03-01 | 0 |
| industry_folio_count | month | 2022-01-01 | 2025-12-01 | 0 |
| investor_transactions | transaction_date | 2024-01-01 | 2025-05-30 | 0 |
| portfolio_holdings | portfolio_date | 2025-12-31 | 2025-12-31 | 0 |
| benchmark_indices | date | 2022-01-03 | 2026-05-29 | 0 |

Dates were parsed into temporary Pandas values only. Original string columns were not changed.

## Numeric checks

No unparseable, non-finite, or unexpected negative numeric values found.

## Interpretation notes

- The 12 missing `monthly_sip_inflows.yoy_growth_pct` values occur at the start of the series; year-over-year growth may be unavailable before a prior-year comparison exists.
- Zero values are not automatically treated as missing or invalid. Signed values in returns, alpha, drawdown, and net inflows can be valid.
- Portfolio holdings cover 34 of 40 master codes; 6 have no holdings rows. This is a coverage gap, not proof that the scheme code is invalid.
- The investor transaction preview redacts every row value while retaining column names. The original CSV is unchanged and excluded from Git.
