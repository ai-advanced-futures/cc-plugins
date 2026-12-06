"""Maps contract text to applicable regulatory compliance requirements."""
import re as _re
from dataclasses import dataclass, field
from enum import Enum
from pathlib import Path

from scripts.utils import check_keyword


class ComplianceStatus(str, Enum):
    MEETS = "MEETS"
    FAILS = "FAILS"
    PARTIAL = "PARTIAL"


COMPLIANCE_DIR = Path(__file__).parent.parent / "compliance"


@dataclass
class ComplianceReport:
    by_regulation: dict[str, dict]   # {regulation: {req_id: {status, ...}}}
    overall_status: ComplianceStatus
    deadlines: dict[str, str] = field(default_factory=dict)
    skipped_regulations: list[str] = field(default_factory=list)


def _parse_requirements(text: str) -> list[dict]:
    """Extract requirements from structured compliance markdown."""
    pattern = _re.compile(
        r"## Requirement: (?P<id>\S+)\n"
        r"- \*\*Regulation:\*\* (?P<regulation>.+)\n"
        r"- \*\*Article/Section:\*\* (?P<article>.+)\n"
        r"- \*\*Applies-to:\*\* (?P<applies_to>.+)\n"
        r"- \*\*Required-clause:\*\* (?P<required_clause>.+)\n"
        r"- \*\*Keywords:\*\* (?P<keywords>.+)\n"
        r"(?:- \*\*Deadline:\*\* (?P<deadline>.+)\n)?"
        r"(?:- \*\*Penalty:\*\* (?P<penalty>.+)\n)?"
        r"(?:- \*\*Recommendation:\*\* (?P<recommendation>.+)\n)?",
        _re.MULTILINE,
    )
    reqs = []
    for m in pattern.finditer(text):
        reqs.append({
            "id": m.group("id"),
            "regulation": m.group("regulation").strip(),
            "article": m.group("article").strip(),
            "applies_to": m.group("applies_to").strip(),
            "required_clause": m.group("required_clause").strip(),
            "keywords": [k.strip() for k in m.group("keywords").split(",")],
            "deadline": (m.group("deadline") or "").strip() or None,
            "penalty": (m.group("penalty") or "").strip() or None,
            "recommendation": (m.group("recommendation") or "").strip() or None,
        })
    return reqs


def check_compliance(
    contract_text: str,
    regulations: list[str],
) -> ComplianceReport:
    """
    Check contract text against specified regulatory requirements.

    Args:
        contract_text: Full contract text
        regulations: List of regulation IDs (e.g. ["gdpr", "ccpa"])

    Returns:
        ComplianceReport with per-regulation results and overall status
    """
    if not regulations:
        raise ValueError("At least one regulation must be specified")

    by_regulation = {}
    deadlines = {}
    report_skipped = []

    for reg in regulations:
        reg_file = COMPLIANCE_DIR / f"{reg}.md"
        if not reg_file.exists():
            report_skipped.append(reg)
            continue

        requirements = _parse_requirements(reg_file.read_text())
        reg_results = {}

        for req in requirements:
            found = any(check_keyword(contract_text, kw) for kw in req["keywords"])
            reg_results[req["id"]] = {
                "status": ComplianceStatus.MEETS if found else ComplianceStatus.FAILS,
                "article": req["article"],
                "required_clause": req["required_clause"],
            }
            # Capture deadline from first requirement that has one
            if req.get("deadline") and reg not in deadlines:
                deadlines[reg] = req["deadline"]

        by_regulation[reg] = reg_results

    # Compute overall status
    all_statuses = [
        r["status"]
        for reg_results in by_regulation.values()
        for r in reg_results.values()
    ]
    if not all_statuses:
        # All regulations were unknown/skipped — cannot confirm compliance
        overall = ComplianceStatus.PARTIAL
    elif all(s == ComplianceStatus.MEETS for s in all_statuses):
        overall = ComplianceStatus.MEETS
    elif all(s == ComplianceStatus.FAILS for s in all_statuses):
        overall = ComplianceStatus.FAILS
    else:
        overall = ComplianceStatus.PARTIAL

    return ComplianceReport(
        by_regulation=by_regulation,
        overall_status=overall,
        deadlines=deadlines,
        skipped_regulations=report_skipped,
    )
