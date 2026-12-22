# Mutual Fund Analytics — Data Dictionary

Generated from the actual raw/processed CSV headers and SQLite `PRAGMA` metadata. Source CSVs are not changed.

## Star schema

`dim_fund` describes scheme-level attributes and `dim_date` provides calendar attributes. Scheme/date facts join through integer surrogate keys. `dim_fund_house` supports the available fund-house AUM grain. Additional aggregate facts retain source datasets that have no scheme-level key.

Fact-table grains are documented below. `fact_performance` and the scheme-snapshot branch of `fact_aum` have no date because the source has none. Monthly `YYYY-MM` records use the first day of that month as a calendar key; this is a period label, not a fabricated daily observation.

## Source and cleaned datasets

### `01_fund_master.csv`

- **Source:** `data/raw/01_fund_master.csv`
- **Cleaned output:** `data/processed/01_fund_master.csv`
- **Rows:** raw 40; cleaned 40.
- **Grain/transform:** One descriptive row per AMFI scheme code. Expense and exit load values retain the source percentage-point representation.

| Column | Source type | Cleaned type | Meaning and rule |
| --- | --- | --- | --- |
| `amfi_code` | integer | integer | Supplied AMFI identifier for the specific scheme/plan/option; digits are not decoded into fund attributes. |
| `fund_house` | text | text | Name of the asset management company/fund house, as supplied by the source. |
| `scheme_name` | text | text | Source scheme display name. |
| `category` | text | text | Source investment category. |
| `sub_category` | text | text | Source scheme subcategory. |
| `plan` | text | text | Plan label (for example Direct or Regular) from the source. |
| `launch_date` | ISO date text (YYYY-MM-DD) | ISO date text (YYYY-MM-DD) | Scheme launch date, serialized as ISO YYYY-MM-DD in the cleaned file. |
| `benchmark` | text | text | Benchmark label supplied for the scheme. |
| `expense_ratio_pct` | real | real | Expense ratio in percentage points, not a decimal fraction. |
| `exit_load_pct` | real | real | Exit-load percentage value as supplied. |
| `min_sip_amount` | integer | integer | Minimum SIP contribution amount in source currency units. |
| `min_lumpsum_amount` | integer | integer | Minimum lump-sum investment amount in source currency units. |
| `fund_manager` | text | text | Named scheme manager supplied by the source. |
| `risk_category` | text | text | Source risk-category label. |
| `sebi_category_code` | text | text | Source SEBI category identifier. |

### `02_nav_history.csv`

- **Source:** `data/raw/02_nav_history.csv`
- **Cleaned output:** `data/processed/02_nav_history.csv`
- **Rows:** raw 46,000; cleaned 46,000.
- **Grain/transform:** One source NAV observation per scheme and date. Missing NAV values are forward-filled only within the same scheme and only on an existing row; no dates are generated.

| Column | Source type | Cleaned type | Meaning and rule |
| --- | --- | --- | --- |
| `amfi_code` | integer | integer | Supplied AMFI identifier for the specific scheme/plan/option; digits are not decoded into fund attributes. |
| `date` | ISO date text (YYYY-MM-DD) | ISO date text (YYYY-MM-DD) | Calendar date of the source observation; cleaned as ISO YYYY-MM-DD. |
| `nav` | real | real | Net Asset Value per fund unit; accepted fact values must be greater than zero. |

### `03_aum_by_fund_house.csv`

- **Source:** `data/raw/03_aum_by_fund_house.csv`
- **Cleaned output:** `data/processed/03_aum_by_fund_house.csv`
- **Rows:** raw 90; cleaned 90.
- **Grain/transform:** Quarterly AUM and scheme counts at fund-house/date grain; this source has no individual scheme identifier. Crore units are checked against lakh-crore units using 1 lakh crore = 100,000 crore.

| Column | Source type | Cleaned type | Meaning and rule |
| --- | --- | --- | --- |
| `date` | ISO date text (YYYY-MM-DD) | ISO date text (YYYY-MM-DD) | Calendar date of the source observation; cleaned as ISO YYYY-MM-DD. |
| `fund_house` | text | text | Name of the asset management company/fund house, as supplied by the source. |
| `aum_lakh_crore` | real | real | Assets under management expressed in lakh-crore units. |
| `aum_crore` | integer | integer | Assets under management expressed in crore units. |
| `num_schemes` | integer | integer | Number of schemes reported for a fund house. |

