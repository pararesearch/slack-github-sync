"""Block Kit message builder for GitHub issue cards in Slack."""

from app.sync.stage_map import STAGE_NAMES, get_current_stage
from app.utils.markdown import github_to_slack


def build_issue_message(
    issue_number: int,
    title: str,
    body: str,
    state: str,
    labels: list[str],
    assignees: list[str],
    author: str,
    repo: str,
    url: str,
) -> tuple[str, list[dict]]:
    """
    Build a rich Slack message for a GitHub issue.

    Returns:
        (fallback_text, blocks) tuple for chat_postMessage / chat_update.
    """
    # State display
    if state == "closed":
        state_icon = ":white_check_mark:"
        state_text = "Closed"
    else:
        state_icon = ":large_green_circle:"
        state_text = "Open"

    # Current stage from labels
    stage = get_current_stage(labels)

    # Filter out stage labels for display (show non-stage labels)
    display_labels = [l for l in labels if not l.startswith("stage:")]
    labels_text = ", ".join(f"`{l}`" for l in display_labels) if display_labels else "_none_"

    # Assignees
    assignees_text = ", ".join(f"`@{a}`" for a in assignees) if assignees else "_unassigned_"

    # Body (convert markdown, truncate)
    body_text = github_to_slack(body)[:2900] if body else "_No description provided_"

    # Fallback text (shown in notifications)
    fallback = f"[{repo}] #{issue_number} {title} ({state_text})"

    blocks = [
        # Header
        {
            "type": "header",
            "text": {
                "type": "plain_text",
                "text": f"#{issue_number} {title}"[:150],
                "emoji": True,
            },
        },
        # Context: repo, state, author
        {
            "type": "context",
            "elements": [
                {
                    "type": "mrkdwn",
                    "text": f"{state_icon} *{state_text}* | `{repo}` | by `@{author}`",
                }
            ],
        },
        # Body
        {
            "type": "section",
            "text": {"type": "mrkdwn", "text": body_text},
        },
        {"type": "divider"},
        # Labels + Assignees
        {
            "type": "section",
            "fields": [
                {"type": "mrkdwn", "text": f"*Labels:* {labels_text}"},
                {"type": "mrkdwn", "text": f"*Assignees:* {assignees_text}"},
            ],
        },
        {"type": "divider"},
        # Action row 1: Stage dropdown + state button
        {
            "type": "actions",
            "block_id": f"actions_issue_{issue_number}",
            "elements": _build_action_elements(issue_number, state, stage, url),
        },
    ]

    return fallback, blocks


def _build_action_elements(
    issue_number: int,
    state: str,
    stage: str | None,
    url: str,
) -> list[dict]:
    """Build the interactive elements for an issue card."""
    elements = []

    # Stage dropdown
    stage_options = [
        {
            "text": {"type": "plain_text", "text": name, "emoji": True},
            "value": name,
        }
        for name in STAGE_NAMES
    ]

    stage_select: dict = {
        "type": "static_select",
        "action_id": "stage_select",
        "placeholder": {"type": "plain_text", "text": "Set stage..."},
        "options": stage_options,
    }
    if stage and stage in STAGE_NAMES:
        stage_select["initial_option"] = {
            "text": {"type": "plain_text", "text": stage, "emoji": True},
            "value": stage,
        }
    elements.append(stage_select)

    # Close / Reopen button
    if state == "open":
        elements.append(
            {
                "type": "button",
                "action_id": "close_issue",
                "text": {"type": "plain_text", "text": "Close Issue"},
                "style": "danger",
                "value": str(issue_number),
            }
        )
    else:
        elements.append(
            {
                "type": "button",
                "action_id": "reopen_issue",
                "text": {"type": "plain_text", "text": "Reopen Issue"},
                "style": "primary",
                "value": str(issue_number),
            }
        )

    # Assign to Me
    elements.append(
        {
            "type": "button",
            "action_id": "assign_to_me",
            "text": {"type": "plain_text", "text": "Assign to Me"},
            "value": str(issue_number),
        }
    )

    # Add Context
    elements.append(
        {
            "type": "button",
            "action_id": "add_context",
            "text": {"type": "plain_text", "text": "Add Context"},
            "value": str(issue_number),
        }
    )

    # View on GitHub (link button)
    elements.append(
        {
            "type": "button",
            "action_id": "view_on_github",
            "text": {"type": "plain_text", "text": "View on GitHub"},
            "url": url,
        }
    )

    return elements


def build_context_modal(issue_number: int, issue_title: str) -> dict:
    """Build a modal for adding context to an issue."""
    return {
        "type": "modal",
        "callback_id": "add_context_modal",
        "private_metadata": str(issue_number),
        "title": {
            "type": "plain_text",
            "text": "Add Context",
        },
        "submit": {
            "type": "plain_text",
            "text": "Submit",
        },
        "close": {
            "type": "plain_text",
            "text": "Cancel",
        },
        "blocks": [
            {
                "type": "section",
                "text": {
                    "type": "mrkdwn",
                    "text": f"Adding context to *#{issue_number} {issue_title}*",
                },
            },
            {
                "type": "input",
                "block_id": "context_block",
                "element": {
                    "type": "plain_text_input",
                    "action_id": "context_input",
                    "multiline": True,
                    "placeholder": {
                        "type": "plain_text",
                        "text": "Add additional context, notes, or details...",
                    },
                },
                "label": {
                    "type": "plain_text",
                    "text": "Context",
                },
            },
        ],
    }


def build_create_issue_modal() -> dict:
    """Build a modal for creating a new GitHub issue from Slack."""
    stage_options = [
        {
            "text": {"type": "plain_text", "text": name, "emoji": True},
            "value": name,
        }
        for name in STAGE_NAMES
    ]

    return {
        "type": "modal",
        "callback_id": "create_issue_modal",
        "title": {
            "type": "plain_text",
            "text": "Create GitHub Issue",
        },
        "submit": {
            "type": "plain_text",
            "text": "Create",
        },
        "close": {
            "type": "plain_text",
            "text": "Cancel",
        },
        "blocks": [
            {
                "type": "input",
                "block_id": "title_block",
                "element": {
                    "type": "plain_text_input",
                    "action_id": "title_input",
                    "placeholder": {
                        "type": "plain_text",
                        "text": "Issue title",
                    },
                },
                "label": {"type": "plain_text", "text": "Title"},
            },
            {
                "type": "input",
                "block_id": "body_block",
                "optional": True,
                "element": {
                    "type": "plain_text_input",
                    "action_id": "body_input",
                    "multiline": True,
                    "placeholder": {
                        "type": "plain_text",
                        "text": "Describe the issue...",
                    },
                },
                "label": {"type": "plain_text", "text": "Description"},
            },
            {
                "type": "input",
                "block_id": "stage_block",
                "optional": True,
                "element": {
                    "type": "static_select",
                    "action_id": "stage_input",
                    "placeholder": {
                        "type": "plain_text",
                        "text": "Select initial stage",
                    },
                    "options": stage_options,
                },
                "label": {"type": "plain_text", "text": "Initial Stage"},
            },
        ],
    }
