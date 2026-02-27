"""Slack interactive action handlers — buttons and dropdowns update GitHub issues."""

import asyncio
import logging

from slack_bolt.async_app import AsyncApp

from app.db import store
from app.github_app import client as gh_client
from app.slack_app.blocks import build_context_modal, build_issue_message
from app.sync.loop_guard import (
    fingerprint_assign,
    fingerprint_comment,
    fingerprint_label,
    fingerprint_state,
    loop_guard,
)
from app.sync.stage_map import STAGE_LABELS, get_current_stage, stage_to_label
from app.sync.user_map import get_user_map
from app.utils.markdown import github_to_slack, slack_to_github

logger = logging.getLogger(__name__)


def register_actions(app: AsyncApp) -> None:
    """Register Slack interactive component handlers on the Bolt app."""

    @app.action("stage_select")
    async def handle_stage_change(ack, body, client) -> None:
        """User changed the stage dropdown → update GitHub labels."""
        await ack()

        new_stage = body["actions"][0]["selected_option"]["value"]
        channel = body["channel"]["id"]
        message_ts = body["message"]["ts"]
        thread_ts = body["message"].get("thread_ts", message_ts)

        # Look up mapping
        mapping = await store.get_mapping_by_thread(channel, thread_ts)
        if mapping is None:
            mapping = await store.get_mapping_by_thread(channel, message_ts)
        if mapping is None:
            logger.warning("No mapping found for stage change in %s", channel)
            return

        new_label = stage_to_label(new_stage)
        if not new_label:
            return

        try:
            # Get current labels from GitHub
            issue = await asyncio.to_thread(
                gh_client.get_issue, mapping.issue_number
            )
            current_labels = [l.name for l in issue.labels]

            # Record loop guard for label removal and addition
            for label in current_labels:
                if label in STAGE_LABELS:
                    loop_guard.record(
                        fingerprint_label(
                            mapping.github_repo,
                            mapping.issue_number,
                            label,
                            "unlabeled",
                        )
                    )

            loop_guard.record(
                fingerprint_label(
                    mapping.github_repo,
                    mapping.issue_number,
                    new_label,
                    "labeled",
                )
            )

            # Compute new label set (remove old stage labels, add new one)
            new_labels = [l for l in current_labels if l not in STAGE_LABELS]
            new_labels.append(new_label)

            # Update on GitHub
            await asyncio.to_thread(
                gh_client.set_labels, mapping.issue_number, new_labels
            )

            # Refresh issue data and update Slack message
            issue = await asyncio.to_thread(
                gh_client.get_issue, mapping.issue_number
            )
            await _refresh_slack_message(mapping, issue, client)

            logger.info(
                "Stage changed to '%s' for issue #%d",
                new_stage,
                mapping.issue_number,
            )
        except Exception:
            logger.exception(
                "Failed to change stage for issue #%d", mapping.issue_number
            )

    @app.action("close_issue")
    async def handle_close(ack, body, client) -> None:
        """User clicked Close Issue → close on GitHub."""
        await ack()

        channel = body["channel"]["id"]
        message_ts = body["message"]["ts"]
        thread_ts = body["message"].get("thread_ts", message_ts)
        user_id = body["user"]["id"]

        mapping = await store.get_mapping_by_thread(channel, thread_ts)
        if mapping is None:
            mapping = await store.get_mapping_by_thread(channel, message_ts)
        if mapping is None:
            return

        try:
            loop_guard.record(
                fingerprint_state(
                    mapping.github_repo, mapping.issue_number, "closed"
                )
            )

            await asyncio.to_thread(gh_client.close_issue, mapping.issue_number)

            # Refresh and update message
            issue = await asyncio.to_thread(
                gh_client.get_issue, mapping.issue_number
            )
            await _refresh_slack_message(mapping, issue, client)

            # Post thread notification
            await client.chat_postMessage(
                channel=mapping.slack_channel,
                thread_ts=mapping.slack_thread_ts,
                text=f":white_check_mark: Issue closed by <@{user_id}>",
            )

            logger.info("Issue #%d closed from Slack", mapping.issue_number)
        except Exception:
            logger.exception(
                "Failed to close issue #%d", mapping.issue_number
            )

    @app.action("reopen_issue")
    async def handle_reopen(ack, body, client) -> None:
        """User clicked Reopen Issue → reopen on GitHub."""
        await ack()

        channel = body["channel"]["id"]
        message_ts = body["message"]["ts"]
        thread_ts = body["message"].get("thread_ts", message_ts)
        user_id = body["user"]["id"]

        mapping = await store.get_mapping_by_thread(channel, thread_ts)
        if mapping is None:
            mapping = await store.get_mapping_by_thread(channel, message_ts)
        if mapping is None:
            return

        try:
            loop_guard.record(
                fingerprint_state(
                    mapping.github_repo, mapping.issue_number, "open"
                )
            )

            await asyncio.to_thread(
                gh_client.reopen_issue, mapping.issue_number
            )

            issue = await asyncio.to_thread(
                gh_client.get_issue, mapping.issue_number
            )
            await _refresh_slack_message(mapping, issue, client)

            await client.chat_postMessage(
                channel=mapping.slack_channel,
                thread_ts=mapping.slack_thread_ts,
                text=f":arrows_counterclockwise: Issue reopened by <@{user_id}>",
            )

            logger.info("Issue #%d reopened from Slack", mapping.issue_number)
        except Exception:
            logger.exception(
                "Failed to reopen issue #%d", mapping.issue_number
            )

    @app.action("assign_to_me")
    async def handle_assign(ack, body, client) -> None:
        """User clicked Assign to Me → add themselves as assignee on GitHub."""
        await ack()

        channel = body["channel"]["id"]
        message_ts = body["message"]["ts"]
        thread_ts = body["message"].get("thread_ts", message_ts)
        user_id = body["user"]["id"]

        mapping = await store.get_mapping_by_thread(channel, thread_ts)
        if mapping is None:
            mapping = await store.get_mapping_by_thread(channel, message_ts)
        if mapping is None:
            return

        user_map = get_user_map()
        gh_username = user_map.slack_to_github(user_id)

        if not gh_username:
            await client.chat_postEphemeral(
                channel=channel,
                user=user_id,
                text=":warning: Your Slack account is not linked to a GitHub account. "
                "Ask an admin to add your mapping to the USER_MAP config.",
            )
            return

        try:
            loop_guard.record(
                fingerprint_assign(
                    mapping.github_repo, mapping.issue_number, gh_username
                )
            )

            await asyncio.to_thread(
                gh_client.add_assignee, mapping.issue_number, gh_username
            )

            issue = await asyncio.to_thread(
                gh_client.get_issue, mapping.issue_number
            )
            await _refresh_slack_message(mapping, issue, client)

            await client.chat_postMessage(
                channel=mapping.slack_channel,
                thread_ts=mapping.slack_thread_ts,
                text=f":bust_in_silhouette: <@{user_id}> assigned themselves",
            )

            logger.info(
                "Issue #%d assigned to %s from Slack",
                mapping.issue_number,
                gh_username,
            )
        except Exception:
            logger.exception(
                "Failed to assign issue #%d", mapping.issue_number
            )

    @app.action("add_context")
    async def handle_add_context(ack, body, client) -> None:
        """User clicked Add Context → open a modal."""
        await ack()

        channel = body["channel"]["id"]
        message_ts = body["message"]["ts"]
        thread_ts = body["message"].get("thread_ts", message_ts)

        mapping = await store.get_mapping_by_thread(channel, thread_ts)
        if mapping is None:
            mapping = await store.get_mapping_by_thread(channel, message_ts)
        if mapping is None:
            return

        # Get issue title for the modal
        try:
            issue = await asyncio.to_thread(
                gh_client.get_issue, mapping.issue_number
            )
            title = issue.title
        except Exception:
            title = f"Issue #{mapping.issue_number}"

        modal = build_context_modal(mapping.issue_number, title)

        await client.views_open(
            trigger_id=body["trigger_id"],
            view=modal,
        )

    @app.view("add_context_modal")
    async def handle_context_submission(ack, body, client, view) -> None:
        """User submitted the Add Context modal → post as GitHub comment."""
        await ack()

        issue_number = int(view["private_metadata"])
        context_text = (
            view["state"]["values"]["context_block"]["context_input"]["value"]
        )
        user_id = body["user"]["id"]

        user_map = get_user_map()

        # Get display name
        try:
            user_info = await client.users_info(user=user_id)
            display_name = (
                user_info["user"]["profile"].get("display_name")
                or user_info["user"]["profile"].get("real_name")
                or user_id
            )
        except Exception:
            display_name = user_id

        github_identity = user_map.format_slack_user_for_github(
            user_id, display_name
        )
        github_body = slack_to_github(context_text)
        comment_text = (
            f"**Additional context from {github_identity}** (via Slack):\n\n"
            f"{github_body}"
        )

        from app.config import get_settings

        settings = get_settings()

        try:
            # Post to GitHub
            comment_id = await asyncio.to_thread(
                gh_client.add_comment, issue_number, comment_text
            )

            # Record in loop guard
            mapping = await store.get_mapping_by_issue(
                settings.github_repo_full, issue_number
            )
            if mapping:
                fp = fingerprint_comment(
                    mapping.github_repo, mapping.issue_number, comment_text
                )
                loop_guard.record(fp)

                # Store comment mapping (use a placeholder slack_reply_ts
                # since the modal doesn't produce a message ts)
                await store.create_comment_mapping(
                    issue_mapping_id=mapping.id,
                    github_comment_id=comment_id,
                    slack_reply_ts=f"modal_{comment_id}",
                )

            logger.info(
                "Context added to issue #%d via modal", issue_number
            )
        except Exception:
            logger.exception(
                "Failed to add context to issue #%d", issue_number
            )

    @app.action("view_on_github")
    async def handle_view_on_github(ack, body, client) -> None:
        """View on GitHub button — Slack handles the URL redirect, just ack."""
        await ack()


async def _refresh_slack_message(mapping, issue, client) -> None:
    """Rebuild and update the Slack message from current GitHub issue state."""
    from app.config import get_settings

    settings = get_settings()

    fields = {
        "issue_number": issue.number,
        "title": issue.title,
        "body": issue.body or "",
        "state": issue.state,
        "labels": [l.name for l in issue.labels],
        "assignees": [a.login for a in issue.assignees],
        "author": issue.user.login,
        "repo": settings.github_repo_full,
        "url": issue.html_url,
    }

    fallback, blocks = build_issue_message(**fields)

    await client.chat_update(
        channel=mapping.slack_channel,
        ts=mapping.slack_message_ts,
        text=fallback,
        blocks=blocks,
    )
