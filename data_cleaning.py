"""Clean the ten supplied Day 1 CSVs without changing their raw sources."""

from __future__ import annotations

import sys
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd


PROJECT_ROOT = Path(__file__).resolve().parent
RAW_DIR = PROJECT_ROOT / "data" / "raw"
PROCESSED_DIR = PROJECT_ROOT / "data" / "processed"
REPORT_PATH = PROJECT_ROOT / "reports" / "day2_cleaning_summary.md"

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
    "fund_master": {"launch_date": "%Y-%m-%d"},
    "nav_history": {"date": "%Y-%m-%d"},
    "aum_by_fund_house": {"date": "%Y-%m-%d"},
    "monthly_sip_inflows": {"month": "%Y-%m"},
    "category_inflows": {"month": "%Y-%m"},
    "industry_folio_count": {"month": "%Y-%m"},
    "investor_transactions": {"transaction_date": "%Y-%m-%d"},
    "portfolio_holdings": {"portfolio_date": "%Y-%m-%d"},
    "benchmark_indices": {"date": "%Y-%m-%d"},
}

BUSINESS_KEYS = {
    "fund_master": ["amfi_code"],
    "nav_history": ["amfi_code", "date"],
    "aum_by_fund_house": ["date", "fund_house"],
    "monthly_sip_inflows": ["month"],
    "category_inflows": ["month", "category"],
    "industry_folio_count": ["month"],
    "scheme_performance": ["amfi_code"],
    "portfolio_holdings": ["amfi_code", "stock_symbol", "portfolio_date"],
    "benchmark_indices": ["date", "index_name"],
}

REQUIRED_COLUMNS = {
    "fund_master": [
        "amfi_code", "fund_house", "scheme_name", "category", "sub_category",
        "plan", "benchmark", "expense_ratio_pct", "exit_load_pct",
        "min_sip_amount", "min_lumpsum_amount", "fund_manager",
        "risk_category", "sebi_category_code",
    ],
    "nav_history": ["amfi_code", "date", "nav"],
    "aum_by_fund_house": [
        "date", "fund_house", "aum_lakh_crore", "aum_crore", "num_schemes",
    ],
    "monthly_sip_inflows": [
        "month", "sip_inflow_crore", "active_sip_accounts_crore",
        "new_sip_accounts_lakh", "sip_aum_lakh_crore",
    ],
    "category_inflows": ["month", "category", "net_inflow_crore"],
    "industry_folio_count": [
        "month", "total_folios_crore", "equity_folios_crore",
        "debt_folios_crore", "hybrid_folios_crore", "others_folios_crore",
    ],
    "scheme_performance": [
        "amfi_code", "scheme_name", "fund_house", "category", "plan",
    ],
    "investor_transactions": [
        "investor_id", "transaction_date", "amfi_code", "transaction_type",
        "amount_inr", "state", "city", "city_tier", "age_group", "gender",
        "annual_income_lakh", "payment_mode", "kyc_status",
    ],
    "portfolio_holdings": [
        "amfi_code", "stock_symbol", "portfolio_date", "weight_pct",
        "stock_name", "sector", "market_value_cr", "current_price_inr",
    ],
    "benchmark_indices": ["date", "index_name", "close_value"],
}

