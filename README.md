# Mutual Fund Analytics — Day 1

Day 1 loads and inspects the ten supplied CSVs, writes local data-quality reports,
and downloads six correctly identified Direct Growth NAV histories from MFapi.in.
The source CSVs are never edited.

## Project layout

```text
mutual-fund-analytics/
├── data/
│   ├── raw/                  # Supplied CSVs and downloaded NAV; ignored by Git
│   └── processed/            # Reserved for later work
├── dashboard/                # Reserved for later work
├── docs/                     # Beginner-friendly walkthrough
├── notebooks/                # Reserved for later work
├── reports/                  # Generated Markdown reports
├── sql/                      # Reserved for later work
├── tests/                    # Focused offline checks
├── data_ingestion.py
├── live_nav_fetch.py
├── requirements.txt
└── README.md
```

## Requirements and Windows PowerShell setup

Use Python 3.10 or newer. From this project folder:

```powershell
py -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
```

If PowerShell blocks activation, run this once in the current terminal:

```powershell
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
.\.venv\Scripts\Activate.ps1
```

## Run and verify

```powershell
python data_ingestion.py
python live_nav_fetch.py
python -m unittest discover -s tests -v
python -m py_compile data_ingestion.py live_nav_fetch.py
```

`data_ingestion.py` prints each dataset's dimensions, types, and first rows.
For investor transactions, it retains the actual column headers but redacts
every sampled row value. It then writes `reports/data_quality_summary.md` and
the local referential-integrity section of `reports/scheme_code_validation.md`.

`live_nav_fetch.py` checks the API response status, returned code, fund name,
metadata, dates, and NAV values before it writes anything. Successful files are
saved under `data/raw/mfapi_live_nav/`. It also records code-identity checks in
`reports/scheme_code_validation.md`.

### Important live-code correction

The supplied endpoint `https://api.mfapi.in/mf/125497` currently identifies
**SBI Small Cap Fund - Direct Plan - Growth**, not HDFC Top 100. The script
deliberately rejects that code for HDFC and uses the current HDFC large-cap
Direct Growth entry, code **119018** (`HDFC Large Cap Fund - Direct Plan -
Growth Option`). The five comparison codes are 119598, 120586, 118632, 120465,
and 120152. The API's current returned names are checked on every run; a valid
number alone is never treated as proof of fund identity.

The local CSV's scheme-code mappings are internally consistent with its NAV,
performance, and transaction tables. This is separate from verifying that a
code still identifies the intended fund in MFapi.in. See both generated reports
for the live results and any exceptions.

## Data privacy and Git

All of `data/raw/` and `data/processed/` are excluded from Git. In particular,
`08_investor_transactions.csv` contains investor-level fields and must not be
published until its owner confirms that publication is permitted. The reports
contain aggregate counts and classification labels, not transaction rows.

Inspect the staged file list before committing:

```powershell
git status --short
git add .gitignore README.md requirements.txt data_ingestion.py live_nav_fetch.py docs reports tests dashboard notebooks sql data\raw\.gitkeep data\processed\.gitkeep
git status --short
git commit -m "Day 1: Data ingestion complete"
```

For a private GitHub repository, first confirm that `gh auth status` shows the
intended account and that the repository does not already exist. If no remote
is configured, create a private repository and push with:

```powershell
gh repo create mutual-fund-analytics --private --source=. --remote=origin --push
```

Never put an access token or password in a project file. Do not change an
existing remote without first reviewing it.

## Beginner concepts

- **CSV:** a plain-text table file, similar to a spreadsheet saved as text.
- **Pandas / DataFrame:** Pandas is a Python data-analysis library; a DataFrame
  is its in-memory table of rows and columns.
- **Schema:** a dataset's columns and their intended meanings/types.
- **Ingestion:** loading source data into a program so it can be inspected or
  processed in a repeatable way.
- **Data quality:** whether values and relationships are complete, valid, and
  consistent enough for the next task.
- **API / JSON:** an API is a defined way for programs to request data; JSON is
  a structured text format commonly used for API responses.
- **NAV:** Net Asset Value is the per-unit value of a mutual-fund scheme.
- **AMFI scheme code:** an identifier for a scheme/plan/option. Its digits are
  not a code for its fund house, category, or risk level.
- **Git commit / push:** a commit is a named local checkpoint of selected files;
  a push sends committed history to a configured remote repository.

For the function-by-function and statement-by-statement walkthrough, see
[`docs/day1_code_walkthrough.md`](docs/day1_code_walkthrough.md).
