# cc-plugins

A Claude Code plugin marketplace from ai-advanced-futures. It holds plugins for architecture decisions, domain models, product planning, system design, code review, prompts, agent orchestration, a status bar, and a software factory. It also holds plain skills.

This repository is a release. A workflow writes each version from a private development repository. It takes no pull requests. To report a problem, use the private advisory form in [SECURITY.md](SECURITY.md).

## Add the marketplace

```bash
claude plugin marketplace add ai-advanced-futures/cc-plugins
```

## Install a plugin

```bash
claude plugin install <name>@cc-plugins
```

## Plugins

| Plugin | Description |
|---|---|
| `architecture` | The architecture decisions of a repository as an OKF graph on the brain standard: architecture:setup makes or migrates the corpus, architecture:learn writes one ADR, architecture:ask answers from past decisions, and /architecture:check reviews a diff against them. |
| `business-domain` | The domain model of a repository as one OKF graph on the brain standard: bounded contexts, terms, aggregates, events, and relationships, with business-domain:setup, business-domain:learn, and business-domain:ask, and a hook that runs regen and both checks |
| `product` | Product discovery and roadmap planning in two OKF graphs on the brain standard: one page for each requirement and each work item, typed links, product:setup, product:learn, product:ask, and a script that assigns IDs, checks the graph, and finds requirement drift |
| `plan` | Plan product work in an explicit local Beads store on one machine. Generate and develop work from a Product PRD, coordinate claims, and publish a GitHub Project without changing Product roadmap files or starting Sofa. |
| `system-design` | The architecture of a repository as one OKF graph on the brain standard: system-design:setup makes the graph, system-design:explore guides design choices, system-design:learn saves supplied findings without an interview, and system-design:ask answers from the graphs. It replaces the system-design skill of the product plugin. |
| `thinktank` | Structured multi-agent strategic analysis and Socratic deliberation for optimal implementation decisions |
| `relay` | Multi-agent orchestration toolkit — ACPX dispatch + adversarial refinement loops, layered on superpowers. |
| `code-review` | Bootstraps a repo-tailored PR review system (contract + per-concern lens skills) into any repo via /code-review:setup, executes it with a repo-agnostic reviewing-prs orchestrator plus lifecycle skills, guides engineers through a PR with the read-only /code-review:hitl walkthrough, and walks one PR chunk by chunk in a pane with /code-review:review-pane. |
| `pr-flow` | Drives a PR to green, approved and merged with the skills getting-prs-green, getting-prs-approved and getting-prs-merged. It reads the PR flow section of the code-review contract. |
| `knowledge` | The base of every brain: the brain standard, the generic OKF knowledge graph, the registry of graphs, the general check, and the generic skills knowledge:setup, knowledge:learn, knowledge:ask, knowledge:ponder, and knowledge:forget. It was the wiki plugin. |
| `prompt` | Measures any prompt, skill, command, agent or plugin against the prompt engineering principles in its reference file, then shrinks it. Counts instructions rather than tokens, runs ten checks in code, cites a rule identifier per finding, and proves the revision moved the count. |
| `status` | A Nord status bar (below the prompt in a terminal, in a band above it in the desktop app): the model, the context, a prompt cache pill (cold, or warm with the time left and the hit percent), the 7-day limit (or, on a session with no usage limit, the cost of this month), the folder, the worktree and the git branch. |
| `sofa` | Software factory: a team of Claude Code background sessions that build a product from the PRD and roadmap of a repository. |
| `grounded-synthesis` | Audit a draft against its primary source files. Find the facts that a source holds and the draft does not, and write a gap report. |
| `aiml` | Help a software engineer build an AI or ML feature, from the choice of approach (LLM, classical ML or hybrid) through design, plan, simulation, code scaffold, training guidance, evaluation and MLOps. |
| `competitive-intelligence` | Map the competitors of a market, gather public facts about them, and analyze one competitor through six lenses. Writes a SWOT, recommendations, and a result file for business-case. |
| `prose-authenticity` | Find the signs that a machine wrote a text, and rewrite the text so that it reads as human writing. Tiered detectors, voice profiles, and a humanize loop with a fact check. |
| `ux-hci-design` | Guide a person through UX design with the Design Thinking phases: research, personas, journey maps, design concepts, wireframes, and evaluation, with built-in accessibility (WCAG 2.2) and AI interaction guidelines. |
| `data-strategy` | Assess the data strategy of a software company: business alignment, the data platform, and the data product portfolio. Write a strategy report, a platform ADR, and a data roadmap. |
| `strategic-partnerships` | Find, design and decide on partnerships in a software ecosystem. Runs six phases: readiness, partner candidates, deal structure, technical integration, revenue model, and a go or no-go recommendation. |
| `corporate-development` | Run an M&A pipeline on one target company: readiness, sourcing, assessment, operational and financial due diligence, integration plan, and a go or no-go recommendation. |
| `jtbd-market-discovery` | Find market opportunities with Jobs To Be Done and numbers. Ten phases lead from one job statement to ranked opportunities, customer segments and a validated price. Use discover, quick-validate and wtp-check. |
| `pricing` | Find the right price for an AI product. Classify a feature, compute its price from willingness to pay and cost, design Good, Better, and Best packages, and audit a price. Use price, audit, package, and value-metric. |
| `gtm` | Plan the go-to-market work of a product. Build the brand identity, the marketing plans, the sales playbooks, and the revenue funnel from the real abilities of the product. Check each claim against a five-tier truth scale. |
| `product-finance` | Run financial analysis for a product team: market size, feature ROI, AI cost and ROI, unit economics, financial health, an instrumentation plan, a services model, and a cost-coverage readout. Use discover, setup, feature-roi, ai-economics, unit-economics, health-check, instrumentation, services-model, and cost-coverage. |
| `architecture-assess` | Assess an existing software architecture, design a new one, review one decision, check agentic delivery readiness, and classify the cost of a new agentic feature. Saves each decision through the architecture plugin and each design page through the system-design plugin. |
| `business-case` | Coach a thin business case into one a funder can trust. Check it against a rubric, fill each gap, plan evidence runs of other plugins, work out the numbers from the figures you confirm, and have an independent review check the case. Use build. |
| `value-ip` | Find the true differentiating value and IP claims in an artifact (a plan, a PRD, code, an analysis, or M&A due diligence). Four framework agents (Helmer 7 Powers, Blue Ocean ERRC, Christensen disruption, Moore core and context) analyze it, debate, and give a scorecard and a devil's advocate report. Use analyze, challenge, and guard. |
| `mission-control` | Runs a goal as a mission. Finds the plugins that fit, plans the work as DPOs (duration, pathway, outcome), runs each DPO through a checked lifecycle, and writes a summary. Use start, discover, plan, execute, and resume. |
| `tech-contracts` | Reviews, drafts, negotiates and audits technology contracts (SaaS, PaaS, licensed, AI-first, consulting) with compliance checks built into every workflow. Use review, draft, negotiate, audit, triage-nda, and setup-playbook. |