NUMERIC_COLUMNS = {
    "fund_master": [
        "amfi_code", "expense_ratio_pct", "exit_load_pct", "min_sip_amount",
        "min_lumpsum_amount",
    ],
    "nav_history": ["amfi_code", "nav"],
    "aum_by_fund_house": ["aum_lakh_crore", "aum_crore", "num_schemes"],
    "monthly_sip_inflows": [
        "sip_inflow_crore", "active_sip_accounts_crore", "new_sip_accounts_lakh",
        "sip_aum_lakh_crore", "yoy_growth_pct",
    ],
    "category_inflows": ["net_inflow_crore"],
    "industry_folio_count": [
        "total_folios_crore", "equity_folios_crore", "debt_folios_crore",
        "hybrid_folios_crore", "others_folios_crore",
    ],
    "scheme_performance": [
        "amfi_code", "return_1yr_pct", "return_3yr_pct", "return_5yr_pct",
        "benchmark_3yr_pct", "alpha", "beta", "sharpe_ratio", "sortino_ratio",
        "std_dev_ann_pct", "max_drawdown_pct", "aum_crore",
        "expense_ratio_pct", "morningstar_rating",
    ],
    "investor_transactions": ["amfi_code", "amount_inr", "annual_income_lakh"],
    "portfolio_holdings": [
        "amfi_code", "weight_pct", "market_value_cr", "current_price_inr",
    ],
    "benchmark_indices": ["close_value"],
}

TRANSACTION_TYPE_ALIASES = {
    "sip": "SIP",
    "s.i.p": "SIP",
    "s.i.p.": "SIP",
    "systematic investment plan": "SIP",
    "lumpsum": "Lumpsum",
    "lump sum": "Lumpsum",
    "lump-sum": "Lumpsum",
    "one time": "Lumpsum",
    "one-time": "Lumpsum",
    "redemption": "Redemption",
    "redeem": "Redemption",
}
KYC_STATUS_VALUES = {"verified": "Verified", "pending": "Pending"}
PERFORMANCE_METRICS = [
    "return_1yr_pct", "return_3yr_pct", "return_5yr_pct", "benchmark_3yr_pct",
    "alpha", "beta", "sharpe_ratio", "sortino_ratio", "std_dev_ann_pct",
    "max_drawdown_pct",
]


def _reject(frame: pd.DataFrame, reasons: pd.Series, mask: pd.Series, reason: str) -> None:
    """Append rejected source rows with a reason; the raw CSV remains unchanged."""
    selected = mask.fillna(False)
    if selected.any():
        reasons.loc[selected] = reasons.loc[selected].map(
            lambda current: f"{current}; {reason}" if current else reason
        )


def _normalise_text(frame: pd.DataFrame) -> pd.DataFrame:
    result = frame.copy()
    for column in result.select_dtypes(include=["object", "string"]).columns:
        values = result[column].astype("string").str.strip()
        result[column] = values.mask(values.eq(""), pd.NA)
    return result


def _date_values(series: pd.Series, date_format: str) -> pd.Series:
    parsed = pd.to_datetime(series, format=date_format, errors="coerce")
    if date_format == "%Y-%m":
        parsed = parsed.dt.to_period("M").dt.to_timestamp()
    return parsed


def _prepare_values(name: str, frame: pd.DataFrame) -> tuple[pd.DataFrame, dict[str, pd.Series]]:
    result = _normalise_text(frame)
    invalid: dict[str, pd.Series] = {}

    for column, date_format in DATE_COLUMNS.get(name, {}).items():
        if column in result.columns:
            original = result[column]
            parsed = _date_values(original, date_format)
            invalid[f"invalid_date:{column}"] = original.notna() & parsed.isna()
            result[column] = parsed

    for column in NUMERIC_COLUMNS[name]:
        if column in result.columns:
            original = result[column]
            converted = pd.to_numeric(original, errors="coerce")
            invalid[f"invalid_numeric:{column}"] = original.notna() & converted.isna()
            invalid[f"non_finite:{column}"] = converted.notna() & ~np.isfinite(converted)
            result[column] = converted

    return result, invalid


def _clean_nav(
    frame: pd.DataFrame,
    reasons: pd.Series,
    invalid: dict[str, pd.Series],
) -> tuple[pd.DataFrame, int]:
    nav = frame
    for issue, mask in invalid.items():
        if issue.startswith("invalid_date:") or issue in {
            "invalid_numeric:amfi_code", "non_finite:amfi_code",
            "invalid_numeric:nav", "non_finite:nav",
        }:
            _reject(nav, reasons, mask, issue)

    nav = nav.sort_values(["amfi_code", "date"], kind="stable", na_position="last")
    nav_was_missing = nav["nav"].isna()
    nav["nav"] = nav.groupby("amfi_code", sort=False)["nav"].ffill()
    filled = int((nav_was_missing & nav["nav"].notna()).sum())
    _reject(nav, reasons, nav["nav"].isna(), "missing_nav_without_prior_value")
    _reject(nav, reasons, nav["nav"].le(0), "nav_not_positive")
    return nav, filled


