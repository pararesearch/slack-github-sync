"""Bidirectional user identity mapping between GitHub and Slack."""

import logging

from app.config import get_settings

logger = logging.getLogger(__name__)


class UserMap:
    def __init__(self):
        settings = get_settings()
        self._gh_to_slack: dict[str, str] = settings.user_map_dict
        self._slack_to_gh: dict[str, str] = {
            v: k for k, v in self._gh_to_slack.items()
        }

    def github_to_slack(self, gh_username: str) -> str | None:
        return self._gh_to_slack.get(gh_username)

    def slack_to_github(self, slack_user_id: str) -> str | None:
        return self._slack_to_gh.get(slack_user_id)

    def format_github_user_for_slack(self, gh_username: str) -> str:
        """Format a GitHub user for display in Slack (mention if mapped)."""
        slack_id = self.github_to_slack(gh_username)
        if slack_id:
            return f"<@{slack_id}>"
        return f"`@{gh_username}`"

    def format_slack_user_for_github(
        self, slack_user_id: str, slack_display_name: str
    ) -> str:
        """Format a Slack user for display in GitHub (@ mention if mapped)."""
        gh_user = self.slack_to_github(slack_user_id)
        if gh_user:
            return f"@{gh_user}"
        return f"Slack user {slack_display_name}"


_user_map: UserMap | None = None


def get_user_map() -> UserMap:
    global _user_map
    if _user_map is None:
        _user_map = UserMap()
    return _user_map
