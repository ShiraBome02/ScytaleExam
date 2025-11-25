"""
GitHub PR Data Extractor - Step 1 of Pipeline

Fetches merged PR data from GitHub API including reviews and status checks.
Saves raw data to data/raw/ for analysis by transform.py.
"""

import os
import json
import logging
import requests
from datetime import datetime
from dotenv import load_dotenv


def setup_logger(name, log_level="INFO"):
    """
    Configure dual logging (console and file).

    Args:
        name: Logger name
        log_level: Logging level (INFO or DEBUG)
    """
    logger = logging.getLogger(name)
    logger.setLevel(getattr(logging, log_level))

    # Don't add handlers twice if logger already exists
    if logger.handlers:
        return logger

    # Log format: timestamp - logger name - level - message
    formatter = logging.Formatter(
        fmt="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S"
    )

    # Handler 1: Console output (so you can watch it run)
    console_handler = logging.StreamHandler()
    console_handler.setLevel(getattr(logging, log_level))
    console_handler.setFormatter(formatter)
    logger.addHandler(console_handler)

    # Handler 2: File output (for later debugging)
    os.makedirs("logs", exist_ok=True)
    log_file = f"logs/extract_{datetime.now().strftime('%Y%m%d')}.log"
    file_handler = logging.FileHandler(log_file)
    file_handler.setLevel(getattr(logging, log_level))
    file_handler.setFormatter(formatter)
    logger.addHandler(file_handler)

    return logger


