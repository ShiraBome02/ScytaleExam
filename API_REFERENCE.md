# GitHub API Reference - PR Checker

## Authentication

### Method
**Personal Access Token (PAT)** - Token-based authentication

### Configuration
```bash
# In .env file
GITHUB_TOKEN=ghp_your_token_here
```

### Request Header
```python
headers = {
    "Authorization": f"token {GITHUB_TOKEN}",
    "Accept": "application/vnd.github.v3+json"
}
```

### Required Scopes
- `repo` - Full control of private repositories
- `read:org` - Read organization data

### Generating a Token
1. Go to: https://github.com/settings/tokens
2. Click "Generate new token (classic)"
3. Select required scopes: `repo` and `read:org`
4. Copy token (starts with `ghp_`)
5. Add to `.env` file

---

## API Endpoints Used

### Base URL
```
https://api.github.com
```

### 1. List Pull Requests
**Endpoint:** `GET /repos/{owner}/{repo}/pulls`

**Purpose:** Fetch all pull requests from a repository

**Parameters:**
- `state` - Filter by state (`open`, `closed`, `all`)
- `per_page` - Results per page (max 100)
- `page` - Page number for pagination
- `sort` - Sort field (`created`, `updated`, `popularity`, `long-running`)
- `direction` - Sort direction (`asc`, `desc`)

**Example Request:**
```python
GET https://api.github.com/repos/Scytale-exercise/scytale-repo3/pulls?state=closed&per_page=100&page=1
```

**Response Fields Used:**
- `number` - PR number
- `title` - PR title
- `user.login` - Author username
- `merged_at` - Merge timestamp (null if not merged)
- `merge_commit_sha` - SHA of merge commit
- `head.sha` - SHA of PR branch head
- `state` - PR state

**Documentation:** https://docs.github.com/en/rest/pulls/pulls#list-pull-requests

---

### 2. List Pull Request Reviews
**Endpoint:** `GET /repos/{owner}/{repo}/pulls/{pull_number}/reviews`

**Purpose:** Fetch review approvals/rejections for a PR

**Parameters:**
- `pull_number` - PR number

**Example Request:**
```python
GET https://api.github.com/repos/Scytale-exercise/scytale-repo3/pulls/123/reviews
```

**Response Fields Used:**
- `state` - Review state:
  - `APPROVED` - Reviewer approved changes
  - `CHANGES_REQUESTED` - Reviewer requested changes
  - `COMMENTED` - Reviewer commented without approval/rejection
  - `DISMISSED` - Review was dismissed

**Documentation:** https://docs.github.com/en/rest/pulls/reviews#list-reviews-for-a-pull-request

---

### 3. Get Commit Status (Legacy)
**Endpoint:** `GET /repos/{owner}/{repo}/commits/{ref}/status`

**Purpose:** Fetch combined status of legacy commit statuses

**Parameters:**
- `ref` - Commit SHA

**Example Request:**
```python
GET https://api.github.com/repos/Scytale-exercise/scytale-repo3/commits/abc123/status
```

**Response Fields Used:**
- `state` - Combined status state:
  - `success` - All checks passed
  - `failure` - At least one check failed
  - `pending` - Checks in progress
  - `error` - Error occurred
- `total_count` - Number of status checks

**Documentation:** https://docs.github.com/en/rest/commits/statuses#get-the-combined-status-for-a-specific-reference

---

### 4. List Check Runs (Modern)
**Endpoint:** `GET /repos/{owner}/{repo}/commits/{ref}/check-runs`

**Purpose:** Fetch GitHub Actions and App check runs

**Parameters:**
- `ref` - Commit SHA

**Example Request:**
```python
GET https://api.github.com/repos/Scytale-exercise/scytale-repo3/commits/abc123/check-runs
```

**Response Fields Used:**
- `check_runs` - Array of check run objects
- `check_runs[].conclusion` - Check result:
  - `success` - Check passed
  - `failure` - Check failed
  - `neutral` - Check completed without pass/fail
  - `cancelled` - Check was cancelled
  - `skipped` - Check was skipped
  - `timed_out` - Check timed out
  - `action_required` - Action required to complete
- `total_count` - Number of check runs

