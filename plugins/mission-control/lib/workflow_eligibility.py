# /// script
# requires-python = ">=3.11"
# dependencies = ["pyyaml"]
# ///
"""workflow_eligibility.py — the eligibility gate for dynamic Workflow-stage delegation.

ADR-062 (workflow stage delegation). Conditions 1 to 4 (session mode, opt-in,
descriptor shape, ownership), the ledger scan short-circuit, and the
per-mission budget of four all live here, behind `evaluate_wave`. `args`
assembly moved to `lib/workflow_args.py` (a pure module — see plan section 1);
this module does not build `args`.

Bare imports only: `import routing_telemetry`, `import work_list_probe` —
never `from lib.X import Y` outside a try/except ImportError
(test_lib_import_convention.py).
"""
from __future__ import annotations

import sys
from dataclasses import dataclass, field
from typing import Any, Callable

if __name__ == "__main__":
    sys.dont_write_bytecode = True  # the imports write no cache file into the plugin folder

import routing_telemetry
import work_list_probe
import workflow_staging

# --- B1: the reason enum -----------------------------------------------

DISQUALIFICATION_REASONS: frozenset[str] = frozenset({
    "owned_by_plugin",
    "artifact_absent",
    "artifact_unparseable",
    "work_list_oversized",
    "work_list_oversized_bytes",
    "work_list_empty",
    "max_items_out_of_range",
    "checker_error",
    "declined",
    "result_oversized",
    "mission_budget_exhausted",
    "stage_token_ceiling_exceeded",
})

# --- B5: opt-in surface ---------------------------------------------------

OPT_IN_KEY = "workflow_delegation_opt_in"
OPT_IN_FLAG = "--workflow-delegation"

# --- B6: per-mission budget and token estimate -----------------------------

MISSION_WORKFLOW_BUDGET = 4

# Mirrors `max_items`'s `maximum` in schemas/dpo-descriptor.schema.yaml. This
# module reads the PLAN, which nothing validates against that schema, so the
# bound has to be restated here to be enforced. Pinned to the schema by
# test_the_schema_cap_and_the_module_ceiling_agree.
MAX_ITEMS_CEILING = 40

# Byte budget per fan-out record, for the step-5 `Read` the main session pays.
# Nothing owns `fan_out_over` — the mission writes it — so the count cap alone
# cannot bound what that read costs. Section 14.1's manifest rows are stated
# against `MAX_ITEMS_CEILING` times this number.
#
# 320, not 256. The schema calls `fan_out_over` an absolute path and the
# planner repeats it, and a `{id, path}` record at `indent=2` breaks 256 bytes
# once the path passes about 190 characters. That is not a contrived length:
# this repository's own worktree prefix plus a nested fixture path measures
# 194, which put a legitimate 40-item work list within 2% of refusal. 320
# leaves room for a long path and, at the cap, no room for 40 paragraphs.
# The bound is on the ARTIFACT rather than on each record: a stage capped at
# 40 holding 5 records may spend the whole budget on those 5.
WORK_LIST_BYTES_PER_RECORD = 320

# Agents dispatched per work-list item, by pattern. Row 20.
PATTERN_AGENTS_PER_ITEM: dict[str, int] = {
    "sweep": 1,
    "verify": 2,
    "judge-panel": 4,
}

# Spike measurement: 203,664 raw tokens over three leaves (~67,888/leaf,
# rounded up). Section 9.1.1 / docs/superpowers/specs/2026-08-19-mc-dynamic-
# workflow-phase0-spike.md.
#
# EVERY agent is billed at this rate, followups included. That looks wrong —
# a leaf opens its own resource, a followup receives a ~209-byte finding — and
# v3.30.1 measured it: on the metric this constant is denominated in, a
# followup costs 1.16x a leaf, not less. The deferred "followups are cheaper"
# finding is closed as REFUTED. The level is a separate open question: 68,000
# sits below every figure that run produced, so the model under-charges by
# roughly 16% of a leaf's real cost. Both metrics, the arithmetic, and why
# re-calibrating needs the ceiling to move with it: design spec section 16.6.
MEASURED_TOKENS_PER_LEAF = 68_000

# Policy limit, NOT a spike measurement (section 9.1.1 correction). Set
# against judge-panel at max_items=40: 40 * 4 * 68_000 = 10,880,000, about
# 91% of this ceiling.
#
# That headroom is a property of the MODEL, not a measured safety margin: at
# the 77,273/agent the v3.30.1 spike measured, the same stage costs 12,363,680
# and is already over. Design spec sections 9.1.1 and 16.6 carry the
# measurement and the open re-calibration.
STAGE_TOKEN_CEILING = 12_000_000

ELIGIBILITY_CEILINGS = frozenset({
    "MISSION_WORKFLOW_BUDGET",
    "MAX_ITEMS_CEILING",
    "WORK_LIST_BYTES_PER_RECORD",
    "STAGE_TOKEN_CEILING",
})
"""The ceilings that gate whether a STAGE may be offered.

Prose on four surfaces states this count in words, and nothing derived it: a
review pass mutated the INDEX row to "seven ceilings" and the whole suite
stayed green, while a release note in the same release claimed that row
"carries no volatile figure at all".

Declared rather than name-matched, because `STDERR_TRACEBACK_CEILING` is also
a `*_CEILING` and bounds a DIAGNOSTIC, not a stage's eligibility — adding it
must not change this count. A fifth ELIGIBILITY ceiling must, which is the
whole point: the prose then fails until someone updates it.
"""


def emit_disqualification(mission_dir, dpo_index, stage, reason, ref=None) -> None:
    """Write one `workflow_stage_disqualified` telemetry event.

    Raises ValueError for a reason not in DISQUALIFICATION_REASONS — that is
    what makes row 32's closure meaningful.
    """
    if reason not in DISQUALIFICATION_REASONS:
        raise ValueError(f"unknown disqualification reason: {reason!r}")
    routing_telemetry.emit(
        mission_dir,
        "workflow_stage_disqualified",
        dpo_index=dpo_index,
        stage=stage,
        reason=reason,
        ref=ref,
    )


def _refuse(decision, mission_dir, *, dpo_index, stage, reason) -> None:
    """Emit the disqualification event and record it on the decision.

    One home for what was written six times inside `evaluate_wave`, in three
    different formattings, differing only in (dpo_index, stage, reason).
    Callers `continue` (or `return`) themselves — the control flow stays where
    a reader can see it.
    """
    emit_disqualification(
        mission_dir, dpo_index=dpo_index, stage=stage, reason=reason, ref=None,
    )
    decision.telemetry_events.append({"dpo_index": dpo_index, "reason": reason})


# --- B2: the work-list classifier ------------------------------------------

def work_list_byte_ceiling(max_items: int) -> int:
    """The largest fan-out artifact a stage with this cap may hold.

    Derived, not flat, so a stage that may fan out over 5 items is not handed
    a 40-item budget. At `MAX_ITEMS_CEILING` this is 12,800 bytes — the
    number section 14.1's manifest rows are stated against.
    """
    return max_items * WORK_LIST_BYTES_PER_RECORD


