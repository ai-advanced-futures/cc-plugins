---
name: archetype-baseline-telemetry
description: Use when you have an archetype-cost-samples.json file (raw cost-per-interaction samples for each archetype) and need the telemetry-derived baseline file .aiml/archetype-baseline-telemetry.json. Computes the median baseline for each archetype. The pricing plugin reads the result.
allowed-tools: Bash(uv run --quiet --directory ${CLAUDE_PLUGIN_ROOT} ${CLAUDE_PLUGIN_ROOT}/scripts/archetype_baseline_emitter.py *) Skill(aiml:archetype-baseline-telemetry-agent)
---

# /aiml:archetype-baseline-telemetry

Turns raw cost-per-interaction samples into a baseline for each archetype.

## Invocation

```
/aiml:archetype-baseline-telemetry --input <path-to-archetype-cost-samples.json>
```

## Steps

1. Read the path after `--input` in the argument text. If there is none, ask the person for the path with `AskUserQuestion`.
2. Run the emitter first, before you start any helper. Run this command on its own, with no other command and no echo. Put the path in single quotes, and write each `'` inside the path as `'\''`. The emitter checks the input file, so check it with no other command, because the grant allows this script only, and a session refuses any other command. The Bash tool reports a non-zero exit code.

   `uv run --quiet --directory ${CLAUDE_PLUGIN_ROOT} ${CLAUDE_PLUGIN_ROOT}/scripts/archetype_baseline_emitter.py --input '<input_path>' --out .aiml/archetype-baseline-telemetry.json`

3. If the exit code is not 0, show the lines on standard error to the person. Start no helper, write no file, and stop.
4. Start `aiml:archetype-baseline-telemetry-agent` with the `Skill` tool. Wait for it to end. The args give the field `output_path`: `.aiml/archetype-baseline-telemetry.json`.
5. Read the last line of the helper reply.
   - `DONE: aiml`: show the path of `.aiml/archetype-baseline-telemetry.json` and the one-line summary from `.aiml/handoff.json`.
   - Any other last line: show the reply to the person, and stop.

## A reply in a later turn

When a later message is not a typed command, and it gives the missing path or asks to run this skill again, reply only with this line, with each value that the person gave in its place: "Type `/aiml:archetype-baseline-telemetry --input <path>` to continue." Start no script and no helper, and write no file, because the grants of this skill end with the turn of its typed command.

## What it does

Reads an `archetype-cost-samples.json` v1.0.0 file (raw `cost_samples[]` for each archetype, the measurement window, and the telemetry source). Computes the median baseline cost-per-interaction for each archetype. Writes `.aiml/archetype-baseline-telemetry.json`. The schemas are in the folder `schemas/` of the plugin: `archetype-cost-samples.schema.json` (input) and `archetype-baseline-telemetry.schema.json` (output).

## Result

`.aiml/archetype-baseline-telemetry.json`. The field `baselines` is `{}` when no archetype is present. The file is always written when the emitter exits 0. The pricing plugin reads this file and uses its values in place of its inferred baselines. Without the file, pricing uses the inferred baselines.

## Helper

`archetype-baseline-telemetry-agent` (haiku, deterministic). It has no `Bash` tool. This skill runs `uv run --quiet --directory ${CLAUDE_PLUGIN_ROOT} ${CLAUDE_PLUGIN_ROOT}/scripts/archetype_baseline_emitter.py` (step 2); the helper reads the output and writes the handoff. `uv` must be installed.
