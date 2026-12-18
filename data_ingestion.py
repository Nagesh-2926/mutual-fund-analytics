"""Load and inspect the ten supplied Day 1 CSV datasets without changing them."""

from __future__ import annotations

import math
import sys
from pathlib import Path
from typing import Any

import pandas as pd


PROJECT_ROOT = Path(__file__).resolve().parent
RAW_DATA_DIR = PROJECT_ROOT / "data" / "raw"
REPORTS_DIR = PROJECT_ROOT / "reports"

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

NUMERIC_COLUMN_HINTS = (
    "amount",
    "aum",
    "beta",
    "close_value",
    "count",
    "expense",
    "folio",
    "income",
    "inflow",
    "load",
    "market_value",
    "min_",
    "nav",
    "price",
    "ratio",
    "rating",
    "return",
    "scheme_code",
    "sharpe",
    "sortino",
    "std_dev",
    "weight",
    "yoy",
)

NON_NEGATIVE_COLUMN_HINTS = (
    "account",
    "amount",
    "aum",
    "close_value",
    "count",
    "expense_ratio",
    "folio",
    "income",
    "market_value",
    "min_",
    "nav",
    "num_schemes",
    "price",
    "rating",
    "scheme_code",
    "std_dev",
    "weight",
)

CODE_TABLES = (
    "nav_history",
    "scheme_performance",
    "investor_transactions",
    "portfolio_holdings",
)


def load_datasets(raw_dir: Path = RAW_DATA_DIR) -> dict[str, pd.DataFrame]:
    """Load every configured CSV, reporting all missing files at once."""
    missing_paths = [raw_dir / filename for filename in DATASETS.values() if not (raw_dir / filename).is_file()]
    if missing_paths:
        missing_text = "\n".join(f"  - {path}" for path in missing_paths)
        raise FileNotFoundError(f"Required CSV file(s) are missing:\n{missing_text}")

    return {
        dataset_name: pd.read_csv(raw_dir / filename)
        for dataset_name, filename in DATASETS.items()
    }


def print_dataset_inspection(datasets: dict[str, pd.DataFrame]) -> None:
    """Print dimensions, column names, inferred types, and a safe sample."""
    for name, frame in datasets.items():
        print(f"\n{'=' * 78}\nDATASET: {name}\nFILE: {DATASETS[name]}")
        print(f"Shape (rows, columns): {frame.shape}")
        print(f"Column names: {list(frame.columns)}")
        print("Data types:")
        print(frame.dtypes.to_string())

        sample = frame.head()
        if name == "investor_transactions":
            sample = pd.DataFrame("[redacted]", index=sample.index, columns=sample.columns)
            print("First five rows (all transaction values redacted; column names retained):")
        else:
            print("First five rows:")
        print(sample.to_string(index=False))


def _is_numeric_candidate(column: str, series: pd.Series) -> bool:
    """Select numeric columns, including numeric-looking columns read as text."""
    lowered = column.lower()
    if "date" in lowered or "month" in lowered:
        return False
    if pd.api.types.is_numeric_dtype(series):
        return True
    return any(hint in lowered for hint in NUMERIC_COLUMN_HINTS)


def inspect_numeric_values(frame: pd.DataFrame) -> list[dict[str, Any]]:
    """Find unparseable/non-finite values and negative values in non-negative fields."""
    issues: list[dict[str, Any]] = []
    for column in frame.columns:
        series = frame[column]
        if not _is_numeric_candidate(column, series):
            continue

        converted = pd.to_numeric(series, errors="coerce")
        conversion_failures = int((series.notna() & converted.isna()).sum())
        non_finite = int(
            converted.dropna().map(lambda value: not math.isfinite(float(value))).sum()
        )
        lowered = column.lower()
        expects_non_negative = any(hint in lowered for hint in NON_NEGATIVE_COLUMN_HINTS)
        negative_values = int((converted.dropna() < 0).sum()) if expects_non_negative else 0

        if conversion_failures or non_finite or negative_values:
            issues.append(
                {
                    "column": column,
                    "conversion_failures": conversion_failures,
                    "non_finite": non_finite,
                    "unexpected_negative": negative_values,
                }
            )
    return issues


def inspect_dates(frame: pd.DataFrame) -> list[dict[str, Any]]:
    """Validate date/month columns in temporary parsed Series, not the source frame."""
    checks: list[dict[str, Any]] = []
    for column in frame.columns:
        lowered = column.lower()
        if "date" not in lowered and "month" not in lowered:
            continue
        parsed = pd.to_datetime(frame[column], errors="coerce")
        valid = parsed.dropna()
        checks.append(
            {
                "column": column,
                "invalid": int((frame[column].notna() & parsed.isna()).sum()),
                "earliest": valid.min().date().isoformat() if not valid.empty else "—",
                "latest": valid.max().date().isoformat() if not valid.empty else "—",
            }
        )
    return checks


