# /// script
# requires-python = ">=3.11"
# dependencies = []
# ///
"""The 5 assumptions of Phase 7: the default of each, and the check of a value that is marked as a default (STORY-287)
or as an estimate of Phase 4 (STORY-310).

The default values come from `questions/discover.json`, and the markers from `result-file.json`. This file
keeps no second copy of them. It has no dependency, so `run_phase_7.py` and `write-run` can both read it.
"""
import json
from pathlib import Path

PLUGIN_ROOT = Path(__file__).resolve().parents[1]
INPUTS = ("labor_rate", "average_error_cost", "average_revenue", "revenue_margin", "risk_tolerance")
# How evc-calculator can settle an assumption (skills/evc-calculator/SKILL.md, step `inputs`).
SOURCES = ("person", "recommended", "asked", "default", "model")
DEFAULT = "default"
MODEL = "model"
# The only assumptions that can be an estimate of Phase 4, each with its key path in p4.json (D-10597).
P4_KEYS = {"labor_rate": ("effort_baseline", "hourly_rate"), "average_error_cost": ("error_baseline", "cost_per_error")}


def defaults() -> dict:
    """The default of each assumption, from the questions file of the discover command."""
    questions = json.loads((PLUGIN_ROOT / "questions" / "discover.json").read_text(encoding="utf-8"))["questions"]
    found = {q["input"]: q["default"] for q in questions if q.get("input") in INPUTS and "default" in q}
    missing = [name for name in INPUTS if name not in found]
    if missing:
        raise ValueError("questions/discover.json has no default for %s" % ", ".join(missing))
    return found


def markers() -> dict:
    """The default marker of each assumption, from the result file declaration of the plugin."""
    declared = json.loads((PLUGIN_ROOT / "result-file.json").read_text(encoding="utf-8"))["defaults"]
    return {d["input"]: d["marker"] for d in declared if d.get("input") in INPUTS}


def source_of(sources, name) -> str:
    """How the input was settled. An input with no recorded source counts as a default (skills/output-assembler/SKILL.md)."""
    value = sources.get(name) if isinstance(sources, dict) else None
    return DEFAULT if value is None else value


def is_default(value, default) -> bool:
    """75 and 75.0 are the same number, and 0.2 and 0.20 too. A string must be the same string.

    Python compares an int and a float exactly. So a very long whole number gives False, and no
    OverflowError as float() does (STORY-319).
    """
    if isinstance(default, str):
        return value == default
    return not isinstance(value, bool) and isinstance(value, (int, float)) and value == default


def p4_estimates(p4) -> dict:
    """The estimates that p4.json gives for the assumptions of P4_KEYS. Only a number more than 0 is an estimate."""
    found = {}
    for name, (section, key) in P4_KEYS.items():
        part = p4.get(section) if isinstance(p4, dict) else None
        value = part.get(key) if isinstance(part, dict) else None
        if isinstance(value, (int, float)) and not isinstance(value, bool) and 0 < value < float("inf"):
            found[name] = value
    return found


def problems(assumptions, sources, strict=False, estimates=None) -> list:
    """One line for each assumption whose value does not agree with its source.

    `estimates` is the result of `p4_estimates`. A `default` must have the default value, and is not valid for an
    input with an estimate. A `model` value must be the estimate. With `strict`, also one line for each source that
    is not one of SOURCES.
    """
    lines = []
    estimates = estimates or {}
    for name, default in defaults().items():
        source = source_of(sources, name)
        if strict and source not in SOURCES:
            lines.append("assumption_sources: %s is %r, but it must be one of %s" % (name, source, ", ".join(SOURCES)))
        elif name not in assumptions:
            continue
        elif source == MODEL and name not in estimates:
            lines.append("assumption_sources: %s is model, but p4.json gives no estimate for it" % name)
        elif source == MODEL and not is_default(assumptions[name], estimates[name]):
            lines.append(
                "assumptions: %s is %r and its source is model, but the estimate of p4.json is %r. Use %r"
                % (name, assumptions[name], estimates[name], estimates[name])
            )
        elif source == DEFAULT and name in estimates:
            lines.append(
                "assumption_sources: %s is default, but p4.json gives the estimate %r (source model)" % (name, estimates[name])
            )
        elif source == DEFAULT and not is_default(assumptions[name], default):
            lines.append(
                "assumptions: %s is %r and its source is default, but the default is %r. Use %r, or use a value "
                "that a person gave and record its source" % (name, assumptions[name], default, default)
            )
    return lines
