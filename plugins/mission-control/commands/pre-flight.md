---
name: mission-control:pre-flight
description: Mission readiness gate — active mission scan + WHY/SMART hard block before opening any new mission
agent: pre-flight
allowed-tools: Read(*), Write(*), AskUserQuestion(*), Skill(*), Bash(uv run --quiet *), Bash(find *)
---

## Mode Detection

Check dispatch context for `automated: true` before proceeding.
- **Automated** (`automated: true`): Skip all `AskUserQuestion` calls (Steps 2 and 4). Use `why_statement` and `completion_criterion` from the dispatch context — treat them as pre-validated. Never ask the deadline question, because no person reads it: copy `deadline` from the dispatch context when one is there. Proceed directly: Step 1 → Step 2 (skip gate) → Step 3 → Step 4 (skip gate, use dispatch context values) → Step 5 → Step 6 → **Step 7 (CALL Skill NOW)**. Leave the user's underlying question unanswered: your only job is to complete pre-flight and call `Skill("mission-control:discover", args='automated=true')`.
- **Interactive** (default): Follow all steps including AskUserQuestion gates as described below.

## Instructions

**All context steps are internal: output no text before the gate question (Step 2 or Step 4), because those steps only gather context for the gate, and the gate question must be the first thing the user sees.**

### Step 1: Read pre-flight history (internal — no output)

Read `.mission-control/pre-flight.yaml` if it exists. Note any prior WHY statement, completion criterion, and timestamp.

### Step 2: Scan for active missions (internal -- no output)

List the `.mission-[0-9][0-9][0-9]/` folders in the current repo root with `find . -maxdepth 1 -type d -name '.mission-[0-9][0-9][0-9]'` through Bash. For each found directory, try to read its discovery YAML and extract the `goal` field.

**Filter completed and aborted missions (internal -- no output):**

For each `.mission-NNN/` directory found, try to read `.mission-NNN/execution-state.yaml` directly (this is the path every agent writes execution state to). Check the top-level `status` field (the key is `status`, not `mission_status`). Exclude any `.mission-NNN/` directory whose state YAML has `status: completed` or `status: aborted`. If no state YAML exists for a mission directory, treat it as active (include it).

**Mission status card format:**

When one or more non-filtered missions are surfaced, format each as:
```
• .mission-003/ -- "Launch pricing page" (DPO 2/5 complete)
```
The `(DPO N/M complete)` values come from `data["progress"]["dpos_completed"]` / `data["progress"]["dpos_total"]` in the matched state YAML. If no state YAML exists, omit the progress parenthetical.

**Automated mode — active mission handling:** If `automated: true` AND one or more active missions exist: check dispatch context for `active_mission_action` field (values: `add_dpo` | `revalidate` | `new`). If `active_mission_action` is absent, default to `new` (start a new standalone mission). Log the choice as `active_mission_action_taken` in Step 5's pre-flight.yaml and proceed accordingly without calling AskUserQuestion.

**Interactive mode — If one or more active (non-filtered) missions exist, you must call AskUserQuestion immediately:**

```json
{
  "questions": [{
    "question": "An active mission already exists: [list each mission directory and goal using the status card format above, one per line]. What would you like to do?",
    "header": "Mission scope",
    "multiSelect": false,
    "options": [
      {
        "label": "Add a DPO to the existing mission",
        "description": "Extend the current mission with a new milestone -- no new mission directory"
      },
      {
        "label": "Re-validate this mission and refresh the DPO plan",
        "description": "Re-run WHY/SMART validation and regenerate DPOs for the existing mission -- use this when goals or context have changed"
      },
      {
        "label": "Start a new standalone mission",
        "description": "This is a separate goal that warrants its own mission tracking"
      }
    ]
  }]
}
```

**If user chose "Add a DPO to the existing mission":** Call `Skill("mission-control:discover")` immediately and stop -- no further steps.

