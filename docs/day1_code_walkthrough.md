# Day 1 Code Walkthrough

This guide explains the implemented scripts in their execution order. The
phrases in backticks are the exact function or variable names to search for in
the Python files. Each bullet explains a meaningful code line or statement;
blank lines and punctuation-only formatting are not repeated.

## 1. Dataset guide: what is in the supplied files?

| File | Meaning | Example of how it connects |
|---|---|---|
| `01_fund_master.csv` | One row per scheme, with scheme name, fund house, category, subcategory, plan, launch date, benchmark, fees, minimum investments, manager, and risk label. | `amfi_code` is the proposed key used to connect scheme-level files. |
| `02_nav_history.csv` | A scheme's historical per-unit NAV observations. | Join its `amfi_code` to the master, then use `date` to order the time series. |
| `03_aum_by_fund_house.csv` | Assets under management and scheme counts by fund house and date. | Compare fund-house-level size over time; it is not one row per scheme. |
| `04_monthly_sip_inflows.csv` | Industry-level monthly SIP investment, accounts, assets, and year-over-year growth. | It is monthly aggregate data and has no scheme code. |
| `05_category_inflows.csv` | Monthly net inflow amounts by investment category. | Combine by month/category, not by scheme code. |
| `06_industry_folio_count.csv` | Monthly total and category-wise industry folio counts. | Use month/category for industry context; a folio is an account/holding record, not necessarily a unique person. |
| `07_scheme_performance.csv` | Scheme returns and risk/benchmark statistics. | Match its `amfi_code` to the master to describe each performance row. |
| `08_investor_transactions.csv` | Investor-level transactions, dates, amounts, scheme codes, and demographic/payment fields. | Its `amfi_code` connects a transaction to the scheme master. Treat this file as sensitive until publication permission is confirmed. |
| `09_portfolio_holdings.csv` | Stocks, sectors, weights, market values, and prices held by a scheme on a portfolio date. | One scheme can have many stock rows, so the scheme code repeats. |
| `10_benchmark_indices.csv` | Daily closing index values by date and index name. | The master contains a benchmark label; compare matching index/date series carefully. |

### A real-code example from these files

The supplied master contains code `119551` labeled “SBI Bluechip Fund - Regular
Plan - Growth.” The same code appears in the supplied NAV, performance, and
transaction files, so it is internally connected across those CSVs. However,
MFapi.in currently returns code `119551` as “Aditya Birla Sun Life Banking &
PSU Debt Fund - Direct Plan - IDCW-Re-investment.” The local consistency check
therefore passes while the public name identity does not. This is why the two
checks must never be treated as interchangeable.

## 2. Essential beginner terms

- **Python library:** reusable code written by other developers. `pandas` gives
  us table and data-cleaning tools; `requests` sends web requests.
- **DataFrame:** a Pandas object shaped like a spreadsheet: rows are records,
  columns are fields. For example, `fund_master` is a DataFrame with 40 rows
  and 15 columns.
- **Schema:** the table's column names and expected meanings/types. The
  `fund_master` schema includes `amfi_code`, `scheme_name`, and `risk_category`.
- **`.shape`:** returns `(row_count, column_count)`, so `(40, 15)` means 40
  schemes and 15 fields.
- **`.dtypes`:** displays the type Pandas inferred for each field. `int64` is
  whole-number data; `float64` is decimal data; `str` is text. Dates in the
  supplied files are initially read as strings and checked separately.
- **`.head()`:** returns the first five rows by default. It helps a person
  quickly inspect a sample; it does not prove that every row is valid.
- **Data ingestion:** loading source files into a program using a repeatable
  process. Here, `pd.read_csv()` is the ingestion step.
- **Data quality:** whether data is complete, valid, non-duplicated, and
  connected correctly enough for its intended use. A missing value can be
  expected; twelve missing beginning-of-series SIP growth values may mean that
  no prior-year comparison exists.
