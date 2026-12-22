"""Build and validate the SQLite star schema from cleaned Day 2 CSVs."""

from __future__ import annotations

import sqlite3
import sys
from pathlib import Path
from typing import Any, Iterator

import pandas as pd
from sqlalchemy import create_engine, event, text
from sqlalchemy.engine import Connection, Engine


PROJECT_ROOT = Path(__file__).resolve().parent
PROCESSED_DIR = PROJECT_ROOT / "data" / "processed"
SCHEMA_PATH = PROJECT_ROOT / "schema.sql"
QUERIES_PATH = PROJECT_ROOT / "queries.sql"
DATABASE_PATH = PROJECT_ROOT / "bluestock_mf.db"
REPORT_PATH = PROJECT_ROOT / "reports" / "day2_database_loading.md"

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

TABLES = [
    "dim_date", "dim_fund_house", "dim_fund", "fact_nav",
    "fact_transactions", "fact_performance", "fact_aum",
    "fact_sip_inflows", "fact_category_inflows", "fact_industry_folios",
    "fact_portfolio_holdings", "fact_benchmark_index",
]
DROP_ORDER = [
    "fact_benchmark_index", "fact_portfolio_holdings", "fact_industry_folios",
    "fact_category_inflows", "fact_sip_inflows", "fact_aum",
    "fact_performance", "fact_transactions", "fact_nav",
    "dim_fund", "dim_fund_house", "dim_date",
]


def _read_processed(processed_dir: Path) -> dict[str, pd.DataFrame]:
    missing = [processed_dir / filename for filename in DATASETS.values()
               if not (processed_dir / filename).is_file()]
    if missing:
        raise FileNotFoundError(
            "Cleaned CSV files are missing; run data_cleaning.py first:\n"
            + "\n".join(f"  - {path}" for path in missing)
        )
    return {
        name: pd.read_csv(processed_dir / filename, low_memory=False)
        for name, filename in DATASETS.items()
    }


def _date_records(datasets: dict[str, pd.DataFrame]) -> pd.DataFrame:
    date_values: set[pd.Timestamp] = set()
    date_columns = {
        "fund_master": ["launch_date"],
        "nav_history": ["date"],
        "aum_by_fund_house": ["date"],
        "monthly_sip_inflows": ["month"],
        "category_inflows": ["month"],
        "industry_folio_count": ["month"],
        "investor_transactions": ["transaction_date"],
        "portfolio_holdings": ["portfolio_date"],
        "benchmark_indices": ["date"],
    }
    for dataset_name, columns in date_columns.items():
        frame = datasets[dataset_name]
        for column in columns:
            parsed = pd.to_datetime(frame[column], format="%Y-%m-%d", errors="coerce")
            date_values.update(value.normalize() for value in parsed.dropna())

    records: list[dict[str, Any]] = []
    for value in sorted(date_values):
        date_string = value.strftime("%Y-%m-%d")
        records.append({
            "date_key": int(value.strftime("%Y%m%d")),
            "full_date": date_string,
            "year": int(value.year),
            "quarter": int(value.quarter),
            "month": int(value.month),
            "day": int(value.day),
            "month_name": value.strftime("%B"),
            "day_of_week": int(value.weekday()),
            "is_month_start": int(value.is_month_start),
            "is_month_end": int(value.is_month_end),
        })
    return pd.DataFrame(records)


def _key_map(connection: Connection, table: str, key: str, value: str) -> dict[Any, Any]:
    result = connection.execute(text(f"SELECT {key}, {value} FROM {table}"))
    return {row[0]: row[1] for row in result.fetchall()}


def _mapped_dates(values: pd.Series, date_keys: dict[str, int]) -> pd.Series:
    parsed = pd.to_datetime(values, format="%Y-%m-%d", errors="raise")
    keys = parsed.dt.strftime("%Y-%m-%d").map(date_keys)
    if keys.isna().any():
        raise ValueError(f"No dim_date key for date(s): {values[keys.isna()].head().tolist()}")
    return keys.astype("int64")


