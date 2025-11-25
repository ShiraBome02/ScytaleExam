# GitHub PR Checker

A Python script that integrates with GitHub to analyze merged pull requests and verify they passed code review and status checks.

## Project Structure

```
github-pr-checker/
├── extract.py              # Extracts PR data from GitHub API
├── transform.py            # Transforms and analyzes PR data
├── requirements.txt        # Python dependencies
├── .env.example           # Environment variables template
├── .gitignore             # Git ignore rules
└── data/
    ├── raw/               # Raw JSON data from GitHub
    └── processed/         # Processed reports (CSV/Parquet)
```

## Requirements

- Python 3.8+
- GitHub Personal Access Token (PAT)

## Setup

1. **Clone the repository**

2. **Create virtual environment**
   ```bash
   python -m venv venv
   source venv/bin/activate  # On Windows: venv\Scripts\activate
   ```

3. **Install dependencies**
   ```bash
   pip install -r requirements.txt
   ```

4. **Configure environment variables**
   ```bash
   cp .env.example .env
   ```

   Edit `.env` and add your configuration:
   ```
   GITHUB_TOKEN=your_personal_access_token
   GITHUB_ORG=Scytale-exercise
   GITHUB_REPO=repository_name
   OUTPUT_FORMAT=csv

   # Optional: Filter PRs by date range
   START_DATE=2023-01-01
   END_DATE=2024-12-31
   ```

## Usage

### Step 1: Extract Data

Run the extraction script to fetch PR data from GitHub:

```bash
python extract.py
```

This will:
- Authenticate with GitHub using your PAT
- Fetch all merged pull requests
- Retrieve reviews and status checks for each PR
- Save raw data to `data/raw/raw_prs_TIMESTAMP.json`

### Step 2: Transform Data

Run the transformation script to analyze the data:

```bash
python transform.py
```

This will:
- Load the latest raw data file
- Analyze each PR for code review approval and status checks
- Generate a report in CSV or Parquet format
- Save to `data/processed/pr_report_TIMESTAMP.csv` (or `.parquet`)

### Optional: Filter by Date Range

To analyze only PRs merged within a specific date range, update your [.env](.env) file:

```
START_DATE=2023-01-01
END_DATE=2024-12-31
```

- **START_DATE**: Only include PRs merged on or after this date
- **END_DATE**: Only include PRs merged on or before this date
- Leave empty to fetch all merged PRs

Then run `python extract.py` as normal.

## Report Output

The generated report includes the following columns:

| Column | Description |
|--------|-------------|
| PR_NUMBER | Pull request number |
| PR_TITLE | Pull request title |
| AUTHOR | PR author username |
| MERGE_DATE | Date when PR was merged |
| CR_PASSED | Whether PR was approved by at least one reviewer (True/False) |
| CHECKS_PASSED | Whether all required status checks passed (True/False) |

## Features

- **Modular Design**: Separate extraction and transformation scripts
- **Reusable Code**: Clean, well-documented functions
- **Flexible Output**: Support for both CSV and Parquet formats
- **Comprehensive Logging**: INFO/DEBUG level logging to console and files
- **Error Handling**: Robust error handling with detailed error messages
- **Pagination Support**: Handles repositories with many PRs
- **Date Filtering**: Optional filtering by date range (start/end dates)

## GitHub API Endpoints Used

- `GET /repos/{owner}/{repo}/pulls` - List pull requests
- `GET /repos/{owner}/{repo}/pulls/{pull_number}/reviews` - Get PR reviews
- `GET /repos/{owner}/{repo}/commits/{ref}/status` - Get commit status
- `GET /repos/{owner}/{repo}/commits/{ref}/check-runs` - Get check runs

## Analysis Logic

### Code Review (CR_PASSED)
A PR passes code review if:
- At least one review has state `APPROVED`

### Status Checks (CHECKS_PASSED)
A PR passes status checks if:
- Combined status state is `success`, OR
- All check runs have conclusion `success`, `neutral`, or `skipped`
- No check runs have conclusion `failure`, `cancelled`, `timed_out`, or `action_required`

## Troubleshooting

**Authentication Error**: Verify your `GITHUB_TOKEN` is valid and has the required scopes:
- `repo` - Full control of private repositories
- `read:org` - Read organization data

**No raw data found**: Run `extract.py` before `transform.py`

**Rate limiting**: GitHub API has rate limits. The script will show errors if limits are exceeded.