def _scheme_codes(frame: pd.DataFrame) -> set[str]:
    """Return normalized, non-empty scheme identifiers from an AMFI-code column."""
    if "amfi_code" not in frame.columns:
        return set()
    return set(frame["amfi_code"].dropna().astype(str).str.strip()) - {""}


def _markdown_table(headers: list[str], rows: list[list[str]]) -> str:
    """Render a small Markdown table without requiring an extra package."""
    lines = [
        "| " + " | ".join(headers) + " |",
        "| " + " | ".join("---" for _ in headers) + " |",
    ]
    lines.extend("| " + " | ".join(row) + " |" for row in rows)
    return "\n".join(lines)


def build_quality_report(datasets: dict[str, pd.DataFrame]) -> str:
    """Build the human-readable data-quality report from loaded DataFrames."""
    inventory_rows: list[list[str]] = []
    missing_sections: list[str] = []
    numeric_sections: list[str] = []
    date_rows: list[list[str]] = []

    for name, frame in datasets.items():
        missing_by_column = frame.isna().sum()
        missing_cells = int(missing_by_column.sum())
        duplicates = int(frame.duplicated().sum())
        inventory_rows.append(
            [DATASETS[name], str(len(frame)), str(len(frame.columns)), str(missing_cells), str(duplicates)]
        )

        missing_details = [
            f"`{column}`: {int(count)}"
            for column, count in missing_by_column.items()
            if count
        ]
        if missing_details:
            missing_sections.append(f"- **{name}:** " + ", ".join(missing_details))

        number_issues = inspect_numeric_values(frame)
        for issue in number_issues:
            numeric_sections.append(
                f"- **{name}.{issue['column']}:** "
                f"{issue['conversion_failures']} unparseable, "
                f"{issue['non_finite']} non-finite, "
                f"{issue['unexpected_negative']} unexpected negative values."
            )

        for check in inspect_dates(frame):
            date_rows.append(
                [
                    name,
                    check["column"],
                    check["earliest"],
                    check["latest"],
                    str(check["invalid"]),
                ]
            )

    master = datasets["fund_master"]
    nav = datasets["nav_history"]
    master_codes = _scheme_codes(master)
    nav_codes = _scheme_codes(nav)
    missing_nav_codes = sorted(master_codes - nav_codes)
    orphan_nav_codes = sorted(nav_codes - master_codes)

    code_rows: list[list[str]] = []
    for table_name in CODE_TABLES:
        codes = _scheme_codes(datasets[table_name])
        code_rows.append(
            [
                table_name,
                str(len(codes)),
                str(len(master_codes - codes)),
                str(len(codes - master_codes)),
            ]
        )

    nav_duplicate_keys = (
        int(nav.duplicated(subset=["amfi_code", "date"]).sum())
        if {"amfi_code", "date"}.issubset(nav.columns)
        else None
    )

    classification_sections: list[str] = []
    for column in ("fund_house", "category", "sub_category", "risk_category"):
        if column in master.columns:
            values = sorted(master[column].dropna().astype(str).unique())
            rendered = ", ".join(f"`{value}`" for value in values) if values else "None"
            classification_sections.append(
                f"- **{column} ({len(values)}):** {rendered}"
            )

    holdings_codes = _scheme_codes(datasets["portfolio_holdings"])
    holdings_without_rows = sorted(master_codes - holdings_codes)

    anomaly_notes = [
        "The 12 missing `monthly_sip_inflows.yoy_growth_pct` values occur at the start of the series; "
        "year-over-year growth may be unavailable before a prior-year comparison exists.",
        "Zero values are not automatically treated as missing or invalid. Signed values in returns, "
        "alpha, drawdown, and net inflows can be valid.",
    ]
    if holdings_without_rows:
        anomaly_notes.append(
            f"Portfolio holdings cover {len(holdings_codes)} of {len(master_codes)} master codes; "
            f"{len(holdings_without_rows)} have no holdings rows. This is a coverage gap, not proof "
            "that the scheme code is invalid."
        )
    anomaly_notes.append(
        "The investor transaction preview redacts every row value while retaining column names. "
        "The original CSV is unchanged and excluded from Git."
    )

    return "\n".join(
        [
            "# Day 1 — Data Quality Summary",
            "",
            "Generated by `data_ingestion.py`. Checks are read-only: source CSVs are not modified.",
            "",
            "## Dataset inventory",
            "",
            _markdown_table(
                ["Dataset file", "Rows", "Columns", "Missing cells", "Duplicate rows"],
                inventory_rows,
            ),
            "",
            "## Missing values",
            "",
            *(missing_sections or ["No missing cells found."]),
            "",
            "## Duplicate key checks",
            "",
            f"- Duplicate full rows in each file are listed above.",
            f"- Duplicate `(amfi_code, date)` rows in `nav_history`: "
            f"**{nav_duplicate_keys if nav_duplicate_keys is not None else 'not checked (columns missing)'}**.",
            "",
            "## Scheme-code coverage across supplied tables",
            "",
            _markdown_table(
                ["Table", "Unique codes", "Master codes absent here", "Codes absent from master"],
                code_rows,
            ),
            "",
            f"- `fund_master` codes missing from `nav_history`: **{len(missing_nav_codes)}** "
            f"({', '.join(missing_nav_codes) if missing_nav_codes else 'none'}).",
            f"- `nav_history` codes absent from `fund_master`: **{len(orphan_nav_codes)}** "
            f"({', '.join(orphan_nav_codes) if orphan_nav_codes else 'none'}).",
            "- This checks internal CSV referential consistency only; live scheme identity is in "
            "`reports/scheme_code_validation.md`.",
            "",
            "## Fund-master classifications",
            "",
            *classification_sections,
            "",
            "## Date coverage and parsing",
            "",
            _markdown_table(
                ["Dataset", "Column", "Earliest parsed date", "Latest parsed date", "Unparseable non-empty values"],
                date_rows,
            ),
            "",
            "Dates were parsed into temporary Pandas values only. Original string columns were not changed.",
            "",
            "## Numeric checks",
            "",
            *(numeric_sections or ["No unparseable, non-finite, or unexpected negative numeric values found."]),
            "",
            "## Interpretation notes",
            "",
            *(f"- {note}" for note in anomaly_notes),
            "",
        ]
    )


