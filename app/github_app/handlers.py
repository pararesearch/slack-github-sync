"""Handlers for GitHub webhook events — posts/updates messages in Slack."""

import asyncio
import logging

from slack_sdk.web.async_client import AsyncWebClient

from app.config import get_settings
from app.db import store
from app.slack_app.blocks import build_issue_message
from app.sync.loop_guard import (
    fingerprint_assign,
    fingerprint_comment,
    fingerprint_label,
    fingerprint_state,
    loop_guard,
)
from app.sync.user_map import get_user_map
from app.utils.markdown import github_to_slack

logger = logging.getLogger(__name__)


def _extract_issue_fields(payload: dict) -> dict:
    """Extract common issue fields from a webhook payload."""
    issue = payload["issue"]
    repo = payload["repository"]["full_name"]
    return {
        "issue_number": issue["number"],
        "title": issue["title"],
        "body": issue.get("body") or "",
        "state": issue["state"],
        "labels": [l["name"] for l in issue.get("labels", [])],
        "assignees": [a["login"] for a in issue.get("assignees", [])],
        "author": issue["user"]["login"],
        "repo": repo,
        "url": issue["html_url"],
    }


async def handle_issue_opened(
    payload: dict, slack_client: AsyncWebClient
) -> None:
    """New issue created on GitHub → post rich message to Slack."""
    settings = get_settings()
    fields = _extract_issue_fields(payload)

    # Build the Block Kit message
    fallback, blocks = build_issue_message(**fields)

    # Post to Slack
    response = await slack_client.chat_postMessage(
        channel=settings.SLACK_CHANNEL_ID,
        text=fallback,
        blocks=blocks,
        unfurl_links=False,
        unfurl_media=False,
    )

    message_ts = response["ts"]

    # Store the mapping
    await store.create_issue_mapping(
        github_repo=fields["repo"],
        issue_number=fields["issue_number"],
        slack_channel=settings.SLACK_CHANNEL_ID,
        slack_message_ts=message_ts,
        slack_thread_ts=message_ts,
    )

    logger.info(
        "Posted issue #%d to Slack (ts=%s)", fields["issue_number"], message_ts
    )


async def handle_issue_comment_created(
    payload: dict, slack_client: AsyncWebClient
) -> None:
    """New comment on GitHub issue → thread reply in Slack."""
    comment = payload["comment"]
    issue = payload["issue"]
    repo = payload["repository"]["full_name"]
    issue_number = issue["number"]
    comment_id = comment["id"]
    comment_body = comment["body"] or ""
    comment_author = comment["user"]["login"]

    # Check loop guard
    fp = fingerprint_comment(repo, issue_number, comment_body)
    if loop_guard.check_and_consume(fp):
        return

    # Look up mapping
    mapping = await store.get_mapping_by_issue(repo, issue_number)
    if mapping is None:
        logger.debug(
            "No mapping for %s#%d, skipping comment", repo, issue_number
        )
        return

    # Check if we already synced this comment
    existing = await store.get_comment_by_github_id(comment_id)
    if existing:
        return

    # Format for Slack
    user_map = get_user_map()
    author_display = user_map.format_github_user_for_slack(comment_author)
    slack_body = github_to_slack(comment_body)
    text = f"*{author_display}* commented:\n\n{slack_body}"

    # Post as thread reply
    response = await slack_client.chat_postMessage(
        channel=mapping.slack_channel,
        thread_ts=mapping.slack_thread_ts,
        text=text,
        unfurl_links=False,
    )

    # Store comment mapping
    await store.create_comment_mapping(
        issue_mapping_id=mapping.id,
        github_comment_id=comment_id,
        slack_reply_ts=response["ts"],
    )

    logger.info(
        "Synced GitHub comment %d to Slack thread for issue #%d",
        comment_id,
        issue_number,
    )


