---
description: "Say which areas of the built-in SDLC features of Claude Code fit this repository, in which order, and why. It changes nothing."
disable-model-invocation: true
allowed-tools: Skill, AskUserQuestion, Bash(python3 ${CLAUDE_PLUGIN_ROOT}/scripts/detect.py *), Bash(python3 ${CLAUDE_PLUGIN_ROOT}/scripts/choices.py *)
---

Start the skill `sdlc:configure-claude` with the Skill tool and this argument: `recommend`