def build_scheme_validation_report(datasets: dict[str, pd.DataFrame]) -> str:
    """Write the local CSV code-link checks; the live script adds API evidence."""
    master = datasets["fund_master"]
    master_codes = _scheme_codes(master)
    rows = []
    for table_name in ("nav_history", "scheme_performance", "investor_transactions"):
        table_codes = _scheme_codes(datasets[table_name])
        rows.append(
            [
                table_name,
                str(len(table_codes)),
                str(len(master_codes & table_codes)),
                str(len(master_codes - table_codes)),
                str(len(table_codes - master_codes)),
            ]
        )
    nav = datasets["nav_history"]
    duplicate_pairs = (
        int(nav.duplicated(subset=["amfi_code", "date"]).sum())
        if {"amfi_code", "date"}.issubset(nav.columns)
        else "not checked"
    )
    return "\n".join(
        [
            "# AMFI Scheme-Code Validation",
            "",
            "## Internal CSV consistency",
            "",
            "A scheme code acts as a key that connects a scheme in the master table to that scheme's "
            "observations in related tables. The local comparisons below do **not** prove that the "
            "supplied mapping is the same as the current public MFapi.in mapping.",
            "",
            _markdown_table(
                ["Table", "Unique codes", "Codes also in fund master", "Master codes missing here", "Codes absent from master"],
                rows,
            ),
            "",
            f"- Duplicate `(amfi_code, date)` pairs in NAV history: **{duplicate_pairs}**.",
            "- Link path: `fund_master.amfi_code` → `nav_history.amfi_code` → "
            "`scheme_performance.amfi_code` and `investor_transactions.amfi_code`.",
            "- Descriptive facts such as fund house, category, risk label, and scheme name come from "
            "the relevant columns; they are not decoded from digits in the scheme code.",
            "",
            "## Live API identity",
            "",
            "Pending `live_nav_fetch.py`. That script separately checks the returned API code and "
            "scheme name before saving a NAV file.",
            "",
        ]
    )


def main() -> int:
    """Run local ingestion, terminal inspection, and report generation."""
    try:
        datasets = load_datasets()
    except FileNotFoundError as error:
        print(error, file=sys.stderr)
        return 1

    print_dataset_inspection(datasets)
    REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    quality_report = build_quality_report(datasets)
    validation_report = build_scheme_validation_report(datasets)
    (REPORTS_DIR / "data_quality_summary.md").write_text(quality_report, encoding="utf-8")
    (REPORTS_DIR / "scheme_code_validation.md").write_text(validation_report, encoding="utf-8")
    print(f"\nWrote {REPORTS_DIR / 'data_quality_summary.md'}")
    print(f"Wrote {REPORTS_DIR / 'scheme_code_validation.md'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())