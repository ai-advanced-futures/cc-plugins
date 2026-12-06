# ADR-056 — lib-module bare-import convention

**Status:** Accepted
**Date:** 2026-05-31
**Supersedes:** —
**Superseded by:** —

## Context

PR #127 (v3.25.2) caught a CRITICAL silent-failure bug (C-1) during code-reviewer Pass 5: `from lib.atomic_write import` failed silently in PreCompact hook context because only `PLUGIN_DIR/lib` was on sys.path (not `PLUGIN_DIR`). The defensive `except Exception:` wrapper in `hook_pre_compact.py` swallowed the failure, leaving the entire ADR-054 synthesis-resume integration dead in production while CI stayed green.

The v3.25.2 fix migrated two modules (`synthesizer_checkpoint.py` + `hook_pre_compact.py`) to bare-name imports but left 6 other lib modules using the same `from lib.X import` form. Any future hook wiring or subprocess invocation that constructs sys.path with only `PLUGIN_DIR/lib` (and not `PLUGIN_DIR`) would re-open the same trap.

Additionally, the v3.25.2 hot-path C-1 fix was narrow — `persistence.py:95` retained an in-function `from lib.atomic_write import` that, while not invoked from hooks today, was the same silent-failure pattern and could activate the trap if persistence-write logic was ever wired to a hook.

## Decision

**All `from <name> import` statements in `plugins/mission-control/lib/*.py` modules must use the bare-name form**, regardless of nesting (module-load-time, inside function bodies, inside method bodies). The only exception is the documented lazy try-except-ImportError fallback pattern used for test-import-path consumability:

```python
# Permitted (lazy fallback for test consumability):
try:
    from lib.validation_gate_router import ValidationGateStrength
except ImportError:
    from validation_gate_router import ValidationGateStrength

# Permitted (doctest/example block — not executed at module load):
if __name__ == "__main__":
    from lib.foo import bar  # documentation only
    bar()

# FORBIDDEN (plain `from lib.X import` at module-load-time):
from lib.mission_state import DPO  # ← REPORTed by trap-class test

# FORBIDDEN (plain `from lib.X import` in function body, no try-fallback):
def save_state(self):
    from lib.atomic_write import atomic_write_yaml  # ← REPORTed too
    ...
```

The bare-name form (`from mission_state import DPO`) works in any sys.path layout where `PLUGIN_DIR/lib` is on sys.path. The `from lib.X` form ONLY works when the PARENT of `lib/` is on sys.path — a strictly narrower precondition that hook contexts do not satisfy.

**Scope clamp:** This convention applies ONLY to `plugins/mission-control/lib/*.py` modules. Test files MAY use `from lib.X import` form because pytest's `pythonpath = .` configuration (resolved against the rootdir, which is `plugins/mission-control/`) adds rootdir to sys.path during test runs.

**Enforcement:** `tests/unit/test_lib_import_convention.py` uses an AST-based scanner with parent-annotation pre-pass. It REPORTs any `from lib.X import` ImportFrom node whose ancestor chain does NOT include a `Try` block or `if __name__ == "__main__":` block. An empty YAML allowlist (`tests/unit/data/lib_import_convention_allowlist.yaml`) exists for future exceptions, but starts with zero entries.

## Consequences

**Positive:**
- Closes the C-1 silent-failure trap-class uniformly. No future code can re-open it without explicitly bypassing the trap-class test (which requires an allowlist entry with a documented rationale).
- Bare-name imports are strictly safer — they work in BOTH `PLUGIN_DIR-on-sys.path` AND `PLUGIN_DIR/lib-on-sys.path` contexts; the `from lib.X` form only works in the former.
- AST-based enforcement is robust against false positives (docstrings, `__main__` blocks, lazy try-except fallbacks all correctly SKIPPED).
- Phase 0 stub-then-body convention preserved (this ADR's stub was created in v3.25.3 Phase 0 before the schema_version.py dispatch-map citation edit).

**Negative / Tradeoffs:**
- Test files using `from lib.X import` form remain unchanged — convention scope is explicitly `lib/*.py` only. Future consistency work (test-file convention extension) would be a separate ADR.
- Persistence.py:95's in-function import was migrated to bare-name but placement was preserved (still in-function); a future ADR may standardize all lib imports at module-load-time, but that is out of scope here to minimize diff surface.
- Allowlist mechanism exists (currently empty); future exceptions require explicit YAML entries with rationale text — small ongoing maintenance overhead, but justified by the alternative of silent trap-class regressions.

**Migration mechanics:** All 6 v3.25.3 T1 edits are 1-line in-place substring replacements (`from lib.X import Y` → `from X import Y`). No scope hoisting; placement preserved (in-function imports stay in-function). Single bulk commit per ADR-056 §Migration mechanics — atomic intent; reverting any single migration would re-open the trap class.

## References

- v3.25.2 PR #127 (C-1 silent-failure bug + fix)
- v3.25.3 spec: `docs/superpowers/specs/2026-05-31-mc-v3.25.3-bundle-design.md`
- ADR-055 (atomic-write semantics + Phase 0 stub-then-body convention precedent)
- Trap-class test: `tests/unit/test_lib_import_convention.py`
- Allowlist: `tests/unit/data/lib_import_convention_allowlist.yaml`
