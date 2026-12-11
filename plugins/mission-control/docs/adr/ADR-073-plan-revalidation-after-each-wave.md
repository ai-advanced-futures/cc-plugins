# ADR-073: The plan is revalidated after each wave

**Status:** Accepted
**Date:** 2026-12-06
**Amended:** 2026-12-11 (decision 13: nothing is owed after the end of a mission)
**Decides:** when the rest of a plan is checked against the mission's WHY, WHAT and WHEN, who judges it, and what may change the plan while a mission runs
**Related:** ADR-024 (the outer loop), ADR-059 (the judge's model tier), ADR-072 (the session is the only dispatcher)
**Replaces:** of ADR-024, the remediation append at the checkpoint; of ADR-059, the actions file (the tier stays); the drift detector of ADR-013 and ADR-019

---

## Context

A wave can change what the next wave needs. Up to 3.34.0 the plan was checked once, before the first wave. Two actors then watched a running mission: the drift detector, and the post-DPO quality scoring of `mission-adapter`. Neither one could change the plan, and they did not agree on what "off track" meant.

The owner asked that each wave be checked against three things: the WHY of the mission, the WHAT (its goal and completion criterion), and the WHEN (its time).

## Decision

1. **One check after each wave, with one judge.** When the DPOs of a wave have ended, `next_wave.py next` lists them under `revalidate`. The session runs `lib/plan_revalidation.py prepare`, starts `mission-control:mission-adapter`, then runs `record`. The judge answers PROCEED, GAP_FILL, REPLAN or ABORT. The script computes the time numbers. The judge never does.

2. **Every record has `findings.WHY`, `findings.WHAT` and `findings.WHEN`.** Each is one non-empty line of at most 300 characters, whatever the verdict. `record` refuses a record without all three. This changes the record schema of the design. `prepare` refuses with `ERROR:` and writes nothing when the pre-flight has no WHY (`why_statement`) or no WHAT (`mission_goal` or `completion_criterion`).

3. **The guard.** Three guards hold the next DPO until the record exists: `next_wave.py next`, `dpo_step.py step`, and the start hook. A recorded change also holds them until it is applied (`revalidation.pending`). The start hook can see each start, because every start of this plugin in a mission of the session carries a dispatch line (`line_rule`, ADR-072 decision 16). So the end of the mission waits too: `plan_revalidation.py line --stage mission-end` refuses while a record is owed, and the hook holds a `mission-end` line until the record exists.

4. **One `in_flight` rule.** A DPO is in flight when its phase is running, owed or waiting for an answer, it is not cancelled, and it has a start event. `due`, the guard and `prepare` use this one rule. A DPO that Phase A marked but never started is not in flight, and it waits for the revalidation before it starts. `prepare` refuses while a started DPO of the wave has not ended.

5. **The WHEN check.** Pre-flight asks once for an optional date, and writes the `deadline` key of `pre-flight.yaml`. `begin` freezes the plan hours. The check compares the projected hours with both. When the time is over, `record` asks the WHEN question for each PROCEED, with two options: "Go on past the time limit" and "Abort the mission". An answer to go on sets `when_overrun`. When the criteria are unmet and the time is over, the WHEN question comes after the unmet answer. Nothing is recorded until both are answered.

6. **One answer per ask, and answers are final.** The session re-sends every `--answer` the person gave, in the order of the questions. An answer left over after the last ask is refused. The unmet question leaves out "Add a gap-fill DPO" at the cap. The REPLAN question leaves out "Approve" at `MAX_REPLANS`.

7. **Unmet criteria include a rejected or escalated DPO**, not only `outcome_gaps`. In automated mode such a DPO gets a gap fill until the caps turn it into a replan, then an end.

8. **A replan is applied only as checked.** `record` writes `pending.mode`. The session writes a candidate plan and runs `check-replan`. A clean check writes `pending.checked_candidate`: the path and its sha256. The session then shows the difference and asks: Approve, Keep the current plan, or Abort the mission. `apply-replan` refuses `--approved-by rule` unless the mode is automated. It also refuses a candidate that `check-replan` did not pass, and a candidate whose bytes changed since. It reads the candidate's bytes once, hashes them as `check-replan` does, and applies the text of those bytes. A candidate it cannot read is one `ERROR:` line. `drop-replan` clears a REPLAN when the candidate fails in automated mode or the person keeps the plan.

9. **Frozen DPOs.** A replan keeps each ended and running DPO, the remediation DPOs and the Mission Summary DPO. The Mission Summary DPO may change its `depends_on`, and nothing else. Without that, removing any DPO would always fail.

10. **The audit of a candidate.** `plan-auditor` writes `<candidate stem>.audit.yaml` beside the candidate. A failure is an item of one of `AUDIT_FAILURE_KEYS`: `failures`, `required_capability_gaps` or `tdd_violations`.

11. **Caps, each spent once.** `MAX_REPLANS` caps the replans of a mission, and `MAX_AUTOMATED_REPLANS` caps those approved by rule. A replan is counted at `record`, so a dropped candidate still spends the cap. `MAX_GAP_FILL_DPOS` caps the gap-fill DPOs of a mission and `MAX_GAP_FILL_PER_DPO` those for one DPO. They are spent at `apply-gap-fill` only.

12. **A refused record is tried once more.** On an `ERROR:` from `record`, or a failed judge start, the session runs `prepare` again once. After a second failure it shows the error to the person. In automated mode it stops the mission with the error.

13. **The end of a mission keeps the hooks on.** `end-mission` cancels the DPOs that have not begun and records `revalidation.ended` with the id of the Mission Summary DPO. After `revalidation.ended` is set, nothing more is owed: `owed()` returns nothing, and `prepare` and `record` refuse with a message that says the mission is ending. So the mission-end start can follow, a DPO that was running at the ABORT owes no record, and no record sets a `pending` of GAP_FILL or REPLAN on an aborted plan. The status stays active, so the hooks guard the Mission Summary DPO that runs next. `stop-handler.sh` writes `aborted` when the summary passes; without `ended` it writes `completed`.

14. **Approval by mode.** A new plan and an abort need a person in interactive and in yolo mode. Automated mode applies them by rule, within the caps.

15. **Deleted.** The `drift-detector` agent and its library. The post-DPO quality scoring of `mission-adapter`. The judge is the one actor that checks a running mission against its goal.

## Consequences

- A wave's results can change the next wave, and the change is on disk in `revalidation/`.
- The judge writes three short lines per wave.
- A sibling that Phase A marked but never started waits for the revalidation.
- A mission cannot loop: the caps end it.
- A person sees each new plan as a difference before it is applied.

## Rejected

The first three reasons are the design's (part 10.4 and part 10.7).

- **Judge in the session.** No extra start. Rejected: it puts the rest of the plan and each result in the session's context after every wave, and the judge would be the same actor that wants to move on.
- **Revalidate per DPO inside a wave.** An earlier warning. Rejected: the DPOs of a wave do not depend on each other, so a verdict in the middle of a wave can only act on later waves, and it would be made without the results that are about to arrive. A REPLAN in the middle of a wave would have to stop work that is running. One judge run costs one start, not one per DPO.
- **Keep the drift detector beside the judge.** A cheap second opinion. Rejected: two verdicts on one question need a third rule to settle them.
- **A DPO that was running at the ABORT still owes its record.** The first form of decision 13. Rejected: the guard then holds the mission-end start until the session runs `prepare`, the judge and `record` on a plan that is aborted, and that `record` can still decide a gap fill or a replan.
- **After the end, `record` writes an aborted decision by rule, with no judge.** The record of each DPO stays complete. Rejected: it keeps 1 more step for a plan that has ended, and the record adds no fact that the ABORT does not give.
- **Let the model compute the time.** The numbers come from the clock and the plan. A model adds nothing and can be wrong.

## Host facts

- The judge runs on layer 1, started by the session, as every agent does under ADR-072.
- Its start carries a dispatch line with stage `revalidation`. The start hook lets it through only when its `start_id`, stage and agent are in `revalidation/starts.json`, which `prepare` and `prepare-replan` write.

## Not done

- A pending GAP_FILL can stay stuck after the stall question's `apply-gap-fill` spends the cap. `drop-replan` has no check for it.
