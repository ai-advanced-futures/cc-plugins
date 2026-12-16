# A GraphQL refusal (station Rule 3c)

Station Rule 3c gives the rules that save the GraphQL budget in each call, and says that a passing probe is not a gate. This file gives the steps after GitHub refuses a call.

- A GraphQL refusal (`graphql_rate_limit`, or "API rate limit already exceeded", also with HTTP 200):
  1. When the refused call printed its headers (`gh api -i`), wait until its `X-Ratelimit-Reset` plus 30 seconds, then run the call 1 time.
  2. Else do not run a write again to read its headers, because a second write can do the action 2 times. Run a read-only probe, at most 5 times, 1 time each 10 seconds: `gh api -i graphql -f query='query{viewer{login}}'`. Take the `X-Ratelimit-Reset` of the first response that has `X-Ratelimit-Remaining: 0`. Wait until that time plus 30 seconds, then run the refused call 1 time.
  3. When no probe has `Remaining: 0`, run the refused call 1 time. On a new refusal, do step 2 1 more time.
  4. After the second refusal with no `Remaining: 0` in the probes, send `BLOCKED · team` with the headers of the last probe.
- A secondary limit has HTTP 403 or 429 and "secondary rate limit" in the message. Call a refusal a secondary limit only when it has both.
