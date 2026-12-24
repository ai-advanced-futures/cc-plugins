# /// script
# requires-python = ">=3.11"
# dependencies = ["pyyaml"]
# ///
# lib/capability_resolver.py
"""Capability resolver — capability resolution for DPO quality gates, and what a target plugin can do.

Gate tiers (ADR-067 drops the old tier 1; the other tiers keep their numbers):
  2. known_plugins registry in gate-protocol.yaml
  3. LLM inference (passed via --tier3-overrides JSON file)
  4. Mission-control native agents (sim-agent, eval-agent, shadow-agent)

`resolve_capabilities(plugin_dir)` gives what a target plugin can do: its entry in the plugin map of
mission-control (`lib/plugin_map.py`), or a generic record with one plain line when it has none.

Always exits 0. Missing capabilities produce null entries.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Optional

import yaml
if __name__ == "__main__":
    sys.dont_write_bytecode = True  # the imports write no cache file into the plugin folder

from atomic_write import atomic_write_yaml

try:
    from lib import plugin_map
except ImportError:  # pragma: no cover - sibling-lib fallback when `lib/` is on sys.path directly
    import plugin_map

QUALITY_ORDER = {"high": 3, "medium": 2, "inferred": 1, "low": 0}


def _quality_rank(q: Optional[str]) -> int:
    return QUALITY_ORDER.get(q or "low", 0)


def _manifest_name(plugin_dir: Path) -> Optional[str]:
    """The name in the plugin's plugin.json, or None when there is none."""
    manifest = Path(plugin_dir) / ".claude-plugin" / "plugin.json"
    try:
        name = json.loads(manifest.read_text(encoding="utf-8")).get("name")
    except (OSError, UnicodeDecodeError, ValueError, AttributeError):
        name = None
    return name if isinstance(name, str) and name else None


def _plugin_name(plugin_dir: Path) -> str:
    """The name in the plugin's plugin.json, or the folder name when there is none."""
    return _manifest_name(plugin_dir) or Path(plugin_dir).name


def resolve_capabilities(plugin_dir: Path, m: Optional[dict] = None) -> dict:
    """What the plugin at plugin_dir can do, from the plugin map.

    A mapped plugin gives `{plugin, mapped: True, commands, graph?, min_version}`. Any other plugin gives
    `{plugin, mapped: False, commands: {}, note}`, where `note` is the one line that the dispatch prints.
    """
    m = plugin_map.load() if m is None else m
    name = _plugin_name(Path(plugin_dir))
    found = plugin_map.entry(m, name)
    if found is None:
        return {"plugin": name, "mapped": False, "commands": {}, "note": plugin_map.generic_note(name)}
    return {"plugin": name, "mapped": True, **found}


def _collect_all_capabilities(
    plugin_dirs: list[Path],
    protocol: dict,
    tier3_overrides: dict,
) -> dict[str, list[dict]]:
    """Collect all candidate providers per capability token, tagged with tier."""
    candidates: dict[str, list[dict]] = {}

    def add(cap_token: str, entry: dict, tier: int) -> None:
        if cap_token not in candidates:
            candidates[cap_token] = []
        candidates[cap_token].append({**entry, "tier": tier})

    # Tier 1 is gone (ADR-067): a plugin folder adds no gate capability. plugin_dirs stays in the
    # signature so that the command line and its callers do not change.

    # Tier 2 — known_plugins registry
    for plugin_name, plugin_data in protocol.get("known_plugins", {}).items():
        for cap_token, cap_data in plugin_data.get("capabilities", {}).items():
            add(cap_token, {**cap_data, "plugin": plugin_name}, tier=2)

    # Tier 3 — LLM-inferred overrides
    for cap_token, cap_data in tier3_overrides.items():
        add(cap_token, cap_data, tier=3)

    # Tier 4 — native capabilities (also register native agent names as capabilities)
    native_cap_map = {
        "sim-agent": "simulate",
        "eval-agent": "eval",
        "shadow-agent": "shadow-execution",
        # Lifecycle stage native fallbacks (ADR-021)
        "brainstorm-agent": "brainstorm",
        "brainstorm-agent-design": "design",
        "planner-spec": "spec",
        "planner-plan": "plan",
        "eval-agent-validate": "validate",
        "sim-agent-devils-advocate": "devils-advocate",
        "dpo-dispatcher-deliver": "deliver",
        "synthesizer-agent-feedback": "feedback",
    }
    for native_name, native_data in protocol.get("native_capabilities", {}).items():
        cap_token = native_cap_map.get(native_name, native_name)
        add(cap_token, {**native_data, "plugin": "mission-control", "native": True}, tier=4)
        # Also register under the native name itself (e.g., "eval-agent")
        if native_name != cap_token:
            add(native_name, {**native_data, "plugin": "mission-control", "native": True}, tier=4)

    return candidates