### `04_monthly_sip_inflows.csv`

- **Source:** `data/raw/04_monthly_sip_inflows.csv`
- **Cleaned output:** `data/processed/04_monthly_sip_inflows.csv`
- **Rows:** raw 48; cleaned 48.
- **Grain/transform:** Industry-wide monthly SIP measures. The initial year-over-year nulls are retained when no prior-year comparison exists.

| Column | Source type | Cleaned type | Meaning and rule |
| --- | --- | --- | --- |
| `month` | ISO date text (YYYY-MM-DD) | ISO date text (YYYY-MM-DD) | Reporting month, represented by its first day in ISO YYYY-MM-DD form. |
| `sip_inflow_crore` | integer | integer | Industry SIP inflow in crore currency units for the month. |
| `active_sip_accounts_crore` | real | real | Active SIP account count in crore units. |
| `new_sip_accounts_lakh` | real | real | New SIP account count in lakh units. |
| `sip_aum_lakh_crore` | real | real | SIP assets under management in lakh-crore units. |
| `yoy_growth_pct` | real | real | Source-reported year-over-year percentage growth; missing values are preserved. |

### `05_category_inflows.csv`

- **Source:** `data/raw/05_category_inflows.csv`
- **Cleaned output:** `data/processed/05_category_inflows.csv`
- **Rows:** raw 144; cleaned 144.
- **Grain/transform:** Monthly category net inflows. Signed values are allowed because inflows may be net redemptions.

| Column | Source type | Cleaned type | Meaning and rule |
| --- | --- | --- | --- |
| `month` | ISO date text (YYYY-MM-DD) | ISO date text (YYYY-MM-DD) | Reporting month, represented by its first day in ISO YYYY-MM-DD form. |
| `category` | text | text | Source investment category. |
| `net_inflow_crore` | real | real | Net category inflow in crore currency units; negative values remain valid. |

### `06_industry_folio_count.csv`

- **Source:** `data/raw/06_industry_folio_count.csv`
- **Cleaned output:** `data/processed/06_industry_folio_count.csv`
- **Rows:** raw 21; cleaned 21.
- **Grain/transform:** Monthly industry-level folio counts; these are account/folio counts, not unique-person counts.

| Column | Source type | Cleaned type | Meaning and rule |
| --- | --- | --- | --- |
| `month` | ISO date text (YYYY-MM-DD) | ISO date text (YYYY-MM-DD) | Reporting month, represented by its first day in ISO YYYY-MM-DD form. |
| `total_folios_crore` | real | real | Total industry folios in crore units. |
| `equity_folios_crore` | real | real | Equity folios in crore units. |
| `debt_folios_crore` | real | real | Debt folios in crore units. |
| `hybrid_folios_crore` | real | real | Hybrid folios in crore units. |
| `others_folios_crore` | real | real | Other-category folios in crore units. |

### `07_scheme_performance.csv`

- **Source:** `data/raw/07_scheme_performance.csv`
- **Cleaned output:** `data/processed/07_scheme_performance.csv`
- **Rows:** raw 40; cleaned 40.
- **Grain/transform:** One undated scheme performance snapshot. Expense ratio is stored in percentage points; no as-of date is present in the source.