def _append_row_rejects(
    frame: pd.DataFrame,
    reasons: pd.Series,
    mask: pd.Series,
    reason: str,
) -> None:
    _reject(frame, reasons, mask, reason)


def _rule_masks(name: str, frame: pd.DataFrame, reasons: pd.Series) -> None:
    for column in REQUIRED_COLUMNS[name]:
        if name == "nav_history" and column == "nav":
            continue
        if column in frame.columns:
            _append_row_rejects(frame, reasons, frame[column].isna(), f"missing_required:{column}")

    if name != "nav_history":
        for issue, mask in _prepare_invalid_masks(name, frame).items():
            _append_row_rejects(frame, reasons, mask, issue)

    if name == "fund_master":
        _append_row_rejects(frame, reasons, frame["amfi_code"].le(0), "amfi_code_not_positive")
        for column in ("expense_ratio_pct", "exit_load_pct", "min_sip_amount", "min_lumpsum_amount"):
            if column in frame:
                _append_row_rejects(frame, reasons, frame[column].lt(0), f"{column}_negative")
    elif name == "aum_by_fund_house":
        for column in ("aum_crore", "aum_lakh_crore", "num_schemes"):
            _append_row_rejects(frame, reasons, frame[column].le(0), f"{column}_not_positive")
        consistent_units = np.isclose(
            frame["aum_crore"],
            frame["aum_lakh_crore"] * 100000,
            atol=0.01,
            rtol=0,
        )
        _append_row_rejects(
            frame, reasons, ~pd.Series(consistent_units, index=frame.index),
            "aum_crore_and_lakh_crore_inconsistent",
        )
    elif name == "monthly_sip_inflows":
        for column in ("sip_inflow_crore", "active_sip_accounts_crore", "new_sip_accounts_lakh", "sip_aum_lakh_crore"):
            _append_row_rejects(frame, reasons, frame[column].lt(0), f"{column}_negative")
    elif name == "industry_folio_count":
        for column in NUMERIC_COLUMNS[name]:
            _append_row_rejects(frame, reasons, frame[column].lt(0), f"{column}_negative")
    elif name == "scheme_performance":
        for column in NUMERIC_COLUMNS[name]:
            if column in frame:
                missing = frame[column].isna()
                _append_row_rejects(frame, reasons, missing, f"missing_numeric:{column}")
        expense = frame["expense_ratio_pct"]
        _append_row_rejects(
            frame, reasons, ~expense.between(0.1, 2.5, inclusive="both"),
            "expense_ratio_pct_outside_0.1_to_2.5_percent",
        )
        _append_row_rejects(frame, reasons, frame["aum_crore"].le(0), "aum_crore_not_positive")
        _append_row_rejects(frame, reasons, frame["std_dev_ann_pct"].lt(0), "std_dev_ann_pct_negative")
        _append_row_rejects(frame, reasons, frame["morningstar_rating"].lt(1) | frame["morningstar_rating"].gt(5), "rating_outside_1_to_5")
    elif name == "investor_transactions":
        raw_types = frame["transaction_type"].astype("string").str.casefold()
        mapped = raw_types.map(TRANSACTION_TYPE_ALIASES)
        _append_row_rejects(frame, reasons, frame["transaction_type"].notna() & mapped.isna(), "unknown_transaction_type")
        frame["transaction_type"] = mapped
        raw_kyc = frame["kyc_status"].astype("string").str.casefold()
        kyc = raw_kyc.map(KYC_STATUS_VALUES)
        _append_row_rejects(frame, reasons, frame["kyc_status"].notna() & kyc.isna(), "unknown_kyc_status")
        frame["kyc_status"] = kyc
        _append_row_rejects(frame, reasons, frame["amount_inr"].le(0), "amount_inr_not_positive")
        _append_row_rejects(frame, reasons, frame["amfi_code"].le(0), "amfi_code_not_positive")
        _append_row_rejects(frame, reasons, frame["annual_income_lakh"].lt(0), "annual_income_lakh_negative")
    elif name == "portfolio_holdings":
        _append_row_rejects(frame, reasons, frame["amfi_code"].le(0), "amfi_code_not_positive")
        _append_row_rejects(frame, reasons, ~frame["weight_pct"].between(0, 100, inclusive="both"), "weight_pct_outside_0_to_100")
        for column in ("market_value_cr", "current_price_inr"):
            _append_row_rejects(frame, reasons, frame[column].le(0), f"{column}_not_positive")
    elif name == "benchmark_indices":
        _append_row_rejects(frame, reasons, frame["close_value"].le(0), "close_value_not_positive")