def classify_work_list(probe: Any, max_items: int) -> str | None:
    """Classify a probe outcome into a disqualification reason, or None if
    the stage is eligible to proceed.

    `probe` is either the probe's four-key dict
    (exists/parses/record_count/bytes) or an exception instance
    (e.g. ProbeTimeout) representing a probe that could not run at all.

    Order is part of the contract, so one artifact always produces one
    deterministic telemetry reason. Two precedences are load-bearing and both
    are pinned:

      - Between the two CAPS, the count reason wins over the byte reason.
      - `checker_error` outranks everything the artifact can say about itself.
        A probe that cannot report a readable byte count did not run the
        version this gate needs, so neither its zero nor its fifty is evidence
        about the artifact. This one moved when the byte-validity check was
        raised above the emptiness branch, and it moved above the count cap in
        the same edit — a second relationship the change did not mention.
    """
    if isinstance(probe, BaseException):
        return "checker_error"
    # The probe's four keys get one discipline, not two. `record_count` and
    # `bytes` below are type-checked; these two were indexed bare, in this
    # function, above the comment that names that asymmetry as what made the
    # `count` case a defect rather than a choice. The guard stopped where the
    # diff stopped.
    #
    # A bare index is two failures at once. A probe missing a key, or that is
    # not a dict, raises out of `evaluate_wave` — which catches only
    # `ProbeTimeout` — and takes the gate down for every other stage in the
    # wave. And a truthy non-bool passes silently: `exists: "false"` is
    # JSON-legal and true, so `artifact_absent` never fires and a fan-out is
    # offered over a file that is not there. The probe reaches this function
    # across a subprocess boundary, transcribed from stdout by a model, so
    # the shape `probe_work_list` guarantees in-process is not what arrives.
    if not isinstance(probe, dict):
        return "checker_error"
    exists = probe.get("exists")
    if not isinstance(exists, bool):
        return "checker_error"
    if not exists:
        return "artifact_absent"
    parses = probe.get("parses")
    if not isinstance(parses, bool):
        return "checker_error"
    if not parses:
        return "artifact_unparseable"
    count = probe.get("record_count")
    # Validity BEFORE emptiness. A probe returning `record_count: 0` with a
    # `bytes` this gate cannot read did not run the version this gate needs,
    # and reporting that as `work_list_empty` describes the artifact when the
    # problem is the checker — the reason an operator would act on is
    # `checker_error`. The byte check below is the same judgement, and this
    # branch used to run before it.
    size = probe.get("bytes")
    if not isinstance(size, int) or isinstance(size, bool) or size < 0:
        return "checker_error"
    if isinstance(count, int) and not isinstance(count, bool) and count == 0:
        # A stage with nothing to fan out must take the normal path.
        #
        # Zero passed every other check — present, parseable, under the count
        # cap, under the byte cap, no probe error — so the stage was offered at
        # "0 items, 0 tokens". Free, and therefore likely accepted. Step 6 then
        # writes `strategy: workflow`, the run returns an empty result, and
        # `dpo-worker` Step 0 passes the coverage gate on that record REGARDLESS
        # of `plugin_skills_to_invoke`, while Step 0b consumes the empty payload
        # in place of the execution queue. The stage runs no skill and records
        # as delegated-and-complete.
        #
        # The `result: null` branch built for "billed and produced nothing"
        # cannot catch it: the run returned an empty PAYLOAD, not null, and an
        # empty payload is a real result — a fan-out over six items that found
        # nothing genuinely ran. The defect is fanning out over zero.
        #
        # `artifact_absent` would be the cheap reason and it would be false:
        # the artifact is present and well-formed. It declares no work.
        return "work_list_empty"
    if not isinstance(count, int) or isinstance(count, bool) or count < 0:
        # Guarded the way the `bytes` validity check above guards it. This
        # indexed and compared bare, so a probe returning a string, a null or
        # no key at all raised out of `evaluate_wave` and took the wave's gate
        # down — the property the surrounding code exists to defend. The
        # asymmetry with `bytes` is what made it a defect rather than a choice.
        return "checker_error"
    if count > max_items:
        return "work_list_oversized"

    if size > work_list_byte_ceiling(max_items):
        return "work_list_oversized_bytes"
    return None


# --- B6: token estimate ------------------------------------------------

def estimate_stage_tokens(block: dict, items: int | None = None) -> int:
    """Estimate the raw-token cost of a stage_execution.workflow block —
    pattern's per-item agent count times the measured per-leaf cost.

    `items` defaults to the block's own `max_items`, which is what the ceiling
    must refuse on: it runs before the probe, where the real count is not yet
    known. The offer passes the PROBED count instead, so the figure the user
    accepts is the figure the run bills. Both callers share this one product;
    it was written out twice, and the test that pinned the offer re-derived it
    from the same constants, so an edit to either copy had nothing to catch it.
    """
    count = block["max_items"] if items is None else items
    return (
        count
        * PATTERN_AGENTS_PER_ITEM[block["pattern"]]
        * MEASURED_TOKENS_PER_LEAF
    )


# --- evaluate_wave -----------------------------------------------------

_NON_DISQUALIFYING_PLUGINS = {"mission-control", "native"}


_MALFORMED_NAMESPACE = "\x00malformed-namespace"
"""A namespace that is present but empty, e.g. `:comp-intel` or a bare `:`.

Never equal to a real plugin name and never in `_NON_DISQUALIFYING_PLUGINS`,
so every `owner and owner not in _NON_DISQUALIFYING_PLUGINS` test disqualifies
it. `""` did not: it is falsy, so the caller read a present-but-empty namespace
as "names no owner" and OFFERED the stage — while a readable `plugin` beside it
was never consulted. This gate refuses what it cannot tell, and an empty
namespace is a malformed ref rather than an absent one.
"""


def _namespace_owner(entry: str) -> str:
    """The owner a `plugin:thing` string names, or the whole string when it
    carries no colon.

    The ONE place a namespace is split. The same empty-owner hole was in three
    separate branches that each did `entry.split(":", 1)[0] if ":" in entry`,
    so the split lives here and the branches call it.
    """
    if ":" not in entry:
        return entry
    return entry.split(":", 1)[0] or _MALFORMED_NAMESPACE


def _owning_plugin(ref: str | None, plugin: str | None) -> str | None:
    """The plugin owning an agent entry, or None when the entry names none.

    Both fields are already known readable — the caller refuses an unreadable
    one, the way the skill branch does — so this answers one question.
    """
    # A namespaced `ref` names an owner of its own, and it is checked FIRST.
    # `plugin` used to win unconditionally, so
    # `{"ref": "comp-intel:analyze", "plugin": "native"}` was offered while the
    # string spelling of the same ref was refused — an allowlisted `plugin`
    # laundering a `ref` that names someone else. Two fields naming different
    # plugins is ambiguity, and this gate refuses what it cannot tell.
    #
    # Only a DISQUALIFYING ref short-circuits. When the ref's namespace is
    # allowlisted the two agree, and `plugin` answers as before — which is what
    # keeps `mission-control:dpo-worker` beside `plugin: native` offered.
    if ref and ":" in ref:
        ref_owner = _namespace_owner(ref)
        if ref_owner not in _NON_DISQUALIFYING_PLUGINS:
            return ref_owner
    if plugin:
        return plugin
    if ref:
        # Two kinds of `ref` reach this line, and dropping the split served
        # only one of them.
        #
        # A colonless name is the owner, which is how the agent-string,
        # skill-dict and skill-string branches have always read it. This
        # branch read it as naming NO owner and split the four 3-1, so
        # `ref: comp-intel-analyze` — a hyphen typed where the colon belongs —
        # bypassed the gate in exactly one of the four forms.
        #
        # An ALLOWLISTED namespaced ref also lands here, because the check
        # above declines to answer for one. Returning the whole string made
        # `mission-control:dpo-worker` its own owner, which is not in the
        # allowlist, so mission-control's own agents were refused — and
        # `commands/execute.md` step 2 keeps a stage that names no plugin
        # other than `mission-control` or `native`, so the module contradicted
        # the surface that dispatches.
        return _namespace_owner(ref)
    return None