def _installed(plugin_dirs: list[Path]) -> set[str]:
    """The names of the installed plugins: one per folder of --plugin-paths, and this plugin.

    A folder with no plugin.json is not a plugin. Its name is not guessed from the folder: in
    the plugin cache that folder is the version (`.../firework/3.0.1`)."""
    names = {_manifest_name(Path(d)) for d in plugin_dirs}
    return {n for n in names if n} | {"mission-control"}


def _resolve(candidates: list[dict]) -> tuple[Optional[dict], Optional[dict]]:
    """Select primary (best tier + quality) and fallback (next best)."""
    if not candidates:
        return None, None
    # Sort: lowest tier number first (Tier 2 > Tier 4), then highest quality
    sorted_c = sorted(candidates, key=lambda c: (c["tier"], -_quality_rank(c.get("quality"))))
    primary = sorted_c[0]
    fallback = sorted_c[1] if len(sorted_c) > 1 else None
    return primary, fallback


def build_capability_map(
    plugin_dirs: list[Path],
    protocol: dict,
    tier3_overrides: dict,
    mission_rigor: Optional[str] = None,
) -> dict:
    """Build the full capability map from all tiers.

    A token with a native agent keeps a tier 2 provider only when its plugin is installed;
    otherwise it runs its native agent, whether it is used as a stage or as a gate, and the
    entry lists the left-out providers in `not_installed`. A token with no native agent keeps
    the providers of plugins from other marketplaces, and drops a provider from a plugin with a
    map entry that is not installed: the gate then rests on tier 3, or has no provider
    (ADR-067 decision 8 and its addendum). The tokens with a native agent are the lifecycle
    stages.
    """
    all_caps = _collect_all_capabilities(plugin_dirs, protocol, tier3_overrides)
    stages = set(protocol.get("lifecycle_stages") or {})
    installed = _installed(plugin_dirs)
    mapped = set(plugin_map.load()["plugins"])
    result: dict = {}

    for cap_token, candidates in all_caps.items():
        def absent(c: dict) -> bool:
            return (c["tier"] == 2 and c["plugin"] not in installed
                    and (cap_token in stages or c["plugin"] in mapped))

        left_out = sorted(c.get("skill") or c.get("agent") or c["plugin"] for c in candidates if absent(c))
        candidates = [c for c in candidates if not absent(c)]
        primary, fallback = _resolve(candidates)
        entry: dict = {
            "primary": primary,
            "fallback": fallback,
            "resolution_tier": primary["tier"] if primary else 4,
        }
        if left_out:
            entry["not_installed"] = left_out
        result[cap_token] = entry

    if mission_rigor:
        result["_meta"] = {"mission_rigor": mission_rigor}

    return result


