"""
Slack <-> GitHub Issues Bi-Directional Sync

FastAPI application that:
1. Receives GitHub webhooks and posts/updates Slack messages
2. Receives Slack events and updates GitHub issues
3. Provides interactive Slack components for issue management
"""

import logging

from fastapi import FastAPI, Request
from slack_bolt.adapter.fastapi.async_handler import AsyncSlackRequestHandler

from app.config import get_settings
from app.db.engine import init_db
from app.github_app.webhooks import github_router
from app.slack_app.bot import slack_app

settings = get_settings()

# Configure logging
logging.basicConfig(
    level=getattr(logging, settings.LOG_LEVEL),
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
logger = logging.getLogger(__name__)

# FastAPI app
api = FastAPI(
    title="Slack-GitHub Issue Sync",
    description="Bi-directional sync between Slack and GitHub Issues",
    version="1.0.0",
)

# Slack Bolt adapter for FastAPI
slack_handler = AsyncSlackRequestHandler(slack_app)


@api.on_event("startup")
async def startup():
    await init_db()
    logger.info(
        "Slack-GitHub sync started. Watching repo: %s", settings.github_repo_full
    )


# --- Slack endpoints (Bolt handles verification internally) ---


@api.post("/slack/events")
async def slack_events(req: Request):
    return await slack_handler.handle(req)


@api.post("/slack/interactions")
async def slack_interactions(req: Request):
    return await slack_handler.handle(req)


# --- GitHub webhook endpoint ---

api.include_router(github_router, prefix="/github")


# --- Health check ---


@api.get("/health")
async def health():
    return {
        "status": "ok",
        "repo": settings.github_repo_full,
        "channel": settings.SLACK_CHANNEL_ID,
    }


# --- Run with uvicorn ---

if __name__ == "__main__":
    import uvicorn

    uvicorn.run(
        "app.main:api",
        host="0.0.0.0",
        port=settings.PORT,
        reload=True,
    )
