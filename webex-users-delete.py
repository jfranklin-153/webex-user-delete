#!/usr/bin/env python3
"""
Webex Admin API Script - Delete All Users Except One
This script loops through a Webex organization and deletes all users except for a defined protected user.
"""

import requests
import os
import sys
import logging
from typing import List, Dict, Optional

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


class WebexUserManager:
    """Manage Webex users via Admin API"""

    BASE_URL = "https://webexapis.com/v1"

    def __init__(self, access_token: str, protected_user_email: str):
        """
        Initialize Webex User Manager

        Args:
            access_token: Webex Admin API access token
            protected_user_email: Email of the user to protect from deletion
        """
        self.access_token = access_token
        self.protected_user_email = protected_user_email.lower()
        self.headers = {
            "Authorization": f"Bearer {access_token}",
            "Content-Type": "application/json"
        }

    def get_all_users(self, org_id: Optional[str] = None) -> List[Dict]:
        """
        Retrieve all users in the organization

        Args:
            org_id: Optional organization ID. If not provided, uses default org.

        Returns:
            List of user dictionaries
        """
        users = []
        url = f"{self.BASE_URL}/people"
        params = {"max": 100}  # Maximum allowed per request

        if org_id:
            params["orgId"] = org_id

        logger.info("Fetching users from organization...")

        while url:
            try:
                response = requests.get(
                    url, headers=self.headers, params=params)
                response.raise_for_status()
                data = response.json()

                users.extend(data.get("items", []))

                # Check for pagination
                url = None
                if "Link" in response.headers:
                    links = response.headers["Link"].split(",")
                    for link in links:
                        if 'rel="next"' in link:
                            url = link[link.find("<") + 1:link.find(">")]
                            params = {}  # Params are in the URL for next page
                            break

            except requests.exceptions.RequestException as e:
                logger.error(f"Error fetching users: {e}")
                raise

        logger.info(f"Found {len(users)} total users")
        return users

    def delete_user(self, user_id: str, user_email: str) -> bool:
        """
        Delete a specific user

        Args:
            user_id: User ID to delete
            user_email: User email (for logging)

        Returns:
            True if successful, False otherwise
        """
        url = f"{self.BASE_URL}/people/{user_id}"

        try:
            response = requests.delete(url, headers=self.headers)
            response.raise_for_status()
            logger.info(f"✓ Deleted user: {user_email}")
            return True
        except requests.exceptions.RequestException as e:
            logger.error(f"✗ Failed to delete user {user_email}: {e}")
            return False

    def delete_all_users_except_protected(self, org_id: Optional[str] = None, dry_run: bool = True) -> Dict[str, int]:
        """
        Delete all users except the protected user

        Args:
            org_id: Optional organization ID
            dry_run: If True, only simulates deletion without actually deleting

        Returns:
            Dictionary with deletion statistics
        """
        users = self.get_all_users(org_id)

        stats = {
            "total_users": len(users),
            "protected": 0,
            "deleted": 0,
            "failed": 0
        }

        logger.info(f"\n{'=' * 60}")
        logger.info(f"Protected user: {self.protected_user_email}")
        logger.info(f"Dry run mode: {dry_run}")
        logger.info(f"{'=' * 60}\n")

        for user in users:
            user_email = user.get("emails", [None])[0]
            user_id = user.get("id")
            display_name = user.get("displayName", "Unknown")

            if not user_email or not user_id:
                logger.warning(
                    f"Skipping user with missing email or ID: {display_name}")
                continue

            # Check if this is the protected user
            if user_email.lower() == self.protected_user_email:
                logger.info(
                    f"🛡️  Protected user found: {user_email} - SKIPPING")
                stats["protected"] += 1
                continue

            # Delete user (or simulate in dry run mode)
            if dry_run:
                logger.info(
                    f"[DRY RUN] Would delete: {user_email} ({display_name})")
                stats["deleted"] += 1
            else:
                if self.delete_user(user_id, user_email):
                    stats["deleted"] += 1
                else:
                    stats["failed"] += 1

        return stats

    def print_summary(self, stats: Dict[str, int]):
        """Print deletion summary"""
        logger.info(f"\n{'=' * 60}")
        logger.info("DELETION SUMMARY")
        logger.info(f"{'=' * 60}")
        logger.info(f"Total users found:    {stats['total_users']}")
        logger.info(f"Protected users:      {stats['protected']}")
        logger.info(f"Deleted users:        {stats['deleted']}")
        logger.info(f"Failed deletions:     {stats['failed']}")
        logger.info(f"{'=' * 60}\n")


def main():
    """Main function"""

    # Configuration - Set these values or use environment variables
    ACCESS_TOKEN = os.getenv("WEBEX_ACCESS_TOKEN", "")
    PROTECTED_USER_EMAIL = os.getenv(
        "PROTECTED_USER_EMAIL", "admin@example.com")
    # Optional: specify organization ID
    ORG_ID = os.getenv("WEBEX_ORG_ID", None)
    DRY_RUN = os.getenv("DRY_RUN", "true").lower(
    ) == "true"  # Default to dry run

    # Validate configuration
    if not ACCESS_TOKEN:
        logger.error("ERROR: WEBEX_ACCESS_TOKEN is not set!")
        logger.error("Set it as an environment variable or update the script.")
        sys.exit(1)

    if not PROTECTED_USER_EMAIL or PROTECTED_USER_EMAIL == "admin@example.com":
        logger.warning(
            "WARNING: Using default protected user email. Please update PROTECTED_USER_EMAIL!")
        logger.warning("Proceeding in 5 seconds...")
        import time
        time.sleep(5)

    try:
        # Initialize manager
        manager = WebexUserManager(ACCESS_TOKEN, PROTECTED_USER_EMAIL)

        # Prompt for confirmation if not in dry run mode
        if not DRY_RUN:
            logger.warning("\n" + "!" * 60)
            logger.warning(
                "WARNING: This will PERMANENTLY DELETE all users except:")
            logger.warning(f"  {PROTECTED_USER_EMAIL}")
            logger.warning("!" * 60)
            confirmation = input("\nType 'DELETE ALL USERS' to confirm: ")

            if confirmation != "DELETE ALL USERS":
                logger.info("Operation cancelled by user.")
                sys.exit(0)

        # Execute deletion
        stats = manager.delete_all_users_except_protected(ORG_ID, DRY_RUN)

        # Print summary
        manager.print_summary(stats)

        if DRY_RUN:
            logger.info("This was a DRY RUN. No users were actually deleted.")
            logger.info("Set DRY_RUN=false to perform actual deletion.")

    except Exception as e:
        logger.error(f"An error occurred: {e}")
        sys.exit(1)


if __name__ == "__main__":
    main()
