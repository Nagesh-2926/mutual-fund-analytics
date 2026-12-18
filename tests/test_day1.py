"""Offline tests for local-file checks and MFapi scheme-identity safeguards."""

import io
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path

import pandas as pd

from data_ingestion import DATASETS, load_datasets, print_dataset_inspection
from live_nav_fetch import (
    SchemeDataError,
    SchemeIdentityError,
    build_nav_frame,
    describe_nav_anomalies,
    validate_scheme_identity,
)


class DatasetLoadingTests(unittest.TestCase):
    def test_missing_files_are_reported_together(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            with self.assertRaises(FileNotFoundError) as raised:
                load_datasets(Path(temporary_directory))

        message = str(raised.exception)
        self.assertIn(DATASETS["fund_master"], message)
        self.assertIn(DATASETS["investor_transactions"], message)

    def test_transaction_preview_redacts_every_row_value(self) -> None:
        transactions = pd.DataFrame(
            {
                "investor_id": ["private-investor-id"],
                "amount_inr": [987654],
                "transaction_type": ["SIP"],
            }
        )
        output = io.StringIO()

        with redirect_stdout(output):
            print_dataset_inspection({"investor_transactions": transactions})

        self.assertIn("[redacted]", output.getvalue())
        self.assertNotIn("private-investor-id", output.getvalue())
        self.assertNotIn("987654", output.getvalue())


class SchemeIdentityTests(unittest.TestCase):
    def setUp(self) -> None:
        self.hdfc_large_cap_payload = {
            "status": "SUCCESS",
            "meta": {
                "scheme_code": 119018,
                "scheme_name": "HDFC Large Cap Fund - Direct Plan - Growth Option",
                "fund_house": "HDFC Mutual Fund",
            },
            "data": [{"date": "18-12-2026", "nav": "100.25"}],
        }

    def test_current_hdfc_large_cap_alias_is_accepted(self) -> None:
        metadata, history = validate_scheme_identity(
            self.hdfc_large_cap_payload,
            "119018",
            (("hdfc", "top", "100"), ("hdfc", "large", "cap")),
        )

        self.assertEqual(metadata["scheme_code"], 119018)
        self.assertEqual(len(history), 1)

    def test_code_for_another_fund_is_rejected(self) -> None:
        wrong_fund_payload = {
            **self.hdfc_large_cap_payload,
            "meta": {
                "scheme_code": 125497,
                "scheme_name": "SBI Small Cap Fund - Direct Plan - Growth",
                "fund_house": "SBI Mutual Fund",
            },
        }

        with self.assertRaisesRegex(SchemeIdentityError, "mismatch"):
            validate_scheme_identity(
                wrong_fund_payload,
                "125497",
                (("hdfc", "top", "100"), ("hdfc", "large", "cap")),
            )

    def test_returned_code_must_match_requested_code(self) -> None:
        with self.assertRaisesRegex(SchemeIdentityError, "Requested scheme code"):
            validate_scheme_identity(
                self.hdfc_large_cap_payload,
                "125497",
                (("hdfc", "large", "cap"),),
            )

    def test_invalid_nav_value_is_rejected(self) -> None:
        with self.assertRaisesRegex(SchemeDataError, "Invalid NAV history"):
            build_nav_frame(
                self.hdfc_large_cap_payload["meta"],
                [{"date": "18-12-2026", "nav": "not-a-number"}],
                "2026-12-18T00:00:00+00:00",
            )

    def test_nav_records_are_sorted_and_numeric(self) -> None:
        result = build_nav_frame(
            self.hdfc_large_cap_payload["meta"],
            [
                {"date": "18-12-2026", "nav": "100.25"},
                {"date": "17-12-2026", "nav": "99.75"},
            ],
            "2026-12-18T00:00:00+00:00",
        )

        self.assertEqual(result["date"].dt.strftime("%Y-%m-%d").tolist(), ["2026-12-17", "2026-12-18"])
        self.assertEqual(result["nav"].tolist(), [99.75, 100.25])

    def test_zero_nav_is_preserved_and_flagged(self) -> None:
        result = build_nav_frame(
            self.hdfc_large_cap_payload["meta"],
            [{"date": "18-12-2026", "nav": "0.00000"}],
            "2026-12-18T00:00:00+00:00",
        )

        self.assertEqual(result["nav"].tolist(), [0.0])
        self.assertEqual(describe_nav_anomalies(result), "1 zero NAV value(s) preserved and flagged")


if __name__ == "__main__":
    unittest.main()