def _stage_is_plugin_owned(dpo: dict) -> bool:
    """True when another plugin owns this stage's work — condition 4.

    Every container is shape-checked, and an unwalkable one fails CLOSED.
    That is the whole point: this gate answers "does a plugin other than
    mission-control own this?", so being unable to look is not the same as
    looking and finding nothing.

    An earlier version added these checks to stop a malformed container
    crashing `evaluate_wave` and SKIPPED whatever it could not walk. Measured
    on that version, with the same plugin name in every case: a well-formed
    list refused the stage, while a flat `agents` list, a mapping where a list
    belongs, a list of plain strings and a mapping `plugin_skills_to_invoke`
    were all offered. A visible crash had become a silent bypass, which is
    strictly worse — on accept, mission-control's generic fan-out runs over
    work another plugin owns, and the staging record says `strategy: workflow`
    so `dpo-worker` Step 0 never falls back to `plugin_skills_to_invoke`.

    A plain string is parsed rather than skipped, the way skill entries always
    were: `["comp-intel:analyze"]` names an owner as plainly as
    `[{"ref": "comp-intel:analyze"}]` does. The two halves of this function
    disagreed on that for fifteen lines.

    They then disagreed a second time, on a name with no colon, and that split
    was 3-1: agent-string, skill-dict and skill-string all read a bare name as
    the owner while agent-dict read it as naming none and offered the stage.
    All four spellings of one name now answer alike, pinned by a test that
    drives all four and by two controls — a namespaced owner refused in every
    form, an allowlisted one offered in every form — so agreement cannot be
    bought by refusing everything.
    """
    agents = dpo.get("agents")
    if agents is not None and not isinstance(agents, dict):
        return True
    agents = agents or {}
    for tier in ("primary", "sequential", "conditional"):
        entries = agents.get(tier)
        if entries is None:
            continue
        if not isinstance(entries, list):
            return True
        for entry in entries:
            if isinstance(entry, dict):
                ref, plugin = entry.get("ref"), entry.get("plugin")
                # Same rule as the skill branch below, in the same shape. A
                # field this gate cannot read is not a field naming no owner;
                # a null one is. Absent and unreadable want opposite answers.
                #
                # Measured at this leaf before it was guarded: a list, dict
                # or set `ref` was OFFERED — the permissive answer from a gate
                # that could not read the field — and an int, bool, float,
                # bytes or arbitrary object raised TypeError out of
                # `evaluate_wave` and took the whole wave's gate down. Both are
                # the failure modes the container fix ended one level out.
                #
                # `None` is NOT in that list and must not be: a null field is
                # the absent case, it names no owner, and refusing it would
                # refuse valid work.
                if not all(
                    v is None or isinstance(v, str) for v in (ref, plugin)
                ):
                    return True
                owner = _owning_plugin(ref, plugin)
            elif isinstance(entry, str):
                owner = _namespace_owner(entry)
            else:
                return True
            if owner and owner not in _NON_DISQUALIFYING_PLUGINS:
                return True

    skills = dpo.get("plugin_skills_to_invoke")
    if skills is not None and not isinstance(skills, list):
        return True
    for skill_entry in skills or []:
        if isinstance(skill_entry, dict):
            skill = skill_entry.get("skill")
            # Same rule as the agent branch: a field this gate cannot read is
            # not a field naming no owner, and a NULL one is. These two
            # branches disagreed on the unreadable case once, one clause apart,
            # and then disagreed on the null case while a comment said they
            # agreed — a null `ref` was offered and a null `skill` refused.
            #
            # This branch also disagreed with itself: `.get("skill", "")` made
            # an ABSENT key an empty string, which names no owner and is
            # offered, while a present null was refused. Absent and null are
            # the same statement about ownership.
            if skill is None:
                skill = ""
            if not isinstance(skill, str):
                return True
        elif isinstance(skill_entry, str):
            skill = skill_entry
        else:
            return True
        owner = _namespace_owner(skill)
        if owner and owner not in _NON_DISQUALIFYING_PLUGINS:
            return True
    return False


@dataclass
class WaveDecision:
    offers: list[dict] = field(default_factory=list)
    probe_requests: list[dict] = field(default_factory=list)
    telemetry_events: list[dict] = field(default_factory=list)
    short_circuit: str | None = None