| Column | Source type | Cleaned type | Meaning and rule |
| --- | --- | --- | --- |
| `amfi_code` | integer | integer | Supplied AMFI identifier for the specific scheme/plan/option; digits are not decoded into fund attributes. |
| `scheme_name` | text | text | Source scheme display name. |
| `fund_house` | text | text | Name of the asset management company/fund house, as supplied by the source. |
| `category` | text | text | Source investment category. |
| `plan` | text | text | Plan label (for example Direct or Regular) from the source. |
| `return_1yr_pct` | real | real | One-year scheme return in percentage points. |
| `return_3yr_pct` | real | real | Three-year scheme return in percentage points. |
| `return_5yr_pct` | real | real | Five-year scheme return in percentage points. |
| `benchmark_3yr_pct` | real | real | Three-year benchmark return in percentage points. |
| `alpha` | real | real | Source alpha statistic; unit/annualization follows the source. |
| `beta` | real | real | Source beta statistic. |
| `sharpe_ratio` | real | real | Source Sharpe ratio. |
| `sortino_ratio` | real | real | Source Sortino ratio. |
| `std_dev_ann_pct` | real | real | Annualized standard deviation in percentage points. |
| `max_drawdown_pct` | real | real | Maximum drawdown in percentage points; negative values are expected. |
| `aum_crore` | integer | integer | Assets under management expressed in crore units. |
| `expense_ratio_pct` | real | real | Expense ratio in percentage points, not a decimal fraction. |
| `morningstar_rating` | integer | integer | Source Morningstar rating on its 1-5 scale. |
| `risk_grade` | text | text | Source-provided risk grade. |

### `08_investor_transactions.csv`

- **Source:** `data/raw/08_investor_transactions.csv`
- **Cleaned output:** `data/processed/08_investor_transactions.csv`
- **Rows:** raw 32,778; cleaned 32,778.
- **Grain/transform:** Investor-level transaction records. Treat as sensitive. KYC values observed and accepted: Verified, Pending.

| Column | Source type | Cleaned type | Meaning and rule |
| --- | --- | --- | --- |
| `investor_id` | text | text | Investor-level identifier. Sensitive field; excluded from Git with processed data and database. |
| `transaction_date` | ISO date text (YYYY-MM-DD) | ISO date text (YYYY-MM-DD) | Transaction calendar date, cleaned as ISO YYYY-MM-DD. |
| `amfi_code` | integer | integer | Supplied AMFI identifier for the specific scheme/plan/option; digits are not decoded into fund attributes. |
| `transaction_type` | text | text | Normalized to SIP, Lumpsum, or Redemption. |
| `amount_inr` | integer | integer | Transaction amount in Indian rupees; must be greater than zero. |
| `state` | text | text | Investor transaction state label. |
| `city` | text | text | Investor transaction city label. |
| `city_tier` | text | text | Source city classification (observed values include B30 and T30). |
| `age_group` | text | text | Source investor age-band label. |
| `gender` | text | text | Source demographic label; retained as supplied. |
| `annual_income_lakh` | real | real | Source annual income in lakh currency units. |
| `payment_mode` | text | text | Source transaction payment method. |
| `kyc_status` | text | text | Know Your Customer status; accepted observed values are Verified and Pending. |

### `09_portfolio_holdings.csv`

- **Source:** `data/raw/09_portfolio_holdings.csv`
- **Cleaned output:** `data/processed/09_portfolio_holdings.csv`
- **Rows:** raw 322; cleaned 322.
- **Grain/transform:** One stock holding per scheme and portfolio date. Coverage is partial in the source.

| Column | Source type | Cleaned type | Meaning and rule |
| --- | --- | --- | --- |
| `amfi_code` | integer | integer | Supplied AMFI identifier for the specific scheme/plan/option; digits are not decoded into fund attributes. |
| `stock_symbol` | text | text | Source stock/ticker symbol held by the scheme. |
| `stock_name` | text | text | Source company/stock display name. |
| `sector` | text | text | Source sector label for the holding. |
| `weight_pct` | real | real | Holding weight as a percentage of the portfolio; must be between 0 and 100. |
| `market_value_cr` | real | real | Holding market value in crore currency units. |
| `current_price_inr` | real | real | Source current stock price in Indian rupees. |
| `portfolio_date` | ISO date text (YYYY-MM-DD) | ISO date text (YYYY-MM-DD) | As-of date for holdings, serialized as ISO YYYY-MM-DD. |

### `10_benchmark_indices.csv`

- **Source:** `data/raw/10_benchmark_indices.csv`
- **Cleaned output:** `data/processed/10_benchmark_indices.csv`
- **Rows:** raw 8,050; cleaned 8,050.
- **Grain/transform:** Daily index closing values by index and date.

| Column | Source type | Cleaned type | Meaning and rule |
| --- | --- | --- | --- |
| `date` | ISO date text (YYYY-MM-DD) | ISO date text (YYYY-MM-DD) | Calendar date of the source observation; cleaned as ISO YYYY-MM-DD. |
| `index_name` | text | text | Name of the benchmark/index series. |
| `close_value` | real | real | Index closing level for the date. |