def _to_nullable_records(frame: pd.DataFrame) -> pd.DataFrame:
    return frame.astype(object).where(pd.notna(frame), None)


def _append(connection: Connection, table: str, frame: pd.DataFrame) -> None:
    frame.to_sql(table, connection, if_exists="append", index=False, chunksize=500)


def _load_dimensions(connection: Connection, datasets: dict[str, pd.DataFrame]) -> tuple[dict[int, int], dict[str, int], dict[str, int]]:
    dates = _date_records(datasets)
    houses = sorted(set(datasets["fund_master"]["fund_house"].dropna().astype(str))
                    | set(datasets["aum_by_fund_house"]["fund_house"].dropna().astype(str)))
    _append(connection, "dim_date", dates)
    _append(connection, "dim_fund_house", pd.DataFrame({"fund_house": houses}))
    _append(connection, "dim_fund", _to_nullable_records(datasets["fund_master"]))

    fund_keys = _key_map(connection, "dim_fund", "amfi_code", "fund_key")
    date_keys = _key_map(connection, "dim_date", "full_date", "date_key")
    house_keys = _key_map(connection, "dim_fund_house", "fund_house", "fund_house_key")
    return (
        {int(code): int(key) for code, key in fund_keys.items()},
        {str(day): int(key) for day, key in date_keys.items()},
        {str(house): int(key) for house, key in house_keys.items()},
    )