- **API:** a documented way for one program to request data from another. The
  script sends an HTTP GET request to MFapi.in.
- **JSON:** a text format made of named values and lists. MFapi's JSON response
  contains `meta` (scheme details), `data` (NAV rows), and `status`.
- **NAV:** Net Asset Value per mutual-fund unit. If a fund has a NAV of 100,
  one unit is valued at 100 currency units at that NAV date.
- **Git commit:** a saved local checkpoint of selected files. A **push** copies
  committed history to a configured remote such as GitHub.

## 3. `data_ingestion.py`, section by section and statement by statement

### Imports, paths, and configuration

- The first docstring states the script's purpose.
- `from __future__ import annotations` lets the file use modern-looking type
  hints without evaluating every annotation immediately.
- `math` checks whether a numeric value is finite; `sys` writes errors to the
  error stream and returns a process exit code.
- `Path` builds Windows-safe paths. `Any` types the small dictionaries used to
  collect issue details.
- `import pandas as pd` loads Pandas and gives it the conventional short name
  `pd`.
- `PROJECT_ROOT = Path(__file__).resolve().parent` finds the folder containing
  this script, rather than relying on whichever directory PowerShell is in.
- `RAW_DATA_DIR` and `REPORTS_DIR` build the input and report paths under that
  root.
- `DATASETS` maps stable logical names such as `fund_master` to actual CSV
  filenames. The loop can therefore load all ten files using one shared
  implementation.
- `NUMERIC_COLUMN_HINTS` helps notice a numeric field even if a malformed cell
  caused Pandas to read the entire column as text.
- `NON_NEGATIVE_COLUMN_HINTS` identifies fields where a negative value is
  usually suspicious, such as NAV or a minimum investment. Signed returns,
  alpha, drawdown, and net inflow are not automatically treated as invalid.
- `CODE_TABLES` names the related files whose `amfi_code` values are compared.

### `load_datasets(raw_dir=RAW_DATA_DIR)`

- The function builds a list of all required paths that do not exist.
- If any are missing, it raises one `FileNotFoundError` listing all of them.
  This is more helpful than failing on only the first absent CSV.
- The dictionary comprehension calls `pd.read_csv(path)` once for every
  configured file. Each resulting DataFrame is stored under its logical name.
- The `raw_dir` parameter is also used by the automated missing-file test; the
  real run uses the default project `data/raw` folder.

### `print_dataset_inspection(datasets)`

- The `for name, frame in datasets.items()` loop visits each named DataFrame.
- `frame.shape` prints rows and columns; `frame.columns` prints the actual
  headers; `frame.dtypes` shows Pandas' inferred type for each column.
- `frame.head()` selects the first five rows for a quick sample.
- For `investor_transactions`, the displayed sample is replaced by a same-sized
  table of `[redacted]` values. The actual column headers and five-row sample
  shape remain visible, but no transaction-level value is printed. The original
  DataFrame and CSV are unchanged.
- `to_string(index=False)` prints readable rows without Pandas' extra row-number
  column.

### Numeric and date checks

- `_is_numeric_candidate(column, series)` skips names containing `date` or
  `month`. It accepts a Pandas numeric type or a field whose name looks numeric.
- `inspect_numeric_values(frame)` checks each selected column using
  `pd.to_numeric(..., errors="coerce")`. Non-empty values that cannot be
  converted become `NaN` in this temporary result and are counted as conversion
  failures.
- `math.isfinite()` detects infinity and not-a-number values after conversion.
- For fields marked non-negative, `(converted < 0)` counts negative values.
  The function records counts only; it never edits source records.
- `inspect_dates(frame)` looks for names containing `date` or `month`,
  temporarily calls `pd.to_datetime(..., errors="coerce")`, and reports
  earliest/latest valid dates and unparseable non-empty rows.
- The temporary parsed result is never assigned back into the source DataFrame,
  so the CSV remains untouched.

