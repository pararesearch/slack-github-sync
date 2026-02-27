import logging
from dataclasses import dataclass

from sqlalchemy import select

from app.db.engine import get_engine
from app.db.models import comment_mappings, issue_mappings

logger = logging.getLogger(__name__)


@dataclass
class IssueMapping:
    id: int
    github_repo: str
    issue_number: int
    slack_channel: str
    slack_message_ts: str
    slack_thread_ts: str


@dataclass
class CommentMapping:
    id: int
    issue_mapping_id: int
    github_comment_id: int
    slack_reply_ts: str


async def create_issue_mapping(
    github_repo: str,
    issue_number: int,
    slack_channel: str,
    slack_message_ts: str,
    slack_thread_ts: str,
) -> int:
    engine = get_engine()
    async with engine.begin() as conn:
        result = await conn.execute(
            issue_mappings.insert().values(
                github_repo=github_repo,
                issue_number=issue_number,
                slack_channel=slack_channel,
                slack_message_ts=slack_message_ts,
                slack_thread_ts=slack_thread_ts,
            )
        )
        mapping_id = result.inserted_primary_key[0]
        logger.info(
            "Created issue mapping: %s#%d -> %s/%s",
            github_repo,
            issue_number,
            slack_channel,
            slack_message_ts,
        )
        return mapping_id


async def get_mapping_by_issue(
    github_repo: str, issue_number: int
) -> IssueMapping | None:
    engine = get_engine()
    async with engine.connect() as conn:
        result = await conn.execute(
            select(issue_mappings).where(
                issue_mappings.c.github_repo == github_repo,
                issue_mappings.c.issue_number == issue_number,
            )
        )
        row = result.fetchone()
        if row is None:
            return None
        return IssueMapping(
            id=row.id,
            github_repo=row.github_repo,
            issue_number=row.issue_number,
            slack_channel=row.slack_channel,
            slack_message_ts=row.slack_message_ts,
            slack_thread_ts=row.slack_thread_ts,
        )


async def get_mapping_by_thread(
    slack_channel: str, slack_thread_ts: str
) -> IssueMapping | None:
    engine = get_engine()
    async with engine.connect() as conn:
        result = await conn.execute(
            select(issue_mappings).where(
                issue_mappings.c.slack_channel == slack_channel,
                issue_mappings.c.slack_thread_ts == slack_thread_ts,
            )
        )
        row = result.fetchone()
        if row is None:
            return None
        return IssueMapping(
            id=row.id,
            github_repo=row.github_repo,
            issue_number=row.issue_number,
            slack_channel=row.slack_channel,
            slack_message_ts=row.slack_message_ts,
            slack_thread_ts=row.slack_thread_ts,
        )


async def update_slack_message_ts(mapping_id: int, new_message_ts: str) -> None:
    engine = get_engine()
    async with engine.begin() as conn:
        await conn.execute(
            issue_mappings.update()
            .where(issue_mappings.c.id == mapping_id)
            .values(slack_message_ts=new_message_ts)
        )


async def create_comment_mapping(
    issue_mapping_id: int,
    github_comment_id: int,
    slack_reply_ts: str,
) -> int:
    engine = get_engine()
    async with engine.begin() as conn:
        result = await conn.execute(
            comment_mappings.insert().values(
                issue_mapping_id=issue_mapping_id,
                github_comment_id=github_comment_id,
                slack_reply_ts=slack_reply_ts,
            )
        )
        return result.inserted_primary_key[0]


async def get_comment_by_github_id(github_comment_id: int) -> CommentMapping | None:
    engine = get_engine()
    async with engine.connect() as conn:
        result = await conn.execute(
            select(comment_mappings).where(
                comment_mappings.c.github_comment_id == github_comment_id
            )
        )
        row = result.fetchone()
        if row is None:
            return None
        return CommentMapping(
            id=row.id,
            issue_mapping_id=row.issue_mapping_id,
            github_comment_id=row.github_comment_id,
            slack_reply_ts=row.slack_reply_ts,
        )


async def get_comment_by_slack_ts(slack_reply_ts: str) -> CommentMapping | None:
    engine = get_engine()
    async with engine.connect() as conn:
        result = await conn.execute(
            select(comment_mappings).where(
                comment_mappings.c.slack_reply_ts == slack_reply_ts
            )
        )
        row = result.fetchone()
        if row is None:
            return None
        return CommentMapping(
            id=row.id,
            issue_mapping_id=row.issue_mapping_id,
            github_comment_id=row.github_comment_id,
            slack_reply_ts=row.slack_reply_ts,
        )
