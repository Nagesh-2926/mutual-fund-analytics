PRAGMA foreign_keys = ON;

CREATE TABLE dim_date (
    date_key INTEGER PRIMARY KEY,
    full_date TEXT NOT NULL UNIQUE,
    year INTEGER NOT NULL CHECK (year BETWEEN 1900 AND 2200),
    quarter INTEGER NOT NULL CHECK (quarter BETWEEN 1 AND 4),
    month INTEGER NOT NULL CHECK (month BETWEEN 1 AND 12),
    day INTEGER NOT NULL CHECK (day BETWEEN 1 AND 31),
    month_name TEXT NOT NULL,
    day_of_week INTEGER NOT NULL CHECK (day_of_week BETWEEN 0 AND 6),
    is_month_start INTEGER NOT NULL CHECK (is_month_start IN (0, 1)),
    is_month_end INTEGER NOT NULL CHECK (is_month_end IN (0, 1))
);

CREATE TABLE dim_fund_house (
    fund_house_key INTEGER PRIMARY KEY,
    fund_house TEXT NOT NULL UNIQUE
);

CREATE TABLE dim_fund (
    fund_key INTEGER PRIMARY KEY,
    amfi_code INTEGER NOT NULL UNIQUE CHECK (amfi_code > 0),
    fund_house TEXT NOT NULL,
    scheme_name TEXT NOT NULL,
    category TEXT NOT NULL,
    sub_category TEXT NOT NULL,
    plan TEXT NOT NULL,
    launch_date TEXT,
    benchmark TEXT NOT NULL,
    expense_ratio_pct REAL NOT NULL CHECK (expense_ratio_pct >= 0),
    exit_load_pct REAL NOT NULL CHECK (exit_load_pct >= 0),
    min_sip_amount REAL NOT NULL CHECK (min_sip_amount >= 0),
    min_lumpsum_amount REAL NOT NULL CHECK (min_lumpsum_amount >= 0),
    fund_manager TEXT NOT NULL,
    risk_category TEXT NOT NULL,
    sebi_category_code TEXT NOT NULL
);

CREATE TABLE fact_nav (
    nav_key INTEGER PRIMARY KEY,
    fund_key INTEGER NOT NULL REFERENCES dim_fund(fund_key),
    date_key INTEGER NOT NULL REFERENCES dim_date(date_key),
    nav REAL NOT NULL CHECK (nav > 0),
    UNIQUE (fund_key, date_key)
);

CREATE TABLE fact_transactions (
    transaction_key INTEGER PRIMARY KEY,
    transaction_date_key INTEGER NOT NULL REFERENCES dim_date(date_key),
    fund_key INTEGER NOT NULL REFERENCES dim_fund(fund_key),
    investor_id TEXT NOT NULL,
    transaction_type TEXT NOT NULL CHECK (transaction_type IN ('SIP', 'Lumpsum', 'Redemption')),
    amount_inr REAL NOT NULL CHECK (amount_inr > 0),
    state TEXT NOT NULL,
    city TEXT NOT NULL,
    city_tier TEXT NOT NULL,
    age_group TEXT NOT NULL,
    gender TEXT NOT NULL,
    annual_income_lakh REAL NOT NULL CHECK (annual_income_lakh >= 0),
    payment_mode TEXT NOT NULL,
    kyc_status TEXT NOT NULL CHECK (kyc_status IN ('Verified', 'Pending'))
);

CREATE TABLE fact_performance (
    performance_key INTEGER PRIMARY KEY,
    fund_key INTEGER NOT NULL UNIQUE REFERENCES dim_fund(fund_key),
    date_key INTEGER REFERENCES dim_date(date_key),
    return_1yr_pct REAL NOT NULL,
    return_3yr_pct REAL NOT NULL,
    return_5yr_pct REAL NOT NULL,
    benchmark_3yr_pct REAL NOT NULL,
    alpha REAL NOT NULL,
    beta REAL NOT NULL,
    sharpe_ratio REAL NOT NULL,
    sortino_ratio REAL NOT NULL,
    std_dev_ann_pct REAL NOT NULL CHECK (std_dev_ann_pct >= 0),
    max_drawdown_pct REAL NOT NULL,
    morningstar_rating INTEGER NOT NULL CHECK (morningstar_rating BETWEEN 1 AND 5)
);