**Documentation:** https://docs.github.com/en/rest/checks/runs#list-check-runs-for-a-git-reference

---

## Rate Limits

### Authenticated Requests
- **5,000 requests per hour**
- Resets every hour

### Check Current Rate Limit
**Endpoint:** `GET /rate_limit`

```python
GET https://api.github.com/rate_limit
```

### Rate Limit Headers
Every API response includes:
- `X-RateLimit-Limit` - Maximum requests per hour
- `X-RateLimit-Remaining` - Remaining requests
- `X-RateLimit-Reset` - Unix timestamp when limit resets

---

## Error Handling

### Common HTTP Status Codes

| Code | Meaning | Action |
|------|---------|--------|
| 200 | Success | Process response |
| 401 | Unauthorized | Check token validity |
| 403 | Forbidden | Check token scopes or rate limit |
| 404 | Not Found | Verify repo/PR exists |
| 422 | Validation Failed | Check request parameters |

### Error Response Format
```json
{
  "message": "Not Found",
  "documentation_url": "https://docs.github.com/rest/..."
}
```

---

## Pagination

### Implementation
GitHub limits results to 100 items per page. Use pagination for larger datasets.

**Pattern:**
```python
page = 1
while True:
    response = requests.get(url, params={"page": page, "per_page": 100})
    items = response.json()

    if not items or len(items) < 100:
        break

    page += 1
```

### Link Headers
Responses include pagination links:
```
Link: <https://api.github.com/repos/org/repo/pulls?page=2>; rel="next",
      <https://api.github.com/repos/org/repo/pulls?page=10>; rel="last"
```

---

## Best Practices

### 1. Error Handling
```python
try:
    response = requests.get(url, headers=headers)
    response.raise_for_status()  # Raise exception for 4xx/5xx
    data = response.json()
except requests.exceptions.HTTPError as e:
    logger.error(f"HTTP error: {e}")
except requests.exceptions.RequestException as e:
    logger.error(f"Request failed: {e}")
```

### 2. Retry Logic
Implement exponential backoff for transient failures:
```python
for attempt in range(3):
    try:
        response = requests.get(url, headers=headers)
        response.raise_for_status()
        break
    except requests.exceptions.RequestException:
        time.sleep(2 ** attempt)  # 1s, 2s, 4s
```

### 3. Caching
Save raw responses to avoid redundant API calls:
```python
# Save raw data
with open("data/raw/raw_prs_{timestamp}.json", "w") as f:
    json.dump(data, f)
```

---

## Security Notes

### Token Security
-  Store in `.env` file (never commit)
-  Add `.env` to `.gitignore`
-  Rotate tokens every 90 days
-  Use read-only tokens when possible
-  Never hardcode in source code
-  Never share in logs or error messages

### Token Exposure
If token is compromised:
1. Revoke immediately at https://github.com/settings/tokens
2. Generate new token
3. Update `.env` file
4. Review repository access logs

---

## API Version

**Current Version:** GitHub REST API v3

**Accept Header:**
```
Accept: application/vnd.github.v3+json
```

### Future Migration
GitHub is developing GraphQL API v4. Consider migration for:
- Reduced API calls (single query for multiple resources)
- Flexible response structure
- Better performance for complex queries

**GraphQL Endpoint:** `https://api.github.com/graphql`

---

## Testing

### Test Authentication
```bash
curl -H "Authorization: token YOUR_TOKEN" \
     https://api.github.com/user
```

### Test Repository Access
```bash
curl -H "Authorization: token YOUR_TOKEN" \
     https://api.github.com/repos/Scytale-exercise/scytale-repo3
```

### Check Rate Limit
```bash
curl -H "Authorization: token YOUR_TOKEN" \
     https://api.github.com/rate_limit
```

---

## Additional Resources

- **GitHub REST API Docs:** https://docs.github.com/en/rest
- **API Changelog:** https://docs.github.com/en/rest/overview/changelog
- **Rate Limiting Guide:** https://docs.github.com/en/rest/using-the-rest-api/rate-limits-for-the-rest-api?apiVersion=2022-11-28
- **Authentication Guide:** https://docs.github.com/en/rest/overview/authenticating-to-the-rest-api
- **Best Practices:** https://docs.github.com/en/rest/guides/best-practices-for-integrators
