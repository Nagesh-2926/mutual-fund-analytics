# AMFI Scheme-Code Validation

## Internal CSV consistency

A scheme code acts as a key that connects a scheme in the master table to that scheme's observations in related tables. The local comparisons below do **not** prove that the supplied mapping is the same as the current public MFapi.in mapping.

| Table | Unique codes | Codes also in fund master | Master codes missing here | Codes absent from master |
| --- | --- | --- | --- | --- |
| nav_history | 40 | 40 | 0 | 0 |
| scheme_performance | 40 | 40 | 0 | 0 |
| investor_transactions | 40 | 40 | 0 | 0 |

- Duplicate `(amfi_code, date)` pairs in NAV history: **0**.
- Link path: `fund_master.amfi_code` → `nav_history.amfi_code` → `scheme_performance.amfi_code` and `investor_transactions.amfi_code`.
- Descriptive facts such as fund house, category, risk label, and scheme name come from the relevant columns; they are not decoded from digits in the scheme code.

## Live API identity

Checked at **2026-12-18T15:42:20.376836+00:00** using MFapi.in. A valid HTTP response is not enough: code and returned fund name must both match.

### Requested NAV downloads

| Code | Intended scheme | API scheme name | API fund house | Identity check | Rows saved | NAV anomalies |
| --- | --- | --- | --- | --- | --- | --- |
| 119018 | HDFC Top 100 Direct Plan - Growth | HDFC Large Cap Fund - Direct Plan - Growth Option | HDFC Mutual Fund | PASS | 3436 | None detected |
| 119598 | SBI Bluechip / SBI Large Cap Direct Plan - Growth | SBI Large Cap Fund - Direct Plan - Growth | SBI Mutual Fund | PASS | 3445 | None detected |
| 120586 | ICICI Prudential Bluechip / Large Cap Direct Plan - Growth | ICICI Prudential Large Cap Fund (erstwhile Bluechip Fund) - Direct Plan - Growth | ICICI Prudential Mutual Fund | PASS | 3435 | None detected |
| 118632 | Nippon India Large Cap Direct Plan - Growth | Nippon India Large Cap Fund - Direct Plan - Growth Option | Nippon India Mutual Fund | PASS | 3435 | None detected |
| 120465 | Axis Bluechip / Axis Large Cap Direct Plan - Growth | Axis Large Cap Fund - Direct Plan - Growth Option | Axis Mutual Fund | PASS | 3444 | 1 zero NAV value(s) preserved and flagged |
| 120152 | Kotak Bluechip / Kotak Large Cap Direct Plan - Growth | Kotak Large Cap Fund - Direct Plan - Growth | Kotak Mahindra Mutual Fund | PASS | 3434 | None detected |

### Earlier assignment-code checks (audit only; these rows are not downloaded under the intended label)

| Code | Intended label | Actual API scheme name | Actual API fund house | Result |
| --- | --- | --- | --- | --- |
| 125497 | HDFC Top 100 Direct Plan - Growth | SBI SMALL CAP FUND - Direct Plan - Growth | SBI Mutual Fund | MISMATCH |
| 119551 | SBI Bluechip Direct Growth | Aditya Birla Sun Life Banking & PSU Debt Fund - Direct Plan - IDCW-Re-investment | Aditya Birla Sun Life Mutual Fund | MISMATCH |
| 120503 | ICICI Prudential Bluechip Direct Growth | Axis ELSS- Tax Saver Fund - Direct Plan - Growth Option | Axis Mutual Fund | MISMATCH |
| 118632 | Nippon India Large Cap Direct Growth | Nippon India Large Cap Fund - Direct Plan - Growth Option | Nippon India Mutual Fund | MATCH |
| 119092 | Axis Bluechip Direct Growth | HDFC Money Market Fund - Direct Plan - Growth Option | HDFC Mutual Fund | MISMATCH |
| 120841 | Kotak Bluechip Direct Growth | Quant Mid Cap Fund - Direct Plan - Growth Option | quant Mutual Fund | MISMATCH |

The primary brief code **125497** fails the HDFC identity check: it currently returns **SBI Small Cap Fund - Direct Plan - Growth**. The download configuration therefore uses **119018**, whose API name is **HDFC Large Cap Fund - Direct Plan - Growth Option** (the current large-cap scheme corresponding to the HDFC Top 100 label). Code 125497 is audited above but its history is never saved as HDFC data.

AMFI scheme codes identify scheme/plan/option records; their digits do not encode fund house, category, or risk grade. The local CSV consistency check above and these live name checks answer different questions.
