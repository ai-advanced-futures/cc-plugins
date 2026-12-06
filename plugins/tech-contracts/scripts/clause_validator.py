"""Validates contract text coverage against clause library."""
import re
from enum import Enum
from pathlib import Path

from scripts.utils import check_keyword


class ClauseStatus(str, Enum):
    PRESENT = "PRESENT"
    MISSING = "MISSING"
    RED_FLAG = "RED_FLAG"
    ABSENT = "ABSENT"  # red-flag clause not found in contract (good — harmful language absent)


CLAUSE_LIBRARY_DIR = Path(__file__).parent.parent / "clause-library"

VALID_CONTRACT_TYPES = {"saas", "licensed", "paas", "ai-first", "consulting"}

RED_FLAG_CLAUSE_IDS = {"saas-wfh-017", "con-wfh-006", "con-ca-007"}


def load_clause_library(contract_type: str) -> list[dict]:
    """Parse clause library markdown for the given contract type."""
    if contract_type not in VALID_CONTRACT_TYPES:
        raise ValueError(
            f"Unknown contract type: {contract_type}. Valid: {sorted(VALID_CONTRACT_TYPES)}"
        )
    lib_file = CLAUSE_LIBRARY_DIR / f"{contract_type}.md"
    return _parse_clauses(lib_file.read_text())


def _parse_clauses(text: str) -> list[dict]:
    """Extract clause definitions from structured markdown."""
    clauses = []
    pattern = re.compile(
        r"## Clause: (?P<id>\S+)\n"
        r"- \*\*Name:\*\* (?P<name>.+)\n"
        r"- \*\*Status:\*\* (?P<status>\S+)\n"
        r"- \*\*Keywords:\*\* (?P<keywords>.+)\n"
        r"- \*\*Citation:\*\* (?P<citation>.+)\n"
        r"- \*\*Consumer-priority:\*\* (?P<consumer_priority>\S+)\n"
        r"- \*\*Seller-priority:\*\* (?P<seller_priority>\S+)\n"
        r"- \*\*Consultant-priority:\*\* (?P<consultant_priority>\S+)\n"
        r"- \*\*Jurisdiction-notes:\*\* (?P<jurisdiction_notes>.+)\n"
        r"- \*\*Recommendation:\*\* (?P<recommendation>.+)",
        re.MULTILINE,
    )
    for m in pattern.finditer(text):
        clauses.append({
            "id": m.group("id"),
            "name": m.group("name").strip(),
            "status": m.group("status").strip(),
            "keywords": [k.strip() for k in m.group("keywords").split(",")],
            "citation": m.group("citation").strip(),
            "consumer_priority": m.group("consumer_priority").strip(),
            "seller_priority": m.group("seller_priority").strip(),
            "consultant_priority": m.group("consultant_priority").strip(),
            "jurisdiction_notes": m.group("jurisdiction_notes").strip(),
            "recommendation": m.group("recommendation").strip(),
        })
    return clauses


def _detect_keywords(contract_text: str, keywords: list[str]) -> bool:
    """Return True if any keyword found in contract text (case-insensitive, word-boundary aware)."""
    return any(check_keyword(contract_text, kw) for kw in keywords)


def validate_contract(contract_text: str, contract_type: str) -> dict[str, dict]:
    """
    Validate contract text against clause library.

    Returns dict keyed by clause ID with status, name, library_status, citation, recommendation.

    Status values:
    - PRESENT:   clause keywords detected in contract (normal clause, found)
    - MISSING:   clause keywords NOT detected (normal clause, absent — a gap)
    - RED_FLAG:  red-flag clause keywords detected (harmful language present — action required)
    - ABSENT:    red-flag clause keywords NOT detected (harmful language absent — no action needed)
    """
    clauses = load_clause_library(contract_type)
    results = {}

    for clause in clauses:
        found = _detect_keywords(contract_text, clause["keywords"])
        clause_id = clause["id"]

        if clause_id in RED_FLAG_CLAUSE_IDS:
            status = ClauseStatus.RED_FLAG if found else ClauseStatus.ABSENT
        else:
            status = ClauseStatus.PRESENT if found else ClauseStatus.MISSING

        results[clause_id] = {
            "status": status,
            "name": clause["name"],
            "library_status": clause["status"],
            "citation": clause["citation"],
            "recommendation": clause["recommendation"],
            "consumer_priority": clause["consumer_priority"],
            "seller_priority": clause["seller_priority"],
            "consultant_priority": clause["consultant_priority"],
        }

    return results
