# ADR-058: Hook Subprocess-Test Contract + Fidelity Coverage

**Status:** Accepted
**Date:** 2026-06-05
**Plugin:** mission-control (v3.26.1)

## Context

Hooks invoke lib modules as subprocesses (`python3 "$PLUGIN_DIR/lib/X.py"`, `-m lib.X`,
heredoc/`python3 -` stdin, and `-c` inline). In v3.25.2 the **C-1 incident** showed a
module's top-level `from lib.X import …` raised `ModuleNotFoundError` *in the hook
subprocess context* (only `lib/` on `sys.path`), the hook shell swallowed it
(`2>/dev/null || …`), and the integration was silently dead in production — while every
direct-import unit test passed (those import with the repo root on `sys.path`).

ADR-056 added a **static** guard (`test_lib_import_convention.py`, an AST scan asserting
bare imports). That is a proxy: it never *runs* a module as a subprocess to prove its
imports *resolve* in the real hook context (a transitive `from lib.Y import` inside an
imported module, a CWD assumption, a missing `__main__` guard would all slip past it).

## Decision

1. **Auto-discover** the hook-invoked module set (17 distinct modules / 18 (name, form)
   pairs) from `hooks-handlers/*.sh` as the single source of truth, recognizing all four
   invocation forms — script-path `"$PLUGIN_DIR/lib/<X>.py"`, `-m lib.<X>`, heredoc/
   `python3 -` stdin bodies, and `-c` inline bodies (the latter two gated on a
   `sys.path.insert(…lib…)` preceding a bare `from <X> import …`, folded into one
   "stdin-inline" harness class). Invoke each module in its own form (Form D `-c` shares
   the `"heredoc"` stdin-inline path — it is not a separate dispatch branch).
2. A **generic startup-smoke** runs each module in a bare subprocess and asserts no
   import-class error on stderr — no per-module input registry, no behavioral assertions
   (behavioral correctness stays with the direct-import unit tests; YAGNI).
3. A **meta-test** enforces completeness (the **DSC-3 anti-vacuous guard**: a hard-coded
   floor ⊇ the discovered set ensures a discovery-regex regression surfaces the missing
   module names rather than silently passing a shrunken/empty set; plus per-name/per-form
   presence, on-disk target existence, and a single-discovery-implementation guard) so
   coverage cannot rot.
4. The **static (ADR-056)** and **runtime (this)** axes are complementary and both retained.

## Consequences

- New hook-invoked modules auto-require a smoke (discovery grows → the parametrized smoke
  + the DSC-3 floor surface any gap loudly).
- The smoke is intentionally **narrow** (import-class signature only; exit code not
  asserted) — it catches the C-1 class, not behavioral regressions.
- Two self-validating control tests (Form A + the Form C/D stdin-inline class) guard
  against a vacuous (non-bare) harness.
- **`lib/lifecycle_runner.py` is in `DISPATCH_SENSITIVE_PATHS`** but this contract only
  IMPORTS/READS it inside the smoke subprocess (no edit) → **no `CURRENT_SCHEMA_VERSION`
  bump and no `.schema-version-allowlist` entry** is triggered.
- This ADR is **not** cited by the `schema_version.py` dispatch-map → a normal ADR (no
  Phase 0 stub-then-body convention needed).