def _load_facts(
    connection: Connection,
    datasets: dict[str, pd.DataFrame],
    fund_keys: dict[int, int],
    date_keys: dict[str, int],
    house_keys: dict[str, int],
) -> dict[str, int]:
    rows_by_table: dict[str, int] = {"dim_fund": len(datasets["fund_master"])}

    nav = datasets["nav_history"].copy()
    nav["fund_key"] = nav["amfi_code"].astype(int).map(fund_keys)
    nav["date_key"] = _mapped_dates(nav["date"], date_keys)
    _append(connection, "fact_nav", nav[["fund_key", "date_key", "nav"]])
    rows_by_table["fact_nav"] = len(nav)

    transactions = datasets["investor_transactions"].copy()
    transactions["fund_key"] = transactions["amfi_code"].astype(int).map(fund_keys)
    transactions["transaction_date_key"] = _mapped_dates(transactions["transaction_date"], date_keys)
    transaction_columns = [
        "transaction_date_key", "fund_key", "investor_id", "transaction_type",
        "amount_inr", "state", "city", "city_tier", "age_group", "gender",
        "annual_income_lakh", "payment_mode", "kyc_status",
    ]
    _append(connection, "fact_transactions", _to_nullable_records(transactions[transaction_columns]))
    rows_by_table["fact_transactions"] = len(transactions)

    performance = datasets["scheme_performance"].copy()
    performance["fund_key"] = performance["amfi_code"].astype(int).map(fund_keys)
    performance_columns = [
        "fund_key", "return_1yr_pct", "return_3yr_pct", "return_5yr_pct",
        "benchmark_3yr_pct", "alpha", "beta", "sharpe_ratio", "sortino_ratio",
        "std_dev_ann_pct", "max_drawdown_pct", "morningstar_rating",
    ]
    _append(connection, "fact_performance", performance[performance_columns])
    rows_by_table["fact_performance"] = len(performance)

    aum_house = datasets["aum_by_fund_house"].copy()
    house_aum_records = pd.DataFrame({
        "reporting_grain": "fund_house",
        "date_key": _mapped_dates(aum_house["date"], date_keys),
        "fund_key": None,
        "fund_house_key": aum_house["fund_house"].map(house_keys),
        "aum_crore": aum_house["aum_crore"],
        "aum_lakh_crore": aum_house["aum_lakh_crore"],
        "num_schemes": aum_house["num_schemes"],
    })
    scheme_facts = performance[["amfi_code", "aum_crore"]].merge(
        datasets["fund_master"][["amfi_code", "fund_house"]],
        on="amfi_code",
        how="left",
        validate="one_to_one",
    )
    scheme_aum_records = pd.DataFrame({
        "reporting_grain": "scheme_snapshot",
        "date_key": None,
        "fund_key": scheme_facts["amfi_code"].astype(int).map(fund_keys),
        "fund_house_key": scheme_facts["fund_house"].map(house_keys),
        "aum_crore": scheme_facts["aum_crore"],
        "aum_lakh_crore": None,
        "num_schemes": None,
    })
    all_aum = pd.concat([house_aum_records, scheme_aum_records], ignore_index=True)
    _append(connection, "fact_aum", _to_nullable_records(all_aum))
    rows_by_table["fact_aum"] = len(all_aum)
    rows_by_table["fact_aum_fund_house"] = len(aum_house)
    rows_by_table["fact_aum_scheme_snapshot"] = len(scheme_facts)

    sip = datasets["monthly_sip_inflows"].copy()
    sip["date_key"] = _mapped_dates(sip["month"], date_keys)
    _append(connection, "fact_sip_inflows", sip[[
        "date_key", "sip_inflow_crore", "active_sip_accounts_crore",
        "new_sip_accounts_lakh", "sip_aum_lakh_crore", "yoy_growth_pct",
    ]])
    rows_by_table["fact_sip_inflows"] = len(sip)

    category = datasets["category_inflows"].copy()
    category["date_key"] = _mapped_dates(category["month"], date_keys)
    _append(connection, "fact_category_inflows", category[["date_key", "category", "net_inflow_crore"]])
    rows_by_table["fact_category_inflows"] = len(category)

    folios = datasets["industry_folio_count"].copy()
    folios["date_key"] = _mapped_dates(folios["month"], date_keys)
    _append(connection, "fact_industry_folios", folios[[
        "date_key", "total_folios_crore", "equity_folios_crore",
        "debt_folios_crore", "hybrid_folios_crore", "others_folios_crore",
    ]])
    rows_by_table["fact_industry_folios"] = len(folios)

    holdings = datasets["portfolio_holdings"].copy()
    holdings["fund_key"] = holdings["amfi_code"].astype(int).map(fund_keys)
    holdings["date_key"] = _mapped_dates(holdings["portfolio_date"], date_keys)
    _append(connection, "fact_portfolio_holdings", holdings[[
        "fund_key", "date_key", "stock_symbol", "stock_name", "sector",
        "weight_pct", "market_value_cr", "current_price_inr",
    ]])
    rows_by_table["fact_portfolio_holdings"] = len(holdings)

    benchmark = datasets["benchmark_indices"].copy()
    benchmark["date_key"] = _mapped_dates(benchmark["date"], date_keys)
    _append(connection, "fact_benchmark_index", benchmark[["date_key", "index_name", "close_value"]])
    rows_by_table["fact_benchmark_index"] = len(benchmark)
    return rows_by_table


def iter_sql_statements(script: str) -> Iterator[str]:
    """Split SQL at complete statement boundaries while retaining SQL comments."""
    buffer = ""
    for line in script.splitlines(keepends=True):
        buffer += line
        if sqlite3.complete_statement(buffer):
            statement = buffer.strip()
            if statement and any(token in statement.upper() for token in ("CREATE ", "PRAGMA ", "SELECT ", "WITH ")):
                yield statement
            buffer = ""
    if buffer.strip():
        raise ValueError("SQL script ends with an incomplete statement.")


def execute_queries(connection: Connection, queries_path: Path = QUERIES_PATH) -> list[tuple[str, int]]:
    results = []
    script = queries_path.read_text(encoding="utf-8")
    for index, statement in enumerate(iter_sql_statements(script), start=1):
        result = connection.execute(text(statement))
        rows = result.fetchall()
        results.append((f"Query {index}", len(rows)))
    if len(results) != 10:
        raise ValueError(f"Expected 10 analytical SQL queries, found {len(results)}.")
    return results


