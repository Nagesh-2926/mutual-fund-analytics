"""Fetch verified Direct Growth NAV histories from MFapi.in."""

from __future__ import annotations

import math
import re
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import pandas as pd
import requests

from data_ingestion import build_scheme_validation_report, load_datasets


PROJECT_ROOT = Path(__file__).resolve().parent
OUTPUT_DIR = PROJECT_ROOT / "data" / "raw" / "mfapi_live_nav"
REPORTS_DIR = PROJECT_ROOT / "reports"
BASE_URL = "https://api.mfapi.in/mf"
REQUEST_TIMEOUT_SECONDS = 20
MAX_ATTEMPTS = 3

# 125497 was supplied for HDFC Top 100, but MFapi currently identifies it as
# SBI Small Cap. The current HDFC large-cap Direct Growth code is 119018.
SCHEMES = (
    {
        "code": "119018",
        "label": "HDFC Top 100 Direct Plan - Growth",
        "expected_name_groups": (("hdfc", "top", "100"), ("hdfc", "large", "cap")),
    },
    {
        "code": "119598",
        "label": "SBI Bluechip / SBI Large Cap Direct Plan - Growth",
        "expected_name_groups": (("sbi", "bluechip"), ("sbi", "large", "cap")),
    },
    {
        "code": "120586",
        "label": "ICICI Prudential Bluechip / Large Cap Direct Plan - Growth",
        "expected_name_groups": (
            ("icici", "prudential", "bluechip"),
            ("icici", "prudential", "large", "cap"),
        ),
    },
    {
        "code": "118632",
        "label": "Nippon India Large Cap Direct Plan - Growth",
        "expected_name_groups": (("nippon", "india", "large", "cap"),),
    },
    {
        "code": "120465",
        "label": "Axis Bluechip / Axis Large Cap Direct Plan - Growth",
        "expected_name_groups": (("axis", "bluechip"), ("axis", "large", "cap")),
    },
    {
        "code": "120152",
        "label": "Kotak Bluechip / Kotak Large Cap Direct Plan - Growth",
        "expected_name_groups": (("kotak", "bluechip"), ("kotak", "large", "cap")),
    },
)

# These are the earlier brief IDs, each checked against the fund label it claimed.
ASSIGNMENT_CODE_CHECKS = (
    {
        "code": "125497",
        "intended_label": "HDFC Top 100 Direct Plan - Growth",
        "expected_name_groups": (("hdfc", "top", "100"), ("hdfc", "large", "cap")),
    },
    {
        "code": "119551",
        "intended_label": "SBI Bluechip Direct Growth",
        "expected_name_groups": (("sbi", "bluechip"), ("sbi", "large", "cap")),
    },
    {
        "code": "120503",
        "intended_label": "ICICI Prudential Bluechip Direct Growth",
        "expected_name_groups": (("icici", "prudential", "bluechip"), ("icici", "prudential", "large", "cap")),
    },
    {
        "code": "118632",
        "intended_label": "Nippon India Large Cap Direct Growth",
        "expected_name_groups": (("nippon", "india", "large", "cap"),),
    },
    {
        "code": "119092",
        "intended_label": "Axis Bluechip Direct Growth",
        "expected_name_groups": (("axis", "bluechip"), ("axis", "large", "cap")),
    },
    {
        "code": "120841",
        "intended_label": "Kotak Bluechip Direct Growth",
        "expected_name_groups": (("kotak", "bluechip"), ("kotak", "large", "cap")),
    },
)

OUTPUT_COLUMNS = [
    "scheme_code",
    "scheme_name",
    "fund_house",
    "date",
    "nav",
    "retrieved_at_utc",
]


class SchemeIdentityError(ValueError):
    """Raised when an API code does not identify the expected mutual-fund scheme."""


class SchemeDataError(ValueError):
    """Raised when an API response is incomplete or contains invalid NAV history."""


