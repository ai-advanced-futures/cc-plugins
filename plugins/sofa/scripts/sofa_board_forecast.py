"""The forecast of the sofa Board: a queue model, not a promise (slice C of the spec
`docs/superpowers/specs/2026-12-02-sofa-board-is-a-product-dashboard-with-its-own-server-and-live-artifact-design.md`).

It is the model of `forecast.py` of the Close Conductor status board, with each constant of that product read from
the `forecast` object of `.claude/sofa-board.json` (the caller passes it as `rules`). The standard library only.

Model, in plain words:
  * W implementers work in parallel. Each takes the next story that may start, and holds it for a time drawn from
    the hours that real stories took from claim to last merged PR.
  * A story may start when: its spec is merged, each story that blocks it is finished, its feature is not blocked,
    and (for a gated milestone) the gate is open.
  * A feature gets its spec at a pace drawn from the days on which specs really merged. The stories of that feature
    may start 3 hours after the spec merges.
  * Order of work: the stories on the road to the focus story, then milestone order.
  * Work already in review or merged finishes within 1 to 6 hours.
Scenarios: pace = how many implementers work at the same time; weight = how much longer a story outside the first
milestone takes; gate = "now" (a gated milestone cannot start) or "access" (it opens after `gate_opens_after_h` hours, 72 by default).
"""
from __future__ import annotations

import bisect
import random
import re
import statistics
from collections import defaultdict

HORIZON_H = 14 * 24
SIMS = 300
SEED = 20261123
GATE_OPEN_H = 72
SPEC_TO_READY_H = 3
DONE = ("done", "released")
INF = float("inf")


def weight_key(w):
    return "%g" % w


def id_key(story_id):
    """Order by the number at the end of an id, then by the id (an imported id has no number)."""
    m = re.search(r"(\d+)$", story_id)
    return (int(m.group(1)) if m else 0, story_id)


def road_to(stories_by_id, focus):
    """The focus story and each story that blocks it, directly or not."""
    road = set()

    def walk(x):
        if x in road or x not in stories_by_id:
            return
        road.add(x)
        for b in stories_by_id[x]["blockedBy"]:
            walk(b)
    if focus:
        walk(focus)
    return road