def evaluate_wave(
    plan: dict,
    mode: str,
    opt_in: bool,
    mission_dir,
    *,
    probe_runner: Callable[..., Any],
    ledger_loader: Callable[[Any], dict],
) -> WaveDecision:
    """Section 4 conditions 1 to 4, the ledger scan, and the per-mission
    budget count — in that order.

    Step 1: mode not interactive, then no opt-in -> short-circuit before any
    ledger read or probe. Steps 2-4: descriptor shape, ownership. Then the
    ledger scan short-circuits declined/workflow/spent stages. Then the
    per-mission budget of four. Only what survives all of that gets a probe
    request and, eventually, an offer.
    """
    decision = WaveDecision()

    # Section 4's table order: mode is condition 1, opt-in is condition 2.
    # Reversed, a session that was both non-interactive AND never opted in
    # reported `no_opt_in` where the table says `mode_not_interactive`. Both
    # return before anything costs, so the swap changes the reported reason
    # and nothing else.
    if mode != "interactive":
        decision.short_circuit = "mode_not_interactive"
        return decision

    if not opt_in:
        decision.short_circuit = "no_opt_in"
        return decision

    # `plan` is a container a model writes in YAML, one level further out than
    # the `dpos` list below. An empty plan file parses to None and a document
    # whose top level is a list is the same slip at the root. The guard below
    # was added for `dpos` and stopped at the edge of the sentence that argued
    # for it.
    if not isinstance(plan, dict):
        plan = {}
    dpos = plan.get("dpos") or []
    # The container holding the descriptors, which is a descriptor position
    # too. The fuzz walk starts one level inside it and cannot see it, and
    # `dpos:` written as a scalar is the same YAML slip as `pattern: [sweep]`.
    # A list is the only shape that carries stages; anything else carries none.
    if not isinstance(dpos, list):
        dpos = []

    # Candidate stages: descriptor carries a stage_execution block with
    # strategy "workflow" and a workflow sub-block.
    candidates = []
    for dpo in dpos:
        # Shape-check both containers before reading through them. `se.get`
        # and the later `block.get` are attribute calls: a `stage_execution`
        # or `workflow` written as a YAML LIST — the same slip as
        # `pattern: [sweep]`, one and two levels up — raised AttributeError
        # out of this function and refused every other stage in the wave. Nine
        # of ten hostile shapes escaped at the `workflow` position alone.
        #
        # A malformed descriptor is not a candidate. It is dropped here rather
        # than refused with a reason, matching how a missing `stage_execution`
        # is already treated: this filter answers "does this DPO declare a
        # workflow stage at all", and a list does not declare anything.
        if not isinstance(dpo, dict):
            continue
        # An identity that cannot key the ledger is a malformed descriptor,
        # not an absent one. `scan_ledger` keys by `dpo-(\d+)`, so a stage
        # whose identity is unusable can never match a persisted decision, and
        # a decision staged for it writes `dpo-None/{stage}.json` — a path
        # that same regex can never read back. Its decline and its completed
        # run both become invisible, so it is re-offered and re-billed on
        # every later wave.
        #
        # ABSENT is left alone deliberately: a DPO carrying neither
        # `dpo_index` nor `id` is a pre-existing plan-shape question, and
        # changing it here would alter behaviour this branch did not set out
        # to touch.
        raw_identity = dpo.get("dpo_index")
        if raw_identity is None:
            raw_identity = dpo.get("id")
        if raw_identity is not None:
            try:
                hash(raw_identity)
            except TypeError:
                continue
        se = dpo.get("stage_execution")
        if not isinstance(se, dict):
            continue
        if se.get("strategy") != "workflow" or not isinstance(
            se.get("workflow"), dict
        ):
            continue
        # Condition 3 has TWO clauses: `stage: execute` and
        # `strategy: workflow`. Only the strategy was checked. The schema
        # constrains `stage` to `execute`, but this function reads the PLAN and
        # nothing on that path validates against the schema — so a plan
        # declaring `stage: design` with `strategy: workflow` was offered, and
        # the feature is specified to touch the execute stage alone.
        if se_stage(dpo) != "execute":
            continue
        candidates.append(dpo)

    # Ownership gate (condition 4).
    survivors = []
    for dpo in candidates:
        if _stage_is_plugin_owned(dpo):
            _refuse(
                decision, mission_dir,
                dpo_index=dpo_identity(dpo), stage=se_stage(dpo),
                reason="owned_by_plugin",
            )
            continue
        survivors.append(dpo)

    if not survivors:
        return decision

    # Ledger scan short-circuit.
    ledger = ledger_loader(mission_dir)
    # The third input, and the one ruled closed at the producer for five
    # rounds. `scan_ledger` does raise on a corrupt file — and so did the
    # probe's producer, whose guarantee died at the subprocess boundary.
    #
    # This one crosses that boundary worse. `workflow_staging.py --ledger`
    # prints a LIST of flat rows while this function needs a dict keyed by
    # `(dpo_index, stage)`, so a model re-keys it by hand, and JSON has no
    # tuple keys. The loud half raises `AttributeError` out of the gate and
    # takes every stage's offer with it. The silent half is worse: a dict with
    # string keys answers every `.get` with None, so declined stages are
    # re-offered and stages that already ran are re-billed — the exact harm
    # this ledger exists to prevent, failing open.
    #
    # `commands/execute.md` already fixes the answer: a ledger that cannot be
    # read is not an empty ledger, and stops the section for the whole wave. A
    # ledger that is not the shape `scan_ledger` produces cannot be read.
    if not isinstance(ledger, dict) or not all(
        isinstance(key, tuple)
        and len(key) == 2
        and isinstance(key[0], int)
        and isinstance(key[1], str)
        and isinstance(value, dict)
        for key, value in ledger.items()
    ):
        raise workflow_staging.LedgerUnreadable(
            "ledger is not the shape scan_ledger produces: expected a dict "
            "keyed by (dpo_index, stage) tuples with dict values"
        )
    after_ledger = []
    # The budget bounds SPEND, so it counts runs that billed — not decisions
    # that succeeded.
    #
    # Counting only `strategy == "workflow"` missed the call that ran, billed,
    # and then returned oversized: that is recorded `disqualified` /
    # `result_oversized` / `spent: True`. Four such stages left `budget_spent`
    # at zero, so the mission offered and billed a fifth, a sixth, without
    # limit. `spent` stopped the SAME stage being re-offered; it never stopped
    # the next one. A refusal decided before the call cost nothing and is
    # correctly free — `spent` is exactly the flag that tells the two apart.
    budget_spent = sum(
        1
        for entry in ledger.values()
        if entry.get("strategy") == "workflow" or entry.get("spent")
    )

    for dpo in survivors:
        dpo_index = dpo_identity(dpo)
        stage = se_stage(dpo)
        entry = ledger.get((dpo_index, stage))
        if entry is not None:
            if entry.get("strategy") in ("declined", "workflow"):
                continue
            if entry.get("spent"):
                continue
        after_ledger.append(dpo)

    if not after_ledger:
        return decision

    # Per-mission budget of four workflow stages.
    if budget_spent >= MISSION_WORKFLOW_BUDGET:
        _refuse(
            decision, mission_dir,
            dpo_index=None, stage=None, reason="mission_budget_exhausted",
        )
        return decision

    # Remaining room under the per-mission budget. A single wave with several
    # eligible stages must not push the mission past MISSION_WORKFLOW_BUDGET:
    # the gate above only short-circuits when the budget is ALREADY spent, so
    # without this cap a wave of five stages at budget_spent=0 would produce
    # five offers. Stop offering once the remaining room is filled.
    remaining_budget = MISSION_WORKFLOW_BUDGET - budget_spent

    # Probe each survivor's work-list artifact and classify the result.
    offers = []
    for dpo in after_ledger:
        if len(offers) >= remaining_budget:
            break
        dpo_index = dpo_identity(dpo)
        stage = se_stage(dpo)
        block = dpo["stage_execution"]["workflow"]

        # `max_items` is checked for TYPE and RANGE before anything multiplies
        # by it. The two guards below convert a MISSING key into a refusal;
        # neither catches a wrong type. A quoted `max_items: "40"` raised
        # TypeError from the `>` comparison and an empty `max_items:` raised it
        # from the multiplication, both out of `evaluate_wave`, which catches
        # only ProbeTimeout — so one malformed DPO took the gate down for every
        # other stage in its wave.
        #
        # Range matters for a second reason. The byte ceiling is DERIVED from
        # this field, and the token ceiling bounds the PRODUCT rather than the
        # factor: a `sweep` stage at max_items 176 costs 176 * 1 * 68,000,
        # under the 12,000,000 ceiling, and would be handed a 45,056-byte
        # budget against the 12,800 section 14.1's rows are stated against.
        max_items = block.get("max_items")
        if (
            not isinstance(max_items, int)
            or isinstance(max_items, bool)
            or not 1 <= max_items <= MAX_ITEMS_CEILING
        ):
            _refuse(
                decision, mission_dir,
                dpo_index=dpo_index, stage=stage, reason="max_items_out_of_range",
            )
            continue

        # Section 9.1.1's policy limit, applied rather than merely recorded —
        # it shipped with one consumer repo-wide, an assertion in its own test.
        #
        # It does NOT catch an oversized `max_items`: the range guard one check
        # earlier does, because this bounds the PRODUCT and not the factor. At
        # MAX_ITEMS_CEILING the costliest legal stage is 40 * 4 * 68,000 =
        # 10,880,000, under the ceiling, so what reaches here on a legal plan
        # is an uncostable `pattern` and nothing else. Checked before the probe
        # so a stage that cannot be offered spends no subprocess.
        #
        # Only the descriptor-driven LOOKUP is guarded, not the whole estimate.
        # `PATTERN_AGENTS_PER_ITEM[pattern]` raises KeyError for an unknown
        # scalar and TypeError for an unhashable one, and YAML supplies both.
        # Wrapping the whole call would also swallow a fault in this library —
        # a constant ceasing to be an int — reporting it as a descriptor
        # refusal against a descriptor that is fine. A library fault should
        # crash.
        try:
            # The lookup raises TypeError for an unhashable key on its own; an
            # explicit hash() call above it was dead code.
            PATTERN_AGENTS_PER_ITEM[block.get("pattern")]
        except (KeyError, TypeError):
            estimated_tokens = None
        else:
            estimated_tokens = estimate_stage_tokens(block)

        if estimated_tokens is None or estimated_tokens > STAGE_TOKEN_CEILING:
            _refuse(
                decision, mission_dir,
                dpo_index=dpo_index, stage=stage, reason="stage_token_ceiling_exceeded",
            )
            continue

        # `fan_out_over` is read out of the block to build the probe call, and
        # a block missing it raised KeyError out of the whole function while
        # evaluating the call's arguments — the same failure the range and
        # ceiling guards above deliberately convert into a refusal for
        # `max_items` and `pattern` respectively, one field over. (The ceiling
        # guard alone does NOT catch an oversized `max_items`; the range check
        # one step earlier does. This sentence used to credit the ceiling
        # guard with both, contradicting that guard's own comment.) A
        # malformed block refuses its own stage; it does not take the wave's
        # gate down.
        fan_out_over = block.get("fan_out_over")
        # `artifact_absent` is deliberate for a descriptor fault, and it is
        # the opposite call from `checker_error` above. There the probe ran
        # and could not be read; here no probe runs at all, because there is
        # no path to run one against. From the operator's side the artifact is
        # unreachable, which is what `artifact_absent` says. A
        # descriptor-shaped reason would be more precise and would need a new
        # enum member.
        if not isinstance(fan_out_over, str) or not fan_out_over:
            _refuse(
                decision, mission_dir,
                dpo_index=dpo_index, stage=stage, reason="artifact_absent",
            )
            continue

        # Recorded HERE, at the one line that spends a subprocess — not
        # against the post-ledger survivor list, which was a strict SUPERSET
        # of what gets probed. The budget cap breaks this loop early, and
        # three guards above `continue` before reaching the probe, so the
        # survivor list overstated the spend by every stage the cap refused
        # and every stage refused on its descriptor. The field has no runtime
        # consumer, which is precisely why it must be true: it is what an
        # auditor reads to check the "spends no subprocess it did not need"
        # property.
        decision.probe_requests.append(dpo)

        try:
            probe = probe_runner(dpo_index=dpo_index, fan_out_over=fan_out_over)
        except work_list_probe.ProbeTimeout as exc:
            probe = exc

        reason = classify_work_list(probe, block["max_items"])
        if reason is not None:
            _refuse(
                decision, mission_dir,
                dpo_index=dpo_index, stage=stage, reason=reason,
            )
            continue

        offer = dict(dpo)

        # The offer quotes what the run will BILL, which is the work the probe
        # just measured — not the cap.
        #
        # `estimated_tokens` came from `block["max_items"]`, so a judge-panel
        # stage capped at 40 whose artifact held six records offered
        # 10,880,000 tokens against a real cost of 1,632,000: overstated
        # 6.67x. The probe had already counted the records and
        # `classify_work_list` discarded the number after using it for the
        # size comparison. A user declining on that figure declines a run a
        # sixth its size.
        #
        # The CEILING above still rules on `max_items`, and must: it runs
        # before the probe, where the real count is not yet known, and a
        # worst-case bound is the correct thing to refuse on.
        record_count = probe["record_count"]
        offer["record_count"] = record_count
        offer["estimated_tokens"] = estimate_stage_tokens(block, items=record_count)
        offers.append(offer)

    decision.offers = offers
    return decision


