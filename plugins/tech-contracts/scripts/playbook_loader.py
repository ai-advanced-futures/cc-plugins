"""
playbook_loader.py — Two-tier organizational playbook detection, parsing, and merging.

Lookup hierarchy (most specific wins per clause_id):
  1. .tech-contracts/playbook-{contract_type}.md  (type overlay)
  2. .tech-contracts/playbook.md                  (org-level)
  3. Framework defaults  (clause library — not handled here)

Playbook markdown format:

    ## Clause: {clause_id}
    - **Standard position:** ...
    - **Acceptable range:** ...
    - **Escalation trigger:** ...
    - **Routing:** sign | negotiate | escalate
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Literal, Optional

VALID_ROUTINGS = ("negotiate", "escalate")
VALID_CONTRACT_TYPES = ("saas", "paas", "licensed", "ai-first", "consulting", "nda")

_CLAUSE_HEADER = re.compile(r"^##\s+Clause:\s+(\S+)", re.MULTILINE)
_FIELD = re.compile(r"-\s+\*\*(?P<key>[^*:]+):\*\*\s*(?P<value>.+)")
_FIELD_MAP = {
    "standard position": "standard_position",
    "acceptable range": "acceptable_range",
    "escalation trigger": "escalation_trigger",
    "routing": "routing",
}


@dataclass
class PlaybookEntry:
    clause_id: str
    standard_position: str = ""
    acceptable_range: str = ""
    escalation_trigger: str = ""
    routing: Literal["sign", "negotiate", "escalate"] = "negotiate"

    def __post_init__(self) -> None:
        if self.routing not in VALID_ROUTINGS:
            raise ValueError(
                f"Invalid routing {self.routing!r} for clause {self.clause_id!r}. "
                f"Valid values: {VALID_ROUTINGS}"
            )


@dataclass
class PlaybookResult:
    org_playbook_path: Optional[Path]
    type_playbook_path: Optional[Path]
    entries: dict[str, PlaybookEntry] = field(default_factory=dict)

    @property
    def loaded(self) -> bool:
        return bool(self.org_playbook_path or self.type_playbook_path)

    @property
    def clause_count(self) -> int:
        return len(self.entries)

    def get(self, clause_id: str) -> Optional[PlaybookEntry]:
        return self.entries.get(clause_id)


def parse_playbook_file(path: Path) -> dict[str, PlaybookEntry]:
    """Parse a playbook markdown file into a clause_id → PlaybookEntry mapping.

    Raises:
        FileNotFoundError: path does not exist.
        ValueError: a routing value is not in VALID_ROUTINGS.
    """
    if not path.exists():
        raise FileNotFoundError(f"Playbook file not found: {path}")

    text = path.read_text(encoding="utf-8")
    entries: dict[str, PlaybookEntry] = {}

    # Split on ## Clause: headers; sections[0] is the preamble, then pairs of (id, body)
    parts = _CLAUSE_HEADER.split(text)
    it = iter(parts[1:])
    for clause_id, body in zip(it, it):
        clause_id = clause_id.strip()
        fields: dict[str, str] = {}
        for line in body.splitlines():
            m = _FIELD.match(line.strip())
            if m:
                mapped = _FIELD_MAP.get(m.group("key").strip().lower())
                if mapped:
                    fields[mapped] = m.group("value").strip()

        entries[clause_id] = PlaybookEntry(
            clause_id=clause_id,
            standard_position=fields.get("standard_position", ""),
            acceptable_range=fields.get("acceptable_range", ""),
            escalation_trigger=fields.get("escalation_trigger", ""),
            routing=fields.get("routing", "negotiate"),  # type: ignore[arg-type]
        )

    return entries


def load_playbook(
    contract_type: str,
    base_dir: Path = Path(".tech-contracts"),
) -> PlaybookResult:
    """Detect and load the two-tier playbook for the given contract type.

    Merge: type-level overlay wins over org-level for the same clause_id.

    Raises:
        ValueError: unknown contract_type or invalid routing in a playbook file.
    """
    if contract_type not in VALID_CONTRACT_TYPES:
        raise ValueError(
            f"Unknown contract type {contract_type!r}. Valid: {VALID_CONTRACT_TYPES}"
        )

    org_path = base_dir / "playbook.md"
    type_path = base_dir / f"playbook-{contract_type}.md"

    resolved_org = org_path if org_path.exists() else None
    resolved_type = type_path if type_path.exists() else None

    org_entries = parse_playbook_file(resolved_org) if resolved_org else {}
    type_entries = parse_playbook_file(resolved_type) if resolved_type else {}

    # Type overlay wins on collision
    merged = {**org_entries, **type_entries}

    return PlaybookResult(
        org_playbook_path=resolved_org,
        type_playbook_path=resolved_type,
        entries=merged,
    )


def format_playbook_summary(result: PlaybookResult) -> str:
    """Return a compact markdown block for use in agent Task prompts."""
    if not result.loaded:
        return "PLAYBOOK: none loaded"

    lines = ["PLAYBOOK LOADED", "==============="]
    if result.org_playbook_path:
        lines.append(f"Org-level:  {result.org_playbook_path}")
    if result.type_playbook_path:
        lines.append(f"Type-level: {result.type_playbook_path}")
    lines.append(f"Clauses defined: {result.clause_count}")
    lines.append("")
    for cid, entry in result.entries.items():
        lines.append(f"### {cid}")
        if entry.standard_position:
            lines.append(f"  Standard: {entry.standard_position}")
        if entry.acceptable_range:
            lines.append(f"  Range:    {entry.acceptable_range}")
        if entry.escalation_trigger:
            lines.append(f"  Escalate: {entry.escalation_trigger}")
        lines.append(f"  Routing:  {entry.routing.upper()}")
    return "\n".join(lines)
