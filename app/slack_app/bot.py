"""Slack Bolt async app — registers all event, action, and command handlers."""

import logging

from slack_bolt.async_app import AsyncApp

from app.config import get_settings

logger = logging.getLogger(__name__)

settings = get_settings()

slack_app = AsyncApp(
    token=settings.SLACK_BOT_TOKEN,
    signing_secret=settings.SLACK_SIGNING_SECRET,
)

# Register all handlers
from app.slack_app.actions import register_actions
from app.slack_app.commands import register_commands
from app.slack_app.events import register_events

register_events(slack_app)
register_actions(slack_app)
register_commands(slack_app)

logger.info("Slack Bolt app initialized with all handlers")