### Rejected-row files

Each cleaned source has a companion `data/processed/rejected/<source filename>` file. It retains the rejected row fields plus `_reject_reason` (text), which lists the validation or duplicate-key reason. Empty reject files contain headers only. Raw originals remain unchanged.

## SQLite tables

### `dim_date`

- **Grain/role:** Calendar dimension with observed source dates and month anchors only.

| Column | SQLite type | Nullable | Key/reference | Meaning and rule |
| --- | --- | --- | --- | --- |
| `date_key` | INTEGER | No | Primary key | Dim date date key. |
| `full_date` | TEXT | No |  | Dim date full date. |
| `year` | INTEGER | No |  | Dim date year. |
| `quarter` | INTEGER | No |  | Dim date quarter. |
| `month` | INTEGER | No |  | Reporting month, represented by its first day in ISO YYYY-MM-DD form. |
| `day` | INTEGER | No |  | Dim date day. |
| `month_name` | TEXT | No |  | Dim date month name. |
| `day_of_week` | INTEGER | No |  | Dim date day of week. |
| `is_month_start` | INTEGER | No |  | Dim date is month start. |
| `is_month_end` | INTEGER | No |  | Dim date is month end. |

### `dim_fund`

- **Grain/role:** One supplied master record per scheme code.

| Column | SQLite type | Nullable | Key/reference | Meaning and rule |
| --- | --- | --- | --- | --- |
| `fund_key` | INTEGER | No | Primary key | Dim fund fund key. |
| `amfi_code` | INTEGER | No |  | Supplied AMFI identifier for the specific scheme/plan/option; digits are not decoded into fund attributes. |
| `fund_house` | TEXT | No |  | Name of the asset management company/fund house, as supplied by the source. |
| `scheme_name` | TEXT | No |  | Source scheme display name. |
| `category` | TEXT | No |  | Source investment category. |
| `sub_category` | TEXT | No |  | Source scheme subcategory. |
| `plan` | TEXT | No |  | Plan label (for example Direct or Regular) from the source. |
| `launch_date` | TEXT | Yes |  | Scheme launch date, serialized as ISO YYYY-MM-DD in the cleaned file. |
| `benchmark` | TEXT | No |  | Benchmark label supplied for the scheme. |
| `expense_ratio_pct` | REAL | No |  | Expense ratio in percentage points, not a decimal fraction. |
| `exit_load_pct` | REAL | No |  | Exit-load percentage value as supplied. |
| `min_sip_amount` | REAL | No |  | Minimum SIP contribution amount in source currency units. |
| `min_lumpsum_amount` | REAL | No |  | Minimum lump-sum investment amount in source currency units. |
| `fund_manager` | TEXT | No |  | Named scheme manager supplied by the source. |
| `risk_category` | TEXT | No |  | Source risk-category label. |
| `sebi_category_code` | TEXT | No |  | Source SEBI category identifier. |

### `dim_fund_house`

- **Grain/role:** Distinct fund-house names from the master and fund-house AUM sources.

| Column | SQLite type | Nullable | Key/reference | Meaning and rule |
| --- | --- | --- | --- | --- |
| `fund_house_key` | INTEGER | No | Primary key | Dim fund house fund house key. |
| `fund_house` | TEXT | No |  | Name of the asset management company/fund house, as supplied by the source. |

### `fact_aum`

- **Grain/role:** Two explicit grains: one row per fund house/date, or one undated scheme AUM snapshot per scheme.

| Column | SQLite type | Nullable | Key/reference | Meaning and rule |
| --- | --- | --- | --- | --- |
| `aum_key` | INTEGER | No | Primary key | Fact aum aum key. |
| `reporting_grain` | TEXT | No |  | Fact aum reporting grain. |
| `date_key` | INTEGER | Yes | `dim_date.date_key` | Fact aum date key. |
| `fund_key` | INTEGER | Yes | `dim_fund.fund_key` | Fact aum fund key. |
| `fund_house_key` | INTEGER | No | `dim_fund_house.fund_house_key` | Fact aum fund house key. |
| `aum_crore` | REAL | No |  | Assets under management expressed in crore units. |
| `aum_lakh_crore` | REAL | Yes |  | Assets under management expressed in lakh-crore units. |
| `num_schemes` | INTEGER | Yes |  | Number of schemes reported for a fund house. |

