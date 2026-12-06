"""Python-level pre-validator for DPO descriptor cross-field invariants."""
from __future__ import annotations


class DescriptorValidationError(ValueError):
    """Raised when a DPO descriptor violates a cross-field invariant."""


def validate_descriptor(descriptor: dict) -> None:
    invoke = descriptor.get("plugin_skills_to_invoke") or []
    skip = descriptor.get("plugin_skills_to_skip") or []
    invoke_set = {e.get("skill") for e in invoke if e.get("skill")}
    skip_set = {e.get("skill") for e in skip if e.get("skill")}
    collision = invoke_set & skip_set
    if collision:
        raise DescriptorValidationError(
            "skill(s) appear in both plugin_skills_to_invoke and "
            f"plugin_skills_to_skip: {sorted(collision)}"
        )
