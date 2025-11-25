# Maintenance Guide - GitHub PR Checker

---

## What This Project Does

This tool analyzes GitHub pull requests to check if they:
1.  Were approved by at least one reviewer (code review passed)
2.  Had all status checks passing before merge

**Why?** To ensure PRs aren't being merged without proper review or passing tests.

---

## Quick Start (In Case You Forgot)

```bash
# 1. Set up your environment
cp .env.example .env
# Edit .env with your GitHub token

# 2. Install dependencies
pip install -r requirements.txt

# 3. Run extraction
python extract.py

# 4. Run transformation
python transform.py

# 5. Check your CSV report in data/processed/
```

---

## Project Structure

```
github-pr-checker/
├── extract.py          # Step 1: Fetches PR data from GitHub API
├── transform.py        # Step 2: Analyzes the data and creates report
├── .env               # Your secrets (NEVER commit this!)
├── requirements.txt   # Python packages needed
├── data/
│   ├── raw/          # JSON files from extract.py
│   └── processed/    # CSV/Parquet reports from transform.py
└── logs/             # Daily log files for debugging
```

---

## How The Code Works

### extract.py - The Data Collector

**What it does:**
1. Connects to GitHub with your Personal Access Token
2. Fetches all merged PRs from a repository
3. For each PR, grabs:
   - Review comments (who approved/rejected)
   - Status checks (did tests pass?)
   - Check runs (CI/CD results)
4. Saves everything to `data/raw/` as JSON

**Key Functions:**
- `get_merged_pull_requests()` - Fetches PRs with pagination (handles 100+ PRs)
- `get_pr_reviews()` - Gets review approvals/rejections
- `get_pr_status_checks()` - Gets old-style status checks
- `get_pr_check_runs()` - Gets new-style GitHub Actions checks

**Important:** The script uses PAGINATION because GitHub only returns 100 results per page. Don't remove that logic or you'll miss PRs!

### transform.py - The Analyzer

**What it does:**
1. Loads the latest JSON file from `data/raw/`
2. Analyzes each PR:
   - `check_code_review_passed()` - Was there at least one "APPROVED" review?
   - `check_status_checks_passed()` - Did all checks succeed?
3. Generates a CSV report with results

**The Analysis Logic (IMPORTANT):**

**Code Review Passes If:**
- At least ONE review has `state: "APPROVED"`
- If no reviews exist → FALSE (failed CR)

**Status Checks Pass If:**
- Combined status is "success" OR
- All check runs are "success", "neutral", or "skipped"
- Any "failure", "cancelled", "timed_out" → FALSE

---

## Common Maintenance Tasks

### 1. Updating the GitHub Token

Your token expires? Here's how to get a new one:

1. Go to: https://github.com/settings/tokens
2. Click "Generate new token (classic)"
3. Select scopes: `repo` and `read:org`
4. Copy the token (starts with `ghp_...`)
5. Update `.env` file: `GITHUB_TOKEN=ghp_your_new_token`

### 2. Analyzing a Different Repository

Edit `.env`:
```
GITHUB_REPO=new-repo-name
```

That's it! Run `python extract.py` again.

### 3. Filtering by Date Range

Want only PRs from specific dates?

Edit `.env`:
```
START_DATE=2024-01-01
END_DATE=2024-12-31
```

Leave empty for all PRs.

### 4. Switching Output Format

Want Parquet instead of CSV?

Edit `.env`:
```
OUTPUT_FORMAT=parquet
```

### 5. Debugging Issues

**Check the logs!** They're in `logs/`:
- `extract_YYYYMMDD.log` - Extraction issues
- `transform_YYYYMMDD.log` - Analysis issues

**Enable DEBUG logging:**
```
LOG_LEVEL=DEBUG
```

This shows MUCH more detail (every PR, every check, etc.)

---

## Common Problems and Fixes

### Problem: "No merged PRs found"

**Possible causes:**
1. The repo actually has no merged PRs (check GitHub web UI)
2. Your date filter is too narrow
3. Token doesn't have access to this repo

**Fix:** Check logs for "Filtered out PR #X" messages.

### Problem: "Rate limit exceeded"

**Cause:** GitHub limits API requests to 5,000/hour with token

**Fix:**
- Wait an hour
- Or add retry logic with exponential backoff (TODO for future)

### Problem: "All PRs show CR_PASSED = False"