### `fact_benchmark_index`

- **Grain/role:** One index closing value per index/date.

| Column | SQLite type | Nullable | Key/reference | Meaning and rule |
| --- | --- | --- | --- | --- |
| `date_key` | INTEGER | No | Primary key | Fact benchmark index date key. |
| `index_name` | TEXT | No | Primary key | Name of the benchmark/index series. |
| `close_value` | REAL | No |  | Index closing level for the date. |

### `fact_category_inflows`

- **Grain/role:** One category net-inflow observation per month/category.

| Column | SQLite type | Nullable | Key/reference | Meaning and rule |
| --- | --- | --- | --- | --- |
| `date_key` | INTEGER | No | Primary key | Fact category inflows date key. |
| `category` | TEXT | No | Primary key | Source investment category. |
| `net_inflow_crore` | REAL | No |  | Net category inflow in crore currency units; negative values remain valid. |

### `fact_industry_folios`

- **Grain/role:** One industry-wide folio summary per month.

| Column | SQLite type | Nullable | Key/reference | Meaning and rule |
| --- | --- | --- | --- | --- |
| `date_key` | INTEGER | No | Primary key | Fact industry folios date key. |
| `total_folios_crore` | REAL | No |  | Total industry folios in crore units. |
| `equity_folios_crore` | REAL | No |  | Equity folios in crore units. |
| `debt_folios_crore` | REAL | No |  | Debt folios in crore units. |
| `hybrid_folios_crore` | REAL | No |  | Hybrid folios in crore units. |
| `others_folios_crore` | REAL | No |  | Other-category folios in crore units. |

### `fact_nav`

- **Grain/role:** One row per scheme and observed NAV date.

| Column | SQLite type | Nullable | Key/reference | Meaning and rule |
| --- | --- | --- | --- | --- |
| `nav_key` | INTEGER | No | Primary key | Fact nav nav key. |
| `fund_key` | INTEGER | No | `dim_fund.fund_key` | Fact nav fund key. |
| `date_key` | INTEGER | No | `dim_date.date_key` | Fact nav date key. |
| `nav` | REAL | No |  | Net Asset Value per fund unit; accepted fact values must be greater than zero. |

### `fact_performance`

- **Grain/role:** One row per scheme for the available undated performance snapshot.

| Column | SQLite type | Nullable | Key/reference | Meaning and rule |
| --- | --- | --- | --- | --- |
| `performance_key` | INTEGER | No | Primary key | Fact performance performance key. |
| `fund_key` | INTEGER | No | `dim_fund.fund_key` | Fact performance fund key. |
| `date_key` | INTEGER | Yes | `dim_date.date_key` | Fact performance date key. |
| `return_1yr_pct` | REAL | No |  | One-year scheme return in percentage points. |
| `return_3yr_pct` | REAL | No |  | Three-year scheme return in percentage points. |
| `return_5yr_pct` | REAL | No |  | Five-year scheme return in percentage points. |
| `benchmark_3yr_pct` | REAL | No |  | Three-year benchmark return in percentage points. |
| `alpha` | REAL | No |  | Source alpha statistic; unit/annualization follows the source. |
| `beta` | REAL | No |  | Source beta statistic. |
| `sharpe_ratio` | REAL | No |  | Source Sharpe ratio. |
| `sortino_ratio` | REAL | No |  | Source Sortino ratio. |
| `std_dev_ann_pct` | REAL | No |  | Annualized standard deviation in percentage points. |
| `max_drawdown_pct` | REAL | No |  | Maximum drawdown in percentage points; negative values are expected. |
| `morningstar_rating` | INTEGER | No |  | Source Morningstar rating on its 1-5 scale. |

### `fact_portfolio_holdings`

- **Grain/role:** One stock holding per scheme/portfolio date/stock symbol.