def _prepare_invalid_masks(name: str, frame: pd.DataFrame) -> dict[str, pd.Series]:
    masks: dict[str, pd.Series] = {}
    for column in DATE_COLUMNS.get(name, {}):
        if column in frame:
            masks[f"invalid_date:{column}"] = frame[column].isna()
    for column in NUMERIC_COLUMNS[name]:
        if column in frame:
            # Conversion failures and infinities are already represented as missing
            # after preparation; infinity remains visible in this check.
            masks[f"non_finite:{column}"] = frame[column].notna() & ~np.isfinite(frame[column])
    return masks


def _mark_duplicates(
    name: str,
    frame: pd.DataFrame,
    reasons: pd.Series,
    valid_mask: pd.Series,
) -> tuple[int, int]:
    exact_mask = frame.loc[valid_mask].duplicated(keep="first")
    exact_indices = frame.loc[valid_mask].index[exact_mask]
    exact_count = len(exact_indices)
    if exact_count:
        reasons.loc[exact_indices] = "duplicate_full_row"

    key = BUSINESS_KEYS.get(name)
    business_count = 0
    if key:
        remaining = valid_mask & reasons.eq("")
        duplicate_mask = frame.loc[remaining].duplicated(subset=key, keep="first")
        duplicate_indices = frame.loc[remaining].index[duplicate_mask]
        business_count = len(duplicate_indices)
        if business_count:
            reasons.loc[duplicate_indices] = "duplicate_business_key"
    return exact_count, business_count


def _serialise_dates(name: str, frame: pd.DataFrame) -> pd.DataFrame:
    result = frame.copy()
    for column in DATE_COLUMNS.get(name, {}):
        if column in result:
            result[column] = result[column].dt.strftime("%Y-%m-%d")
    return result


def clean_dataset(name: str, source: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame, dict[str, Any]]:
    """Return accepted rows, rejected rows and a concise reconciliation record."""
    frame, invalid = _prepare_values(name, source)
    frame = frame.reset_index(drop=True)
    reasons = pd.Series("", index=frame.index, dtype="string")
    filled_nav = 0

    _rule_masks(name, frame, reasons)
    if name == "nav_history":
        frame, filled_nav = _clean_nav(frame, reasons, invalid)
        # _clean_nav sorts and may retain the source index; align the reason vector.
        reasons = reasons.reindex(frame.index, fill_value="")

    # Check every dataset's required dates/identifiers and reject invalid values.
    for issue, mask in invalid.items():
        if issue.startswith("invalid_date:") or issue.startswith("invalid_numeric:") or issue.startswith("non_finite:"):
            _reject(frame, reasons, mask.reindex(frame.index, fill_value=False), issue)

    invalid_rows = reasons.ne("")
    exact_duplicates, business_duplicates = _mark_duplicates(
        name, frame, reasons, ~invalid_rows
    )
    rejected_mask = reasons.ne("")
    rejected = frame.loc[rejected_mask].copy()
    rejected["_reject_reason"] = reasons.loc[rejected_mask]
    accepted = frame.loc[~rejected_mask].copy()
    accepted = _serialise_dates(name, accepted)
    rejected = _serialise_dates(name, rejected)

    if name == "scheme_performance":
        for column in PERFORMANCE_METRICS:
            if column in accepted:
                accepted[column] = pd.to_numeric(accepted[column], errors="coerce")

    stats = {
        "source_rows": len(source),
        "cleaned_rows": len(accepted),
        "rejected_rows": len(rejected),
        "full_duplicates_removed": exact_duplicates,
        "business_key_duplicates_removed": business_duplicates,
        "nav_values_forward_filled": filled_nav,
        "reject_reasons": rejected["_reject_reason"].value_counts().to_dict(),
    }
    return accepted.reset_index(drop=True), rejected.reset_index(drop=True), stats


