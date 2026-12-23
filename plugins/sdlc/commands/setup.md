---
description: "Set up the built-in SDLC features of Claude Code in this repository, 1 step at a time. You choose the areas, and you can skip each step."
argument-hint: "[base|run|review|shipping|gate] [--choose <step>=<option>]"
disable-model-invocation: true
allowed-tools: Skill, AskUserQuestion, Bash(python3 ${CLAUDE_PLUGIN_ROOT}/scripts/detect.py *), Bash(python3 ${CLAUDE_PLUGIN_ROOT}/scripts/choices.py *)
---

Start the skill `sdlc:configure-claude` with the Skill tool and these arguments: `setup $ARGUMENTS`