**If user chose "Re-validate this mission and refresh the DPO plan":** Note the existing mission directory (e.g., `.mission-001`) — you will need it in Step 5. Continue to Step 3 to re-run WHY/SMART validation against the updated context, then proceed through Steps 4, 5, and 6 (call discover). This re-runs the full pre-flight → discover chain so DPOs are regenerated from the validated goals. Keep the existing mission directory rather than creating a new one, because Step 5 records it as `reuse_mission_directory` for discover to reuse.

**If user chose "Start a new standalone mission":**

**Continue to Step 3 now; do not skip to Step 6, because a new mission must pass the WHY/SMART gate in Step 4 first.** You chose to start a new standalone mission.

**If no active missions exist:** continue to Step 3.

### Step 3: Extract and assess the goal (internal — no output)

Extract the user's goal from the current conversation. Classify it using these signals:

- **Activity-phrased** (bad): starts with gerund ("Reviewing contracts…"), names a task not an outcome
- **Decision-gate** (good): names a verifiable state change, has a clear success condition

If the goal is activity-phrased, note this — you will address it in Step 4.

### Step 4: WHY + SMART hard block

**AUTOMATED MODE**: If `automated: true` in dispatch context, skip this entire step. Use `why_statement` and `completion_criterion` from the dispatch context as pre-validated values, and `deadline` when the context has one. Proceed directly to Step 5.

**In interactive mode, you must call AskUserQuestion.** Ask for both the WHY statement and completion criterion in a single question. Adapt the question to what you found:

- **First time / no history**: Ask for both WHY and SMART as shown below
- **Returning user with prior WHY**: Show the prior WHY and ask if it still applies or if they want to update it
- **Activity-phrased goal detected**: Name the activity you detected and guide toward a goal-framing question

```json
{
  "questions": [
    {
      "question": "Before we plan this mission, let's make sure the goal is solid. What is the WHY behind this mission?\n\nFormat: 'To [what you contribute] so that [lasting impact for others].'\nExample: 'To protect IP and working conditions so that the engagement can proceed without legal risk.'",
      "header": "Mission WHY",
      "multiSelect": false,
      "options": [
        {
          "label": "I'll type my own",
          "description": "Enter a WHY statement following the To/so that format"
        },
        {
          "label": "Help me draft one",
          "description": "You'll guide me through the Sinek WHY framework"
        }
      ]
    },
    {
      "question": "What is the completion criterion for this mission?\n\nThis mission is complete when: ___\n\nMust be specific and verifiable by a third party — not 'everything is done'.",
      "header": "Done when",
      "multiSelect": false,
      "options": [
        {
          "label": "I'll type my own",
          "description": "Describe a concrete artifact, decision, or state"
        },
        {
          "label": "Help me draft one",
          "description": "You'll guide me to a SMART completion criterion"
        }
      ]
    }
  ]
}
```

**After receiving answers, validate both inputs (internal — no output for passing checks):**

**WHY validation rules (reject if any apply):**
- Does not match "To [contribution] so that [impact]" structure → invalid
- Circular impact (e.g., "so that the work is done", "so that I finish") → invalid
- Either clause fewer than 3 meaningful words → invalid
- Focus on personal gain only (e.g., "so that I get promoted") → invalid

**Completion criterion validation rules (reject if any apply):**
- Fewer than 5 words → invalid
- Contains vague phrases ("everything is done", "all done", "work is complete", "tasks are finished") → invalid
- Starts with a gerund ("Reviewing…", "Sending…", "Creating…") → invalid

**On validation failure — inline coaching (maximum two rounds):**

**Round 1 failure**: Draft a candidate from the user's stated goal and the conversation context:

```
Your WHY statement isn't quite right yet. Here's a candidate based on your goal:

  "To [draft contribution based on their goal] so that [draft impact]."

Does this capture your intent, or would you like to refine it?
```

Call AskUserQuestion again with:
- Option A: "Yes, use this" → accept the draft
- Option B: "[User types their own revision]" → validate the revision
- Option C: "Help me think through it" → ask one Socratic question (e.g., "Who benefits most from this work being done?")