**Cause:** The repo might not use GitHub's review feature

**Check:** Look at `data/raw/*.json` - are the `reviews` arrays empty?

### Problem: "CHECKS_PASSED always False"

**Cause:** The repo might use a different CI system (not GitHub Actions/Checks)

**Fix:** Look at the raw data - is `status_checks` or `check_runs` empty?

---

## Code Quality Standards

When modifying this code, follow these rules:

### DO:
- Use descriptive variable names (`merged_prs` not `mp`)
- Add comments explaining WHY, not WHAT
- Log important steps with `logger.info()`
- Handle errors gracefully (try/except)
- Test with a small repo first!

###  DON'T:
- Hardcode credentials (use `.env`)
- Remove pagination logic (GitHub limits to 100 results)
- Use print() statements (use logging)
- Commit `.env` file to Git
- Skip error handling on API calls

---

## Extending the Project

### Want to add more checks?

1. **Extract phase:** Add new API calls in `extract.py`
   ```python
   def get_pr_comments(self, pr_number):
       url = f"{self.base_url}/repos/{self.org}/{self.repo}/issues/{pr_number}/comments"
       response = requests.get(url, headers=self.headers)
       return response.json()
   ```

2. **Transform phase:** Add new analysis in `transform.py`
   ```python
   def check_has_discussion(self, comments):
       return len(comments) > 5  # At least 5 comments
   ```

3. **Add to report:**
   ```python
   analysis = {
       ...
       "HAS_DISCUSSION": self.check_has_discussion(pr_data["comments"])
   }
   ```

### Want to analyze multiple repos?

Create a loop in `main()`:
```python
repos = ["repo1", "repo2", "repo3"]
for repo in repos:
    os.environ["GITHUB_REPO"] = repo
    extractor = GitHubExtractor(logger)
    # ... rest of code
```

---

## GitHub API Documentation

If you need to add new features, check these docs:

- **Pull Requests API:** https://docs.github.com/en/rest/pulls/pulls
- **Reviews API:** https://docs.github.com/en/rest/pulls/reviews
- **Status Checks API:** https://docs.github.com/en/rest/commits/statuses
- **Check Runs API:** https://docs.github.com/en/rest/checks/runs

---

## Dependencies

If packages break in 2 years:

```bash
# Update all packages
pip install --upgrade -r requirements.txt

# Or update one specific package
pip install --upgrade pandas
```

**Critical packages:**
- `requests` - API calls
- `pandas` - Data processing
- `python-dotenv` - Environment variables
- `pyarrow` - Parquet support (optional)

---

## Testing Your Changes

Before running on a huge repo:

1. Test with a small repo (5-10 PRs)
2. Check `data/raw/*.json` - does it look right?
3. Check `data/processed/*.csv` - does it make sense?
4. Compare a few PRs manually on GitHub

---

## Performance Notes

**Current performance:**
- ~1-2 seconds per PR (3 API calls each)
- 100 PRs = ~2-3 minutes
- 1000 PRs = ~20-30 minutes

**If it's too slow:**
1. Add concurrent requests (use `asyncio` + `aiohttp`)
2. Cache results (save API responses)
3. Use GitHub GraphQL API (fewer requests)

---

## Security Notes

**IMPORTANT:** Your GitHub token has full repo access!

- Keep `.env` in `.gitignore`
- Rotate tokens every 90 days
- Use read-only tokens when possible
- NEVER commit tokens to Git
- NEVER share tokens in Slack/Email

---

## Questions Future Me Might Have

**Q: Why separate extract.py and transform.py?**
A: So you can re-analyze data without hitting GitHub API again. Saves time and API quota.

**Q: Why save intermediate JSON files?**
A: For debugging! If transform.py fails, you don't lose the raw data.

**Q: Can I run this on private repos?**
A: Yes! Your token just needs access to those repos.

**Q: What if GitHub changes their API?**
A: Check their changelog: https://docs.github.com/en/rest/overview/changelog
   Update the affected functions in extract.py.

---

## Final Notes

**If you're stuck:**
1. Check the logs (`logs/` folder)
2. Enable DEBUG logging in `.env`
3. Look at the raw JSON data
4. Compare with GitHub web UI

**If GitHub API changes:**
1. Check their docs (links above)
2. Look at example responses
3. Update the parsing logic



---

*Last updated: November 2025*
*Next review: Check if GitHub API v3 is still supported*
