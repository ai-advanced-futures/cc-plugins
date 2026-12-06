# scripts/models.py
"""Canonical data models shared across tech-contracts v2 pipeline and MCP servers."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Literal, TypedDict


class ComplianceFinding(TypedDict):
    regulation: str
    status: Literal["MEETS", "FAILS", "PARTIAL"]


@dataclass
class ClauseAddress:
    raw: str
    normalized: str
    pattern: Literal["decimal", "article-section", "clause"]
    heading: str
    depth: list[str]


@dataclass
class RedlineRecord:
    record_id: str
    session_id: str
    clause_address: ClauseAddress
    clause_name: str
    change_type: Literal["modify", "add", "delete", "restructure"]
    original: str | None
    proposed: str | None
    rationale: str
    framework_citation: str
    legal_citations: list[str]
    priority: Literal["critical", "high", "medium", "low"]
    status: Literal["proposed", "accepted", "rejected", "pending", "superseded"]
    persona: Literal["consumer", "seller", "consultant"]
    status_updated_at: str | None = None

    def __post_init__(self):
        valid_change_types = ("modify", "add", "delete", "restructure")
        valid_priorities = ("critical", "high", "medium", "low")
        valid_statuses = ("proposed", "accepted", "rejected", "pending", "superseded")
        valid_personas = ("consumer", "seller", "consultant")
        if self.change_type not in valid_change_types:
            raise ValueError(f"Invalid change_type: {self.change_type!r}. Valid: {valid_change_types}")  # noqa: E501
        if self.priority not in valid_priorities:
            raise ValueError(f"Invalid priority: {self.priority!r}. Valid: {valid_priorities}")
        if self.status not in valid_statuses:
            raise ValueError(f"Invalid status: {self.status!r}. Valid: {valid_statuses}")
        if self.persona not in valid_personas:
            raise ValueError(f"Invalid persona: {self.persona!r}. Valid: {valid_personas}")


@dataclass
class DealRecord:
    deal_id: str
    session_id: str
    contract_type: Literal["saas", "paas", "licensed", "ai-first", "consulting", "nda"]
    jurisdiction: list[str]
    persona: Literal["consumer", "seller", "consultant"]
    parties: dict[str, str]
    risk_rating: Literal["RED", "YELLOW", "GREEN"]
    redline_records: list[str]
    compliance_findings: list[ComplianceFinding]
    created_at: str = ""

    def __post_init__(self):
        valid_contract_types = ("saas", "paas", "licensed", "ai-first", "consulting", "nda")
        valid_personas = ("consumer", "seller", "consultant")
        valid_risk_ratings = ("RED", "YELLOW", "GREEN")
        if self.contract_type not in valid_contract_types:
            raise ValueError(f"Invalid contract_type: {self.contract_type!r}")
        if self.persona not in valid_personas:
            raise ValueError(f"Invalid persona: {self.persona!r}")
        if self.risk_rating not in valid_risk_ratings:
            raise ValueError(f"Invalid risk_rating: {self.risk_rating!r}")
        valid_finding_statuses = ("MEETS", "FAILS", "PARTIAL")
        for finding in self.compliance_findings:
            if finding.get("status") not in valid_finding_statuses:
                raise ValueError(
                    f"Invalid ComplianceFinding status: {finding.get('status')!r}. "
                    f"Valid: {valid_finding_statuses}"
                )


@dataclass
class MatchResult:
    confidence: Literal["exact", "heading", "fuzzy", "none"]
    addr1_normalized: str
    addr2_normalized: str
    basis: str