def fetch_json(scheme_code: str) -> dict[str, Any]:
    """GET one MFapi endpoint, retrying timeouts and temporary server errors."""
    url = f"{BASE_URL}/{scheme_code}"

    for attempt in range(MAX_ATTEMPTS):
        try:
            response = requests.get(url, timeout=REQUEST_TIMEOUT_SECONDS)
        except (requests.Timeout, requests.ConnectionError):
            if attempt == MAX_ATTEMPTS - 1:
                raise
            time.sleep(2**attempt)
            continue

        if response.status_code == 429 or response.status_code >= 500:
            if attempt == MAX_ATTEMPTS - 1:
                response.raise_for_status()
            time.sleep(2**attempt)
            continue

        response.raise_for_status()
        try:
            payload = response.json()
        except ValueError as error:
            raise SchemeDataError(f"MFapi returned invalid JSON for code {scheme_code}.") from error
        if not isinstance(payload, dict):
            raise SchemeDataError(f"MFapi response for code {scheme_code} is not a JSON object.")
        return payload

    raise SchemeDataError(f"MFapi request did not complete for code {scheme_code}.")


def _validate_response_metadata(
    payload: dict[str, Any],
    requested_code: str,
) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    """Check the response envelope and confirm the API returned the requested code."""
    if str(payload.get("status", "")).strip().upper() != "SUCCESS":
        raise SchemeDataError(
            f"MFapi status for code {requested_code} was {payload.get('status')!r}, not SUCCESS."
        )

    metadata = payload.get("meta")
    history = payload.get("data")
    if not isinstance(metadata, dict):
        raise SchemeDataError(f"MFapi metadata is missing or invalid for code {requested_code}.")
    if not isinstance(history, list) or not history:
        raise SchemeDataError(f"MFapi NAV history is empty or invalid for code {requested_code}.")

    returned_code = str(metadata.get("scheme_code", "")).strip()
    if returned_code != str(requested_code):
        raise SchemeIdentityError(
            f"Requested scheme code {requested_code}, but MFapi returned code {returned_code!r}."
        )
    if not str(metadata.get("scheme_name", "")).strip():
        raise SchemeDataError(f"MFapi scheme name is missing for code {requested_code}.")
    return metadata, history


def _name_matches(scheme_name: str, expected_name_groups: tuple[tuple[str, ...], ...]) -> bool:
    """Match one of the allowed name aliases by complete word tokens."""
    words = set(re.findall(r"[a-z0-9]+", scheme_name.casefold()))
    return any(set(group).issubset(words) for group in expected_name_groups)


def validate_scheme_identity(
    payload: dict[str, Any],
    requested_code: str,
    expected_name_groups: tuple[tuple[str, ...], ...],
) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    """Reject valid codes whose API scheme name does not match the intended fund."""
    metadata, history = _validate_response_metadata(payload, requested_code)
    actual_name = str(metadata["scheme_name"]).strip()
    if not _name_matches(actual_name, expected_name_groups):
        expected = " OR ".join(" ".join(group) for group in expected_name_groups)
        raise SchemeIdentityError(
            f"Scheme code {requested_code} mismatch: expected name containing "
            f"[{expected}], but MFapi returned {actual_name!r}."
        )
    return metadata, history


def build_nav_frame(
    metadata: dict[str, Any],
    history: list[dict[str, Any]],
    retrieved_at_utc: str,
) -> pd.DataFrame:
    """Convert validated API NAV records to typed, chronologically sorted rows."""
    fund_house = str(metadata.get("fund_house", "")).strip()
    if not fund_house:
        raise SchemeDataError("MFapi fund-house metadata is missing.")

    frame = pd.DataFrame(history)
    if not {"date", "nav"}.issubset(frame.columns):
        raise SchemeDataError("MFapi NAV records must contain both date and nav fields.")

    parsed_dates = pd.to_datetime(frame["date"], format="%d-%m-%Y", errors="coerce")
    parsed_nav = pd.to_numeric(frame["nav"], errors="coerce")
    invalid_dates = int(parsed_dates.isna().sum())
    invalid_nav = int(parsed_nav.isna().sum())
    non_finite_nav = int(
        parsed_nav.dropna().map(lambda value: not math.isfinite(float(value))).sum()
    )
    negative_nav = int((parsed_nav.dropna() < 0).sum())
    if invalid_dates or invalid_nav or non_finite_nav or negative_nav:
        raise SchemeDataError(
            "Invalid NAV history values: "
            f"{invalid_dates} invalid dates, {invalid_nav} non-numeric NAVs, "
            f"{non_finite_nav} non-finite NAVs, {negative_nav} negative NAVs."
        )
    if parsed_dates.duplicated().any():
        raise SchemeDataError("MFapi returned duplicate NAV dates for one scheme.")

    result = pd.DataFrame(
        {
            "scheme_code": str(metadata["scheme_code"]),
            "scheme_name": str(metadata["scheme_name"]).strip(),
            "fund_house": fund_house,
            "date": parsed_dates,
            "nav": parsed_nav.astype(float),
            "retrieved_at_utc": retrieved_at_utc,
        }
    )
    return result.sort_values("date").reset_index(drop=True)[OUTPUT_COLUMNS]


