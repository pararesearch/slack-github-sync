"""Slack event handlers — thread replies become GitHub issue comments."""

import asyncio
import logging

from slack_bolt.async_app import AsyncApp

from app.config import get_settings
from app.db import store
from app.github_app import client as gh_client
from app.sync.loop_guard import fingerprint_comment, loop_guard
from app.sync.user_map import get_user_map
from app.utils.markdown import slack_to_github

logger = logging.getLogger(__name__)


def register_events(app: AsyncApp) -> None:
    """Register Slack event handlers on the Bolt app."""

    @app.event("message")
    async def handle_message(event: dict, client, say) -> None:
        """
        Handle messages in channels. We only care about thread replies
        in our configured channel that aren't from bots.
        """
        settings = get_settings()

        # Only process messages in our configured channel
        channel = event.get("channel", "")
        if channel != settings.SLACK_CHANNEL_ID:
            return

        # Only process threaded replies (must have thread_ts different from ts)
        thread_ts = event.get("thread_ts")
        if not thread_ts:
            return  # Not a thread reply

        # Skip bot messages
        if event.get("bot_id") or event.get("subtype") == "bot_message":
            return

        # Skip message subtypes we don't care about (edits, deletes, etc.)
        subtype = event.get("subtype")
        if subtype and subtype != "file_share":
            return

        message_text = event.get("text", "")
        if not message_text.strip():
            return

        # Check loop guard
        mapping = await store.get_mapping_by_thread(channel, thread_ts)
        if mapping is None:
            return  # Not a synced issue thread

        fp = fingerprint_comment(
            mapping.github_repo, mapping.issue_number, message_text
        )
        if loop_guard.check_and_consume(fp):
            return

        # Resolve Slack user identity
        user_id = event.get("user", "")
        user_map = get_user_map()

        # Try to get the user's display name from Slack
        try:
            user_info = await client.users_info(user=user_id)
            display_name = (
                user_info["user"]["profile"].get("display_name")
                or user_info["user"]["profile"].get("real_name")
                or user_id
            )
        except Exception:
            display_name = user_id

        # Format for GitHub
        github_identity = user_map.format_slack_user_for_github(
            user_id, display_name
        )
        github_body = slack_to_github(message_text)
        comment_text = f"**{github_identity}** (via Slack):\n\n{github_body}"

        # Post to GitHub
        try:
            comment_id = await asyncio.to_thread(
                gh_client.add_comment, mapping.issue_number, comment_text
            )

            # Record in loop guard so the GitHub webhook is skipped
            gh_fp = fingerprint_comment(
                mapping.github_repo, mapping.issue_number, comment_text
            )
            loop_guard.record(gh_fp)

            # Store comment mapping
            await store.create_comment_mapping(
                issue_mapping_id=mapping.id,
                github_comment_id=comment_id,
                slack_reply_ts=event["ts"],
            )

            logger.info(
                "Synced Slack reply to GitHub comment %d on issue #%d",
                comment_id,
                mapping.issue_number,
            )
        except Exception:
            logger.exception(
                "Failed to sync Slack reply to GitHub for issue #%d",
                mapping.issue_number,
            )
            # Post ephemeral error to the user
            try:
                await client.chat_postEphemeral(
                    channel=channel,
                    user=user_id,
                    thread_ts=thread_ts,
                    text=":warning: Failed to sync this reply to GitHub. Please try again.",
                )
            except Exception:
                pass
