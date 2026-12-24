---
name: cost-amplifier-readout
description: Use when you have measured P75 and P95 multipliers for each cost amplifier from production (Datadog, Grafana, wandb, Trackio or manual logs). Produces .aiml/cost-amplifier-readout.json in telemetry-enriched mode from an amplifier-telemetry-input.json file.
allowed-tools: Bash(uv run --quiet --directory ${CLAUDE_PLUGIN_ROOT} ${CLAUDE_PLUGIN_ROOT}/scripts/cost_amplifier_readout_emitter.py *) Skill(aiml:cost-amplifier-readout-agent)
---

# /aiml:cost-amplifier-readout

Produces a telemetry-enriched cost-amplifier readout.

## When to use

Use it when you have **measured** per-amplifier P75 and P95 multipliers from your production environment. If you have only framework defaults, use the `rule_of_thumb` mode of the pricing plugin.

## Invocation

```
/aiml:cost-amplifier-readout <path-to-amplifier-telemetry-input.json>
```

## Steps

1. Read the path in the argument text. If there is none, ask the person for the path with `AskUserQuestion`.
2. Run the emitter first, before you start any helper. Run this command on its own, with no other command and no echo. Put the path in single quotes, and write each `'` inside the path as `'\''`. The emitter checks the input file, so check it with no other command, because the grant allows this script only, and a session refuses any other command. The Bash tool reports a non-zero exit code.

   `uv run --quiet --directory ${CLAUDE_PLUGIN_ROOT} ${CLAUDE_PLUGIN_ROOT}/scripts/cost_amplifier_readout_emitter.py --input '<input_path>' --out .aiml/cost-amplifier-readout.json --verbose`

3. If the exit code is not 0, show the lines on standard error to the person. Start no helper, write no file, and stop.
4. Start `aiml:cost-amplifier-readout-agent` with the `Skill` tool. Wait for it to end. The args give the field `output_path`: `.aiml/cost-amplifier-readout.json`.
5. Read the last line of the helper reply.
   - `DONE: aiml`: show the path of `.aiml/cost-amplifier-readout.json` and the one-line summary from `.aiml/handoff.json`.
   - Any other last line: show the reply to the person, and stop.

## A reply in a later turn

When a later message is not a typed command, and it gives the missing path or asks to run this skill again, reply only with this line, with each value that the person gave in its place: "Type `/aiml:cost-amplifier-readout <path>` to continue." Start no script and no helper, and write no file, because the grants of this skill end with the turn of its typed command.

## Input format

See `schemas/amplifier-telemetry-input.schema.json` in the plugin folder. A small sample is `tests/fixtures/agentic-pricing/sample-input.json` in the same folder.

## Result

- `.aiml/cost-amplifier-readout.json`: the readout, in telemetry-enriched mode. The schema is `schemas/cost-amplifier-readout.schema.json`.
- `.aiml/handoff.json`: the handoff with the composite summary.

## Helper

`cost-amplifier-readout-agent` (haiku, deterministic). It has no `Bash` tool. This skill runs `uv run --quiet --directory ${CLAUDE_PLUGIN_ROOT} ${CLAUDE_PLUGIN_ROOT}/scripts/cost_amplifier_readout_emitter.py` (step 2); the helper reads the output and writes the handoff. `uv` must be installed.

## Related

- The `/pricing:cost-amplifier-readout` skill of the pricing plugin produces the `rule_of_thumb` mode from framework defaults.
- The two files can exist together. A reader picks one, based on the data it has.
