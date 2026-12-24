"""Write the files of a graph bundle, and refuse each symbolic link in their path.

The same file is in each plugin whose save code uses it, and in the vendored scripts of the
architecture plugin: change all the copies together. `tests/test_graph_save_code.py` compares them.

`root` is the folder that holds the bundle: the project root, or the work folder of a command that
builds pages before it puts them in place. A link above `root` is followed. No function resolves a
path before its check, because a resolved path hides the link.
"""
from __future__ import annotations

import os
import shutil
import stat
import tempfile
import time
from pathlib import Path

# On Windows, a program that reads a file can stop its replace for a short time: the waits in seconds.
RETRY_WAITS = (0.1, 0.2, 0.4, 0.8)


class LinkRefused(Exception):
    """A path has a symbolic link, or is not below the root. The command prints the text and exits 1."""


def _shown(root, path) -> str:
    """The path from the root, on 1 line: a control character or a line break shows in its escaped form."""
    path = Path(path)
    text = path.relative_to(root).as_posix() if path.is_relative_to(root) else str(path)
    return "".join(c if c.isprintable() else c.encode("unicode_escape").decode("ascii") for c in text)


def _is_link(path) -> bool:
    isjunction = getattr(os.path, "isjunction", None)  # Python 3.12 and later
    return os.path.islink(path) or bool(isjunction and isjunction(path))


def _first_link(root, path) -> Path | None:
    """The first part of `path` below `root` that is a link, from the top. Refuse a path that is not below `root`."""
    root, path = Path(root), Path(path)
    if not path.is_relative_to(root) or ".." in path.relative_to(root).parts:
        raise LinkRefused(f"{_shown(root, path)} is not a path below the project root, so nothing is written.")
    place = root
    for part in path.relative_to(root).parts:
        place = place / part
        if _is_link(place):
            return place
    return None


def _refusal(root, links) -> LinkRefused:
    first = min(links, key=lambda link: Path(link).relative_to(root).as_posix())
    text = (f"{_shown(root, first)} is a symbolic link, so nothing is written. "
            "Put the file or the folder itself there.")
    return LinkRefused(text + (f" ({len(links)} links in all)" if len(links) > 1 else ""))


def check_path(root, path) -> None:
    """Refuse `path` when a part of it below `root` is a link. A part that does not exist is correct."""
    link = _first_link(root, path)
    if link is not None:
        raise _refusal(root, [link])


def check_bundle(root, *paths) -> None:
    """Refuse the paths when one of them, or a file or a folder below one of them, is a link.

    The walk does not enter a hidden folder below a path, for example `.obsidian`: no command edits a file there.
    The error names the first link in sort order, and gives the count."""
    links = set()
    for path in map(Path, paths):
        link = _first_link(root, path)
        if link is not None:
            links.add(link)
            continue
        folders = [str(path)]
        while folders:
            # The entry knows its type, so a large project needs no system call for each file.
            try:
                with os.scandir(folders.pop()) as found:
                    entries = list(found)
            except OSError:  # a file, or no such folder; the write itself gives each other error
                continue
            for entry in entries:
                if entry.is_symlink() or (hasattr(entry, "is_junction") and entry.is_junction()):
                    links.add(Path(entry.path))
                elif entry.is_dir() and not entry.name.startswith("."):
                    folders.append(entry.path)
    if links:
        raise _refusal(root, links)


def _new_mode() -> int:
    """The mode of a new file: 0o666 without the bits of the umask, which only a set can read."""
    mask = os.umask(0o022)
    os.umask(mask)
    return 0o666 & ~mask


def _replace(source, target) -> None:
    for wait in RETRY_WAITS if os.name == "nt" else ():
        try:
            os.replace(source, target)
            return
        except PermissionError:
            time.sleep(wait)
    os.replace(source, target)


def write_bytes(root, path, data) -> None:
    """Write `data` to a temporary file in the folder of `path`, then put it in the place of `path`.

    A write that fails keeps the old file. The mode of an old file stays."""
    path = Path(path)
    check_path(root, path)
    path.parent.mkdir(parents=True, exist_ok=True)
    handle, temp = tempfile.mkstemp(dir=path.parent, prefix=f".{path.name}.", suffix=".tmp")
    try:
        with os.fdopen(handle, "wb") as stream:
            stream.write(data)
        os.chmod(temp, stat.S_IMODE(path.stat().st_mode) if path.exists() else _new_mode())
        _replace(temp, path)
    except BaseException:
        os.unlink(temp)
        raise


def write_text(root, path, text, newline="") -> None:
    """`write_bytes` for UTF-8 text. `newline` has the meaning that it has in `open`: None gives the line end of the system."""
    end = os.linesep if newline is None else newline
    write_bytes(root, path, (text.replace("\n", end) if end else text).encode("utf-8"))


def create_text(root, path, text) -> None:
    """Make the new file `path`. FileExistsError when it is there: an entry file of the log never replaces a file."""
    check_path(root, path)
    with Path(path).open("x", encoding="utf-8", newline="") as handle:
        handle.write(text)


def make_folder(root, path) -> None:
    """Make the folder and each folder above it that is missing."""
    check_path(root, path)
    Path(path).mkdir(parents=True, exist_ok=True)


def remove_file(root, path, missing_ok=False) -> None:
    check_path(root, path)
    Path(path).unlink(missing_ok=missing_ok)


def move(root, source, target, made=None) -> None:
    """Move a file or a folder below `root`. `made` is the work folder that holds `source`, when `root` does not.

    A move below `root` is 1 rename: it is done in full, or an error leaves the 2 places as they were. Only a work
    folder can be on a different disk, so only a move out of it can copy."""
    check_path(root if made is None else made, source)
    check_path(root, target)
    if made is None:
        _replace(source, target)
    else:
        shutil.move(str(source), str(target))