def _markdown_table(headers: list[str], rows: list[list[str]]) -> str:
    lines = ["| " + " | ".join(headers) + " |", "| " + " | ".join("---" for _ in headers) + " |"]
    lines.extend("| " + " | ".join(row) + " |" for row in rows)
    return "\n".join(lines)


def build_database_report(
    datasets: dict[str, pd.DataFrame],
    loaded_by_table: dict[str, int],
    actual_counts: dict[str, int],
    query_results: list[tuple[str, int]],
    foreign_key_errors: list[tuple[Any, ...]],
) -> str:
    source_to_table = {
        "fund_master": ("dim_fund", "one row per AMFI scheme code"),
        "nav_history": ("fact_nav", "one scheme/date NAV observation"),
        "aum_by_fund_house": ("fact_aum_fund_house", "one fund-house/date AUM observation"),
        "monthly_sip_inflows": ("fact_sip_inflows", "one industry/month SIP summary"),
        "category_inflows": ("fact_category_inflows", "one category/month net-inflow observation"),
        "industry_folio_count": ("fact_industry_folios", "one industry/month folio summary"),
        "scheme_performance": ("fact_performance", "one undated performance snapshot per scheme"),
        "investor_transactions": ("fact_transactions", "one source transaction row; no source transaction ID"),
        "portfolio_holdings": ("fact_portfolio_holdings", "one scheme/date/stock holding"),
        "benchmark_indices": ("fact_benchmark_index", "one index/date closing value"),
    }
    reconciliation = []
    for source, filename in DATASETS.items():
        cleaned_count = len(datasets[source])
        target, grain = source_to_table[source]
        loaded_count = loaded_by_table[target]
        rejected_path = PROCESSED_DIR / "rejected" / filename
        rejected_count = len(pd.read_csv(rejected_path)) if rejected_path.exists() else 0
        with (PROJECT_ROOT / "data" / "raw" / filename).open(encoding="utf-8") as source_file:
            raw_count = sum(1 for _ in source_file) - 1
        reconciliation.append([
            filename, str(raw_count), str(cleaned_count), str(rejected_count),
            str(loaded_count), grain,
        ])
    counts = [[table, str(count)] for table, count in sorted(actual_counts.items())]
    query_rows = [[name, "PASS", str(count)] for name, count in query_results]
    fk_result = "PASS (no violations)" if not foreign_key_errors else f"FAIL ({len(foreign_key_errors)} violations)"
    return "\n".join([
        "# Day 2 — SQLite Loading Report", "",
        "The database was rebuilt from the processed CSV outputs in one transaction. Re-running the loader replaces the schema/data from those same clean inputs rather than appending duplicates.", "",
        "## Source-to-table row reconciliation", "",
        _markdown_table(
            ["Source file", "Raw rows", "Cleaned rows", "Rejected rows", "Primary rows loaded", "Grain"],
            reconciliation,
        ), "",
        "The performance source additionally contributes its undated `aum_crore` snapshot to `fact_aum`; fund-house AUM contributes only its dated fund-house grain there. Those are reported separately below.", "",
        "## Database tables", "",
        _markdown_table(["Table", "Rows"], counts), "",
        f"- `fact_aum` total rows: {loaded_by_table['fact_aum']}; fund-house/date observations: "
        f"{loaded_by_table['fact_aum_fund_house']}; undated scheme snapshots: {loaded_by_table['fact_aum_scheme_snapshot']}.",
        f"- Foreign-key check: **{fk_result}**.",
        "- No transaction natural key is present in the source; `transaction_key` is a database surrogate key, and repeated transaction attributes are not deduplicated.",
        "- The database contains investor-level fields. It is intentionally excluded from Git; use only in the local workspace unless publishing is approved.",
        "", "## Analytical query execution", "",
        _markdown_table(["Query", "Status", "Rows returned"], query_rows), "",
    ])


