"""Focused cleaning, database-integrity, and query tests for Day 2."""

import sqlite3
import tempfile
import unittest
from pathlib import Path

import pandas as pd

from data_cleaning import PROCESSED_DIR, clean_dataset, run_cleaning
from data_dictionary import build_dictionary
from database_loader import load_database


ROOT = Path(__file__).resolve().parents[1]


class CleaningRuleTests(unittest.TestCase):
    def test_nav_forward_fill_is_limited_to_existing_rows_of_same_scheme(self) -> None:
        source = pd.DataFrame({
            "amfi_code": [101, 101, 202, 202],
            "date": ["2024-01-01", "2024-01-02", "2024-01-01", "2024-01-02"],
            "nav": [10.0, None, None, 20.0],
        })

        cleaned, rejected, stats = clean_dataset("nav_history", source)

        scheme_one = cleaned.loc[cleaned["amfi_code"] == 101, "nav"].tolist()
        scheme_two = cleaned.loc[cleaned["amfi_code"] == 202, "nav"].tolist()
        self.assertEqual(scheme_one, [10.0, 10.0])
        self.assertEqual(scheme_two, [20.0])
        self.assertEqual(stats["nav_values_forward_filled"], 1)
        self.assertEqual(len(rejected), 1)
        self.assertIn("missing_nav_without_prior_value", rejected["_reject_reason"].iloc[0])

    def test_nav_duplicate_business_keys_and_nonpositive_values_are_rejected(self) -> None:
        source = pd.DataFrame({
            "amfi_code": [101, 101, 101],
            "date": ["2024-01-01", "2024-01-01", "2024-01-02"],
            "nav": [10.0, 11.0, 0.0],
        })

        cleaned, rejected, stats = clean_dataset("nav_history", source)

        self.assertEqual(len(cleaned), 1)
        self.assertEqual(len(rejected), 2)
        self.assertEqual(stats["business_key_duplicates_removed"], 1)
        self.assertTrue(any("nav_not_positive" in value for value in rejected["_reject_reason"]))

    def test_transactions_normalize_known_labels_and_reject_unknown_kyc(self) -> None:
        source = pd.DataFrame({
            "investor_id": ["inv-1", "inv-2", "inv-3"],
            "transaction_date": ["2024-01-01"] * 3,
            "amfi_code": [101, 101, 101],
            "transaction_type": ["  systematic investment plan ", "LUMP SUM", "SIP"],
            "amount_inr": [1000, 2000, 0],
            "state": ["State"] * 3,
            "city": ["City"] * 3,
            "city_tier": ["T30"] * 3,
            "age_group": ["26-35"] * 3,
            "gender": ["Female"] * 3,
            "annual_income_lakh": [10.0] * 3,
            "payment_mode": ["UPI"] * 3,
            "kyc_status": ["verified", "Pending", "Approved"],
        })

        cleaned, rejected, _stats = clean_dataset("investor_transactions", source)

        self.assertEqual(cleaned["transaction_type"].tolist(), ["SIP", "Lumpsum"])
        self.assertEqual(cleaned["kyc_status"].tolist(), ["Verified", "Pending"])
        self.assertEqual(len(rejected), 1)
        self.assertIn("unknown_kyc_status", rejected["_reject_reason"].iloc[0])
        self.assertIn("amount_inr_not_positive", rejected["_reject_reason"].iloc[0])

    def test_performance_expense_ratio_is_percentage_points(self) -> None:
        source = pd.read_csv(ROOT / "data" / "raw" / "07_scheme_performance.csv").head(1).copy()
        source["expense_ratio_pct"] = 0.55
        cleaned, rejected, _stats = clean_dataset("scheme_performance", source)
        self.assertEqual(len(cleaned), 1)
        self.assertTrue(rejected.empty)

        source["expense_ratio_pct"] = 0.0055
        cleaned, rejected, _stats = clean_dataset("scheme_performance", source)
        self.assertTrue(cleaned.empty)
        self.assertIn("expense_ratio_pct_outside_0.1_to_2.5_percent", rejected["_reject_reason"].iloc[0])

    def test_performance_malformed_return_is_rejected(self) -> None:
        source = pd.read_csv(ROOT / "data" / "raw" / "07_scheme_performance.csv").head(1).copy()
        source["return_3yr_pct"] = "not-numeric"
        cleaned, rejected, _stats = clean_dataset("scheme_performance", source)
        self.assertTrue(cleaned.empty)
        self.assertIn("invalid_numeric:return_3yr_pct", rejected["_reject_reason"].iloc[0])

    def test_fund_house_aum_units_must_reconcile(self) -> None:
        source = pd.DataFrame({
            "date": ["2025-12-31"],
            "fund_house": ["Example Mutual Fund"],
            "aum_lakh_crore": [1.0],
            "aum_crore": [100000],
            "num_schemes": [10],
        })
        cleaned, rejected, _stats = clean_dataset("aum_by_fund_house", source)
        self.assertEqual(len(cleaned), 1)
        self.assertTrue(rejected.empty)

        source.loc[0, "aum_crore"] = 100001
        cleaned, rejected, _stats = clean_dataset("aum_by_fund_house", source)
        self.assertTrue(cleaned.empty)
        self.assertIn("aum_crore_and_lakh_crore_inconsistent", rejected["_reject_reason"].iloc[0])


class DatabaseIntegrationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        run_cleaning()
        cls.temporary_directory = tempfile.TemporaryDirectory()
        cls.database_path = Path(cls.temporary_directory.name) / "day2_test.db"
        cls.result = load_database(
            database_path=cls.database_path,
            report_path=None,
        )

    @classmethod
    def tearDownClass(cls) -> None:
        cls.temporary_directory.cleanup()

    def test_clean_csvs_and_database_counts_reconcile(self) -> None:
        self.assertEqual(len(self.result["query_results"]), 10)
        self.assertTrue(all(name.startswith("Query ") for name, _count in self.result["query_results"]))
        self.assertFalse(self.result["foreign_key_errors"])
        self.assertEqual(self.result["table_counts"]["fact_nav"], 46000)
        self.assertEqual(self.result["table_counts"]["fact_transactions"], 32778)
        self.assertEqual(self.result["table_counts"]["fact_aum"], 130)

        processed = pd.read_csv(PROCESSED_DIR / "02_nav_history.csv")
        self.assertTrue(pd.to_datetime(processed["date"], errors="coerce").notna().all())
        self.assertTrue((processed["nav"] > 0).all())
        transactions = pd.read_csv(PROCESSED_DIR / "08_investor_transactions.csv")
        self.assertTrue((transactions["amount_inr"] > 0).all())
        self.assertEqual(set(transactions["transaction_type"]), {"SIP", "Lumpsum", "Redemption"})
        self.assertEqual(set(transactions["kyc_status"]), {"Verified", "Pending"})
        self.assertTrue((pd.read_csv(PROCESSED_DIR / "07_scheme_performance.csv")["expense_ratio_pct"].between(0.1, 2.5)).all())
        self.assertTrue(pd.to_numeric(pd.read_csv(PROCESSED_DIR / "07_scheme_performance.csv")["return_5yr_pct"], errors="coerce").notna().all())

        for filename, columns in {
            "01_fund_master.csv": ["launch_date"],
            "02_nav_history.csv": ["date"],
            "03_aum_by_fund_house.csv": ["date"],
            "04_monthly_sip_inflows.csv": ["month"],
            "05_category_inflows.csv": ["month"],
            "06_industry_folio_count.csv": ["month"],
            "08_investor_transactions.csv": ["transaction_date"],
            "09_portfolio_holdings.csv": ["portfolio_date"],
            "10_benchmark_indices.csv": ["date"],
        }.items():
            frame = pd.read_csv(PROCESSED_DIR / filename)
            for column in columns:
                self.assertTrue(pd.to_datetime(frame[column], errors="coerce").notna().all())

    def test_database_enforces_primary_foreign_and_business_keys(self) -> None:
        connection = sqlite3.connect(self.database_path)
        try:
            connection.execute("PRAGMA foreign_keys = ON")
            fund_key, date_key, nav = connection.execute(
                "SELECT fund_key, date_key, nav FROM fact_nav LIMIT 1"
            ).fetchone()
            with self.assertRaises(sqlite3.IntegrityError):
                connection.execute(
                    "INSERT INTO fact_nav (fund_key, date_key, nav) VALUES (?, ?, ?)",
                    (fund_key, date_key, nav),
                )
            with self.assertRaises(sqlite3.IntegrityError):
                connection.execute(
                    "INSERT INTO fact_nav (fund_key, date_key, nav) VALUES (?, ?, ?)",
                    (999999, date_key, nav),
                )
            house_key = connection.execute(
                "SELECT fund_house_key FROM dim_fund_house LIMIT 1"
            ).fetchone()[0]
            with self.assertRaises(sqlite3.IntegrityError):
                connection.execute(
                    "INSERT INTO dim_fund_house (fund_house_key, fund_house) VALUES (?, ?)",
                    (house_key, "Duplicate primary key"),
                )
        finally:
            connection.close()

    def test_dictionary_documents_source_and_database_fields(self) -> None:
        dictionary = build_dictionary(database_path=self.database_path)
        self.assertIn("`08_investor_transactions.csv`", dictionary)
        self.assertIn("`investor_id`", dictionary)
        self.assertIn("`fact_transactions`", dictionary)
        self.assertIn("`transaction_key`", dictionary)
        self.assertIn("`_reject_reason`", dictionary)

    def test_reloading_rebuilds_without_duplicate_rows(self) -> None:
        before = self.result["table_counts"]
        second = load_database(
            database_path=self.database_path,
            report_path=None,
        )
        self.assertEqual(second["table_counts"], before)
        self.assertEqual(len(second["query_results"]), 10)


if __name__ == "__main__":
    unittest.main()
