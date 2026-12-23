# Live tests of the sofa plugin (ADR-0001). Local, on demand. CI runs only the tiers slack, readiness and snapshot,
# with -m unbilled (ADR-0001 item 9). SOFA_ITEST=1 opens the money gate of each other tier (tests/integration/conftest.py).
SHELL := /bin/bash

TIER ?=

# A tier is the first part of a test name: rule2 (a live session that runs station Rule 2),
# readiness (readiness.py on fixture repositories, no paid session),
# start (live /sofa:start sessions with a claude stub, and the migration of a template 10 docs/adlc.md),
# slack (sofa-slack with the fake Slack API, no paid session),
# slacklive (live /sofa:setup sessions, step 5, with the fake Slack API),
# skillslive (live /sofa:setup sessions, step 2.5, the factory skills; needs the network),
# pendinglive (1 live /sofa:setup session with no named item: the list of the pending tasks, PLAN-STORY-1098),
# hitllive (live hitl sessions that post a card with sofa-chat post, with the fake Slack API),
# snapshot (sofa-state snapshot take and decision log on fixture stores with a scratch bare origin that gets no call, no paid session),
# worktree (7 live implementer sessions that check a worktree path by station Rule 3 before EnterWorktree, PLAN-STORY-700),
# logfault (real faults of macOS on the log of sofa-publish, PLAN-STORY-662; no paid session, but CI cannot run it: macOS only).
# branchupdate (up to 27 live merger, author and auto mode sessions of the update of a PR branch, PLAN-STORY-701; 12
# sessions with the deny rules of a forced push from dispatch.sh, PLAN-STORY-713; and 1 run of sofa-automode apply with
# no session).
# decisions (5 live merger sessions and 2 live reviewer sessions on the heading ## Autonomous decisions of a PR body,
# STORY-467; d4 has 2 turns of 1 session).
# onemerge (25 live merger sessions, 5 runs of 5 cases: 1 merge command for each head, no parallel fetch, the author
# and the branch in a BLOCKED for the author, STORY-501).
# mergerecover (33 live merger runs, 3 runs of 11 cases, in the permission mode auto: a merger that starts or wakes with an
# interrupted merge, PLAN-STORY-1301).
# storystart (10 live story stations, with their subagents, that dispatch.sh starts with a station brief, PLAN-STORY-1307; needs
# SOFA_ITEST_TRUSTED_FOLDER, and STORYSTART_BASE_TOKENS for the size check).
# reviewwalk (1 live interactive session in tmux that walks a feature and 2 stories with /sofa:review, PLAN-FEATURE-103).
# claimrenew (sofa-claim-renew with a real Plan store of a fixture; no paid session, but CI has no bd, dolt and uv for it).
# storywait (24 live orchestrator and story station sessions, 3 runs of 6 cases, with stubs of gh and claude and a real
# Plan store, and runs of the harness with no session, PLAN-STORY-1300).
# storyscope (30 cases of live story station, orchestrator, merger and specifier sessions, 3 runs of 10 cases: a spec change, a
# new wish, a code fault and a limit of a story, PLAN-STORY-1302).
# personrequest (6 live implementer sessions of 2 turns, 3 runs of 2 cases: a person types a request for the work of another
# role, PLAN-STORY-1345).
PYTEST := SOFA_ITEST=1 python3 -m pytest tests/integration -m integration -rs

.PHONY: itest
itest:
	@test -n "$(TIER)" || { echo "TIER is required: make itest TIER=rule2|readiness|start|slack|slacklive|skillslive|pendinglive|hitllive|snapshot|worktree|logfault|branchupdate|decisions|onemerge|chatrole|resume|liveness|jobdone|reviewwalk|mergerecover|claimrenew|storywait|storyscope|personrequest|storystart|all"; exit 2; }
ifeq ($(TIER),all)
	$(PYTEST)
else ifneq ($(filter $(TIER),rule2 readiness start slack slacklive skillslive pendinglive hitllive snapshot worktree logfault branchupdate decisions onemerge chatrole resume liveness jobdone reviewwalk mergerecover claimrenew storywait storyscope personrequest storystart),)
	$(PYTEST) -k "test_$(TIER)_"
else
	@echo "unknown TIER '$(TIER)': use rule2|readiness|start|slack|slacklive|skillslive|pendinglive|hitllive|snapshot|worktree|logfault|branchupdate|decisions|onemerge|chatrole|resume|liveness|jobdone|reviewwalk|mergerecover|claimrenew|storywait|storyscope|personrequest|storystart|all"; exit 2
endif
