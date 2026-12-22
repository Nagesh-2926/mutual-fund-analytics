"""Generate a data dictionary from the actual source, clean, and SQLite schemas."""

from __future__ import annotations

import sqlite3
from pathlib import Path

import pandas as pd


ROOT = Path(__file__).resolve().parent
RAW_DIR = ROOT / "data" / "raw"
PROCESSED_DIR = ROOT / "data" / "processed"
DATABASE_PATH = ROOT / "bluestock_mf.db"
OUTPUT_PATH = ROOT / "data_dictionary.md"

DATASETS = {
    "fund_master": "01_fund_master.csv",
    "nav_history": "02_nav_history.csv",
    "aum_by_fund_house": "03_aum_by_fund_house.csv",
    "monthly_sip_inflows": "04_monthly_sip_inflows.csv",
    "category_inflows": "05_category_inflows.csv",
    "industry_folio_count": "06_industry_folio_count.csv",
    "scheme_performance": "07_scheme_performance.csv",
    "investor_transactions": "08_investor_transactions.csv",
    "portfolio_holdings": "09_portfolio_holdings.csv",
    "benchmark_indices": "10_benchmark_indices.csv",
}

DATE_COLUMNS = {
    "fund_master": {"launch_date"},
    "nav_history": {"date"},
    "aum_by_fund_house": {"date"},
    "monthly_sip_inflows": {"month"},
    "category_inflows": {"month"},
    "industry_folio_count": {"month"},
    "investor_transactions": {"transaction_date"},
    "portfolio_holdings": {"portfolio_date"},
    "benchmark_indices": {"date"},
}

DATASET_NOTES = {
    "fund_master": "One descriptive row per AMFI scheme code. Expense and exit load values retain the source percentage-point representation.",
    "nav_history": "One source NAV observation per scheme and date. Missing NAV values are forward-filled only within the same scheme and only on an existing row; no dates are generated.",
    "aum_by_fund_house": "Quarterly AUM and scheme counts at fund-house/date grain; this source has no individual scheme identifier. Crore units are checked against lakh-crore units using 1 lakh crore = 100,000 crore.",
    "monthly_sip_inflows": "Industry-wide monthly SIP measures. The initial year-over-year nulls are retained when no prior-year comparison exists.",
    "category_inflows": "Monthly category net inflows. Signed values are allowed because inflows may be net redemptions.",
    "industry_folio_count": "Monthly industry-level folio counts; these are account/folio counts, not unique-person counts.",
    "scheme_performance": "One undated scheme performance snapshot. Expense ratio is stored in percentage points; no as-of date is present in the source.",
    "investor_transactions": "Investor-level transaction records. Treat as sensitive. KYC values observed and accepted: Verified, Pending.",
    "portfolio_holdings": "One stock holding per scheme and portfolio date. Coverage is partial in the source.",
    "benchmark_indices": "Daily index closing values by index and date.",
}