def _markdown_table(headers: list[str], rows: list[list[str]]) -> str:
    lines = ["| " + " | ".join(headers) + " |", "| " + " | ".join("---" for _ in headers) + " |"]
    lines.extend("| " + " | ".join(row) + " |" for row in rows)
    return "\n".join(lines)


def _performance_outliers(frame: pd.DataFrame) -> list[str]:
    findings = []
    for column in PERFORMANCE_METRICS:
        if column not in frame or frame[column].dropna().empty:
            continue
        values = frame[column].dropna()
        q1, q3 = values.quantile([0.25, 0.75])
        spread = q3 - q1
        lower, upper = q1 - 1.5 * spread, q3 + 1.5 * spread
        count = int((~values.between(lower, upper, inclusive="both")).sum())
        if count:
            findings.append(f"- `{column}`: {count} value(s) outside the 1.5×IQR review range; retained.")
    return findings


def build_cleaning_report(
    stats_by_name: dict[str, dict[str, Any]],
    cleaned_frames: dict[str, pd.DataFrame],
) -> str:
    rows = []
    reasons = []
    for name, filename in DATASETS.items():
        stats = stats_by_name[name]
        rows.append([
            filename, str(stats["source_rows"]), str(stats["cleaned_rows"]),
            str(stats["rejected_rows"]), str(stats["full_duplicates_removed"]),
            str(stats["business_key_duplicates_removed"]),
            str(stats["nav_values_forward_filled"]),
        ])
        reason_counts = stats["reject_reasons"]
        if reason_counts:
            reasons.append(f"- **{filename}:** " + ", ".join(
                f"`{reason}`: {count}" for reason, count in sorted(reason_counts.items())
            ))
    performance = cleaned_frames["scheme_performance"]
    expense = performance["expense_ratio_pct"]
    outliers = _performance_outliers(performance)
    master_codes = set(cleaned_frames["fund_master"]["amfi_code"].astype(int))
    coverage = []
    for name in ("nav_history", "scheme_performance", "investor_transactions", "portfolio_holdings"):
        codes = set(cleaned_frames[name]["amfi_code"].astype(int))
        coverage.append(f"- `{name}`: {len(codes)} scheme codes; "
                        f"{len(master_codes - codes)} master schemes without rows; "
                        f"{len(codes - master_codes)} codes absent from master.")
    return "\n".join([
        "# Day 2 — Cleaning and Reconciliation Summary", "",
        "Generated by `data_cleaning.py`. Raw CSV files are read-only and were not modified.", "",
        "## Row reconciliation", "",
        _markdown_table(
            ["Source file", "Source", "Cleaned", "Rejected", "Exact duplicates", "Business-key duplicates", "NAV forward-filled"],
            rows,
        ), "",
        "Rejected rows are retained in `data/processed/rejected/` with `_reject_reason`; original input rows remain in `data/raw/`.", "",
        "## Rejection details", "", *(reasons or ["No records were rejected."]), "",
        "## Validation decisions", "",
        "- NAV rows are sorted by scheme/date. Only missing NAV cells on an existing row may be forward-filled within the same scheme; no dates are generated. A missing first observation, malformed value, invalid date/identifier, or NAV ≤ 0 is rejected.",
        "- Transaction types are normalized to `SIP`, `Lumpsum`, or `Redemption`; KYC values are restricted to the observed source labels `Verified` and `Pending`. Amounts must be positive.",
        "- `expense_ratio_pct` is stored in percentage points (observed source range "
        f"{expense.min():.2f}–{expense.max():.2f}); the requested validation interval is 0.1–2.5 percent.",
        "- Fund-house AUM's crore and lakh-crore columns are cross-checked using 1 lakh crore = 100,000 crore (0.01 crore tolerance).",
        "- Statistical performance outliers are review flags only; valid extreme values are not removed.",
        "- The 12 initial `monthly_sip_inflows.yoy_growth_pct` nulls are retained because a prior-year comparison may not exist at the beginning of the series.",
        "- Transaction records have no source transaction identifier. Exact duplicate rows can be removed, but repeated investor/date/scheme/type/amount combinations are not assumed to be duplicates.",
        "- Month-level source records are represented as the first calendar day of their month; that date is a month key, not an observed daily event.",
        "", "## Scheme-code coverage after cleaning", "", *coverage, "",
        "## Performance statistical review", "", *(outliers or ["No performance metrics fell outside the 1.5×IQR review range."]), "",
        "## Source coverage and known limitations", "",
        "- The ten supplied base CSVs are the sources processed; generated `mfapi_live_nav/` downloads are outside this ten-source Day 2 set.",
        "- `scheme_performance.csv` has no as-of date. Its return and risk values are loaded as undated snapshots; no date is fabricated.",
        "- Fund-house AUM is observed at quarterly date/fund-house grain. Scheme AUM comes from the undated performance snapshot and remains a separate grain in `fact_aum`.",
        "- Portfolio holdings cover only the schemes present in the source; missing holdings are not fabricated.",
        "",
    ])


