"""FastAPI router for receiving GitHub webhook events."""

import logging

from fastapi import APIRouter, Header, HTTPException, Request

from app.github_app.handlers import (
    handle_issue_assigned,
    handle_issue_closed,
    handle_issue_comment_created,
    handle_issue_edited,
    handle_issue_labeled,
    handle_issue_opened,
    handle_issue_reopened,
    handle_issue_unassigned,
    handle_issue_unlabeled,
)
from app.utils.signature import verify_github_signature

logger = logging.getLogger(__name__)

github_router = APIRouter()


def _get_slack_client():
    """Import here to avoid circular imports — Bolt app owns the client."""
    from app.slack_app.bot import slack_app

    return slack_app.client


@github_router.post("/webhooks")
async def github_webhook(
    request: Request,
    x_github_event: str = Header(..., alias="X-GitHub-Event"),
    x_hub_signature_256: str = Header(..., alias="X-Hub-Signature-256"),
):
    # Verify signature
    body = await request.body()
    if not verify_github_signature(body, x_hub_signature_256):
        raise HTTPException(status_code=401, detail="Invalid webhook signature")

    payload = await request.json()
    action = payload.get("action", "")
    slack_client = _get_slack_client()

    logger.info("GitHub webhook: event=%s action=%s", x_github_event, action)

    # Skip events from our own bot
    sender = payload.get("sender", {})
    if sender.get("type") == "Bot" and sender.get("login", "").endswith("[bot]"):
        logger.debug("Skipping bot-originated event from %s", sender.get("login"))
        return {"status": "skipped", "reason": "bot sender"}

    # Dispatch based on event type and action
    if x_github_event == "issues":
        handlers = {
            "opened": handle_issue_opened,
            "closed": handle_issue_closed,
            "reopened": handle_issue_reopened,
            "labeled": handle_issue_labeled,
            "unlabeled": handle_issue_unlabeled,
            "assigned": handle_issue_assigned,
            "unassigned": handle_issue_unassigned,
            "edited": handle_issue_edited,
        }
        handler = handlers.get(action)
        if handler:
            await handler(payload, slack_client)
        else:
            logger.debug("Unhandled issues action: %s", action)

    elif x_github_event == "issue_comment":
        if action == "created":
            await handle_issue_comment_created(payload, slack_client)
        else:
            logger.debug("Unhandled issue_comment action: %s", action)

    elif x_github_event == "ping":
        logger.info("GitHub webhook ping received")

    else:
        logger.debug("Unhandled event type: %s", x_github_event)

    return {"status": "ok"}
