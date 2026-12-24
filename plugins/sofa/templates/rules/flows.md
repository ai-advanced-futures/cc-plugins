# Before you route work (orchestrator)

This file has the full text of the flows of section 4 of `docs/adlc.md`. Read it in full before you route work or fill the queue. A section number, and a rule number with no other name, is one of `docs/adlc.md`. When the section or the line there names a file, that file has the text.

## Feature flow

This flow uses the Plan store of the factory and the retained GitHub Project. Legacy Product keeps its roadmap-file and board-sync instructions in the role files.

```
Plan store of the factory
  → orchestrator reads readiness and order from Plan
  → tracker assigns responsibility; the actual working station claims eligible work as itself
  → a claim of another station blocks the work
  → specifier: spec PR (business-domain reviews the domain language) → merge
       a spec with an unknown → specifier asks researcher for existing proofs
       no proof exists → orchestrator coordinates a proof of concept (research or a prototype in docs/proofs/)
       architect, designer or researcher learn the result into their brain
  → specifier attaches the merged spec through Plan, then requests approved promotion (rule 1)
  → orchestrator assigns a ready Story to a free implementer (or starts one); that station takes its own claim
  → implementer: code PR with the Proofs block → REVIEW; the same PR learns the spec into the system design (`system-design:learn`) and deletes the spec file (a spec lives only until its implementation)
  → reviewer (code, Proofs block, autonomous decisions), verifier (functions, product line), security and code-quality, at the same time
       request changes → implementer fixes → the same roles again (max 3 rounds)
       after 3 rounds  → decision-judge → card → orchestrator forwards it unchanged → hitl
  → merger: squash merge, also when the PR is behind main; on a conflict the merger updates the branch (a merge, or a rebase with a lease push) and the review roles check the new head → author runs `wrapup`
  → tester: e2e tests from the verifier scenarios → test PR → reviewer and verifier, at the same time → merger
  → plan-auditor: approved Plan completion after code and required tests merge; Sofa projections and metrics
  → Plan check → the publisher process of the tracker (`sofa-publish start`) publishes
```

## Release flow

```
feature done on main
  → operator deploys (or CI deploys), reports the environment and the time
  → monitoring watches the feature for the healthy window
       healthy → monitoring requests approved Plan status released for stories and feature → Plan check → plan-auditor writes Sofa projections and metrics
       not healthy → troubleshooter → root cause → TASK to the orchestrator (implementer or operator)
       no metric to watch → 1 ASK → decision-judge → card → orchestrator forwards it unchanged → hitl
  → feedback and ux-quality propose a proof-of-intent score and improvements → hitl confirms → planner writes stories
```

## Decision flow

```
any role: BLOCKED · decision (with the result of knowledge:ask) → orchestrator
  → decision-judge: knowledge:ask (station Rule 2), assessor subagent (level, confidence, reversibility, visibility), cross-check
       cell = decide → ANSWER to the orchestrator (line `decided by: decision-judge (...)`), decision in the state store, TASK to scribe
       cell = ask    → card → orchestrator forwards it unchanged → hitl → human → ANSWER → decision-judge sends scribe `learn`, and `correct` when the answer is against the pick
  → orchestrator sends the ANSWER to each station that asked, relayed or waits for it, and to the planner or the architect when a rule or an ADR changes
  → hitl: daily digest of the autonomous decisions. A veto by number → ASK, and scribe gets `correct` for the pages of the decision
```

## Side flows

- Design question from any role → architect (ADR) or designer (system design).
- Domain question → business-domain.
- ADR finding from a reviewer → architect → decision flow (section 4, "ADR finding flow").
- Rule question from the specifier → decision flow. A `revisit:` → planner or architect (section 4, "Ask the Rule").
- Gap in PRD or roadmap, or a new request → planner → checked Plan result, or PR for PRD files → tracker updates the Project from Plan. Legacy Product uses roadmap files for its tracker `SYNC`.
- Manual step → chores.
- Study, bench, spike, measurement, or a search for existing proofs → researcher.
- Problem in an environment → troubleshooter.
- Command in an environment → operator.
- Security question → security.
- A new folder in a PR → designer (router), except a folder in the Proofs folder of section 1.
- A new fact (an answer, a result, a retro outcome) → scribe.
- User changes a role → retro.
- Blocker from any role → orchestrator → chores (`user step`, with the 3 items of station Rule 5: the commands, the folder and the check), decision-judge (`decision`) or the role that must act (`team`).

## ADR finding flow

```
reviewer: ADR finding → VERDICT: CHANGES → orchestrator
  → orchestrator: finding → architect (starts the architect if it is not running)
  → architect: verdict → orchestrator → reviewer and implementer
       no ADR change          → reviewer: new VERDICT for the PR
       contradicts ADR-NNNN   → BLOCKED · decision (change the code | change the ADR | deviate)
       needs an ADR           → BLOCKED · decision (accept the decision | change the code)
  → decision flow → ANSWER
  → architect: ADR PR (status proposed) if the ANSWER changes an ADR, adds one, or deviates (`deviates_from`) → merge
  → implementer: code fix if the ANSWER says so
  → reviewer and verifier: new check of the code PR
```

- The orchestrator gives the question the priority `blocks code now`.
- The implementer does not change the code for an ADR finding before the `ANSWER`. An ADR finding and its new check are not one of the 3 review rounds.
- The code PR does not merge until the `ANSWER` is in, the ADR PR (if there is one) is merged, and the reviewer and the verifier approve the last code.
- On the ADR PR of the architect, the reviewer checks that the ADR names the `ANSWER`.
- An ADR finding from a review is an exception to any rule that says "write the ADR now and do not stop to ask".
