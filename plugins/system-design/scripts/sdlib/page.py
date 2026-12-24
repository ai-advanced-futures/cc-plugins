"""One page: frontmatter, head bytes, and body."""
from __future__ import annotations

import datetime as _dt
import re
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

import yaml

FRONTMATTER_RE = re.compile(r"\A---\r?\n(.*?)\r?\n---[ \t]*(?:\r?\n|\Z)", re.DOTALL)
LOAD_ERRORS = (yaml.YAMLError, ValueError, RecursionError)
_load_once = lru_cache(maxsize=None)(yaml.safe_load)


@dataclass
class Page:
    path: Path
    frontmatter: dict | None
    head: str
    body: str
    error: str = ""

    @property
    def type(self):
        return (self.frontmatter or {}).get("type")

    @property
    def id(self) -> str:
        return self.path.stem

    @property
    def title(self) -> str:
        return " ".join(str((self.frontmatter or {}).get("title") or self.path.stem).split())

    @property
    def live(self) -> bool:
        return (self.frontmatter or {}).get("status") != "deprecated"


def decode(data, errors="strict") -> str:
    """The text of a file. A CRLF line ending reads as LF (PLAN-STORY-907)."""
    return data.decode("utf-8", errors).replace("\r\n", "\n")


def read_text(path) -> str:
    return decode(Path(path).read_bytes())


def normalise(value):
    if isinstance(value, (_dt.datetime, _dt.date)):
        return value.isoformat()
    if isinstance(value, dict):
        return {k: normalise(v) for k, v in value.items()}
    if isinstance(value, list):
        return [normalise(v) for v in value]
    return value


def parse_text(path, text, load=lambda words: normalise(_load_once(words))) -> Page:
    match = FRONTMATTER_RE.match(text)
    if not match:
        return Page(Path(path), None, "", text, "the file has no frontmatter")
    try:
        data = load(match.group(1))
    except LOAD_ERRORS as error:
        return Page(Path(path), None, text[: match.end()], text[match.end():],
                    f"the frontmatter does not parse: {error.__class__.__name__}")
    if not isinstance(data, dict):
        return Page(Path(path), None, text[: match.end()], text[match.end():], "the frontmatter is not a mapping")
    return Page(Path(path), data, text[: match.end()], text[match.end():])


def parse(path) -> Page:
    return parse_text(path, read_text(path))


def ordered(frontmatter: dict, key_order) -> dict:
    first = [k for k in key_order if k in frontmatter]
    rest = sorted(k for k in frontmatter if k not in key_order)
    return {k: frontmatter[k] for k in first + rest}


def dump(frontmatter, body) -> str:
    return "---\n" + yaml.safe_dump(frontmatter, sort_keys=False, allow_unicode=True, width=1000) + "---\n" + body