def _install_foreign_keys(engine: Engine) -> None:
    @event.listens_for(engine, "connect")
    def enable_foreign_keys(dbapi_connection: sqlite3.Connection, _connection_record: Any) -> None:
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA foreign_keys = ON")
        cursor.close()


def load_database(
    processed_dir: Path = PROCESSED_DIR,
    database_path: Path = DATABASE_PATH,
    schema_path: Path = SCHEMA_PATH,
    queries_path: Path = QUERIES_PATH,
    report_path: Path | None = REPORT_PATH,
) -> dict[str, Any]:
    """Rebuild the database atomically and return verified table/query counts."""
    datasets = _read_processed(processed_dir)
    database_path.parent.mkdir(parents=True, exist_ok=True)
    engine = create_engine(f"sqlite:///{database_path.as_posix()}")
    _install_foreign_keys(engine)
    try:
        with engine.begin() as connection:
            for table in DROP_ORDER:
                connection.exec_driver_sql(f"DROP TABLE IF EXISTS {table}")
            for statement in iter_sql_statements(schema_path.read_text(encoding="utf-8")):
                connection.exec_driver_sql(statement)
            fund_keys, date_keys, house_keys = _load_dimensions(connection, datasets)
            loaded_by_table = _load_facts(connection, datasets, fund_keys, date_keys, house_keys)

            existing = {
                row[0] for row in connection.execute(text(
                    "SELECT name FROM sqlite_master WHERE type = 'table' AND name NOT LIKE 'sqlite_%'"
                )).fetchall()
            }
            if existing != set(TABLES):
                raise ValueError(f"Unexpected SQLite tables: expected {sorted(TABLES)}, found {sorted(existing)}")

            actual_counts = {
                table: int(connection.execute(text(f"SELECT COUNT(*) FROM {table}")).scalar_one())
                for table in TABLES
            }
            for table, expected in loaded_by_table.items():
                if table in actual_counts and actual_counts[table] != expected:
                    raise ValueError(
                        f"Loaded row count mismatch for {table}: expected {expected}, found {actual_counts[table]}"
                    )

            house_count = int(connection.execute(text(
                "SELECT COUNT(*) FROM fact_aum WHERE reporting_grain = 'fund_house'"
            )).scalar_one())
            scheme_count = int(connection.execute(text(
                "SELECT COUNT(*) FROM fact_aum WHERE reporting_grain = 'scheme_snapshot'"
            )).scalar_one())
            if house_count != loaded_by_table["fact_aum_fund_house"] or scheme_count != loaded_by_table["fact_aum_scheme_snapshot"]:
                raise ValueError("fact_aum row counts do not reconcile to their two source grains.")

            foreign_key_errors = connection.exec_driver_sql("PRAGMA foreign_key_check").fetchall()
            if foreign_key_errors:
                raise ValueError(f"SQLite foreign-key violations found: {foreign_key_errors[:5]}")

            query_results = execute_queries(connection, queries_path)
            report = build_database_report(
                datasets, loaded_by_table, actual_counts, query_results, foreign_key_errors
            )
        if report_path:
            report_path.parent.mkdir(parents=True, exist_ok=True)
            report_path.write_text(report, encoding="utf-8")
        return {
            "table_counts": actual_counts,
            "loaded_by_table": loaded_by_table,
            "query_results": query_results,
            "foreign_key_errors": foreign_key_errors,
        }
    finally:
        engine.dispose()


def main() -> int:
    try:
        result = load_database()
    except (FileNotFoundError, OSError, ValueError, sqlite3.Error) as error:
        print(f"Database load failed: {error}", file=sys.stderr)
        return 1
    print(f"Created and verified {DATABASE_PATH}")
    for table, count in sorted(result["table_counts"].items()):
        print(f"  {table}: {count:,} rows")
    print(f"Executed {len(result['query_results'])} analytical SQL queries.")
    print(f"Wrote {REPORT_PATH}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
