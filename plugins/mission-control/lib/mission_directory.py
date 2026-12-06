"""
MissionDirectory: Auto-detect and assign sequential .mission-NNN/ directories.

When a new mission is created in a repository, this module scans for existing
.mission-NNN/ directories and assigns the next sequential number (zero-padded
3-digit). Prevents mission-control from creating semantic directory names like
'.gtm/' or '.re-evaluation/' instead of '.mission-003/'.
"""

import os
import re
import threading
from datetime import datetime, timezone
from pathlib import Path

_MISSION_DIR_RE = re.compile(r"^\.mission-(\d{3})$")
# The id of a mission, written once in its folder when the folder is made (ADR-069, decision 4):
# the folder name and the UTC time to the second, such as mission-001-20261205T143015Z.
ID_FILE = "mission-id"
_ID_RE = re.compile(r"^([a-z0-9][a-z0-9._-]{0,99})-(\d{8}T\d{6}Z)$")


class IdError(ValueError):
    """The id file of a mission folder cannot be written, or holds no id of this folder."""


class MissionDirectory:
    """Utilities for managing sequential .mission-NNN/ workspace directories.

    Each mission gets its own numbered directory under the repository root.
    DPO outputs are written to sub-directories named dpo-N-slug/ (ADR-045).

    Example layout:
        .mission-001/
            dpo-1-analyze-auth/
            dpo-2-design-di/
        .mission-002/
            dpo-1-assess-gaps/
    """

    @staticmethod
    def find_existing(root: str = ".") -> list:
        """Scan root directory for .mission-NNN entries and return their numbers.

        Args:
            root: Directory to scan. Defaults to current working directory.

        Returns:
            Sorted list of existing mission numbers (integers). Empty if none.
        """
        root_path = Path(root)
        numbers = []
        try:
            for entry in root_path.iterdir():
                m = _MISSION_DIR_RE.match(entry.name)
                if m and entry.is_dir():
                    numbers.append(int(m.group(1)))
        except PermissionError:
            pass
        return sorted(numbers)

    @classmethod
    def next_number(cls, root: str = ".") -> int:
        """Return the next sequential mission number.

        Args:
            root: Directory to scan. Defaults to current working directory.

        Returns:
            1 if no missions exist, otherwise max_existing + 1.
        """
        existing = cls.find_existing(root)
        return (max(existing) + 1) if existing else 1

    @classmethod
    def next_directory_name(cls, root: str = ".") -> str:
        """Return the next sequential mission directory name.

        Args:
            root: Directory to scan. Defaults to current working directory.

        Returns:
            e.g. ".mission-001", ".mission-002", ".mission-003"
        """
        n = cls.next_number(root)
        return f".mission-{n:03d}"

    @staticmethod
    def dpo_subdir(dpo_id: int, slug: str) -> str:
        """Generate the DPO sub-directory name within a mission directory.

        Normalizes slug: lowercased, spaces/underscores replaced with hyphens,
        non-alphanumeric characters (except hyphens) stripped.

        Args:
            dpo_id: 1-based DPO sequence number.
            slug: Human-readable DPO name to normalize.

        Returns:
            e.g. "dpo-1-analyze-auth-module", "dpo-2-design-di-architecture"
        """
        normalized = slug.lower()
        normalized = re.sub(r"[ _]+", "-", normalized)
        normalized = re.sub(r"[^a-z0-9-]", "", normalized)
        normalized = re.sub(r"-+", "-", normalized).strip("-")
        return f"dpo-{dpo_id}-{normalized}"

    @classmethod
    def create(cls, mission_dir, root: str = ".", now=None) -> Path:
        """Create the mission directory if it doesn't already exist, and write its id once.

        Args:
            mission_dir: Directory name (e.g. ".mission-003") or full Path.
            root: Repository root where mission_dir should be created.
            now: The time of the id (default: now, UTC). An id that exists stays.

        Returns:
            Absolute path to the created (or existing) directory.
        """
        path = Path(root) / mission_dir
        path.mkdir(parents=True, exist_ok=True)
        cls.write_id(path, now=now)
        return path.resolve()

    @staticmethod
    def _check(mission_dir):
        """(id, None) for a valid id file, else (None, the reason)."""
        path = Path(mission_dir)
        try:
            text = (path / ID_FILE).read_text(encoding="utf-8").strip()
        except FileNotFoundError:
            return None, "is missing"
        except (OSError, UnicodeDecodeError) as error:
            return None, "cannot be read: %s" % (getattr(error, "strerror", None) or error)
        if not text:
            return None, "is empty"
        match = _ID_RE.match(text)
        try:
            datetime.strptime(match.group(2), "%Y%m%dT%H%M%SZ") if match else None
        except ValueError:
            match = None
        if not match:
            return None, "holds %r, which is not an id" % text[:60]
        if match.group(1) != path.name.lstrip("."):
            # A copied or edited file must not join this mission to the pages of another one.
            return None, "holds the id of another folder, %s" % match.group(1)
        return text, None

    @classmethod
    def read_id(cls, mission_dir):
        """The id in the id file of the folder, or None when the file is missing or is not an id of
        this folder."""
        return cls._check(mission_dir)[0]

    @classmethod
    def ensure_id(cls, mission_dir) -> str:
        """The id of the folder. When the folder has no id file, write one now: whatever made the
        folder, the first code that needs the id makes it, and it stays for the life of the folder.
        Raise IdError when the file cannot be written, or holds no id of this folder: it is never
        replaced."""
        if not (Path(mission_dir) / ID_FILE).exists():
            try:
                cls.write_id(mission_dir)
            except OSError as error:
                raise IdError("cannot be written: %s" % (error.strerror or error))
        found, reason = cls._check(mission_dir)
        if found is None:
            raise IdError(reason)
        return found

    @classmethod
    def write_id(cls, mission_dir, now=None) -> str:
        """Write the id file once, and return the id in the folder. The file is written whole under
        another name, then linked to its name: a link never replaces a file, so one writer wins and no
        reader sees half an id. A second call, such as pre-flight run again, changes nothing."""
        path = Path(mission_dir)
        stamp = (now or datetime.now(timezone.utc)).astimezone(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
        mission_id = "%s-%s" % (path.name.lstrip("."), stamp)
        temporary = path / (".%s.%d.%d" % (ID_FILE, os.getpid(), threading.get_ident()))
        temporary.write_text(mission_id + "\n", encoding="utf-8")
        try:
            os.link(temporary, path / ID_FILE)
        except FileExistsError:
            pass
        finally:
            temporary.unlink()
        return cls.read_id(path)