def simulate(stories, features, miles, durations, spec_rates, now, rules, outside_extra=None):
    """The scenarios of the forecast. RULES is the `forecast` object of the file, with its defaults filled in."""
    implementers = tuple(rules["implementers"])
    weights = tuple(float(w) for w in rules["weights"])
    gated = dict(rules["gated_milestones"])
    after = dict(rules["after_milestone"])
    outside = dict(rules["outside"], **(outside_extra or {}))
    gate_open_h = rules.get("gate_opens_after_h", GATE_OPEN_H)
    base = rules.get("base_milestone")
    S = {s["id"]: s for s in stories}
    F = {f["id"]: f for f in features}
    road = road_to(S, rules.get("focus_story"))
    order = sorted([s for s in stories if s["col"] not in DONE],
                   key=lambda s: (0 if s["id"] in road else 1, s["milestone"] or "ZZ", id_key(s["id"])))
    unspecced = sorted([f for f in features if not f["specDir"] and any(S[x]["col"] not in DONE for x in f["stories"])],
                       key=lambda f: (f["milestone"] or "ZZ", f["id"]))
    n_done0 = sum(1 for s in stories if s["col"] in DONE)
    ms_stories = defaultdict(list)
    for s in stories:
        ms_stories[s["milestone"]].append(s["id"])
    in_review = [s["id"] for s in stories if s["col"] in ("review", "merged")]
    holding = [s["id"] for s in stories if s["col"] == "implementing"]
    out = {}
    for W in implementers:
        for weight in weights:
            for gate in ("now", "access"):
                rng = random.Random(SEED)
                agg_done, agg_started = defaultdict(int), defaultdict(int)
                fin_days = defaultdict(list)
                feat_all, feat_frac = defaultdict(int), defaultdict(float)
                mil_all, mil_frac = defaultdict(int), defaultdict(float)
                cum_by_day = [[] for _ in range(15)]
                for _ in range(SIMS):
                    finish, start = {}, {}
                    for s in stories:
                        if s["col"] in DONE:
                            finish[s["id"]] = -1.0
                            start[s["id"]] = -1.0
                    for x in in_review:
                        start[x] = 0.0
                        finish[x] = rng.uniform(1, 6)
                    # a story with no feature has its spec only when it says so
                    avail = {s["id"]: (0.0 if (s["hasSpec"] or F.get(s["feature"], {}).get("specDir")) else None) for s in order}
                    queue = list(unspecced)
                    for day in range(14):
                        for _k in range(rng.choice(spec_rates)):
                            if queue:
                                f = queue.pop(0)
                                t = day * 24 + rng.uniform(0, 24) + SPEC_TO_READY_H
                                for x in f["stories"]:
                                    if x in avail:
                                        avail[x] = t
                    slots = [0.0] * W
                    # only the stories that can start in this run (PLAN-STORY-942)
                    pending = [s for s in order if s["id"] not in start and s["id"] not in outside
                               and avail.get(s["id"]) is not None
                               and not (gate == "now" and s["milestone"] in gated)]
                    for x in holding:  # a story that an implementer holds now
                        if x in start:
                            continue
                        i = min(range(W), key=lambda j: slots[j])
                        d = rng.choice(durations) * 0.5
                        start[x], finish[x] = 0.0, d
                        slots[i] = d
                        pending = [s for s in pending if s["id"] != x]
                    guard = 0
                    while pending and min(slots) < HORIZON_H and guard < 20000:
                        guard += 1
                        i = min(range(W), key=lambda j: slots[j])
                        t = slots[i]
                        pick = None
                        nxt = INF  # the earliest time at which a failed check can pass
                        for s in pending:
                            x = s["id"]
                            a = avail.get(x)
                            if a is None or x in outside:
                                continue
                            if a > t:
                                nxt = min(nxt, a)
                                continue
                            if s["milestone"] in gated and (gate == "now" or t < gate_open_h):
                                if gate != "now":
                                    nxt = min(nxt, gate_open_h)
                                continue
                            blocked = False
                            for b in s["blockedBy"]:
                                if b in S and (b not in finish or finish[b] > t):
                                    blocked = True
                                    if b in finish:
                                        nxt = min(nxt, finish[b])
                            pre = after.get(s["milestone"])
                            if pre:
                                for y in ms_stories[pre]:
                                    if y not in finish or finish[y] > t:
                                        blocked = True
                                        if y in finish:
                                            nxt = min(nxt, finish[y])
                            for b in F.get(s["feature"], {}).get("blockedBy", []):
                                if b in S and (b not in finish or finish[b] > t):
                                    blocked = True
                                    if b in finish:
                                        nxt = min(nxt, finish[b])
                            if blocked:
                                continue
                            pick = s
                            break
                        if pick is None:
                            slots[i] = t + 1.0
                            # each step is a pass of the old loop with no pick and no random call
                            while (guard < 20000 and slots[i] < nxt and min(slots) < HORIZON_H
                                   and slots.index(min(slots)) == i):
                                slots[i] += 1.0
                                guard += 1
                            continue
                        d = rng.choice(durations) * (weight if pick["milestone"] != base else 1.0)
                        start[pick["id"]], finish[pick["id"]] = t, t + d
                        slots[i] = t + d
                        pending.remove(pick)
                    values = sorted(finish.values())
                    for day in range(15):
                        cum_by_day[day].append(bisect.bisect_right(values, day * 24))
                    for s in stories:
                        x = s["id"]
                        if s["col"] in DONE:
                            continue
                        if x in finish and finish[x] <= HORIZON_H:
                            agg_done[x] += 1
                            fin_days[x].append(finish[x] / 24)
                        if x in start and start[x] <= HORIZON_H:
                            agg_started[x] += 1
                    for f in features:
                        if f["stories"]:
                            fr = sum(1 for x in f["stories"] if x in finish and finish[x] <= HORIZON_H) / len(f["stories"])
                            feat_frac[f["id"]] += fr
                            feat_all[f["id"]] += 1 if fr == 1 else 0
                    for m in miles:
                        ss = ms_stories.get(m["id"], [])
                        if ss:
                            fr = sum(1 for x in ss if x in finish and finish[x] <= HORIZON_H) / len(ss)
                            mil_frac[m["id"]] += fr
                            mil_all[m["id"]] += 1 if fr == 1 else 0
                pct = lambda a, q: sorted(a)[min(len(a) - 1, int(q * len(a)))]
                band = [[pct(cum_by_day[d], .15), pct(cum_by_day[d], .5), pct(cum_by_day[d], .85)] for d in range(15)]
                out["%d|%s|%s" % (W, weight_key(weight), gate)] = {
                    "band": band,  # per day 0..14: P15, P50, P85 of stories done
                    # story: [chance done, chance started, median day done]
                    "stories": {x: [round(agg_done.get(x, 0) / SIMS, 2), round(agg_started.get(x, 0) / SIMS, 2),
                                    round(statistics.median(fin_days[x]), 1) if fin_days.get(x) else None]
                                for x in S if S[x]["col"] not in DONE},
                    # feature and milestone: [chance all done, average share done]
                    "features": {f["id"]: [round(feat_all[f["id"]] / SIMS, 2), round(feat_frac[f["id"]] / SIMS, 2)]
                                 for f in features if f["stories"]},
                    "milestones": {m["id"]: [round(mil_all[m["id"]] / SIMS, 2), round(mil_frac[m["id"]] / SIMS, 2)]
                                   for m in miles if ms_stories.get(m["id"])},
                }
    totals = {k: v["band"][-1] for k, v in out.items()}
    return {"enabled": True, "horizonDays": 14, "sims": SIMS, "seed": SEED, "startedAt": now.isoformat(),
            "implementers": list(implementers), "weights": list(rules["weights"]),
            "gatedMilestones": gated, "gateOpensAfterHours": gate_open_h,
            "afterMilestone": after, "outside": outside,
            "scenarios": out, "totals": totals,
            "inputs": {"durationsHours": [round(d, 1) for d in durations], "specsPerDay": spec_rates,
                       "doneAtStart": n_done0}}
