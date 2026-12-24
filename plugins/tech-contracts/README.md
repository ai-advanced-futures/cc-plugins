# tech-contracts

Reviews, drafts, negotiates and audits technology contracts: SaaS, PaaS, licensed software, AI-first and consulting agreements. Each workflow checks the contract against GDPR, CCPA, the EU AI Act, NIST AI RMF, ISO 42001, SOC 2 and HIPAA.

This review is not legal advice. Ask a lawyer before you sign.

Needs `uv` ([install it](https://docs.astral.sh/uv/)). The agents run the plugin scripts with `uv run`. The `negotiate` skill also needs the `thinktank` plugin. Without it, the run goes on with no negotiate layer.

## Skills

| Skill | What it does |
|---|---|
| `/tech-contracts:review` | Assesses an existing contract. |
| `/tech-contracts:draft` | Drafts a new contract or improves a template. |
| `/tech-contracts:negotiate` | Prepares negotiation positions on disputed clauses, with `thinktank:debate`. |
| `/tech-contracts:audit` | Runs a compliance-only analysis. |
| `/tech-contracts:triage-nda` | Screens an NDA in about one minute. |
| `/tech-contracts:setup-playbook` | Sets up the negotiation playbook of your organization. |

## How a run works

The `orchestrator` agent runs each skill. It makes a session folder `.tech-contracts-tmp/<session id>/` in your project. Each worker agent writes its part there: `intake.md`, `gap-analysis.md`, `compliance-report.md`, `redline.md` and `redline.json`, `draft.md` or `nda-triage.md`. The run ends with `final-report.md` in that folder. The orchestrator then returns 3 lines: the path of the report, the risk rating (`RED`, `YELLOW`, `GREEN`, or `UNKNOWN` when the report gives none), and the line about legal advice.

The agents run the plugin's Python through one script, with no Python setup on your side. To run it yourself, type this command. `<plugin root>` is the absolute path of the plugin folder:

```
uv run --quiet --directory "<plugin root>" "<plugin root>/scripts/tc_cli.py" <subcommand>
```

Its subcommands are `validate`, `clause-library`, `jurisdictions`, `compliance`, `playbook`, `redline`, `parse-address`, `new-id` and `now`. Run it with `--help` for the options.

The plugin starts no outside service and has no MCP server. So a run gives no case-law citations, no memory of earlier deals and no `.docx` redline. The compliance agent can search the web, and the redline is in Markdown and JSON.

The org playbook lives in `.tech-contracts/` of your project. `/tech-contracts:setup-playbook` writes it.

## When mission-control dispatches it

`mission-control` maps one route of this plugin, `tech-contracts:review-agent`, to its `compliance-review` gate. The gate dispatch passes `mission_dir`, `dpo_id`, `dpo_artifacts_dir`, `artifacts_written` and `automated: true`. `review-agent` reviews the files that `artifacts_written` names, writes `{dpo_artifacts_dir}/gap-analysis.md` and returns its path. When an input is missing, it writes no file and returns one line, `Missing input: <field>`. The route writes no `plugin-result/1` file, so mission-control takes that return as the end of the run.

The plugin has no hooks.

## Permissions for a caller

A run that another session starts gets no permission from the tools lists of this plugin. In the default mode, Claude Code refuses each call that no rule of the session allows. The session must give these grants. `<plugin root>` is the absolute path of the install folder of this plugin, so a rule has 2 slashes, for example `Read(//srv/plugins/tech-contracts/**)`. The `Bash` rule names the one script that the agents run, in the form that they run it. The list does not cover the `find` and `mkdir` calls of the orchestrator, which clear and make its session folder under `.tech-contracts-tmp/`, so a headless caller must give its own rules for them or accept that those steps are refused. `caller-grants.json` holds the same list.

<!-- caller-grants:start -->
```
Bash(uv run --quiet --directory "<plugin root>" "<plugin root>/scripts/tc_cli.py*)
Edit(/.tech-contracts/**)
Edit(/.tech-contracts-tmp/**)
Read(/<plugin root>/**)
```
<!-- caller-grants:end -->

A session that starts a skill of this plugin with the Skill tool gives these rules. A slash command needs none. `caller-grants.json` holds the same list as `skill_routes`.

<!-- skill-routes:start -->
```
Skill(tech-contracts:audit)
Skill(tech-contracts:audit *)
Skill(tech-contracts:draft)
Skill(tech-contracts:draft *)
Skill(tech-contracts:negotiate)
Skill(tech-contracts:negotiate *)
Skill(tech-contracts:review)
Skill(tech-contracts:review *)
Skill(tech-contracts:setup-playbook)
Skill(tech-contracts:setup-playbook *)
Skill(tech-contracts:triage-nda)
Skill(tech-contracts:triage-nda *)
```
<!-- skill-routes:end -->

## Playbook delta in the output

When a playbook is loaded, Layer 2 of every review includes:

```
## Playbook Delta (Your Org's Standard Positions)

### saas-liability-cap: Liability Cap — ESCALATE
- Framework verdict: PRESENT
- Your standard: Mutual cap at 2× ARR
- Acceptable range: 1× ARR minimum, must be mutual
- Contract position: 1× ARR, seller-favorable (unilateral)
- Gap: Cap is unilateral — escalation required per playbook
- Routing: ESCALATE — senior counsel sign-off required
```

## Port

This plugin was ported from the private plugin repository, at version 2.2.0. The port left out the three MCP servers, the root `SKILL.md`, and the development plans. The [porting inventory](docs/porting-inventory.md) lists each file, and [ADR-004](docs/adr/ADR-004-port-to-cc-plugins.md) gives the reasons.