async def handle_issue_closed(
    payload: dict, slack_client: AsyncWebClient
) -> None:
    """Issue closed on GitHub → update Slack message + post notification."""
    fields = _extract_issue_fields(payload)
    repo = fields["repo"]
    issue_number = fields["issue_number"]

    # Check loop guard
    fp = fingerprint_state(repo, issue_number, "closed")
    if loop_guard.check_and_consume(fp):
        return

    await _update_issue_message(fields, slack_client)

    # Post a thread notification
    mapping = await store.get_mapping_by_issue(repo, issue_number)
    if mapping:
        closer = payload.get("sender", {}).get("login", "someone")
        user_map = get_user_map()
        closer_display = user_map.format_github_user_for_slack(closer)
        await slack_client.chat_postMessage(
            channel=mapping.slack_channel,
            thread_ts=mapping.slack_thread_ts,
            text=f":white_check_mark: Issue closed by {closer_display}",
        )


async def handle_issue_reopened(
    payload: dict, slack_client: AsyncWebClient
) -> None:
    """Issue reopened on GitHub → update Slack message + post notification."""
    fields = _extract_issue_fields(payload)
    repo = fields["repo"]
    issue_number = fields["issue_number"]

    # Check loop guard
    fp = fingerprint_state(repo, issue_number, "open")
    if loop_guard.check_and_consume(fp):
        return

    await _update_issue_message(fields, slack_client)

    mapping = await store.get_mapping_by_issue(repo, issue_number)
    if mapping:
        reopener = payload.get("sender", {}).get("login", "someone")
        user_map = get_user_map()
        reopener_display = user_map.format_github_user_for_slack(reopener)
        await slack_client.chat_postMessage(
            channel=mapping.slack_channel,
            thread_ts=mapping.slack_thread_ts,
            text=f":arrows_counterclockwise: Issue reopened by {reopener_display}",
        )


async def handle_issue_labeled(
    payload: dict, slack_client: AsyncWebClient
) -> None:
    """Label added to issue on GitHub → update Slack message."""
    fields = _extract_issue_fields(payload)
    label_name = payload["label"]["name"]

    fp = fingerprint_label(
        fields["repo"], fields["issue_number"], label_name, "labeled"
    )
    if loop_guard.check_and_consume(fp):
        return

    await _update_issue_message(fields, slack_client)


async def handle_issue_unlabeled(
    payload: dict, slack_client: AsyncWebClient
) -> None:
    """Label removed from issue on GitHub → update Slack message."""
    fields = _extract_issue_fields(payload)
    label_name = payload["label"]["name"]

    fp = fingerprint_label(
        fields["repo"], fields["issue_number"], label_name, "unlabeled"
    )
    if loop_guard.check_and_consume(fp):
        return

    await _update_issue_message(fields, slack_client)


async def handle_issue_assigned(
    payload: dict, slack_client: AsyncWebClient
) -> None:
    """Assignee added to issue on GitHub → update Slack message."""
    fields = _extract_issue_fields(payload)
    assignee = payload.get("assignee", {}).get("login", "")

    fp = fingerprint_assign(fields["repo"], fields["issue_number"], assignee)
    if loop_guard.check_and_consume(fp):
        return

    await _update_issue_message(fields, slack_client)


async def handle_issue_unassigned(
    payload: dict, slack_client: AsyncWebClient
) -> None:
    """Assignee removed from issue on GitHub → update Slack message."""
    fields = _extract_issue_fields(payload)
    await _update_issue_message(fields, slack_client)


async def handle_issue_edited(
    payload: dict, slack_client: AsyncWebClient
) -> None:
    """Issue title/body edited on GitHub → update Slack message."""
    fields = _extract_issue_fields(payload)
    await _update_issue_message(fields, slack_client)


async def _update_issue_message(
    fields: dict, slack_client: AsyncWebClient
) -> None:
    """Rebuild and update the existing Slack message for an issue."""
    mapping = await store.get_mapping_by_issue(
        fields["repo"], fields["issue_number"]
    )
    if mapping is None:
        logger.debug(
            "No mapping for %s#%d, cannot update Slack message",
            fields["repo"],
            fields["issue_number"],
        )
        return

    fallback, blocks = build_issue_message(**fields)

    try:
        await slack_client.chat_update(
            channel=mapping.slack_channel,
            ts=mapping.slack_message_ts,
            text=fallback,
            blocks=blocks,
        )
        logger.info("Updated Slack message for issue #%d", fields["issue_number"])
    except Exception:
        logger.exception(
            "Failed to update Slack message for issue #%d",
            fields["issue_number"],
        )
