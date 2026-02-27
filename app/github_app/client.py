"""Wrapper around PyGithub for common issue operations.

All functions are synchronous (PyGithub is sync). Call them from async
handlers using `await asyncio.to_thread(fn, *args)`.
"""

import logging

from github import GithubException
from github.Issue import Issue
from github.Repository import Repository

from app.config import get_settings
from app.github_app.auth import get_github_client

logger = logging.getLogger(__name__)


def get_repo() -> Repository:
    settings = get_settings()
    gh = get_github_client()
    return gh.get_repo(settings.github_repo_full)


def get_issue(issue_number: int) -> Issue:
    repo = get_repo()
    return repo.get_issue(issue_number)


def create_issue(
    title: str,
    body: str = "",
    labels: list[str] | None = None,
    assignees: list[str] | None = None,
) -> Issue:
    repo = get_repo()
    kwargs: dict = {"title": title, "body": body}
    if labels:
        kwargs["labels"] = labels
    if assignees:
        kwargs["assignees"] = assignees
    return repo.create_issue(**kwargs)


def add_comment(issue_number: int, body: str) -> int:
    """Add a comment to an issue. Returns the comment ID."""
    issue = get_issue(issue_number)
    comment = issue.create_comment(body)
    return comment.id


def close_issue(issue_number: int) -> None:
    issue = get_issue(issue_number)
    issue.edit(state="closed")


def reopen_issue(issue_number: int) -> None:
    issue = get_issue(issue_number)
    issue.edit(state="open")


def set_labels(issue_number: int, label_names: list[str]) -> None:
    """Replace all labels on an issue with the given set."""
    issue = get_issue(issue_number)
    issue.set_labels(*label_names)


def add_assignee(issue_number: int, username: str) -> None:
    issue = get_issue(issue_number)
    issue.add_to_assignees(username)


def ensure_labels_exist(label_configs: dict[str, str]) -> None:
    """Create labels in the repo if they don't exist. {name: color}."""
    repo = get_repo()
    existing = {label.name for label in repo.get_labels()}
    for name, color in label_configs.items():
        if name not in existing:
            try:
                repo.create_label(name=name, color=color)
                logger.info("Created label: %s", name)
            except GithubException as e:
                logger.warning("Failed to create label %s: %s", name, e)