def enrich_dpo(
    dpo_id: str,
    plan_path: Path,
    protocol: dict,
    cap_map: dict,
) -> None:
    """Lazy enrichment: read single DPO, resolve gates, write back with gates_enriched: true."""
    plan = yaml.safe_load(plan_path.read_text(encoding="utf-8"))
    if dpo_id not in plan:
        # Unknown DPO — log and exit cleanly
        print(f"[capability_resolver] WARNING: DPO '{dpo_id}' not found in plan", file=sys.stderr)
        return

    dpo = plan[dpo_id]
    dpo_type = dpo.get("dpo_type", "implementation")
    modifiers = dpo.get("modifiers", [])
    mission_rigor = dpo.get("mission_rigor", "standard")

    rigor_level = {"minimal": 0, "standard": 1, "high": 2}.get(mission_rigor, 1)

    type_gates = protocol.get("dpo_types", {}).get(dpo_type, {})
    pre_gates_raw = list(type_gates.get("pre_gates", []))
    post_gates_raw = list(type_gates.get("post_gates", []))

    # Append modifier gates
    for modifier in modifiers:
        mod_gates = protocol.get("modifiers", {}).get(modifier, {}).get("append_post_gates", [])
        post_gates_raw.extend(mod_gates)

    def _resolve_gate(gate: dict) -> Optional[dict]:
        gate_rigor = {"minimal": 0, "standard": 1, "high": 2}.get(gate.get("required_rigor", "standard"), 1)
        if gate_rigor > rigor_level:
            return None  # filtered by rigor
        cap_token = gate["capability"]
        entry = cap_map.get(cap_token, {})
        provider = entry.get("primary")
        result: dict = {
            "capability": cap_token,
            "required_rigor": gate["required_rigor"],
            "on_failure": gate["on_failure"],
            "provider": provider,
        }
        if provider is None:
            # The cause decides (ADR-067 addendum): a provider dropped because its plugin is not
            # installed makes the gate capability_unavailable for every on_failure, block_dpo too.
            if gate.get("on_failure", "skip") == "block_dpo" and not entry.get("not_installed"):
                result["MISSING_REQUIRED_CAPABILITY"] = True
            else:
                result["skip_reason"] = "capability_unavailable"
        return result

    seen_pre_capabilities: set[str] = set()
    pre_gates = []
    for gate in pre_gates_raw:
        cap_token = gate["capability"]
        if cap_token in seen_pre_capabilities:
            continue
        resolved = _resolve_gate(gate)
        if resolved is not None:
            seen_pre_capabilities.add(cap_token)
            pre_gates.append(resolved)

    seen_capabilities: set[str] = set()
    post_gates = []
    for gate in post_gates_raw:
        cap_token = gate["capability"]
        if cap_token in seen_capabilities:
            continue  # dedup by capability token
        resolved = _resolve_gate(gate)
        if resolved is not None:
            seen_capabilities.add(cap_token)
            post_gates.append(resolved)

    plan[dpo_id]["pre_gates"] = pre_gates
    plan[dpo_id]["post_gates"] = post_gates
    plan[dpo_id]["gates_enriched"] = True

    atomic_write_yaml(plan_path, plan)


def gates_not_run(plan: dict, cap_map: dict) -> list[str]:
    """One line for each gate that has no provider and so does not run (ADR-067 addendum).

    A gate is one of these when enrichment gave it `provider: null` and
    `skip_reason: capability_unavailable`. The line names the DPOs and the plugin to install,
    which the capability map lists in `not_installed`.
    """
    dpos: dict[str, list[str]] = {}
    for dpo_id, dpo in plan.items():
        if dpo_id.startswith("_") or not isinstance(dpo, dict):
            continue
        for gate in (dpo.get("pre_gates") or []) + (dpo.get("post_gates") or []):
            if gate.get("provider") is None and gate.get("skip_reason") == "capability_unavailable":
                found = dpos.setdefault(gate["capability"], [])
                if dpo_id not in found:
                    found.append(dpo_id)
    lines = []
    for token, ids in dpos.items():
        plugins = sorted({name.split(":")[0] for name in (cap_map.get(token) or {}).get("not_installed", [])})
        if len(plugins) == 1:
            why = f"{plugins[0]} is not installed. Install {plugins[0]} to run it."
        elif plugins:
            why = f"none of {', '.join(plugins)} is installed. Install one of them to run it."
        else:
            why = "no installed plugin provides it."
        lines.append(f"⚠️ Gate `{token}` does not run ({', '.join(ids)}): {why}")
    return lines


def _read_mapping(path: Optional[str], flag: str) -> dict:
    """The YAML mapping in `path`, or ValueError with one line that names the file and the cause."""
    if not path:
        raise ValueError(f"{flag}: the option is required with --gates-not-run")
    try:
        data = yaml.safe_load(Path(path).read_text(encoding="utf-8"))
    except OSError as e:
        raise ValueError(f"{path}: {e.strerror or e}") from e
    except yaml.YAMLError as e:
        raise ValueError(f"{path}: not valid YAML ({' '.join(str(e).split())})") from e
    if data is None:
        return {}
    if not isinstance(data, dict):
        raise ValueError(f"{path}: expected a mapping, found {type(data).__name__}")
    return data


