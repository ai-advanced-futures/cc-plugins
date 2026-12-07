# plugins/mission-control/lib/risk_policy.py
"""Shared risk-threshold module for DPO lifecycle gating."""
from __future__ import annotations

import re

# ── Signal 1: Assessment verbs ────────────────────────────────────────────────
_ASSESSMENT_VERBS = re.compile(
    r"\b("
    r"assess|classify|evaluate|audit|recommend|decide|rate|score|rank|determine|"
    r"categorize|label|tag|prioritize|select|choose|compare|benchmark|grade|judge|"
    r"review existing|analyze existing|migrate|retire|archive|deprecate|sunset|"
    r"decommission|reuse|refactor existing|rewrite|extract from|port from|"
    r"consolidate|merge|replace|supersede"
    r")\b",
    re.IGNORECASE,
)

# Strong disposition verbs that alone imply prior context — a subset of Signal 1
# that are sufficient without a second signal.
_STRONG_DISPOSITION_VERBS = re.compile(
    r"\b("
    r"retire|reuse|rewrite|migrate|archive|deprecate|sunset|decommission|"
    r"refactor existing|supersede|port from|extract from"
    r")\b",
    re.IGNORECASE,
)

# ── Signal 2: Assessment noun phrases ────────────────────────────────────────
_ASSESSMENT_NOUNS = re.compile(
    r"\b("
    r"architecture decision|ADRs?|architectural decision record|"
    r"classification matrix|decision brief|assessment report|inventory|"
    r"landscape analysis|portfolio review|maturity assessment|gap analysis|"
    r"capability assessment|technical debt assessment|migration strategy|"
    r"disposition decision|due diligence|existing system|existing repo|"
    r"existing codebase|legacy system|prior mission|prior work|prior artifact|"
    r"prior decision"
    r")\b",
    re.IGNORECASE,
)

# ── Signal 3: required_inputs paths ──────────────────────────────────────────
_PRIOR_INPUT_RE = re.compile(
    r"(\.mission-\d+/|ADR|adr-|docs/adr/|architecture/)",
    re.IGNORECASE,
)

# ── Signal 4a: Outcome deliverable types (text-based) ────────────────────────
_OUTCOME_TYPE_RE = re.compile(
    r"\b("
    r"classification|decision|assessment|recommendation|brief|migration|"
    r"decision record|migration plan|disposition"
    r")\b",
    re.IGNORECASE,
)

# ── Signal 4b: Decision-outcome dpo_type (field-based) ───────────────────────
_DECISION_DPO_TYPES = {"design", "architecture", "strategy"}

# ── Suppression: pure-implementation signals ──────────────────────────────────
_IMPLEMENTATION_RE = re.compile(
    r"\b(build|implement|create|scaffold|write tests for|add feature|fix bug)\b",
    re.IGNORECASE,
)

# Entity extraction near signal verbs.
# Captures repo-name / system-name tokens — capitalized words OR lowercase
# multi-segment identifiers (e.g., billing-api, data-lake, foo_bar).
# Excludes single bare lowercase words to avoid harvesting common verbs/articles.
_ENTITY_RE = re.compile(
    r"\b("
    r"[A-Z][a-z0-9_-]+(?:[/-][a-z0-9_-]+)*"           # CamelCase / Capitalized
    r"|[a-z][a-z0-9]*[-_/][a-z0-9_-]+"                # multi-segment lowercase
    r")\b"
)
# Tokens to filter out of entity output (verbs/nouns matched as capitalized
# sentence starters, e.g., "Classify" at the start of a pathway).
_ENTITY_STOPWORDS = frozenset({
    "assess", "classify", "evaluate", "audit", "recommend", "decide",
    "rate", "score", "rank", "determine", "categorize", "label", "tag",
    "prioritize", "select", "choose", "compare", "benchmark", "grade",
    "judge", "migrate", "retire", "archive", "deprecate", "sunset",
    "decommission", "reuse", "rewrite", "consolidate", "merge", "replace",
    "supersede",
})