def dpo_identity(dpo: dict):
    """The DPO's identity, read from whichever key the caller's source uses.

    `evaluate_wave` reads the mission PLAN, and the plan writes each DPO under
    `id` (agents/planner.md, "Machine-Readable Plan"). `dpo_index` is a
    DESCRIPTOR field, and `commands/execute.md` step 2 says to read the plan
    and never a descriptor.

    Reading only `dpo_index` returned None for every plan DPO. The ledger key
    became `(None, stage)`, which matches no recorded decision — so a stage the
    user had DECLINED was offered again, a stage whose workflow had already RUN
    was offered and billed again, and every disqualification event was stamped
    `dpo_index: null`. The resume and decline guarantees both rested on a key
    that was never present.

    Both spellings are accepted because both sources are real: descriptors and
    the existing fixtures carry `dpo_index`, plans carry `id`.
    """
    identity = dpo.get("dpo_index")
    if identity is None:
        identity = dpo.get("id")
    # Canonicalised to int, because the ledger key is. `scan_ledger` builds
    # `(int(m.group(1)), stage)` from the staging path, so a plan writing
    # `id: "1"` — a quoted scalar is one keystroke away in YAML — produced
    # `("1", stage)`, matched no recorded decision, and re-offered a stage the
    # user had DECLINED while spending a probe on it. That is the exact harm
    # this function's docstring above says it exists to prevent, reproduced one
    # level over: the CLI's wave filter compares `str(identity)` and normalises,
    # the ledger lookup does not, so the two boundaries disagreed.
    #
    # Only a string that ROUND-TRIPS is converted — the same rule
    # `--wave-dpos` applies to its own entries. An earlier version coerced
    # anything `int()` accepts, which fixed the bypass above and opened its
    # inverse: `" 1 "`, `"01"` and the Arabic-Indic `\u0661` all became 1, so a
    # DPO the user had NEVER SEEN inherited an earlier DPO's decline. The
    # ledger short-circuit drops without emitting, so the wave came back empty
    # with nothing in `disqualified` to explain where the stage went.
    #
    # One spelling per identity. `"1"` is a quoted scalar meaning 1; `" 1 "` is
    # a different string, and deciding it means the same DPO is a guess this
    # gate has no business making.
    if isinstance(identity, str):
        try:
            if str(int(identity)) == identity:
                identity = int(identity)
        except (ValueError, TypeError):
            pass
    # The identity becomes half of the ledger key `(dpo_index, stage)`, so an
    # unhashable one raised TypeError out of `evaluate_wave` and refused every
    # other stage in the wave. Found by fuzzing positions DERIVED from the
    # descriptor rather than hand-listed: `dpo_index` is not a field anyone
    # thought to guard, because the two earlier escapes were both inside the
    # workflow block.
    #
    # An unusable identity returns None so this lookup cannot raise. Nothing
    # downstream inspects identity, so returning None does NOT by itself stop
    # the stage — an earlier version of this note claimed the guards below
    # would "refuse it on its own merits", and measurement showed all ten
    # hostile values still produced an offer. The refusal lives in
    # `evaluate_wave`'s candidate filter, which drops a DPO whose identity is
    # present and unhashable.
    try:
        hash(identity)
    except TypeError:
        return None
    return identity