def main() -> None:
    parser = argparse.ArgumentParser(description="Resolve capabilities for DPO quality gates")
    parser.add_argument("--plugin-paths", required=True, help="Path to JSON file with array of plugin dirs")
    parser.add_argument("--gate-protocol", required=True, help="Path to gate-protocol.yaml")
    parser.add_argument("--output", help="Path to write capability-map.yaml (stdout if omitted)")
    parser.add_argument("--tier3-overrides", help="Path to JSON with LLM-inferred mappings")
    parser.add_argument("--mission-rigor", help="Mission rigor level: minimal | standard | high")
    parser.add_argument("--enrich-dpo", help="DPO id for lazy enrichment mode")
    parser.add_argument("--plan", help="Path to plan.yaml (required with --enrich-dpo)")
    parser.add_argument("--gates-not-run", action="store_true",
                        help="Print one line for each gate of --plan that does not run; --output is the map")
    args = parser.parse_args()

    # Load plugin paths from JSON file
    plugin_dirs: list[Path] = []
    try:
        paths_data = json.loads(Path(args.plugin_paths).read_text(encoding="utf-8"))
        plugin_dirs = [Path(p) for p in paths_data if p]
    except Exception as e:
        print(f"[capability_resolver] WARNING: could not load plugin paths: {e}", file=sys.stderr)

    # Load gate protocol — degrade gracefully so orchestrator never sees a non-zero exit
    gate_protocol_path = Path(args.gate_protocol)
    protocol: dict = {}
    if not gate_protocol_path.exists():
        print(f"[capability_resolver] WARNING: gate-protocol not found: {gate_protocol_path} — all gates will resolve as null", file=sys.stderr)
    else:
        try:
            protocol = yaml.safe_load(gate_protocol_path.read_text(encoding="utf-8")) or {}
        except Exception as e:
            print(f"[capability_resolver] WARNING: could not load gate-protocol: {e} — all gates will resolve as null", file=sys.stderr)

    # Load Tier 3 overrides
    tier3_overrides: dict = {}
    if args.tier3_overrides:
        try:
            tier3_overrides = json.loads(Path(args.tier3_overrides).read_text(encoding="utf-8"))
        except Exception as e:
            print(f"[capability_resolver] WARNING: could not load tier3 overrides: {e}", file=sys.stderr)

    if args.gates_not_run:
        # A report that cannot read its inputs must not look like "every gate runs".
        try:
            plan = _read_mapping(args.plan, "--plan")
            cap_map = _read_mapping(args.output, "--output")
        except ValueError as e:
            print(f"ERROR: {e}", file=sys.stderr)
            sys.exit(1)
        try:
            lines = gates_not_run(plan, cap_map)
        except (AttributeError, KeyError, TypeError) as e:
            print(f"ERROR: {args.plan} with {args.output}: a plan or map entry has the wrong shape "
                  f"({type(e).__name__}: {e})", file=sys.stderr)
            sys.exit(1)
        for line in lines:
            print(line)
        return

    if args.enrich_dpo:
        # Enrich-DPO mode: read existing capability-map, enrich single DPO
        if not args.plan:
            print("[capability_resolver] WARNING: --plan required with --enrich-dpo — skipping enrichment", file=sys.stderr)
            return
        plan_path = Path(args.plan)
        if not plan_path.exists():
            print(f"[capability_resolver] WARNING: plan file not found: {plan_path} — skipping enrichment", file=sys.stderr)
            return
        cap_map: dict = {}
        if args.output and Path(args.output).exists():
            try:
                cap_map = yaml.safe_load(Path(args.output).read_text(encoding="utf-8")) or {}
            except Exception:
                cap_map = {}
        enrich_dpo(args.enrich_dpo, plan_path, protocol, cap_map)
        return

    # Normal mode: build full capability map
    cap_map = build_capability_map(plugin_dirs, protocol, tier3_overrides, args.mission_rigor)
    output_yaml = yaml.dump(cap_map, default_flow_style=False)

    if args.output:
        Path(args.output).write_text(output_yaml, encoding="utf-8")
    else:
        print(output_yaml, end="")


if __name__ == "__main__":
    import caller_folder
    caller_folder.enter()
    main()
