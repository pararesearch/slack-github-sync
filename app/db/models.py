from datetime import datetime, timezone

from sqlalchemy import (
    Column,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    MetaData,
    Table,
    Text,
    UniqueConstraint,
)

metadata = MetaData()

issue_mappings = Table(
    "issue_mappings",
    metadata,
    Column("id", Integer, primary_key=True, autoincrement=True),
    Column("github_repo", Text, nullable=False),
    Column("issue_number", Integer, nullable=False),
    Column("slack_channel", Text, nullable=False),
    Column("slack_message_ts", Text, nullable=False),
    Column("slack_thread_ts", Text, nullable=False),
    Column(
        "created_at",
        DateTime,
        default=lambda: datetime.now(timezone.utc),
    ),
    Column(
        "updated_at",
        DateTime,
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
    ),
    UniqueConstraint("github_repo", "issue_number", name="uq_issue"),
    Index("ix_slack_thread", "slack_channel", "slack_thread_ts"),
)

comment_mappings = Table(
    "comment_mappings",
    metadata,
    Column("id", Integer, primary_key=True, autoincrement=True),
    Column(
        "issue_mapping_id",
        Integer,
        ForeignKey("issue_mappings.id"),
        nullable=False,
    ),
    Column("github_comment_id", Integer, nullable=False, unique=True),
    Column("slack_reply_ts", Text, nullable=False),
    Column(
        "created_at",
        DateTime,
        default=lambda: datetime.now(timezone.utc),
    ),
    Index("ix_slack_reply", "slack_reply_ts"),
)
