---
description: "Show what is set up of the built-in SDLC features of Claude Code, what is missing, and what waits for a person. It changes nothing."
disable-model-invocation: true
allowed-tools: Skill, AskUserQuestion, Bash(python3 ${CLAUDE_PLUGIN_ROOT}/scripts/detect.py *), Bash(python3 ${CLAUDE_PLUGIN_ROOT}/scripts/choices.py *)
---

Start the skill `sdlc:configure-claude` with the Skill tool and this argument: `check`