| Column | SQLite type | Nullable | Key/reference | Meaning and rule |
| --- | --- | --- | --- | --- |
| `fund_key` | INTEGER | No | Primary key | Fact portfolio holdings fund key. |
| `date_key` | INTEGER | No | Primary key | Fact portfolio holdings date key. |
| `stock_symbol` | TEXT | No | Primary key | Source stock/ticker symbol held by the scheme. |
| `stock_name` | TEXT | No |  | Source company/stock display name. |
| `sector` | TEXT | No |  | Source sector label for the holding. |
| `weight_pct` | REAL | No |  | Holding weight as a percentage of the portfolio; must be between 0 and 100. |
| `market_value_cr` | REAL | No |  | Holding market value in crore currency units. |
| `current_price_inr` | REAL | No |  | Source current stock price in Indian rupees. |

### `fact_sip_inflows`

- **Grain/role:** One industry-wide SIP summary per month.

| Column | SQLite type | Nullable | Key/reference | Meaning and rule |
| --- | --- | --- | --- | --- |
| `date_key` | INTEGER | No | Primary key | Fact sip inflows date key. |
| `sip_inflow_crore` | REAL | No |  | Industry SIP inflow in crore currency units for the month. |
| `active_sip_accounts_crore` | REAL | No |  | Active SIP account count in crore units. |
| `new_sip_accounts_lakh` | REAL | No |  | New SIP account count in lakh units. |
| `sip_aum_lakh_crore` | REAL | No |  | SIP assets under management in lakh-crore units. |
| `yoy_growth_pct` | REAL | Yes |  | Source-reported year-over-year percentage growth; missing values are preserved. |

### `fact_transactions`

- **Grain/role:** One row per source transaction; there is no natural transaction key in the source.

| Column | SQLite type | Nullable | Key/reference | Meaning and rule |
| --- | --- | --- | --- | --- |
| `transaction_key` | INTEGER | No | Primary key | Fact transactions transaction key. |
| `transaction_date_key` | INTEGER | No | `dim_date.date_key` | Fact transactions transaction date key. |
| `fund_key` | INTEGER | No | `dim_fund.fund_key` | Fact transactions fund key. |
| `investor_id` | TEXT | No |  | Investor-level identifier. Sensitive field; excluded from Git with processed data and database. |
| `transaction_type` | TEXT | No |  | Normalized to SIP, Lumpsum, or Redemption. |
| `amount_inr` | REAL | No |  | Transaction amount in Indian rupees; must be greater than zero. |
| `state` | TEXT | No |  | Investor transaction state label. |
| `city` | TEXT | No |  | Investor transaction city label. |
| `city_tier` | TEXT | No |  | Source city classification (observed values include B30 and T30). |
| `age_group` | TEXT | No |  | Source investor age-band label. |
| `gender` | TEXT | No |  | Source demographic label; retained as supplied. |
| `annual_income_lakh` | REAL | No |  | Source annual income in lakh currency units. |
| `payment_mode` | TEXT | No |  | Source transaction payment method. |
| `kyc_status` | TEXT | No |  | Know Your Customer status; accepted observed values are Verified and Pending. |

## Relationships and business assumptions

- `dim_fund.amfi_code` is unique. Scheme codes identify scheme/plan/option records; their digits do not encode descriptive fund attributes.
- `fact_nav`, `fact_transactions`, `fact_performance`, and scheme-snapshot `fact_aum` reference `dim_fund`.
- Date-bearing facts reference `dim_date`; `fact_performance.date_key` and scheme-snapshot `fact_aum.date_key` are nullable because no source date is available.
- Fund-house AUM uses `(fund_house_key, date_key)` as its unique business key; scheme AUM snapshots use one row per `fund_key`.
- `fact_transactions.transaction_key` is a generated database surrogate key. No source transaction ID exists, so repeated field combinations are not presumed duplicates.
- KYC source values accepted: `Verified`, `Pending`. Transaction values are normalized to `SIP`, `Lumpsum`, `Redemption`.
- Expense ratios use percentage points. For `scheme_performance`, accepted values are 0.1 through 2.5 inclusive; observed range is 0.55 through 1.64.
- `data/processed/` and `bluestock_mf.db` are ignored by Git because the transaction dataset and database contain investor-level data.