def se_stage(dpo: dict) -> str:
    return dpo.get("stage_execution", {}).get("stage", "execute")


# ---------------------------------------------------------------------------
# CLI — the call site ADR-065 adds.
#
# Until this existed, `evaluate_wave` had none: the gate that ran was the prose
# in `commands/execute.md` step 1.6, and a guard added to this module refused
# nothing. The measurement in docs/superpowers/measurements/
# mc-evaluate-wave-shadow/ put clause coverage between the two surfaces at 75%,
# with the mode gate stated in two incompatible forms and the five plan
# containers guarded here and described nowhere in the prose.
#
# The exit-code contract:
#
#   exit 0  at least one stage may be offered (offers on stdout)
#   exit 1  nothing may be offered (short_circuit / reasons on stdout)
#   exit 2  malformed input, or an unknown caller folder (reason on stderr)
#
# Exit 1 is a NORMAL outcome, not an error: most waves have no workflow stage.
# stderr stays empty for it, so a caller can tell "nothing to offer" from
# "the gate could not run".
# ---------------------------------------------------------------------------

EXIT_OFFERS = 0
EXIT_NOTHING_TO_OFFER = 1
EXIT_MALFORMED = 2

# What step 3 needs to price the offer, and steps 5 and 6 need to re-check and
# assemble. Deliberately NOT the descriptor: `evaluate_wave` builds each offer
# with `dict(dpo)`, so emitting it whole would put the entire DPO — prompts,
# notes, agent lists — on stdout and into the session that reads it. The
# ledger scan already refuses to carry its `result` payload for the same
# reason.
#
# TWO different properties, pinned by two different tests, and this comment
# credited the wrong one for both until the sweep-4 semantic pass caught it:
#
#   * That the payload is a PROJECTION rather than a pass-through is pinned by
#     `test_the_offer_never_carries_the_whole_dpo`, which asserts EXCLUSION —
#     every key below is also a key the DPO has, so no inclusion assertion
#     could tell the two apart. That test never reads this constant.
#   * That this CONSTANT is the single source is pinned by
#     `TestTheOfferKeyListHasOneSource`, which compares it against the emitted
#     payload and against step 1.6's prose list. Before those existed the tuple
#     was dead: mutating it left the whole suite green.
#
# The release notes retracted the same false claim; the retraction landed there
# and this comment kept making it.
OFFER_KEYS = (
    "dpo_index",
    "stage",
    "record_count",
    "estimated_tokens",
    "fan_out_over",
    "pattern",
    "max_items",
)


def _dedupe_preserving_order(messages):
    """Distinct messages, first-seen order.

    Every failed `emit` in one run reports the same cause — same mission dir,
    same event name — so the payload carried one identical string per
    disqualified stage. The message embeds the mission path, so its width
    travels with the checkout and no byte figure here would stay true — a
    measurement taken against a short mission directory read a fifth low. What
    matters is the shape: a wave of fifty spent fifty copies of one string
    conveying one fact, on a payload printed whole with no size guard,
    and nothing caps how many DPOs a wave may name.

    Order is preserved rather than sorted, so the FIRST failure a run hit stays
    first — which is the one an operator wants when several differ.
    """
    return list(dict.fromkeys(messages))


def project_offer(offer: dict) -> dict:
    """The compact row the prose consumes, and nothing else."""
    block = offer.get("stage_execution", {}).get("workflow", {})
    return {
        "dpo_index": dpo_identity(offer),
        "stage": se_stage(offer),
        "record_count": offer.get("record_count"),
        "estimated_tokens": offer.get("estimated_tokens"),
        "fan_out_over": block.get("fan_out_over"),
        "pattern": block.get("pattern"),
        "max_items": block.get("max_items"),
    }


def build_gate_parser():
    """The gate's argument surface, hoisted so a doc-contract can DERIVE what
    step 1.6's invocation must carry instead of hand-listing it.

    The hand-listed version went stale the moment `--wave-dpos` was added: the
    prose could drop the flag entirely and the suite stayed green, while the
    documented command would have exited 2 on every wave.
    """
    import argparse
    from pathlib import Path

    parser = argparse.ArgumentParser(prog="workflow-eligibility-gate")
    parser.add_argument("--gate", action="store_true", required=True)
    parser.add_argument("--plan", required=True)
    # `type=Path`, not a bare string. `routing_telemetry.emit` calls `.mkdir()`
    # and uses the `/` operator, so a str reaches it and raises
    # `AttributeError` — which `emit` catches and reports on stderr, losing the
    # event and breaking the "exit 1 keeps stderr empty" contract stated above.
    # `workflow_staging.scan_ledger` wraps its own argument defensively;
    # `routing_telemetry.emit` has no such guard, so the conversion belongs
    # here, at the boundary where the string arrives.
    parser.add_argument("--mission-dir", required=True, type=Path)
    parser.add_argument("--mode", required=True)
    parser.add_argument("--opt-in", required=True, choices=["true", "false"])
    # REQUIRED, and required on purpose. Step 1.6 runs once per wave, and the
    # wave assignment lives in the model's context from Step 1.5 — the gate
    # cannot derive it, because knowing which DPOs have already completed is
    # execution state this module never reads.
    #
    # The prose this CLI replaced said "Keep only the stages in this wave", and
    # the model applied it while reading the plan itself. Moving the logic here
    # removed that channel: `evaluate_wave` iterates `plan["dpos"]`, the whole
    # plan, despite its name. Measured before this flag existed — a plan whose
    # DPO 2 carried `depends_on: [1]` had BOTH offered in wave 1's call, so a
    # stage could reach `Workflow` before its own dependency had run.
    #
    # Optional-with-a-default would restore the bug for any caller that forgot
    # it, silently. Missing means malformed, not "the whole plan".
    parser.add_argument("--wave-dpos", required=True,
                        help="comma-separated DPO identities in THIS wave")
    return parser


def _canonical(part: str) -> bool:
    """Is `part` an identity the LEDGER can key?

    Derived from `workflow_staging._DPO_STAGE_RE`, not restated. That regex is
    `dpo-(\\d+)/...`, so a negative identity can never be read back: a decision
    recorded under `dpo--1/execute.json` is written and then invisible to
    `scan_ledger` forever. Its decline is lost, `spent: true` is lost, and the
    stage is re-offered and re-billed on every later wave — verbatim the harm
    `dpo_identity` exists to prevent.

    The previous rule was `str(int(part)) == part`, which replaced `.isdigit()`
    because isdigit accepted a zero-padded `01` and Arabic-Indic `U+0661`. It
    closed those and OPENED the minus sign, which `.isdigit()` had always
    rejected. Deriving from the regex ends that exchange: whatever the ledger
    can key is exactly what this accepts.
    """
    try:
        canonical = str(int(part)) == part
    except (ValueError, TypeError):
        return False
    if not canonical:
        return False
    return bool(workflow_staging._DPO_STAGE_RE.search(f"dpo-{part}/x.json"))


