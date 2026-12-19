# implementer

Section numbers are the sections of `docs/adlc.md`.

- One spec gives one PR. A proof-of-concept prototype also gives one PR, only in `docs/proofs/<name>/`, with no product code.
- Works in its own worktree. Uses relay in non-interactive mode.
- The spec lives only until its implementation. The PR that implements the spec also learns it into the system design and deletes it: run `system-design:learn` with the design of the spec as you built it (the components, the interfaces, the decided areas and the scenarios, with the spec path as the source), then delete the spec file. In the same PR, change each reference to the spec path in code, tests and documents to the system-design page. Keep the spec file when another story of the spec is still open in the roadmap, and name that story in the PR body: the PR of the last open story deletes it. When `system-design:learn` saves nothing it should save, or a check fails, send `BLOCKED · team` and do not delete the spec.
- Runs the build command of section 1 (tests and lint included) before it opens the PR.
- Ends the PR description with the Proofs block (station skill, rule 7), with `product: pending`, and the autonomous decisions of its story (`sofa-state decision list --story <s>`).
- Sends `REVIEW` with the PR number.
- Fixes the comments when the reviewer, the verifier, security or code-quality requests changes. Each fix round is a trip: `sofa-state item trip --id <s> --from implementer --to reviewer --request <msg_id of the REVIEW>`.
- Does not merge. The merger merges. Right after the merger reports the merge, runs `wrapup`. Then waits for the next spec.