def run_cleaning(raw_dir: Path = RAW_DIR, processed_dir: Path = PROCESSED_DIR) -> tuple[dict[str, pd.DataFrame], dict[str, dict[str, Any]]]:
    missing = [raw_dir / filename for filename in DATASETS.values() if not (raw_dir / filename).is_file()]
    if missing:
        raise FileNotFoundError("Required raw CSV files are missing:\n" + "\n".join(f"  - {path}" for path in missing))

    processed_dir.mkdir(parents=True, exist_ok=True)
    rejected_dir = processed_dir / "rejected"
    rejected_dir.mkdir(parents=True, exist_ok=True)
    cleaned_frames: dict[str, pd.DataFrame] = {}
    stats_by_name: dict[str, dict[str, Any]] = {}

    for name, filename in DATASETS.items():
        raw = pd.read_csv(raw_dir / filename, dtype={"amfi_code": "string", "investor_id": "string"}, low_memory=False)
        cleaned, rejected, stats = clean_dataset(name, raw)
        cleaned.to_csv(processed_dir / filename, index=False)
        rejected.to_csv(rejected_dir / filename, index=False)
        cleaned_frames[name] = cleaned
        stats_by_name[name] = stats
        print(f"{filename}: source={stats['source_rows']:,}, cleaned={stats['cleaned_rows']:,}, rejected={stats['rejected_rows']:,}")

    report = build_cleaning_report(stats_by_name, cleaned_frames)
    REPORT_PATH.parent.mkdir(parents=True, exist_ok=True)
    REPORT_PATH.write_text(report, encoding="utf-8")
    print(f"Wrote {REPORT_PATH}")
    return cleaned_frames, stats_by_name


def main() -> int:
    try:
        run_cleaning()
    except (FileNotFoundError, KeyError, ValueError, OSError) as error:
        print(f"Data cleaning failed: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
