"""The --out path check of the lib scripts (STORY-348).

A named permission rule allows any argument of a script, so the script itself
refuses an --out path outside .prose-authenticity/ of the working folder.
Only the standard library.
"""
import sys
from pathlib import Path


def _refuse(raw: str) -> None:
    caller = Path(sys.argv[0]).name
    print(f"{caller}: --out {raw!r} is outside .prose-authenticity/ of the project, so it writes nothing",
          file=sys.stderr)
    sys.exit(1)


def checked_out(raw: str) -> Path:
    """The resolved --out path, or exit 1 when it is not inside .prose-authenticity/ of the working folder."""
    root = Path.cwd() / ".prose-authenticity"
    if root.is_symlink() or (root.exists() and not root.is_dir()):
        _refuse(raw)
    real_root = root.resolve()
    target = (Path.cwd() / raw).resolve()
    if target == real_root or not target.is_relative_to(real_root):
        _refuse(raw)
    return target