def describe_nav_anomalies(frame: pd.DataFrame) -> str:
    """Describe numeric zero NAV values without removing the API's source rows."""
    zero_count = int((frame["nav"] == 0).sum())
    if zero_count:
        return f"{zero_count} zero NAV value(s) preserved and flagged"
    return "None detected"


def _safe_filename(label: str) -> str:
    """Convert a human-readable scheme label into a filesystem-safe slug."""
    slug = re.sub(r"[^a-z0-9]+", "_", label.casefold()).strip("_")
    return slug


def _audit_assignment_codes(
    cached_payloads: dict[str, dict[str, Any]],
) -> list[dict[str, str]]:
    """Check the earlier brief IDs and record name mismatches without saving their NAVs."""
    results: list[dict[str, str]] = []
    for check in ASSIGNMENT_CODE_CHECKS:
        code = check["code"]
        try:
            payload = cached_payloads.get(code)
            if payload is None:
                payload = fetch_json(code)
                cached_payloads[code] = payload
            metadata, _ = _validate_response_metadata(payload, code)
            name = str(metadata["scheme_name"]).strip()
            status = "MATCH" if _name_matches(name, check["expected_name_groups"]) else "MISMATCH"
            results.append(
                {
                    "code": code,
                    "intended": check["intended_label"],
                    "returned": name,
                    "fund_house": str(metadata.get("fund_house", "not supplied")),
                    "result": status,
                }
            )
        except (requests.RequestException, SchemeDataError, SchemeIdentityError) as error:
            results.append(
                {
                    "code": code,
                    "intended": check["intended_label"],
                    "returned": "not available",
                    "fund_house": "not available",
                    "result": f"ERROR: {error}",
                }
            )
    return results


def _markdown_table(headers: list[str], rows: list[list[str]]) -> str:
    lines = [
        "| " + " | ".join(headers) + " |",
        "| " + " | ".join("---" for _ in headers) + " |",
    ]
    lines.extend("| " + " | ".join(row) + " |" for row in rows)
    return "\n".join(lines)


