"""Maps party jurisdictions to applicable compliance regulatory frameworks."""
from dataclasses import dataclass, field

JURISDICTION_REGULATIONS = {
    "US": ["ccpa", "soc2"],
    "EU": ["gdpr"],
    "UK": ["uk-gdpr"],
    "CA": ["ccpa", "soc2"],
    "CANADA": ["pipeda"],
    "GLOBAL": ["gdpr", "ccpa", "uk-gdpr", "soc2"],
}

AI_CONTRACT_TYPES = {"ai-first"}

KNOWN_JURISDICTIONS = set(JURISDICTION_REGULATIONS.keys())


@dataclass
class JurisdictionResult:
    regulations: list[str]
    jurisdiction_clause_type: str
    notes: list[str] = field(default_factory=list)


def map_jurisdictions(
    party_locations: list[str],
    contract_type: str = None,
    has_health_data: bool = False,
) -> JurisdictionResult:
    """
    Maps party locations to applicable compliance frameworks.

    Args:
        party_locations: List of jurisdiction codes (e.g. ["US", "EU"])
        contract_type: Contract type string (e.g. "ai-first", "saas")
        has_health_data: Conditional HIPAA trigger

    Returns:
        JurisdictionResult with sorted regulation list and jurisdiction clause type
    """
    if not party_locations:
        raise ValueError("At least one jurisdiction must be provided")

    regulations = set()
    notes = []

    for loc in party_locations:
        loc_upper = loc.upper()
        if loc_upper not in KNOWN_JURISDICTIONS:
            regulations.update(JURISDICTION_REGULATIONS["GLOBAL"])
            notes.append(f"Unknown jurisdiction '{loc}' — defaulted to GLOBAL regulations")
        else:
            regulations.update(JURISDICTION_REGULATIONS[loc_upper])

    # AI-specific frameworks for AI-first contracts
    if contract_type and contract_type in AI_CONTRACT_TYPES:
        if "gdpr" in regulations:            # EU jurisdiction
            regulations.add("eu-ai-act")
        # NIST AI RMF: for US-based AI contracts
        if "ccpa" in regulations or "soc2" in regulations:
            regulations.add("nist-ai-rmf")
        # ISO 42001: always triggers for AI-first contracts (international standard, all jurisdictions)  # noqa: E501
        regulations.add("iso-42001")

    # HIPAA: conditional trigger
    if has_health_data:
        regulations.add("hipaa")

    # Jurisdiction clause type (HCCH)
    unique_locs = {loc.upper() for loc in party_locations}
    if len(unique_locs) > 1 or "GLOBAL" in unique_locs:
        clause_type = "non-exclusive"
        notes.append("Cross-border: non-exclusive or asymmetric jurisdiction clause recommended (HCCH)")  # noqa: E501
    else:
        clause_type = "exclusive"

    return JurisdictionResult(
        regulations=sorted(regulations),
        jurisdiction_clause_type=clause_type,
        notes=notes,
    )
