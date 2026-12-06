"""5-signal classifier for synthesis-producing DPOs.

ANY signal → True. Signal 4 (explicit `synthesis_class`) overrides all
other signals when set to "trivial" — explicit user/planner overrides win.

Mirrors lib/substantive_creation.py pattern (ADR-044). Used by
synthesis-discipline-stage-agent to decide whether to dispatch
grounded-synthesis / promotion checks for a DPO.

Stdlib-only. No external dependencies (per spec §8.5 / ADR-046).
"""
from __future__ import annotations

import re
from pathlib import Path

SYNTHESIS_NAMING_RE = re.compile(
    r"(strategy|analysis|synthesis|brief|memo|report|summary)", re.IGNORECASE
)
SYNTHESIS_PATHS = (
    "briefs/", "summaries/", "reports/", "memos/", "strategy/", "org-design/",
)
SYNTHESIS_PATHWAYS = {"strategic", "analysis", "research"}
MIN_WORD_COUNT_SIGNAL_1 = 500


def classify(dpo_state: dict) -> bool:
    """Return True if ANY of the 5 signals fires.

    Signals (any one trips classification → True):
      1. produced artifact ≥500 words under a canonical synthesis path
         (briefs/, summaries/, reports/, memos/, strategy/, org-design/)
      2. produced artifact whose filename matches a synthesis naming
         pattern (strategy|analysis|synthesis|brief|memo|report|summary)
      3. DPO descriptor declares sources_required: true
      4. DPO descriptor sets synthesis_class: "grounded"
      5. DPO pathway is one of {strategic, analysis, research}

    Explicit override:
      synthesis_class == "trivial" forces False regardless of other signals.
    """
    # Signal 4 (explicit override, fastest check)
    sc = dpo_state.get("synthesis_class")
    if sc == "grounded":
        return True
    if sc == "trivial":
        return False  # explicit override beats other signals

    # Signal 3 (descriptor declaration)
    if dpo_state.get("sources_required"):
        return True

    # Signal 5 (pathway)
    if dpo_state.get("pathway") in SYNTHESIS_PATHWAYS:
        return True

    # Signal 1 (artifact size + canonical path)
    for art in dpo_state.get("produced_artifacts", []):
        path = art.get("path", "")
        if any(path.startswith(p) for p in SYNTHESIS_PATHS):
            if art.get("word_count", 0) >= MIN_WORD_COUNT_SIGNAL_1:
                return True

    # Signal 2 (synthesis naming pattern in ANY produced artifact)
    for art in dpo_state.get("produced_artifacts", []):
        if SYNTHESIS_NAMING_RE.search(Path(art.get("path", "")).name):
            return True

    return False