def detect_prior_context_required(dpo: dict) -> tuple[bool, list[str]]:
    """Return (required, entities) — whether this DPO needs a prior-context scan.

    Four-signal detection:
      Signal 1 (assessment verbs) + Signal 4a (outcome type text)     → True
      Signal 1 + Signal 4b (dpo_type in design/architecture/strategy) → True
      Signal 1 (strong disposition verb) alone                         → True
      Signal 4b alone (dpo_type is design/architecture/strategy)       → True
      Signal 3 (prior-mission required_inputs) alone                   → True
      Signal 1 + Signal 2 (noun phrases)                               → True
      Two or more signals from any combination                          → True
      Strong implementation suppression with no other signals           → False
    """
    text = " ".join(filter(None, [
        dpo.get("pathway", ""),
        dpo.get("outcome", ""),
        dpo.get("name", ""),
        dpo.get("description", ""),
    ]))

    s1 = bool(_ASSESSMENT_VERBS.search(text))
    s1_strong = bool(_STRONG_DISPOSITION_VERBS.search(text))
    s2 = bool(_ASSESSMENT_NOUNS.search(text))
    # A required input is `{path_or_ref, purpose, read_type}` (the descriptor schema); an old one is a string.
    s3 = any(_PRIOR_INPUT_RE.search(inp.get("path_or_ref") or "" if isinstance(inp, dict) else str(inp))
             for inp in (dpo.get("required_inputs") or []))
    s4a = bool(_OUTCOME_TYPE_RE.search(text))  # outcome deliverable text (text already includes outcome+pathway)
    dpo_type_val = dpo.get("dpo_type", "")
    s4b = dpo_type_val in _DECISION_DPO_TYPES  # decision-outcome dpo_type
    s4 = s4a or s4b

    # Suppression must NOT fire when s4b (authoritative dpo_type field) is set.
    impl = bool(_IMPLEMENTATION_RE.search(text)) and not s1 and not s3 and not s4b

    # Trigger combinations (named explicitly so the signal_count fallback doesn't hide intent):
    #   (s1 and s4)   — assessment verb + outcome deliverable text/dpo_type
    #   s3            — prior-mission/ADR path in required_inputs
    #   (s1 and s2)   — assessment verb + assessment noun phrase
    #   s1_strong     — disposition verb alone (retire/migrate/etc.) implies prior context
    #   s4b           — dpo_type=design/architecture/strategy alone is authoritative
    #   (s2 and s3)   — noun phrases co-occurring with structural prior-input paths
    #   (s2 and s4a)  — noun phrases co-occurring with outcome deliverable text
    required = (
        (s1 and s4)
        or s3
        or (s1 and s2)
        or s1_strong
        or s4b
        or (s2 and s4a)
    ) and not impl

    entities: list[str] = []
    if required and s1:
        for m in _ASSESSMENT_VERBS.finditer(text):
            start = max(0, m.start() - 50)
            end = min(len(text), m.end() + 50)
            window = text[start:end]
            for tok in _ENTITY_RE.findall(window):
                if tok.lower() in _ENTITY_STOPWORDS:
                    continue  # skip verb-as-sentence-starter false positives
                entities.append(tok)
    # Signal 4b entity token
    if required and s4b:
        entities.append(f"dpo_type:{dpo_type_val}")
    entities = list(dict.fromkeys(entities))  # deduplicate, preserve order

    return required, entities


# A plan made before the numeric field can hold a word score. The router reads it the same way.
RISK_WORDS = {"low": 0.2, "medium": 0.5, "high": 0.8}


def risk_number(value, default: float) -> float:
    """A risk score as a number: a number as it is, a word from RISK_WORDS, else `default`."""
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        return float(value)
    if isinstance(value, str):
        return RISK_WORDS.get(value.strip().lower(), default)
    return default


def compute_risk_policy(dpo: dict, yolo_safe: bool) -> dict:
    """Compute risk_policy flags from a DPO descriptor.

    A missing or unreadable risk_score counts as 1.0 (full policy) — fail-safe.
    """
    risk_score = risk_number(dpo.get("risk_score"), 1.0)
    prior_required, prior_entities = detect_prior_context_required(dpo)
    return {
        "run_simulate": not (risk_score < 0.3 and yolo_safe),
        "run_shadow": risk_score >= 0.5,
        "generate_dod": risk_score >= 0.3,
        "run_devils_advocate": True,  # Non-negotiable per ADR-022; always runs.
        "prior_context_required": prior_required,
        "prior_context_entities": prior_entities,
    }