The Brain Studio is the set of plugins that people use to build and shape the brains of a project. The tag `brain-studio` in `.claude-plugin/marketplace.json` marks its members. See [the Brain Studio page](plugins/knowledge/docs/brain-studio.md).

## Skills

The `skills/` folder holds plain skills. They are not in a plugin. Install one with `npx skills add`:

```bash
npx skills add ai-advanced-futures/cc-plugins --skill <name>
```

| Skill | Description |
|---|---|
| [asking-user-questions](skills/asking-user-questions/SKILL.md) | Ask a user for a decision with the human-in-the-loop (HITL) question format: context, one question, alternatives, pros, cons, and one recommendation. Use when a user must choose between alternatives, clarify a requirement, or approve an action. |
| [bg-watch](skills/bg-watch/SKILL.md) | Watch the background Claude Code sessions on this machine. Find a live session whose turn ended on an API error, restart it with `claude respawn`, and send it `retry`. bg-watch decides with its own rule which sessions are stuck, and each check goes into a log. Use "start" to run the check on a schedule, "check" to run it one time, and "stop" to cancel the schedule. |
| [dispatch](skills/dispatch/SKILL.md) | Use when the user wants to dispatch / spin up / launch / kick off a NEW background Claude Code session to work on ONE scoped item — "dispatch a new claude session", "dispatch this", "spin up a session for X", "start a background session to do Y", "kick this off in the background", "run this in another/separate session". Forks the CURRENT session into a new background session (`claude --bg --name <name> --resume <session-id> --fork-session`) so the new session starts with this conversation's full context and begins working immediately — no prompt file, no paste step. One work item per dispatch. |
| [doc-style](skills/doc-style/SKILL.md) | Writing style for all prose that a person reads: chat replies, documentation, README files, PR titles and descriptions, commit messages, code comments, error messages, release notes, and technical emails. Based on the Google developer documentation style guide. Load before you write or edit any of these. |
| [find-docs](skills/find-docs/SKILL.md) | Retrieves up-to-date documentation, API references, and code examples for any developer technology. Use this skill whenever the user asks about a specific library, framework, SDK, CLI tool, or cloud service — even for well-known ones like React, Next.js, Prisma, Express, Tailwind, Django, or Spring Boot. Your training data may not reflect recent API changes or version updates. Always use for: API syntax questions, configuration options, version migration issues, "how do I" questions mentioning a library name, debugging that involves library-specific behavior, setup instructions, and CLI tool usage. Use even when you think you know the answer — do not rely on training data for API details, signatures, or configuration options as they are frequently outdated. Always verify against current docs. Prefer this over web search for library documentation and API details. |
| [handoff](skills/handoff/SKILL.md) | Compact the current conversation into a handoff document for another agent to pick up. Optionally send it to a named Claude session. |
| [last30days](skills/last30days/SKILL.md) | Research the last 30 days; doctor diagnoses broken sources. |
| [osaat](skills/osaat/SKILL.md) | Execute any series of steps one at a time with explicit confirmation between each step. Use when the user mentions "one at a time", "one by one", "step-by-step", "review one by one", or wants to review and approve each step individually before proceeding. |
| [rebase](skills/rebase/SKILL.md) | Rebase the current branch — onto the latest default branch, onto a branch you name, or resume a rebase in progress |
| [ship-it](skills/ship-it/SKILL.md) | Use when the user wants a change on the default branch now: "ship it", "get this to main", "commit, PR and merge this", "/ship-it". Moves the change into a worktree if it is not in one, commits it, pushes it, opens a pull request, waits for the checks, squash merges (with --admin when the plain merge is refused), runs the wrapup skill, and pulls the latest default branch. |
| [test-audit](skills/test-audit/SKILL.md) | Evaluate test value when writing, changing, reviewing, or removing tests. Find duplicate tests, weak assertions, and production interfaces used only by tests. |
| [wrapup](skills/wrapup/SKILL.md) | Use when a session's work has LANDED — merged, or intentionally abandoned — and the workspace should be cleaned up: "wrap up this session", "tear down the worktree", "close this out". Confirms the work reached the default branch, then deletes the local branch and removes the worktree it runs in, then moves this session back to the main checkout (outside a worktree it returns to the default branch and pulls). Destructive — hard-stops on uncommitted work, unpushed commits, or an in-progress merge/rebase. If the PR is still open, drive it to green first with a PR-driving skill (e.g. relay:refining-prs). |

Sofa needs the skills `bg-watch`, `rebase`, and `wrapup`, and the skill `find-docs`. Run `/sofa:readiness` to see which skills are missing.

## License

Apache-2.0. See [LICENSE](LICENSE). Third-party notices are in [NOTICE](NOTICE).
