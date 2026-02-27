"""Convert between GitHub Markdown and Slack mrkdwn format."""

import re


def github_to_slack(text: str) -> str:
    """Convert GitHub-flavored Markdown to Slack mrkdwn."""
    if not text:
        return "_No description_"

    result = text

    # Headers: ## Heading -> *Heading*
    result = re.sub(r"^#{1,6}\s+(.+)$", r"*\1*", result, flags=re.MULTILINE)

    # Bold: **text** -> *text*
    result = re.sub(r"\*\*(.+?)\*\*", r"*\1*", result)

    # Links: [text](url) -> <url|text>
    result = re.sub(r"\[([^\]]+)\]\(([^)]+)\)", r"<\2|\1>", result)

    # Images: ![alt](url) -> <url|alt> (image)
    result = re.sub(r"!\[([^\]]*)\]\(([^)]+)\)", r"<\2|\1 (image)>", result)

    # Inline code and code blocks stay the same in Slack mrkdwn

    # Strikethrough: ~~text~~ -> ~text~
    result = re.sub(r"~~(.+?)~~", r"~\1~", result)

    return result


def slack_to_github(text: str) -> str:
    """Convert Slack mrkdwn to GitHub-flavored Markdown."""
    if not text:
        return ""

    result = text

    # Slack user mentions: <@U01ABC123> -> @U01ABC123
    result = re.sub(r"<@(\w+)>", r"@\1", result)

    # Slack channel mentions: <#C01ABC123|channel-name> -> #channel-name
    result = re.sub(r"<#\w+\|([^>]+)>", r"#\1", result)

    # Slack links: <url|text> -> [text](url)
    result = re.sub(r"<(https?://[^|>]+)\|([^>]+)>", r"[\2](\1)", result)

    # Bare Slack links: <url> -> url
    result = re.sub(r"<(https?://[^>]+)>", r"\1", result)

    # Bold: *text* -> **text** (but not inside code blocks)
    # Be careful not to double-convert already bold text
    result = re.sub(r"(?<!\*)\*([^*\n]+)\*(?!\*)", r"**\1**", result)

    # Strikethrough: ~text~ -> ~~text~~
    result = re.sub(r"(?<!~)~([^~\n]+)~(?!~)", r"~~\1~~", result)

    return result
