# lib/specificity_injector.py
"""Detects market discovery DPOs and injects beachhead specificity requirements.

Called by planner.md for each DPO descriptor before writing dpo-plan.json.
See ADR-016 for rationale and propagation path.
"""
from __future__ import annotations

MARKET_DISCOVERY_SIGNALS = [
    "market-discovery", "beachhead", "icp", "segment", "customer-discovery",
    "identify segment", "define icp", "size market", "prioritize segment",
    "who is the customer", "target market", "buyer profile",
]

SPECIFICITY_BLOCK = (
    "SPECIFICITY REQUIRED for market segment definitions:\n"
    '- Named specialty or vertical (e.g., "interventional cardiologists", not "physicians")\n'
    '- Geography scope (e.g., "Southeast US independent practices", not "US market")\n'
    '- Practice/org size (e.g., "2-10 physician independent practices", not "small practices")\n'
    '- Buyer archetype with budget authority (e.g., "office manager controlling EMR budget")\n'
    "Generic segment descriptors without these four dimensions are not acceptable in this output."
)


def should_inject(dpo_descriptor: dict) -> bool:
    """Return True if this DPO requires specificity injection."""
    text = " ".join([
        dpo_descriptor.get("pathway", ""),
        dpo_descriptor.get("outcome", ""),
        dpo_descriptor.get("context", ""),
    ]).lower()
    return any(signal in text for signal in MARKET_DISCOVERY_SIGNALS)


def inject_specificity(dpo_descriptor: dict) -> dict:
    """Return a copy of dpo_descriptor with the specificity block injected.

    If should_inject() is False, returns the original dict unchanged.
    Does not mutate the input.
    """
    if not should_inject(dpo_descriptor):
        return dpo_descriptor
    result = dict(dpo_descriptor)
    existing = result.get("context", "").strip()
    if existing:
        result["context"] = f"{existing}\n\n{SPECIFICITY_BLOCK}".strip()
    else:
        result["context"] = SPECIFICITY_BLOCK
    result["specificity_injected"] = True
    return result