### Scheme keys and Markdown helpers

- `_scheme_codes(frame)` returns a set of trimmed, non-empty string IDs. Sets
  make comparisons such as “codes in A but not B” direct and fast.
- `_markdown_table(headers, rows)` writes a Markdown header, divider, and row
  strings. It avoids adding another package just to format reports.

### `build_quality_report(datasets)`

- The function loops through all ten DataFrames and records each file's row
  count, column count, missing-cell count, and duplicate-full-row count.
- `frame.isna().sum()` counts missing values by column. It does not confuse a
  valid zero with a missing value.
- It calls the numeric and date check helpers and collects only reportable
  findings.
- The code creates `master_codes` and `nav_codes` sets, then compares them in
  both directions. `master_codes - nav_codes` means codes in the master with
  no NAV rows; the reverse subtraction finds NAV codes absent from the master.
- A separate `duplicated(subset=["amfi_code", "date"])` check catches two NAV
  records for the same scheme/date even if the rest of the rows differ.
- The classification loop reports actual distinct fund houses, categories,
  subcategories, and risk labels from the fund master.
- The holdings comparison counts schemes with holdings and missing holdings
  coverage. No holdings row is not automatically a bad scheme code.
- The final list assembles the checks and interpretation notes into Markdown.
  The current actual report is `reports/data_quality_summary.md`.

### `build_scheme_validation_report(datasets)` and `main()`

- `build_scheme_validation_report` compares master codes to NAV, performance,
  and transaction codes, then records duplicate NAV keys. It explains that
  matching IDs locally do not prove current public identity.
- `main()` loads the data, prints all previews, creates `reports/` if needed,
  and writes both Markdown reports with UTF-8 encoding.
- `if __name__ == "__main__":` runs `main()` only when this file is executed
  directly. `SystemExit` passes its return code back to PowerShell: 0 means
  success, non-zero means the operation failed.

## 4. `live_nav_fetch.py`, section by section and statement by statement

### Imports and request configuration

- `math` validates finite NAV numbers; `re` tokenizes names and makes safe
  filenames; `sys` prints errors; `time` supports retry delays.
- `datetime` and `timezone` create a UTC retrieval timestamp for each download.
- `Path` makes paths independent of the current terminal location.
- Pandas converts the API's list of NAV records into a DataFrame. `requests`
  makes HTTP calls.
- The imports from `data_ingestion` reuse the local code report and CSV loader
  instead of duplicating them.
- `BASE_URL` is the endpoint prefix. Adding a code creates a URL such as
  `https://api.mfapi.in/mf/119018`.
- `REQUEST_TIMEOUT_SECONDS = 20` means a stalled server does not block forever.
  `MAX_ATTEMPTS = 3` caps temporary retries.
- `SCHEMES` lists the six intended downloads with each code, label, and accepted
  name aliases. Accepted aliases allow historical names such as “Bluechip” and
  current names such as “Large Cap.”
- `ASSIGNMENT_CODE_CHECKS` records the original questioned codes separately.
  These checks report what each ID actually means; they never save a mismatched
  history under the intended name.
- `OUTPUT_COLUMNS` fixes the requested CSV field order and includes
  `retrieved_at_utc`.

### Errors and `fetch_json(scheme_code, session)`

- `SchemeIdentityError` is used for wrong IDs or names; `SchemeDataError` is
  used for malformed/invalid API data. Both errors tell the caller why a row was
  rejected.
- `session or requests.Session()` reuses one HTTP session for several calls.
- `client.get(url, timeout=20)` sends the GET request. A GET asks for data; it
  does not change the fund service.
- Timeout/connection failures and HTTP 429/5xx responses are retried up to the
  configured limit, with short increasing waits.
- `raise_for_status()` surfaces other HTTP failures (for example 404).
- `response.json()` parses JSON into Python dictionaries/lists. Invalid JSON
  causes a clear `SchemeDataError`; a non-object response is also rejected.

