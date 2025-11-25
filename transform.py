"""
GitHub PR Data Transformer - Step 2 of Pipeline

Analyzes PR data from extract.py and generates compliance reports.
Checks code review approvals and status check results.
"""

import os
import json
import glob
import logging
import pandas as pd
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
    log_file = f"logs/transform_{datetime.now().strftime('%Y%m%d')}.log"
    file_handler = logging.FileHandler(log_file)
    file_handler.setLevel(getattr(logging, log_level))
    file_handler.setFormatter(formatter)
    logger.addHandler(file_handler)

    return logger


class PRDataTransformer:
    """
    Analyzes PR data for code review and status check compliance.
    """

    def __init__(self, logger=None):
        """
        Initialize transformer with output format from environment.

        Args:
            logger: Optional logger instance
        """
        self.output_format = os.getenv("OUTPUT_FORMAT", "csv").lower()
        self.logger = logger or logging.getLogger(__name__)

    def load_latest_raw_data(self):
        """
        Load most recent raw data file from data/raw/.

        Returns:
            list: Raw PR data

        Raises:
            FileNotFoundError: If no raw data files exist
        """
        # Find all JSON files from extract.py
        raw_files = glob.glob("data/raw/raw_prs_*.json")

        # Safety check: Did you run extract.py first?
        if not raw_files:
            raise FileNotFoundError("No raw data files found. Please run extract.py first.")

        # Get the newest file (in case you've run extract.py multiple times)
        latest_file = max(raw_files, key=os.path.getctime)
        self.logger.info(f"Loading data from: {latest_file}")

        # Load the JSON data
        with open(latest_file, "r", encoding="utf-8") as f:
            data = json.load(f)

        self.logger.info(f"Loaded {len(data)} PRs from raw data")
        return data

    def check_code_review_passed(self, reviews):
        """
        Check if PR has at least one approved review.

        Args:
            reviews: List of review objects

        Returns:
            bool: True if at least one APPROVED review exists
        """
        # No reviews at all? Then it didn't pass code review
        if not reviews:
            return False

        # Look through all reviews - if ANY are approved, we pass!
        for review in reviews:
            if review.get("state") == "APPROVED":
                return True

        # Got reviews, but none were approvals
        return False

    def check_status_checks_passed(self, status_checks, check_runs):
        """
        Check if all status checks and check runs passed.

        Handles both legacy status checks and modern check runs.

        Args:
            status_checks: Status checks object
            check_runs: Check runs object

        Returns:
            bool: True if all checks passed
        """
        # Check the OLD system first
        status_state = status_checks.get("state", "")
        if status_state == "failure" or status_state == "error":
            return False  # Old system had failures

        # Check the NEW system (GitHub Actions, etc.)
        check_runs_list = check_runs.get("check_runs", [])
        if check_runs_list:
            # Look for any failures in the new system
            for check in check_runs_list:
                conclusion = check.get("conclusion", "")
                if conclusion in ["failure", "cancelled", "timed_out", "action_required"]:
                    return False  # Found a failure!

        # If old system says success, we're definitely good
        if status_state == "success" or not check_runs_list:
            if status_state == "success":
                return True

        # If we have check runs, make sure they're all good
        if check_runs_list:
            all_passed = all(
                check.get("conclusion") in ["success", "neutral", "skipped", None]
                for check in check_runs_list
            )
            return all_passed

        # No checks found? Assume it's okay (some repos don't use CI/CD)
        return True

    def transform_data(self, raw_data):
        """
        Analyze PRs and generate compliance report data.

        Args:
            raw_data: List of raw PR data

        Returns:
            List of analyzed PR data with CR_PASSED and CHECKS_PASSED fields
        """
        self.logger.info(f"Transforming {len(raw_data)} pull requests")

        transformed_data = []

        # Analyze each PR one by one
        for idx, pr_data in enumerate(raw_data, 1):
            try:
                pr_number = pr_data["pr_number"]
                self.logger.info(f"Analyzing PR #{pr_number} ({idx}/{len(raw_data)}): {pr_data['title']}")

                # Run our two key checks
                cr_passed = self.check_code_review_passed(pr_data["reviews"])
                checks_passed = self.check_status_checks_passed(
                    pr_data["status_checks"],
                    pr_data["check_runs"]
                )

                # Build the analysis result
                analysis = {
                    "PR_NUMBER": pr_number,
                    "PR_TITLE": pr_data["title"],
                    "AUTHOR": pr_data["author"],
                    "MERGE_DATE": pr_data["merge_date"],
                    "CR_PASSED": cr_passed,
                    "CHECKS_PASSED": checks_passed
                }

                transformed_data.append(analysis)

                # Log the results in DEBUG mode
                self.logger.debug(f"PR #{pr_number}: CR={cr_passed}, Checks={checks_passed}")

            except Exception as e:
                # If one PR fails, keep going with the others
                self.logger.error(f"Error transforming PR #{pr_data.get('pr_number', 'unknown')}: {e}")
                continue

        self.logger.info(f"Successfully transformed {len(transformed_data)} PRs")
        return transformed_data

    def save_processed_data(self, data):
        """
        Save analyzed data to JSON file for debugging purposes.

        Args:
            data: Transformed PR analysis data

        Returns:
            str: Output filename
        """
        os.makedirs("data/processed", exist_ok=True)

        # Create timestamped filename so each run is saved separately
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        filename = f"data/processed/processed_prs_{timestamp}.json"

        # Save as pretty-printed JSON (indent=2 makes it readable)
        with open(filename, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2, ensure_ascii=False)

        self.logger.info(f"Processed data saved to: {filename}")
        return filename

    def generate_report(self, data):
        """
        Generate compliance report in CSV or Parquet format.

        Args:
            data: Transformed PR analysis data

        Returns:
            str: Report filename
        """
        os.makedirs("data/processed", exist_ok=True)

        # Create timestamped filename
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        df = pd.DataFrame(data)

        # Save as either Parquet or CSV based on .env setting
        if self.output_format == "parquet":
            filename = f"data/processed/pr_report_{timestamp}.parquet"
            df.to_parquet(filename, index=False, engine="pyarrow")
        else:
            # CSV is the default - easy to open in Excel!
            filename = f"data/processed/pr_report_{timestamp}.csv"
            df.to_csv(filename, index=False, encoding="utf-8")

        self.logger.info(f"Report generated: {filename}")

        # Calculate some helpful stats
        cr_passed_count = sum(1 for pr in data if pr['CR_PASSED'])
        checks_passed_count = sum(1 for pr in data if pr['CHECKS_PASSED'])
        fully_compliant = sum(1 for pr in data if pr['CR_PASSED'] and pr['CHECKS_PASSED'])

        # Print a nice summary so you can see the results immediately
        self.logger.info("=" * 60)
        self.logger.info("Report Summary:")
        self.logger.info(f"  Total PRs analyzed: {len(data)}")
        self.logger.info(f"  PRs with CR passed: {cr_passed_count}")
        self.logger.info(f"  PRs with checks passed: {checks_passed_count}")
        self.logger.info(f"  PRs fully compliant: {fully_compliant}")
        self.logger.info("=" * 60)

        return filename


def main():
    """
    Main execution function for PR data transformation.
    """
    # Load environment variables first (so we can read LOG_LEVEL, OUTPUT_FORMAT, etc.)
    load_dotenv()

    log_level = os.getenv("LOG_LEVEL", "INFO")
    logger = setup_logger("github_transformer", log_level)

    try:
        # Log a nice header so it's clear when transformation starts
        logger.info("=" * 60)
        logger.info("GitHub PR Data Transformation Started")
        logger.info("=" * 60)

        # Run the transformation pipeline
        transformer = PRDataTransformer(logger)
        raw_data = transformer.load_latest_raw_data()
        transformed_data = transformer.transform_data(raw_data)
        transformer.save_processed_data(transformed_data)
        transformer.generate_report(transformed_data)

        # Celebrate success!
        logger.info("=" * 60)
        logger.info("Transformation completed successfully!")
        logger.info("=" * 60)

    except Exception as e:
        # If anything fails, log the error with full traceback
        logger.error(f"Transformation failed: {e}", exc_info=True)
        exit(1)  # Exit with error code so scripts know it failed


# This is Python's way of saying "only run main() if this script is executed directly"
# (not if it's imported as a module)
if __name__ == "__main__":
    main()
