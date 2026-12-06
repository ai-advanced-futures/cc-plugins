"""Shared JSON Schema validation primitives for mission-control plugin scripts.

FormatChecker (uuid + date-time) + SCHEMAS_DIR for validating against the local
copy of the Charter schema in the plugin's own schemas/ folder. mc-local copy of the
gtm/aiml/architecture helper — NO cross-plugin import (Charter §6.1). Reached via
sys.path.insert(scripts) + bare import (mc scripts/ is not a package).
"""
from __future__ import annotations

import re
from datetime import datetime
from pathlib import Path
from urllib.parse import urlparse

from jsonschema import FormatChecker

# scripts -> mission-control; the plugin keeps a copy of the one schema it uses
SCHEMAS_DIR = Path(__file__).resolve().parents[1] / "schemas"

FORMAT_CHECKER = FormatChecker()

_UUID_RE = re.compile(
    r"^[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}$"
)


@FORMAT_CHECKER.checks("uuid", raises=ValueError)
def _check_uuid(value):
    if not isinstance(value, str):
        raise ValueError(f"uuid must be string, got {type(value).__name__}")
    if not _UUID_RE.match(value):
        raise ValueError(f"invalid uuid: {value!r}")
    return True


@FORMAT_CHECKER.checks("date-time", raises=ValueError)
def _check_iso8601(value):
    if not isinstance(value, str):
        raise ValueError(f"date-time must be string, got {type(value).__name__}")
    datetime.fromisoformat(value.replace("Z", "+00:00"))
    return True


@FORMAT_CHECKER.checks("uri", raises=ValueError)
def _check_uri(value):
    if not isinstance(value, str):
        raise ValueError(f"uri must be string, got {type(value).__name__}")
    parsed = urlparse(value)
    if not parsed.scheme:
        raise ValueError(f"invalid uri (missing scheme): {value!r}")
    if parsed.scheme in ("http", "https", "ftp", "wss") and not parsed.netloc:
        raise ValueError(f"invalid uri (empty authority for {parsed.scheme}): {value!r}")
    return True
