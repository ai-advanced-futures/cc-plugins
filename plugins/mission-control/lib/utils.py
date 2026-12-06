"""Shared utilities for mission-control lib modules."""
from typing import Literal


def truncate_at_word_boundary(text: str, max_chars: int) -> str:
    """Truncate text to max_chars, breaking at the last word boundary."""
    if len(text) <= max_chars:
        return text
    candidate = text[:max_chars]
    last_space = candidate.rfind(" ")
    return (candidate[:last_space] if last_space > max_chars // 2 else candidate).rstrip()


def derive_short_title(goal: str, max_len: int = 60) -> str:
    """Extract a display title from a goal string, breaking at clause boundaries.

    Searches up to 33% beyond max_len for a separator so the result reads as a
    complete phrase rather than a hard-truncated word fragment.
    """
    if len(goal) <= max_len:
        return goal
    window = goal[: max_len + max_len // 3]
    for sep in (",", ";", " -", " —"):
        idx = window.find(sep)
        if 0 < idx <= len(window):
            return window[:idx].rstrip()
    return goal[:max_len].rstrip()


def format_duration(seconds: int, style: Literal["long", "short", "banded"] = "long") -> str:
    """Format a duration in seconds into a human-readable string.

    Args:
        seconds: Duration in seconds (non-negative integer)
        style: "long" -> "1 minute 30 seconds", "short" -> "1m 30s", "banded" -> "1-2 minutes"
    """
    if style == "short":
        if seconds < 60:
            return f"{seconds}s"
        minutes, secs = divmod(seconds, 60)
        if minutes < 60:
            return f"{minutes}m {secs}s" if secs else f"{minutes}m"
        hours, mins = divmod(minutes, 60)
        return f"{hours}h {mins}m" if mins else f"{hours}h"
    elif style == "banded":
        if seconds < 60:
            return "< 1 minute"
        elif seconds < 120:
            return "1-2 minutes"
        elif seconds < 300:
            return "2-5 minutes"
        elif seconds < 600:
            return "5-10 minutes"
        else:
            minutes = seconds // 60
            return f"~{minutes} minutes"
    else:  # long
        if seconds < 60:
            return f"{seconds} second{'s' if seconds != 1 else ''}"
        minutes, secs = divmod(seconds, 60)
        if minutes < 60:
            parts = [f"{minutes} minute{'s' if minutes != 1 else ''}"]
            if secs:
                parts.append(f"{secs} second{'s' if secs != 1 else ''}")
            return " ".join(parts)
        hours, mins = divmod(minutes, 60)
        parts = [f"{hours} hour{'s' if hours != 1 else ''}"]
        if mins:
            parts.append(f"{mins} minute{'s' if mins != 1 else ''}")
        return " ".join(parts)
