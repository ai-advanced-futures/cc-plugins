---
name: running-isolated-probes
description: "Run live probes, subprocess tests, and negative controls with isolated resources, bounded execution, verified descendant cleanup, and secret-safe evidence. Use when an experiment or a live check starts child processes, uses credentials or shared services, or can leave resources behind. This skill makes the run safe. proving-technical-assumptions decides what to prove."
---

# Run isolated probes

Keep a probe's effects within its authorized fixture and owned resources. Use
the repository's supported harness when it provides these controls.

## Inputs

- The behavior to probe, expected result, and required runtime or dependencies.
- The permitted fixture, side effects, credentials, and resource limits.
- Supported process isolation, termination, and cleanup methods on this host.

## Procedure

1. Identify commands, subprocesses, network writes, and resources the probe can
   create. Choose a fixture and bounded execution time. A test label grants no
   authority to change production, incur charges, or publish test artifacts.
2. Give the probe its own workspace and resource identifiers. For terminal
   multiplexers, use a private server or equivalent isolated session. Record
   only the owned resources needed for cleanup. Leave shared services running,
   because other work can depend on them.
3. Run subprocess probes in a dedicated process group, job, or supported host
   equivalent that permits descendant termination. Arrange timeout and exit
   cleanup before starting. Terminating the launcher alone may leave children.
4. For leak tests, mutants, or probes that intentionally expose environment
   values, start the outer test runner in a scrubbed environment with only
   required tool paths, a temporary home, and fabricated credential values.
   Scrubbing only its children leaves the runner's errors able to leak secrets.
5. Keep real credentials out of probe output, assertions, exception arguments,
   and recorded commands. Use fixed failure messages and boolean leak checks
   rather than assertions that print the searched value. Inspect the harness
   before executing a negative control designed to trigger a leak.
6. Run the probe and inspect its actual result. A skipped test, unavailable
   dependency, timeout, or harness failure is not the intended negative result.
   Confirm that a negative control fails at the stated guard before counting it.
7. On timeout, stop the owned group and verify that its descendants have exited.
   On normal completion, check for leaked processes and resources as well.
   Clean up only resources belonging to the probe; report any cleanup failure.

## Output

Record the behavior checked, fixture identity without private paths, bounded
runtime, result, and cleanup evidence. If a real secret appears, report only the
credential name and follow the incident procedure, because repeating its value spreads the leak.

## Completion

The probe is complete when its outcome is understood and owned resources are
cleaned up or explicitly reported as remaining. Missing isolation or cleanup
capability blocks the unsafe run, because an unbounded attempt can leave uncontrolled side effects.
