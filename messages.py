"""
Message formatting helpers for the Truth or Dare Bot.
"""

from __future__ import annotations

from datetime import datetime, timezone


def format_duration(seconds: int) -> str:
    """Return a human-readable duration string (e.g. '2m 34s')."""
    if seconds < 60:
        return f"{seconds}s"
    minutes, sec = divmod(seconds, 60)
    if minutes < 60:
        return f"{minutes}m {sec}s"
    hours, minutes = divmod(minutes, 60)
    return f"{hours}h {minutes}m {sec}s"


def format_datetime(dt_str: str) -> str:
    """Parse a SQLite datetime string and return a readable date."""
    try:
        dt = datetime.strptime(dt_str, "%Y-%m-%d %H:%M:%S")
        return dt.strftime("%d %b %Y")
    except (ValueError, TypeError):
        return str(dt_str)


def display_name(first_name: str, username: str | None, anonymous: bool) -> str:
    """
    Return the display name to show in the chat.

    If *anonymous* is True we show a masked name; phone numbers and IDs are
    never exposed.
    """
    if anonymous:
        return "🕵️ Anonymous"
    return first_name


def truncate(text: str, max_len: int = 200) -> str:
    """Truncate *text* to *max_len* characters with an ellipsis."""
    if len(text) <= max_len:
        return text
    return text[: max_len - 1] + "…"


def safe_markdown(text: str) -> str:
    """Escape characters that could break Telegram MarkdownV2 formatting."""
    # We use Markdown (v1) throughout the bot, but this helper escapes
    # user-supplied text before embedding it into a template.
    for ch in r"\_*[]()~`>#+-=|{}.!":
        text = text.replace(ch, "\\" + ch)
    return text
