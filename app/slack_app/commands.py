"""Slack slash command handlers — /ghissue creates a new GitHub issue."""

import asyncio
import logging

from slack_bolt.async_app import AsyncApp

from app.github_app import client as gh_client
from app.slack_app.blocks import build_create_issue_modal
from app.sync.stage_map import stage_to_label
from app.utils.markdown import slack_to_github

logger = logging.getLogger(__name__)


def register_commands(app: AsyncApp) -> None:
    """Register slash command handlers on the Bolt app."""

    @app.command("/ghissue")
    async def create_issue_command(ack, body, client) -> None:
        """Open a modal to create a new GitHub issue."""
        await ack()

        modal = build_create_issue_modal()
        await client.views_open(
            trigger_id=body["trigger_id"],
            view=modal,
        )

    @app.view("create_issue_modal")
    async def handle_create_issue_submit(ack, body, client, view) -> None:
        """User submitted the Create Issue modal → create on GitHub."""
        await ack()

        values = view["state"]["values"]
        title = values["title_block"]["title_input"]["value"]
        body_text = (
            values["body_block"]["body_input"].get("value") or ""
        )
        stage_selection = values["stage_block"]["stage_input"].get(
            "selected_option"
        )

        # Determine labels
        labels = []
        if stage_selection:
            stage_name = stage_selection["value"]
            label = stage_to_label(stage_name)
            if label:
                labels.append(label)
        else:
            # Default to Triage
            labels.append("stage:triage")

        # Convert Slack mrkdwn to GitHub markdown
        github_body = slack_to_github(body_text)

        user_id = body["user"]["id"]

        try:
            # Create the issue on GitHub
            issue = await asyncio.to_thread(
                gh_client.create_issue,
                title=title,
                body=github_body,
                labels=labels,
            )

            # The GitHub webhook for issues.opened will automatically
            # create the Slack message, so we don't need to do it here.
            # Just post an ephemeral confirmation.
            logger.info(
                "Created GitHub issue #%d from Slack by user %s",
                issue.number,
                user_id,
            )

        except Exception:
            logger.exception("Failed to create GitHub issue from Slack")
