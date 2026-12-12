# The env keys of a team session

A team session (a station) has 3 env keys that a session of a person does not have. Code outside sofa can read them to find a team session (STORY-423, STORY-309).

| Key | Set by | Read by | Reason |
|---|---|---|---|
| `SOFA_SESSION_NAME` | `scripts/dispatch.sh`: the `env` object of `--settings` of each station that it starts, with or without an App | `TEAM_KEYS` in `plugins/ux-hci-design/scripts/uxlib/writer.py`, `plugins/competitive-intelligence/scripts/cilib/writer.py`, `plugins/business-case/scripts/bclib/writer.py` and `plugins/jtbd-market-discovery/scripts/jtbdlib/writer.py` | It names the station. The mod of sofa reads it. |
| `SOFA_GITHUB_APP` | `scripts/sofa-github`, `cmd_settings`: the `env` of the settings of a station that acts as the team App | `TEAM_KEYS` in `plugins/ux-hci-design/scripts/uxlib/writer.py`, `plugins/competitive-intelligence/scripts/cilib/writer.py`, `plugins/business-case/scripts/bclib/writer.py` and `plugins/jtbd-market-discovery/scripts/jtbdlib/writer.py` | The station acts on GitHub as the team App. |
| `SOFA_STATE_DB` | `scripts/sofa-github`, `cmd_settings`, with `SOFA_GITHUB_APP` | `TEAM_KEYS` in `plugins/ux-hci-design/scripts/uxlib/writer.py`, `plugins/competitive-intelligence/scripts/cilib/writer.py`, `plugins/business-case/scripts/bclib/writer.py` and `plugins/jtbd-market-discovery/scripts/jtbdlib/writer.py` | It names the state store of the team. |

## The contract

- The 3 keys are a contract. A rename or a removal of a key is a change for each reader in the table, in the same PR.
- Each reader keeps its own copy of the key names (ADR-0026). A reader imports no file of sofa.
- `tests/test_team_session_env_keys.py` of the repository checks that each key of each reader is in this file and in the code that sets it.
- The keys mark a team session for a guard against an honest mistake. They prove nothing: a caller can remove them, and a resumed session does not keep the `env` of `--settings`.