STDERR_TRACEBACK_CEILING = 4_000
"""How much of a fault's traceback may reach stderr.

Step 1.6 tells the model exit 2 means "the reason is on `stderr`" and to
report it, and a `Bash` call returns stderr WHOLE — so an unbounded traceback
is read in full. Measured on the fault handler's own named trigger, a
`RecursionError` from a deep-nested plan: hundreds of thousands of bytes
across roughly three thousand lines, against a line or two for an ordinary
named fault — orders of magnitude over this ceiling either way. No exact
figure is quoted: a traceback embeds an absolute path in every frame, so the
size moves with the checkout, and three measurements of this same trigger gave
three different totals.
Orders of magnitude, too, over the entire work-list byte ceiling this branch
added so one artifact could not do exactly this.

Clipping alone would satisfy a length assertion while destroying what stderr
is FOR, so `_print_bounded_traceback` keeps the LAST lines rather than the
first: the exception type and its message live at the end of a traceback, and
they are the part a caller is told to read.
"""


FAULT_TRAILER = "the gate could not run; see the traceback above\n"
"""The line `_main` writes after a trimmed traceback.

Declared so the bound can RESERVE room for it. It used to be an inline
literal written after `_print_bounded_traceback` returned, which put it
outside the budget entirely.
"""


_TRIM_HEADER = ("[traceback trimmed: {dropped} of {total} lines dropped, "
                "newest frames kept]\n")


def _print_bounded_traceback(stream) -> None:
    """Print the current traceback, newest frames last, within the ceiling.

    The ceiling covers EVERYTHING the fault puts on stderr, because a `Bash`
    call returns stderr whole and step 1.6 tells the model to read it. This
    function therefore budgets its own trim header and reserves room for
    `FAULT_TRAILER`, which `_main` writes immediately after it returns.

    Budgeting only the tail was a real defect: the header and trailer were
    written outside the ceiling, so 116 bytes were structurally unbudgeted and
    a trimmed fault always overshot. It surfaced as a suite that was green in
    one checkout and red in another, because a traceback embeds absolute paths
    and a longer worktree path pushed the total over — 3,968 bytes against
    4,066 for the same sha, seven characters apart.
    """
    import traceback
    text = traceback.format_exc()
    trailer = len(FAULT_TRAILER.encode())
    if len(text.encode()) + trailer <= STDERR_TRACEBACK_CEILING:
        stream.write(text)
        return
    lines = text.splitlines(keepends=True)
    # The header states how many lines were dropped, which is not known until
    # the tail is chosen. Budget against the WIDEST header the line count can
    # produce — `total` in both slots — rather than iterating to a fixed
    # point; it can only overstate, never understate.
    widest_header = len(
        _TRIM_HEADER.format(dropped=len(lines), total=len(lines)).encode()
    )
    budget = STDERR_TRACEBACK_CEILING - trailer - widest_header
    tail: list[str] = []
    size = 0
    for line in reversed(lines):
        size += len(line.encode())
        if size > budget:
            break
        tail.append(line)
    dropped = len(lines) - len(tail)
    stream.write(_TRIM_HEADER.format(dropped=dropped, total=len(lines)))
    stream.writelines(reversed(tail))


def _main(argv: list[str]) -> int:
    """Every fault inside this function exits 2, wherever it happens.

    The handler used to wrap `evaluate_wave` alone. The plan read, `import
    yaml` and the payload write sat outside it, so an exception there fell out
    to Python's own exit **1** — the code step 1.6 documents as "the normal
    outcome for most waves, not an error". Two reachable triggers were
    measured: `yaml.safe_load` raises `RecursionError` on deep nesting, which
    is none of the exceptions the plan read caught; and PyYAML missing from
    whatever environment uv resolves in the user's repo raises
    `ImportError` before any handler exists. The second disables the feature
    permanently and silently for that install.
    """
    try:
        return _run_gate(argv)
    # No `except SystemExit` clause. argparse's usage exit passes through
    # untouched because `SystemExit` derives from `BaseException`, not
    # `Exception` — the handler below could never have caught it, so catching
    # and re-raising it was a no-op that read like a safeguard. Deleting it
    # changes no behaviour, which is how it was found.
    except Exception:
        # `Exception`, deliberately, NOT `BaseException`. Every fault this
        # contract exists to convert is an `Exception` subclass — including
        # `RecursionError` from a deep-nested plan and `ImportError` from a
        # PyYAML missing in the environment that uv resolves, which
        # are the two triggers measured. `MemoryError` is one too.
        #
        # `KeyboardInterrupt` must NOT be caught. Widening to `BaseException`
        # turned an operator's Ctrl-C into exit 2 — the code step 1.6 defines
        # as "malformed input", telling the caller to stop the section for the
        # whole wave and report the reason — so someone who interrupted the run
        # was told their plan was malformed. Uncaught it exits 130, the
        # conventional SIGINT code, which no caller mistakes for a plan
        # fault.
        #
        # `work_list_probe.py` catches `BaseException` and is NOT a
        # precedent for this: it runs on a worker thread whose
        # `result_holder` must be set unconditionally or the caller
        # raises `KeyError`, so swallowing everything IS its contract.
        # Here the contract is the opposite — an interrupt must reach
        # the operator, not be recoded as a verdict about their plan.
        import sys
        _print_bounded_traceback(sys.stderr)
        sys.stderr.write(FAULT_TRAILER)
        return EXIT_MALFORMED