COLUMN_DESCRIPTIONS = {
    "amfi_code": "Supplied AMFI identifier for the specific scheme/plan/option; digits are not decoded into fund attributes.",
    "fund_house": "Name of the asset management company/fund house, as supplied by the source.",
    "scheme_name": "Source scheme display name.",
    "category": "Source investment category.",
    "sub_category": "Source scheme subcategory.",
    "plan": "Plan label (for example Direct or Regular) from the source.",
    "launch_date": "Scheme launch date, serialized as ISO YYYY-MM-DD in the cleaned file.",
    "benchmark": "Benchmark label supplied for the scheme.",
    "expense_ratio_pct": "Expense ratio in percentage points, not a decimal fraction.",
    "exit_load_pct": "Exit-load percentage value as supplied.",
    "min_sip_amount": "Minimum SIP contribution amount in source currency units.",
    "min_lumpsum_amount": "Minimum lump-sum investment amount in source currency units.",
    "fund_manager": "Named scheme manager supplied by the source.",
    "risk_category": "Source risk-category label.",
    "sebi_category_code": "Source SEBI category identifier.",
    "date": "Calendar date of the source observation; cleaned as ISO YYYY-MM-DD.",
    "nav": "Net Asset Value per fund unit; accepted fact values must be greater than zero.",
    "aum_lakh_crore": "Assets under management expressed in lakh-crore units.",
    "aum_crore": "Assets under management expressed in crore units.",
    "num_schemes": "Number of schemes reported for a fund house.",
    "month": "Reporting month, represented by its first day in ISO YYYY-MM-DD form.",
    "sip_inflow_crore": "Industry SIP inflow in crore currency units for the month.",
    "active_sip_accounts_crore": "Active SIP account count in crore units.",
    "new_sip_accounts_lakh": "New SIP account count in lakh units.",
    "sip_aum_lakh_crore": "SIP assets under management in lakh-crore units.",
    "yoy_growth_pct": "Source-reported year-over-year percentage growth; missing values are preserved.",
    "net_inflow_crore": "Net category inflow in crore currency units; negative values remain valid.",
    "total_folios_crore": "Total industry folios in crore units.",
    "equity_folios_crore": "Equity folios in crore units.",
    "debt_folios_crore": "Debt folios in crore units.",
    "hybrid_folios_crore": "Hybrid folios in crore units.",
    "others_folios_crore": "Other-category folios in crore units.",
    "return_1yr_pct": "One-year scheme return in percentage points.",
    "return_3yr_pct": "Three-year scheme return in percentage points.",
    "return_5yr_pct": "Five-year scheme return in percentage points.",
    "benchmark_3yr_pct": "Three-year benchmark return in percentage points.",
    "alpha": "Source alpha statistic; unit/annualization follows the source.",
    "beta": "Source beta statistic.",
    "sharpe_ratio": "Source Sharpe ratio.",
    "sortino_ratio": "Source Sortino ratio.",
    "std_dev_ann_pct": "Annualized standard deviation in percentage points.",
    "max_drawdown_pct": "Maximum drawdown in percentage points; negative values are expected.",
    "morningstar_rating": "Source Morningstar rating on its 1-5 scale.",
    "investor_id": "Investor-level identifier. Sensitive field; excluded from Git with processed data and database.",
    "transaction_date": "Transaction calendar date, cleaned as ISO YYYY-MM-DD.",
    "transaction_type": "Normalized to SIP, Lumpsum, or Redemption.",
    "amount_inr": "Transaction amount in Indian rupees; must be greater than zero.",
    "state": "Investor transaction state label.",
    "city": "Investor transaction city label.",
    "city_tier": "Source city classification (observed values include B30 and T30).",
    "age_group": "Source investor age-band label.",
    "gender": "Source demographic label; retained as supplied.",
    "annual_income_lakh": "Source annual income in lakh currency units.",
    "payment_mode": "Source transaction payment method.",
    "kyc_status": "Know Your Customer status; accepted observed values are Verified and Pending.",
    "stock_symbol": "Source stock/ticker symbol held by the scheme.",
    "stock_name": "Source company/stock display name.",
    "sector": "Source sector label for the holding.",
    "weight_pct": "Holding weight as a percentage of the portfolio; must be between 0 and 100.",
    "market_value_cr": "Holding market value in crore currency units.",
    "current_price_inr": "Source current stock price in Indian rupees.",
    "portfolio_date": "As-of date for holdings, serialized as ISO YYYY-MM-DD.",
    "index_name": "Name of the benchmark/index series.",
    "close_value": "Index closing level for the date.",
}

FACT_GRAINS = {
    "fact_nav": "One row per scheme and observed NAV date.",
    "fact_transactions": "One row per source transaction; there is no natural transaction key in the source.",
    "fact_performance": "One row per scheme for the available undated performance snapshot.",
    "fact_aum": "Two explicit grains: one row per fund house/date, or one undated scheme AUM snapshot per scheme.",
    "fact_sip_inflows": "One industry-wide SIP summary per month.",
    "fact_category_inflows": "One category net-inflow observation per month/category.",
    "fact_industry_folios": "One industry-wide folio summary per month.",
    "fact_portfolio_holdings": "One stock holding per scheme/portfolio date/stock symbol.",
    "fact_benchmark_index": "One index closing value per index/date.",
}

TABLE_NOTES = {
    "dim_date": "Calendar dimension with observed source dates and month anchors only.",
    "dim_fund_house": "Distinct fund-house names from the master and fund-house AUM sources.",
    "dim_fund": "One supplied master record per scheme code.",
}


def _escape(value: object) -> str:
    return str(value).replace("|", "\\|").replace("\n", " ")


def _type_name(dtype: object, column: str, dataset: str) -> str:
    if column in DATE_COLUMNS.get(dataset, set()):
        return "ISO date text (YYYY-MM-DD)"
    if pd.api.types.is_integer_dtype(dtype):
        return "integer"
    if pd.api.types.is_float_dtype(dtype):
        return "real"
    if pd.api.types.is_bool_dtype(dtype):
        return "boolean"
    return "text"


def _dataset_section(
    name: str,
    filename: str,
    raw_dir: Path,
    processed_dir: Path,
) -> list[str]:
    raw_path = raw_dir / filename
    clean_path = processed_dir / filename
    if not raw_path.is_file() or not clean_path.is_file():
        raise FileNotFoundError(f"Dictionary inputs missing for {filename}; run data_cleaning.py first.")
    raw = pd.read_csv(raw_path, low_memory=False)
    clean = pd.read_csv(clean_path, low_memory=False)
    lines = [
        f"### `{filename}`",
        "",
        f"- **Source:** `data/raw/{filename}`",
        f"- **Cleaned output:** `data/processed/{filename}`",
        f"- **Rows:** raw {len(raw):,}; cleaned {len(clean):,}.",
        f"- **Grain/transform:** {DATASET_NOTES[name]}",
        "",
        "| Column | Source type | Cleaned type | Meaning and rule |",
        "| --- | --- | --- | --- |",
    ]
    for column in raw.columns:
        description = COLUMN_DESCRIPTIONS.get(column, f"Source-provided {column.replace('_', ' ')}.")
        lines.append(
            f"| `{_escape(column)}` | {_type_name(raw[column].dtype, column, name)} "
            f"| {_type_name(clean[column].dtype, column, name)} | {_escape(description)} |"
        )
    return lines + [""]