### Response identity checks

- `_validate_response_metadata(payload, requested_code)` requires API status
  `SUCCESS`, a metadata dictionary, a non-empty history list, the exact returned
  scheme code, and a non-empty scheme name.
- `_name_matches(...)` turns the name into lowercase word tokens and accepts
  only one complete configured alias group. This avoids loose substring checks.
- `validate_scheme_identity(...)` combines envelope/code validation with the
  expected-name check. A code can be real yet still fail because it belongs to
  a different scheme.

### `build_nav_frame(metadata, history, retrieved_at_utc)`

- The function requires fund-house metadata and both `date` and `nav` fields.
- `pd.to_datetime(..., format="%d-%m-%Y", errors="coerce")` parses MFapi's
  day-month-year strings. `pd.to_numeric(..., errors="coerce")` turns NAV text
  into decimal numbers.
- The function rejects missing/unparseable dates, non-numeric or non-finite
  NAVs, negative NAVs, and duplicate dates. It raises a clear error instead of
  writing an apparently good file.
- A zero NAV is numeric but anomalous for an active fund. The actual Axis
  response has one zero on 2013-04-07. The row is preserved, and
  `describe_nav_anomalies` flags it in both terminal output and the report.
- The result DataFrame repeats scheme code/name/fund house and retrieval time
  on every row, so a row remains identifiable after files are combined.
- Sorting by `date` makes the time series oldest-to-newest. No API rows are
  silently filtered out.

### Code audit, report, and `main()`

- `_safe_filename` turns the intended display label into a filesystem-safe
  name, so one CSV is created per scheme without punctuation in the filename.
- `_audit_assignment_codes` fetches the earlier IDs and records each returned
  name/fund house as MATCH, MISMATCH, or ERROR. It is an audit only.
- `write_validation_report` starts with local referential-integrity results,
  appends the most recent API result tables, and writes
  `reports/scheme_code_validation.md`.
- `main()` creates the output directory, loops over the six desired schemes,
  and validates each response before saving. Errors are reported per scheme so
  one failed endpoint does not hide the rest.
- Each valid scheme is saved to its own CSV. `pd.concat` combines successful
  DataFrames, `sort_values` orders the combined output, and `to_csv(index=False)`
  writes it without a redundant Pandas index column.
- The exact code/name audit also requests code `125497`. It is rejected for
  HDFC because MFapi currently says SBI Small Cap. Code `119018` is used for
  HDFC's current “HDFC Large Cap Fund - Direct Plan - Growth Option” record.
- The last `SystemExit(main())` returns a non-zero status if any intended NAV
  download fails, making failures visible in scripts and automated jobs.

## 5. AMFI codes, actual checks, and safe next commands

An AMFI scheme code identifies a specific scheme/plan/option record. Do not
infer fund house, category, or risk from the digits. Use descriptive columns
and verify the code-to-name response.

Two independent questions are answered:

1. **Internal integrity:** do supplied master codes occur in the local NAV,
   performance, and transaction tables? In this dataset, all 40 unique master
   codes occur in each of those three tables.
2. **Live identity:** does the public API name the intended scheme for a code?
   Code `125497` fails the HDFC test and currently names SBI Small Cap. Current
   API code `119018` names HDFC Large Cap Direct Growth. These results are in
   `reports/scheme_code_validation.md`.

From Windows PowerShell, in the project directory:

```powershell
py -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python data_ingestion.py
python live_nav_fetch.py
python -m unittest discover -s tests -v
python -m py_compile data_ingestion.py live_nav_fetch.py
```

Git first records a selected snapshot with `git commit -m "Day 1: Data
ingestion complete"`. The later `git push` sends that snapshot to the GitHub
remote. The `.gitignore` excludes `data/raw/` and `data/processed/`, so the raw
investor transactions are not included by default. Always inspect
`git status --short` before staging or pushing.
