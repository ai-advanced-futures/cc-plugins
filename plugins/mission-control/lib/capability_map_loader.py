"""Load capability-map.yaml and return {stage: provider} mapping."""
from pathlib import Path

import yaml


def load_capability_map(path: Path) -> dict[str, str]:
    """Return {stage: provider} dict. Empty dict if file missing.

    Handles the production format from capability_resolver.build_capability_map():
        {stage: {primary: {skill: ..., agent: ...}, fallback: ..., resolution_tier: N}}

    The "provider" is the fully-qualified agent/skill identifier (prefer agent if
    present, else skill). The "_meta" key is skipped. Entries without a resolved
    primary are skipped (caller treats as unresolved).

    Raises yaml.YAMLError on malformed YAML (caller decides fallback).
    """
    p = Path(path)
    if not p.exists():
        return {}
    data = yaml.safe_load(p.read_text()) or {}
    result: dict[str, str] = {}
    for stage, info in data.items():
        if stage.startswith("_"):  # skip _meta and other reserved keys
            continue
        if not isinstance(info, dict):
            continue
        primary = info.get("primary") or {}
        if not isinstance(primary, dict):
            continue
        provider = primary.get("agent") or primary.get("skill")
        if provider:
            result[stage] = provider
    return result
