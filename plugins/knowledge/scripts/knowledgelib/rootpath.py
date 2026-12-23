"""The project root in each form that a Windows shell gives (STORY-179).

Git Bash gives /c/x, Cygwin gives /cygdrive/c/x, and Windows gives C:/x or C:\\x.
Windows Python reads /c/x as a folder c on the current drive, so native() of
plugin_finder.py changes each form to the drive path first. Standard library only.
"""
from __future__ import annotations

from pathlib import Path

from plugin_finder import native

_GIVEN: dict[Path, str] = {}


def resolve(raw: str) -> Path:
    """The resolved root for the text of --root. It keeps the text, so that a message can name both."""
    root = native(raw).resolve()
    _GIVEN[root] = raw
    return root


def given(root) -> str:
    """The text of --root that gave this root, or the root when no text gave it."""
    return _GIVEN.get(Path(root), str(root))