def _database_section(database_path: Path) -> list[str]:
    if not database_path.is_file():
        raise FileNotFoundError(f"Database {database_path} does not exist; run database_loader.py first.")
    connection = sqlite3.connect(database_path)
    lines: list[str] = []
    try:
        table_names = [
            row[0] for row in connection.execute(
                "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%' ORDER BY name"
            )
        ]
        for table in table_names:
            columns = connection.execute(f"PRAGMA table_info({table})").fetchall()
            foreign_keys = connection.execute(f"PRAGMA foreign_key_list({table})").fetchall()
            fk_by_column = {row[3]: f"`{row[2]}.{row[4]}`" for row in foreign_keys}
            note = FACT_GRAINS.get(table, TABLE_NOTES.get(table, ""))
            if note:
                lines.extend([f"### `{table}`", "", f"- **Grain/role:** {note}", ""])
            lines.extend([
                "| Column | SQLite type | Nullable | Key/reference | Meaning and rule |",
                "| --- | --- | --- | --- | --- |",
            ])
            for _cid, column, sql_type, not_null, _default, primary_key in columns:
                nullable = "No" if not_null or primary_key else "Yes"
                key = "Primary key" if primary_key else fk_by_column.get(column, "")
                description = COLUMN_DESCRIPTIONS.get(
                    column,
                    f"{table.replace('_', ' ').capitalize()} {column.replace('_', ' ')}.",
                )
                lines.append(
                    f"| `{column}` | {sql_type or 'dynamic'} | {nullable} | {key} | {_escape(description)} |"
                )
            lines.append("")
    finally:
        connection.close()
    return lines


def build_dictionary(
    raw_dir: Path = RAW_DIR,
    processed_dir: Path = PROCESSED_DIR,
    database_path: Path = DATABASE_PATH,
) -> str:
    lines = [
        "# Mutual Fund Analytics — Data Dictionary",
        "",
        "Generated from the actual raw/processed CSV headers and SQLite `PRAGMA` metadata. Source CSVs are not changed.",
        "",
        "## Star schema",
        "",
        "`dim_fund` describes scheme-level attributes and `dim_date` provides calendar attributes. Scheme/date facts join through integer surrogate keys. `dim_fund_house` supports the available fund-house AUM grain. Additional aggregate facts retain source datasets that have no scheme-level key.",
        "",
        "Fact-table grains are documented below. `fact_performance` and the scheme-snapshot branch of `fact_aum` have no date because the source has none. Monthly `YYYY-MM` records use the first day of that month as a calendar key; this is a period label, not a fabricated daily observation.",
        "",
        "## Source and cleaned datasets",
        "",
    ]
    for name, filename in DATASETS.items():
        lines.extend(_dataset_section(name, filename, raw_dir, processed_dir))
    lines.extend([
        "### Rejected-row files",
        "",
        "Each cleaned source has a companion `data/processed/rejected/<source filename>` file. It retains the rejected row fields plus `_reject_reason` (text), which lists the validation or duplicate-key reason. Empty reject files contain headers only. Raw originals remain unchanged.",
        "",
    ])
    lines.extend(["## SQLite tables", ""])
    lines.extend(_database_section(database_path))
    lines.extend([
        "## Relationships and business assumptions",
        "",
        "- `dim_fund.amfi_code` is unique. Scheme codes identify scheme/plan/option records; their digits do not encode descriptive fund attributes.",
        "- `fact_nav`, `fact_transactions`, `fact_performance`, and scheme-snapshot `fact_aum` reference `dim_fund`.",
        "- Date-bearing facts reference `dim_date`; `fact_performance.date_key` and scheme-snapshot `fact_aum.date_key` are nullable because no source date is available.",
        "- Fund-house AUM uses `(fund_house_key, date_key)` as its unique business key; scheme AUM snapshots use one row per `fund_key`.",
        "- `fact_transactions.transaction_key` is a generated database surrogate key. No source transaction ID exists, so repeated field combinations are not presumed duplicates.",
        "- KYC source values accepted: `Verified`, `Pending`. Transaction values are normalized to `SIP`, `Lumpsum`, `Redemption`.",
        "- Expense ratios use percentage points. For `scheme_performance`, accepted values are 0.1 through 2.5 inclusive; observed range is 0.55 through 1.64.",
        "- `data/processed/` and `bluestock_mf.db` are ignored by Git because the transaction dataset and database contain investor-level data.",
        "",
    ])
    return "\n".join(lines)


def write_dictionary(
    database_path: Path = DATABASE_PATH,
    output_path: Path = OUTPUT_PATH,
    raw_dir: Path = RAW_DIR,
    processed_dir: Path = PROCESSED_DIR,
) -> None:
    output_path.write_text(build_dictionary(raw_dir, processed_dir, database_path), encoding="utf-8")


if __name__ == "__main__":
    write_dictionary()
    print(f"Wrote {OUTPUT_PATH}")
