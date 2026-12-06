# ADR-055: Atomic-Rename Write Semantics for Mission-State YAML

**Status:** Accepted
**Date:** 2026-05-31
**Authors:** mission-control v3.25.2

## Context

`PersistenceManager.save_mission_state` uses a non-atomic `open() + yaml.safe_dump`
pattern. Concurrent readers (PreCompact hook, v3.25.1 PreToolUse back-stop hook,
debug tools) can observe partial YAML during the write. v3.25.1 added a defensive
`(yaml.YAMLError, OSError)` broad-catch downstream; this ADR introduces the
write-side fix using a shared `lib/atomic_write.py` helper module.

## Decision

Introduce `lib/atomic_write.py` shared helper with two public functions:

- `atomic_write_text(path: Path, content: str) -> None`
- `atomic_write_yaml(path: Path, obj: dict) -> None`

Both use the same primitive:

```python
tmp = tempfile.NamedTemporaryFile(
    mode="w",
    dir=path.parent,
    prefix=f".{path.name}.",
    suffix=".tmp",
    delete=False,
)
try:
    # write/dump content
    tmp.flush()
    os.fsync(tmp.fileno())
    tmp.close()
    os.replace(tmp.name, path)
except Exception:
    try: tmp.close()
    except Exception: pass
    try: os.unlink(tmp.name)
    except FileNotFoundError: pass
    raise
```

Hardened except-cleanup wraps each `tmp.close()` and `os.unlink()` in its own
try/except so a failing close does not mask the original raise and does not
prevent the unlink of the leftover temp file.

`PersistenceManager.save_mission_state` (now in `DISPATCH_SENSITIVE_PATHS`)
calls `atomic_write_yaml`. `lib/synthesizer_checkpoint.py::record_dpo_processed`
calls `atomic_write_text(sidecar_path, json.dumps(state))`.

## Consequences

**Positive:**
- Concurrent readers of mission-state YAML never see partial content.
- v3.25.1's `(yaml.YAMLError, OSError)` broad-catch defense-in-depth in the
  PreToolUse back-stop hook becomes a true fail-safe rather than the primary
  defense.
- Shared helper centralizes the primitive — one place to evolve atomic-write
  semantics (e.g., adding `fdatasync` variants, parallel-fsync optimization,
  Windows compatibility).

**Negative:**
- POSIX-only. `os.replace` atomicity guarantee is POSIX-specific. CI matrix
  is Linux + macOS — Windows is explicitly out of scope. Tests assert POSIX
  semantics without `os.name == 'posix'` guards.
- One temp file per write, slight I/O cost vs raw `open() + write()`. Negligible
  at the call frequency of mission-state writes (low-rate, per-DPO at most).
- `lib/persistence.py` newly added to `DISPATCH_SENSITIVE_PATHS` — future
  changes to any function in that file require either a schema_version bump
  or an explicit `.schema-version-allowlist` entry with rationale.

## Phase 0 Stub-Then-Body Convention

ADRs cited by `schema_version.py` dispatch-map docstrings MUST exist as
Phase-0 stubs (title + `Status: Draft` + 3-line Context placeholder) before
the schema_version edit. Bodies completed in Phase 4. This convention is
NEW to v3.25.2 — motivated by v3.25.1's retro identifying the
schema_version dispatch-map → ADR-053 ordering pain point. Earlier ADRs
(050/051) were one-shot full bodies; the stub-then-body pattern breaks the
citation-before-file circular dep at audit Check 5. Promotion to repo-wide
CLAUDE.md deferred to v3.25.3.

## Alternatives Considered

- **Inline tempfile pattern at each call site** — rejected. Duplicates
  ~25 lines of error-prone error-handling at every callsite; two future-
  maintenance vectors instead of one.
- **Existing `state_file_writer.locked_state_write`** — rejected as
  primary atomicity mechanism. That helper uses `fcntl.flock`, which
  serializes writers but does NOT provide partial-read immunity to
  concurrent readers (the lock is advisory and readers can still observe
  mid-write content).

## References

- ADR-054 (synthesizer compaction checkpoint — second consumer of the helper)
- v3.25.1 spec §T3 (broad-catch defense in PreToolUse back-stop)
- v3.25.2 spec §T0, §T3

### v3.25.4 amendment — roundtrip variant + lib/ migration completion

**Decision (extended):** Add a fourth public helper `atomic_write_yaml_roundtrip(path, data, yaml_rt)`
for ruamel round-trip YAML writes (comment-preserving). It cannot reuse `atomic_write_yaml`
(PyYAML `safe_dump`), which strips round-trip comments; it routes the caller-supplied
`ruamel.yaml.YAML()` instance through the same `_atomic_write` primitive (tempfile + flush +
fsync + os.replace + hardened except-cleanup) via `_atomic_write(path, lambda tmp: yaml_rt.dump(data, tmp))`.

**Consequences (extended):** The remaining migratable raw atomic-write idioms in `lib/` are migrated
onto the helper family: `lifecycle_runner.save_state` and the stage-signal writer adopt
`atomic_write_json`; the remediation-DPO YAML writes (plan + exec-state, in `append_remediation_dpo`) call `atomic_write_yaml_roundtrip` directly;
`synthesizer_checkpoint` adopts `atomic_write_json`. As of v3.25.4 the three migratable raw
`tempfile`+`os.replace` idioms in `lib/` are on the helper family; the ONLY remaining raw idiom is
`lifecycle_router._handle_record_counter_increment` (L685), which intentionally keeps its
`fcntl.flock`-wrapped, `mkstemp`-per-call write for concurrent-writer safety and is pinned by
`test_wave1_critical_fixes::test_counter_handler_uses_unique_tempfile_not_static_suffix` — it is
deliberately NOT migratable to the static-naming, lock-free helpers. Three of the four migrations
(`save_state`, the stage-signal writer, the remediation-DPO YAML writes) are byte-output-preserving; the
`synthesizer_checkpoint` sidecar changes from compact JSON to `indent=2` (semantically inert — its
sole reader is `json.loads`, which is whitespace-agnostic). The only behavioral delta is added
`fsync` durability + hardened temp cleanup. The fault-injection fixture interception point moves
from `Path.write_text` to the primitive's single `os.replace` commit point, making it
write-idiom-agnostic for future migrations.