**Round 2 (Socratic fallback)**: If the second attempt still fails, ask ONE targeted question:
- WHY: "Who benefits most from this work being done, and what changes for them?"
- Completion: "What would you show someone to prove this mission is done?"

Then synthesize their answer into a candidate and confirm.

**Both must pass before proceeding. Advance to Step 5 only when both are valid.**

**The deadline.** When the completion criterion is valid, ask one more question with `AskUserQuestion`: `Is there a date by which this mission must be done?` Options: `No deadline`, `Yes: I will give the date`. Write the date as ISO 8601: a date such as `2026-12-31`, which means the end of that day in UTC, or a date-time with an offset such as `2026-12-31T17:00:00+00:00`. Ask once. When the answer is not a date, ask for it again once. When it is still not a date, take no deadline, and tell the person so.

**After round 2 (if either still fails):** Write `.mission-control/pre-flight.yaml` with `validation_failed: true` and the fields that did pass. Then output:

```
Pre-flight validation could not be completed after two coaching rounds.

The mission has not been started. Run `/mission-control:pre-flight` again when you have a clear WHY statement and completion criterion.
```

Stop. Do not call discover, because validation failed and the mission has not started.

### Step 5: Save state (internal — no output)

Write `.mission-control/pre-flight.yaml`:

**Base fields (always written):**
```yaml
mission_goal: "[goal from user's actual conversation message]"
complexity: "[simple|moderate|complex based on word count and content]"
why_statement: "[validated WHY statement]"
completion_criterion: "[validated completion criterion]"
deadline: "[ISO 8601 date or date-time]"
user_choice: "structured"
chosen_at: "[current ISO 8601 timestamp]"
```

For `deadline`, leave the key out when there is no deadline.

**If the user chose "Re-validate this mission and refresh the DPO plan" in Step 2**, append this field to the YAML as an uncommented key:
```yaml
reuse_mission_directory: "[the existing mission dir noted in Step 2, e.g. .mission-001]"
```

**If in automated mode and active missions were found**, append:
```yaml
active_mission_action_taken: "[the branch taken: add_dpo|revalidate|new]"
```

After writing, verify `reuse_mission_directory` is a top-level key in the file (not commented) if the re-validate path was taken.

### Step 6: Write context artifacts, then show the brains item

After writing `pre-flight.yaml`, write the two mission context artifacts (ADR-032, ADR-033). These writes are non-fatal: if they fail, still route to discover in Step 7. Derive `<repo_root>` as the current working directory, `<mission_id>` as the directory name without the leading dot (e.g., `mission-013`), and `<date>` as today in `YYYY-MM-DD` format.

```bash
uv run --quiet --directory "${CLAUDE_PLUGIN_ROOT}" "${CLAUDE_PLUGIN_ROOT}/lib/mission_history_writer.py" \
    <repo_root> write-placeholder <mission_id> "<goal_one_sentence>" "<why_statement>" <date>

uv run --quiet --directory "${CLAUDE_PLUGIN_ROOT}" "${CLAUDE_PLUGIN_ROOT}/lib/mission_claude_md_writer.py" \
    <mission_dir> write <mission_id> "<goal>" "<why_statement>" "<completion_criterion>" <date>
```

The two writes print nothing. Then run `uv run --quiet --directory "${CLAUDE_PLUGIN_ROOT}" "${CLAUDE_PLUGIN_ROOT}/lib/pre_flight.py" brains --root <repo_root>` and show the person its `line`, the one output of this step, so the person knows whether planning can read the decisions and knowledge of the project. Go on to Step 7 whatever the item says, because it is advice for the person and not a gate.

### Step 7: Route — CALL Skill NOW

**This step is required. Your only output after Step 6 is a Skill() tool call: no prose response, no answer to the user's underlying question, and no "the plan is ready".**

- **Automated mode** (`automated: true` in dispatch context): Call `Skill("mission-control:discover", args='automated=true')` — forward the automated flag so the discoverer subagent receives it in its fresh context.
- **Interactive mode** (default): Call `Skill("mission-control:discover")` — always Structured DPO, no exceptions.