CREATE TABLE fact_aum (
    aum_key INTEGER PRIMARY KEY,
    reporting_grain TEXT NOT NULL CHECK (reporting_grain IN ('fund_house', 'scheme_snapshot')),
    date_key INTEGER REFERENCES dim_date(date_key),
    fund_key INTEGER REFERENCES dim_fund(fund_key),
    fund_house_key INTEGER NOT NULL REFERENCES dim_fund_house(fund_house_key),
    aum_crore REAL NOT NULL CHECK (aum_crore > 0),
    aum_lakh_crore REAL CHECK (aum_lakh_crore IS NULL OR aum_lakh_crore > 0),
    num_schemes INTEGER CHECK (num_schemes IS NULL OR num_schemes > 0),
    CHECK (
        (reporting_grain = 'fund_house' AND date_key IS NOT NULL AND fund_key IS NULL AND num_schemes IS NOT NULL)
        OR
        (reporting_grain = 'scheme_snapshot' AND date_key IS NULL AND fund_key IS NOT NULL AND num_schemes IS NULL)
    )
);

CREATE UNIQUE INDEX uq_fact_aum_house_date
    ON fact_aum (fund_house_key, date_key)
    WHERE reporting_grain = 'fund_house';
CREATE UNIQUE INDEX uq_fact_aum_scheme_snapshot
    ON fact_aum (fund_key)
    WHERE reporting_grain = 'scheme_snapshot';

CREATE TABLE fact_sip_inflows (
    date_key INTEGER PRIMARY KEY REFERENCES dim_date(date_key),
    sip_inflow_crore REAL NOT NULL CHECK (sip_inflow_crore >= 0),
    active_sip_accounts_crore REAL NOT NULL CHECK (active_sip_accounts_crore >= 0),
    new_sip_accounts_lakh REAL NOT NULL CHECK (new_sip_accounts_lakh >= 0),
    sip_aum_lakh_crore REAL NOT NULL CHECK (sip_aum_lakh_crore >= 0),
    yoy_growth_pct REAL
);

CREATE TABLE fact_category_inflows (
    date_key INTEGER NOT NULL REFERENCES dim_date(date_key),
    category TEXT NOT NULL,
    net_inflow_crore REAL NOT NULL,
    PRIMARY KEY (date_key, category)
);

CREATE TABLE fact_industry_folios (
    date_key INTEGER PRIMARY KEY REFERENCES dim_date(date_key),
    total_folios_crore REAL NOT NULL CHECK (total_folios_crore >= 0),
    equity_folios_crore REAL NOT NULL CHECK (equity_folios_crore >= 0),
    debt_folios_crore REAL NOT NULL CHECK (debt_folios_crore >= 0),
    hybrid_folios_crore REAL NOT NULL CHECK (hybrid_folios_crore >= 0),
    others_folios_crore REAL NOT NULL CHECK (others_folios_crore >= 0)
);

CREATE TABLE fact_portfolio_holdings (
    fund_key INTEGER NOT NULL REFERENCES dim_fund(fund_key),
    date_key INTEGER NOT NULL REFERENCES dim_date(date_key),
    stock_symbol TEXT NOT NULL,
    stock_name TEXT NOT NULL,
    sector TEXT NOT NULL,
    weight_pct REAL NOT NULL CHECK (weight_pct BETWEEN 0 AND 100),
    market_value_cr REAL NOT NULL CHECK (market_value_cr > 0),
    current_price_inr REAL NOT NULL CHECK (current_price_inr > 0),
    PRIMARY KEY (fund_key, date_key, stock_symbol)
);

CREATE TABLE fact_benchmark_index (
    date_key INTEGER NOT NULL REFERENCES dim_date(date_key),
    index_name TEXT NOT NULL,
    close_value REAL NOT NULL CHECK (close_value > 0),
    PRIMARY KEY (date_key, index_name)
);

CREATE INDEX idx_fact_nav_date_fund ON fact_nav (date_key, fund_key);
CREATE INDEX idx_fact_transactions_date_type ON fact_transactions (transaction_date_key, transaction_type);
CREATE INDEX idx_fact_transactions_fund ON fact_transactions (fund_key);
CREATE INDEX idx_fact_transactions_state ON fact_transactions (state);
CREATE INDEX idx_fact_performance_fund ON fact_performance (fund_key);
CREATE INDEX idx_fact_aum_date_house ON fact_aum (date_key, fund_house_key);
CREATE INDEX idx_fact_holdings_date_fund ON fact_portfolio_holdings (date_key, fund_key);
CREATE INDEX idx_fact_benchmark_name_date ON fact_benchmark_index (index_name, date_key);