class GitHubExtractor:
    """
    Handles GitHub API communication for PR data extraction.
    """

    def __init__(self, logger=None):
        """
        Initialize extractor with GitHub credentials from environment.

        Args:
            logger: Optional logger instance
        """
        load_dotenv()  # Load environment variables from .env file

        self.token = os.getenv("GITHUB_TOKEN")
        self.org = os.getenv("GITHUB_ORG", "Scytale-exercise")
        self.repo = os.getenv("GITHUB_REPO")
        self.logger = logger or logging.getLogger(__name__)

        # Safety check: Can't run without token and repo name
        if not self.token or not self.repo:
            raise ValueError("GITHUB_TOKEN and GITHUB_REPO must be set in .env file")

        # GitHub API configuration
        self.headers = {
            "Authorization": f"token {self.token}",  # Authenticate all requests
            "Accept": "application/vnd.github.v3+json"  # Use API v3
        }
        self.base_url = "https://api.github.com"

        self.logger.info(f"Initialized GitHub extractor for {self.org}/{self.repo}")

    def get_merged_pull_requests(self, start_date=None, end_date=None):
        """
        Fetch merged pull requests with pagination support.

        Args:
            start_date: Filter PRs merged on/after this date (YYYY-MM-DD)
            end_date: Filter PRs merged on/before this date (YYYY-MM-DD)

        Returns:
            list: Merged pull requests matching date criteria
        """
        url = f"{self.base_url}/repos/{self.org}/{self.repo}/pulls"
        params = {
            "state": "closed",
            "per_page": 100,
            "sort": "updated",
            "direction": "desc"
        }

        all_prs = []
        page = 1

        self.logger.info(f"Fetching merged PRs from {self.org}/{self.repo}")
        if start_date or end_date:
            date_filter = f"{start_date or 'any'} to {end_date or 'any'}"
            self.logger.info(f"Applying date filter: {date_filter}")

        while True:
            params["page"] = page
            response = requests.get(url, headers=self.headers, params=params)
            response.raise_for_status()

            prs = response.json()
            if not prs:
                break

            self.logger.debug(f"Page {page}: Retrieved {len(prs)} closed PRs")

            merged_prs = [pr for pr in prs if pr.get("merged_at")]
            self.logger.debug(f"Page {page}: {len(merged_prs)} are merged PRs")

            # Apply date filtering if specified
            if start_date or end_date:
                filtered_prs = []
                for pr in merged_prs:
                    merged_date = pr.get("merged_at")
                    if merged_date:
                        # Parse the date (format: yyyy-mm-ddT10:30:00Z)
                        pr_date = datetime.strptime(merged_date[:10], "%Y-%m-%d")

                        # Check start date
                        if start_date:
                            start = datetime.strptime(start_date, "%Y-%m-%d")
                            if pr_date < start:
                                self.logger.debug(f"Filtered out PR #{pr.get('number')}: {pr_date.date()} before {start.date()}")
                                continue

                        # Check end date
                        if end_date:
                            end = datetime.strptime(end_date, "%Y-%m-%d")
                            if pr_date > end:
                                self.logger.debug(f"Filtered out PR #{pr.get('number')}: {pr_date.date()} after {end.date()}")
                                continue

                        filtered_prs.append(pr)

                merged_prs = filtered_prs

            all_prs.extend(merged_prs)

            if len(prs) < 100:
                break

            page += 1

        self.logger.info(f"Fetched {len(all_prs)} merged PRs after filtering")
        return all_prs

    def get_pr_reviews(self, pr_number):
        """
        Fetch reviews for a pull request.

        Args:
            pr_number: Pull request number

        Returns:
            list: Review objects
        """
        url = f"{self.base_url}/repos/{self.org}/{self.repo}/pulls/{pr_number}/reviews"
        response = requests.get(url, headers=self.headers)
        response.raise_for_status()
        return response.json()

    def get_pr_status_checks(self, commit_sha):
        """
        Fetch legacy status checks for a commit.

        Args:
            commit_sha: Commit SHA

        Returns:
            dict: Status checks object
        """
        url = f"{self.base_url}/repos/{self.org}/{self.repo}/commits/{commit_sha}/status"
        response = requests.get(url, headers=self.headers)
        response.raise_for_status()
        return response.json()

    def get_pr_check_runs(self, commit_sha):
        """
        Fetch check runs for a commit.

        Args:
            commit_sha: Commit SHA

        Returns:
            dict: Check runs object
        """
        url = f"{self.base_url}/repos/{self.org}/{self.repo}/commits/{commit_sha}/check-runs"
        response = requests.get(url, headers=self.headers)
        response.raise_for_status()
        return response.json()

    def extract_all_data(self, start_date=None, end_date=None):
        """
        Extract PR data with reviews and status checks.

        Args:
            start_date: Filter PRs merged on/after this date (YYYY-MM-DD)
            end_date: Filter PRs merged on/before this date (YYYY-MM-DD)

        Returns:
            list: Enriched PR data
        """
        merged_prs = self.get_merged_pull_requests(start_date, end_date)

        enriched_data = []

        for idx, pr in enumerate(merged_prs, 1):
            pr_number = pr["number"]
            self.logger.info(f"Processing PR #{pr_number} ({idx}/{len(merged_prs)}): {pr['title']}")

            try:
                reviews = self.get_pr_reviews(pr_number)
                commit_sha = pr.get("merge_commit_sha") or pr["head"]["sha"]
                status_checks = self.get_pr_status_checks(commit_sha)
                check_runs = self.get_pr_check_runs(commit_sha)

                enriched_pr = {
                    "pr_number": pr["number"],
                    "title": pr["title"],
                    "author": pr["user"]["login"],
                    "merge_date": pr["merged_at"],
                    "merge_commit_sha": commit_sha,
                    "state": pr["state"],
                    "reviews": reviews,
                    "status_checks": status_checks,
                    "check_runs": check_runs
                }

                enriched_data.append(enriched_pr)
                self.logger.debug(f"PR #{pr_number}: {len(reviews)} reviews, "
                                 f"{status_checks.get('total_count', 0)} status checks, "
                                 f"{check_runs.get('total_count', 0)} check runs")

            except Exception as e:
                self.logger.error(f"Failed to process PR #{pr_number}: {e}")
                continue

        return enriched_data

    def save_raw_data(self, data):
        """
        Save extracted data to JSON file.

        Args:
            data: Enriched PR data

        Returns:
            str: Output filename
        """
        os.makedirs("data/raw", exist_ok=True)

        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        filename = f"data/raw/raw_prs_{timestamp}.json"

        with open(filename, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2, ensure_ascii=False)

        self.logger.info(f"Raw data saved to: {filename}")
        return filename


def main():
    """
    Main execution function for PR data extraction.
    """
    load_dotenv()

    log_level = os.getenv("LOG_LEVEL", "INFO")
    logger = setup_logger("github_extractor", log_level)

    try:
        logger.info("=" * 60)
        logger.info("GitHub PR Data Extraction Started")
        logger.info("=" * 60)

        # Get optional date filters from environment
        start_date = os.getenv("START_DATE")
        end_date = os.getenv("END_DATE")

        # Clean up empty strings and whitespace
        if start_date:
            start_date = start_date.strip()
            if start_date == "":
                start_date = None

        if end_date:
            end_date = end_date.strip()
            if end_date == "":
                end_date = None

        extractor = GitHubExtractor(logger)
        data = extractor.extract_all_data(start_date, end_date)
        extractor.save_raw_data(data)

        logger.info("=" * 60)
        logger.info(f"Extraction completed successfully! Processed {len(data)} PRs")
        logger.info("=" * 60)

    except Exception as e:
        logger.error(f"Extraction failed: {e}", exc_info=True)
        exit(1)


if __name__ == "__main__":
    main()
