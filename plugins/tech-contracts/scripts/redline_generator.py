"""Generates annotated diffs between original and revised contract text."""
import difflib
from dataclasses import dataclass
from enum import Enum


class ChangeType(str, Enum):
    ADDITION = "ADDITION"
    REMOVAL = "REMOVAL"


@dataclass
class Change:
    change_type: ChangeType
    text: str
    line_number: int
    reason: str | None = None


@dataclass
class RedlineResult:
    changes: list[Change]
    summary: str
    total_changes: int


def generate_redline(
    original: str,
    revised: str,
    change_reasons: dict[str, str] | None = None,
) -> RedlineResult:
    """
    Generate annotated diff between original and revised contract text.

    Args:
        original: Original contract text
        revised: Revised contract text
        change_reasons: Optional dict mapping text snippets to reason strings

    Returns:
        RedlineResult with list of annotated changes
    """
    change_reasons = change_reasons or {}
    if not original or not revised:
        raise ValueError("original and revised contract text must not be empty")
    original_lines = original.splitlines(keepends=True)
    revised_lines = revised.splitlines(keepends=True)

    changes = []
    differ = difflib.unified_diff(original_lines, revised_lines, lineterm="")

    line_num = 0
    for diff_line in differ:
        if diff_line.startswith("---") or diff_line.startswith("+++") or diff_line.startswith("@@"):
            if diff_line.startswith("@@"):
                # Extract line number from unified diff header
                parts = diff_line.split(" ")
                try:
                    # parts[2] is "+<start>,<count>" — revised-file hunk start
                    line_num = int(parts[2][1:].split(",")[0])
                except (IndexError, ValueError):
                    line_num = 0
            continue

        if diff_line.startswith("+"):
            text = diff_line[1:].strip()
            if text:
                reason = next(
                    (r for snippet, r in change_reasons.items() if snippet in text),
                    None,
                )
                changes.append(Change(
                    change_type=ChangeType.ADDITION,
                    text=text,
                    line_number=line_num,
                    reason=reason,
                ))
            line_num += 1
        elif diff_line.startswith("-"):
            text = diff_line[1:].strip()
            if text:
                changes.append(Change(
                    change_type=ChangeType.REMOVAL,
                    text=text,
                    line_number=line_num,
                    reason=None,
                ))
            line_num += 1
        else:
            line_num += 1

    additions = sum(1 for c in changes if c.change_type == ChangeType.ADDITION)
    removals = sum(1 for c in changes if c.change_type == ChangeType.REMOVAL)
    summary = f"{len(changes)} change(s): {additions} addition(s), {removals} removal(s)"

    return RedlineResult(
        changes=changes,
        summary=summary,
        total_changes=len(changes),
    )