def write_validation_report(
    fetch_results: list[dict[str, str]],
    assignment_checks: list[dict[str, str]],
) -> None:
    """Combine local CSV consistency with the latest live API identity checks."""
    try:
        local_report = build_scheme_validation_report(load_datasets())
        local_report = local_report.split("## Live API identity", maxsplit=1)[0].rstrip()
    except FileNotFoundError as error:
        local_report = (
            "# AMFI Scheme-Code Validation\n\n"
            f"Local CSV consistency could not be checked: `{error}`"
        )

    fetch_rows = [
        [
            item["code"],
            item["intended"],
            item["returned"],
            item["fund_house"],
            item["result"],
            item["rows"],
            item["nav_anomalies"],
        ]
        for item in fetch_results
    ]
    assignment_rows = [
        [
            item["code"],
            item["intended"],
            item["returned"],
            item["fund_house"],
            item["result"],
        ]
        for item in assignment_checks
    ]
    report = "\n".join(
        [
            local_report,
            "",
            "## Live API identity",
            "",
            f"Checked at **{datetime.now(timezone.utc).isoformat()}** using MFapi.in. "
            "A valid HTTP response is not enough: code and returned fund name must both match.",
            "",
            "### Requested NAV downloads",
            "",
            _markdown_table(
                [
                    "Code",
                    "Intended scheme",
                    "API scheme name",
                    "API fund house",
                    "Identity check",
                    "Rows saved",
                    "NAV anomalies",
                ],
                fetch_rows or [["—", "No schemes configured", "—", "—", "—", "0", "—"]],
            ),
            "",
            "### Earlier assignment-code checks (audit only; these rows are not downloaded under the intended label)",
            "",
            _markdown_table(
                ["Code", "Intended label", "Actual API scheme name", "Actual API fund house", "Result"],
                assignment_rows,
            ),
            "",
            "The primary brief code **125497** fails the HDFC identity check: it currently returns "
            "**SBI Small Cap Fund - Direct Plan - Growth**. The download configuration therefore "
            "uses **119018**, whose API name is **HDFC Large Cap Fund - Direct Plan - Growth Option** "
            "(the current large-cap scheme corresponding to the HDFC Top 100 label). Code 125497 "
            "is audited above but its history is never saved as HDFC data.",
            "",
            "AMFI scheme codes identify scheme/plan/option records; their digits do not encode "
            "fund house, category, or risk grade. The local CSV consistency check above and these "
            "live name checks answer different questions.",
            "",
        ]
    )
    REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    (REPORTS_DIR / "scheme_code_validation.md").write_text(report, encoding="utf-8")


def main() -> int:
    """Fetch each intended scheme independently and save only validated histories."""
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    cached_payloads: dict[str, dict[str, Any]] = {}
    successful_frames: list[pd.DataFrame] = []
    fetch_results: list[dict[str, str]] = []
    failures: list[str] = []

    for scheme in SCHEMES:
        code = scheme["code"]
        try:
            payload = fetch_json(code)
            cached_payloads[code] = payload
            metadata, history = validate_scheme_identity(
                payload,
                code,
                scheme["expected_name_groups"],
            )
            retrieved_at = datetime.now(timezone.utc).isoformat()
            frame = build_nav_frame(metadata, history, retrieved_at)
            filename = f"scheme_{code}_{_safe_filename(scheme['label'])}.csv"
            frame.to_csv(OUTPUT_DIR / filename, index=False)
            successful_frames.append(frame)
            nav_anomalies = describe_nav_anomalies(frame)
            fetch_results.append(
                {
                    "code": code,
                    "intended": scheme["label"],
                    "returned": str(metadata["scheme_name"]),
                    "fund_house": str(metadata["fund_house"]),
                    "result": "PASS",
                    "rows": str(len(frame)),
                    "nav_anomalies": nav_anomalies,
                }
            )
            print(f"Saved {len(frame):,} NAV rows for code {code}: {metadata['scheme_name']}")
            if nav_anomalies != "None detected":
                print(f"WARNING: code {code}: {nav_anomalies}.")
        except (
            requests.RequestException,
            SchemeDataError,
            SchemeIdentityError,
            OSError,
        ) as error:
            message = f"Code {code} ({scheme['label']}): {error}"
            failures.append(message)
            fetch_results.append(
                {
                    "code": code,
                    "intended": scheme["label"],
                    "returned": "not saved",
                    "fund_house": "not saved",
                    "result": f"FAIL: {error}",
                    "rows": "0",
                    "nav_anomalies": "Not checked",
                }
            )
            print(message, file=sys.stderr)

    if successful_frames:
        combined = pd.concat(successful_frames, ignore_index=True)
        combined = combined.sort_values(["scheme_code", "date"]).reset_index(drop=True)
        combined.to_csv(OUTPUT_DIR / "all_schemes_nav.csv", index=False)
        print(f"Saved combined history with {len(combined):,} rows.")

    assignment_checks = _audit_assignment_codes(cached_payloads)
    write_validation_report(fetch_results, assignment_checks)
    print(f"Wrote {REPORTS_DIR / 'scheme_code_validation.md'}")

    if failures:
        print("One or more requested downloads failed; see the report above.", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())