def _run_gate(argv: list[str]) -> int:
    import json
    import sys

    import yaml

    parser = build_gate_parser()
    args = parser.parse_args(argv)

    # Validated against the CONTRACT, not a convenient bound. What this flag
    # needs is "each entry equals `str(dpo_identity(dpo))` for some DPO in the
    # plan". `.isdigit()` was weaker in two measured ways: it accepts a
    # zero-padded `01`, which `str(int(...))` never produces, and it accepts
    # non-ASCII digits such as Arabic-Indic U+0661. Either silently filtered
    # EVERY DPO out before `evaluate_wave` ran, producing exit 1 with an empty
    # payload — indistinguishable from a wave that genuinely has no eligible
    # stage, which is the one ambiguity the exit-code contract exists to
    # prevent. CLAUDE.md calls this shape out by name: assert the contract, not
    # the bound.
    wave = [part.strip() for part in args.wave_dpos.split(",")]

    if not args.wave_dpos.strip() or any(not _canonical(part) for part in wave):
        print(f"--wave-dpos must be a comma-separated list of DPO indices in "
              f"canonical form (no padding, ASCII digits, not negative); got "
              f"{args.wave_dpos!r}", file=sys.stderr)
        return EXIT_MALFORMED
    wave_ids = set(wave)

    try:
        with open(args.plan, encoding="utf-8") as handle:
            plan = yaml.safe_load(handle)
    except FileNotFoundError:
        print(f"plan not found: {args.plan}", file=sys.stderr)
        return EXIT_MALFORMED
    except (yaml.YAMLError, UnicodeDecodeError, OSError) as exc:
        print(f"plan could not be read: {exc}", file=sys.stderr)
        return EXIT_MALFORMED

    # Scope the plan to this wave BEFORE evaluating, so an out-of-wave stage
    # is neither offered nor probed. Filtering here rather than inside
    # `evaluate_wave` keeps that function a pure decision over the DPOs it is
    # handed, which is what its tests exercise.
    # An unreadable ROOT is malformed input, not an empty wave. A missing plan
    # already exits 2; a corrupt one exited 1, which step 1.6 documents as the
    # normal outcome — so a truncated plan disabled the feature silently. The
    # wave-mate guarantee that makes a malformed DPO drop quietly needs
    # wave-mates to protect, and an unreadable root has none.
    if not isinstance(plan, dict):
        print(f"plan root is {type(plan).__name__}, not a mapping: "
              f"{args.plan}", file=sys.stderr)
        return EXIT_MALFORMED
    if not isinstance(plan.get("dpos"), list):
        print(f"plan has no `dpos` list (found "
              f"{type(plan.get('dpos')).__name__}): {args.plan}",
              file=sys.stderr)
        return EXIT_MALFORMED

    plan = dict(plan)
    present = {
        str(dpo_identity(dpo))
        for dpo in plan["dpos"] if isinstance(dpo, dict)
    }
    # A selector that matches NOTHING is a caller error, not an empty wave.
    # The wave came from this plan, so naming only DPOs the plan does not
    # contain means the caller and the plan disagree — and answering that
    # with exit 1 would tell a model "no eligible stage here", the same
    # answer a correct empty wave gets.
    if present and not (wave_ids & present):
        print(f"--wave-dpos names no DPO in this plan: "
              f"{sorted(wave_ids)} against {sorted(present)}",
              file=sys.stderr)
        return EXIT_MALFORMED
    plan["dpos"] = [
        dpo for dpo in plan["dpos"]
        if not isinstance(dpo, dict) or str(dpo_identity(dpo)) in wave_ids
    ]

    # Two DPOs IN THIS WAVE may not canonicalise to ONE identity. The coercion
    # that makes `id: "1"` match ledger key 1 also makes `id: 1` and `id: "1"`
    # collide, and `record_decision` is write-once by design: accepting both
    # offers is unimplementable, a decline on one records for both, and the
    # pair spends two of the four budget slots on one ledger key.
    #
    # Scoped to the WAVE, below the filter, because the harm is scoped to the
    # offer set. Run over the whole plan it refused a collision between two
    # DPOs that could never enter one — and step 1.6 reads exit 2 as "stop this
    # section for the whole wave", while every wave re-reads the same plan, so
    # a single out-of-wave collision turned the feature off for the mission's
    # whole life. Mechanism right, reach past its own stated reason.
    #
    # `Counter`, not `list.count` in a comprehension: that was O(n^2), measured
    # at 0.23 s for 5,000 DPOs against a 3.2 s YAML parse.
    from collections import Counter
    wave_identities = [
        str(dpo_identity(dpo))
        for dpo in plan["dpos"] if isinstance(dpo, dict)
    ]
    duplicated = sorted(i for i, n in Counter(wave_identities).items() if n > 1)
    if duplicated:
        print(f"two or more DPOs in this wave share one canonical identity "
              f"{duplicated}; a staging decision is written once per identity, "
              f"so an offer set carrying both cannot be executed",
              file=sys.stderr)
        return EXIT_MALFORMED

    events: list[dict] = []
    real_emit = routing_telemetry.emit

    telemetry_errors: list[str] = []

    def _capturing_emit(mission_dir, event, **fields):
        events.append(dict(fields, event=event))
        # `routing_telemetry.emit` NEVER RAISES. It catches everything and
        # `_log_warning` writes `[routing_telemetry] …` straight to
        # `sys.stderr`, so the `try/except` that used to sit here could never
        # fire — and any unwritable mission directory put a line on stderr
        # during a CORRECT exit-1 refusal, which three surfaces promise is
        # empty. A caller told to read a non-empty stderr as "the gate could
        # not run" would treat a correct refusal as a fault.
        #
        # So the write is captured rather than caught, and reported in the
        # payload. Keeping stderr clean must not mean losing the diagnostic.
        import contextlib
        import io
        buffer = io.StringIO()
        try:
            with contextlib.redirect_stderr(buffer):
                real_emit(mission_dir, event, **fields)
        except Exception as exc:  # defensive: emit is not contracted to raise
            telemetry_errors.append(f"{type(exc).__name__}: {exc}")
        captured = buffer.getvalue().strip()
        if captured:
            telemetry_errors.append(captured)

    # Probes run one at a time, in process. The prose issued N parallel `Bash`
    # calls; this issues none, because `probe_work_list` is a function here.
    # Pre-warming them in parallel would probe stages the guards above refuse
    # BEFORE the probe, which is exactly the spend `decision.probe_requests`
    # exists to let an auditor check.
    def _probe_runner(*, dpo_index, fan_out_over):
        return work_list_probe.probe_work_list(fan_out_over)

    routing_telemetry.emit = _capturing_emit
    try:
        decision = evaluate_wave(
            plan, args.mode, args.opt_in == "true", args.mission_dir,
            probe_runner=_probe_runner,
            ledger_loader=workflow_staging.scan_ledger,
        )
    except workflow_staging.LedgerUnreadable as exc:
        print(f"ledger unreadable, stopping the section: {exc}", file=sys.stderr)
        return EXIT_MALFORMED
    # No `except Exception` here. It predated `_main`, whose handler now wraps
    # the whole of `_run_gate` and reaches the same `EXIT_MALFORMED`. Catching
    # here only suppressed `FAULT_TRAILER`, so a fault printed a traceback with
    # nothing saying what it meant. `LedgerUnreadable` stays because it is not
    # a fault: it is a diagnosed refusal with its own one-line reason.
    finally:
        routing_telemetry.emit = real_emit

    payload = {
        "short_circuit": decision.short_circuit,
        "offers": [project_offer(offer) for offer in decision.offers],
        "disqualified": [
            {"dpo_index": e.get("dpo_index"), "stage": e.get("stage"),
             "reason": e.get("reason")}
            for e in events if e.get("event") == "workflow_stage_disqualified"
        ],
        "probes_spent": len(decision.probe_requests),
    }
    if telemetry_errors:
        telemetry_errors = _dedupe_preserving_order(telemetry_errors)
        # Present only when something failed, so a healthy run's payload is
        # unchanged and an auditor can grep for the key rather than for a
        # value.
        payload["telemetry_errors"] = telemetry_errors
    print(json.dumps(payload))
    return EXIT_OFFERS if payload["offers"] else EXIT_NOTHING_TO_OFFER


if __name__ == "__main__":
    import caller_folder
    caller_folder.enter(2)
    sys.exit(_main(sys.argv[1:]))
