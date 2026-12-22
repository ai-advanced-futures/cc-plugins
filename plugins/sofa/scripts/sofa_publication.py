# NOTES (moved from reference.md; a new note goes as a comment at its test case or function, not here)
# `sofa_publication.py`: optional Plan-to-GitHub publication controls.
# `sofa-plan publication status|preview|enable|disable` reads or saves local approval in the ignored `.sofa/github-publication.json` file.
# Enable needs `--fingerprint` from the setup preview.
# `guarded_run(plan, args, *, limit=None)` supplies the factory App environment for GitHub commands.
# Before each apply, it holds the local publication lock and checks enablement and the approved target.
# Both `sofa-plan` and `sofa-publish` use it.
# It preserves `(code, out, err)`, Plan error text, partial results, and `PlanTimeout`, so the part loop keeps its outcome and retry rules.
# Only a complete verified result advances `last_verified`.
# Local Plan work remains available when publication is disabled or fails.
# `../references/publication.md` gives setup and recovery steps.
# Tests: `../tests/test_publication.py`.
# END NOTES
"""Optional factory publication. Approval is local; Plan owns targets and bindings."""
import argparse
from contextlib import closing, contextmanager
from datetime import datetime, timezone
import fcntl
import hashlib
import json
import os
from pathlib import Path
import sqlite3
import stat
import tempfile

from sofa_plan import PlanFailure, run, validation_environment
from sofa_store import open_read


SCRIPTS = Path(__file__).resolve().parent
STATE_FILE = "github-publication.json"
TARGET_KEYS = ("repo", "owner", "number", "writer", "type_mode", "node_id")
# `sofa_publication.py`, Jira (PLAN-FEATURE-99, spec section 7): `sofa-plan publication --provider jira <word>` keeps
# the approval, the location of the credential file and the trial in the ignored `.sofa/jira-publication.json` (mode
# 600, written in 1 step, lock `.sofa/jira-publication.lock`). `publication` with no `--provider` is GitHub and does
# not change. The words: `status` (`disabled`, `blocked` with `reason`, `trial`, `ready`, `verified`; it reads only
# local files and makes no Plan call; a `partial`, `held` or `failed` attempt keeps `ready`), `configure --credentials
# PATH` (an `lstat` check of sofa: a regular file of this user with mode 600 outside the repository; then `jira
# credentials` of Plan; it saves the location and `credentials_site`; sofa never opens the file), `discover --site URL
# --project KEY` and `check` (to Plan), `preview` (`jira check`, then `jira preview`; a `stop` row is an error; it
# gives `target`, `counts`, `warnings`, `approval_fingerprint` and `preview`), `trial propose` (`jira candidates`),
# `trial publish parent|child [--item ID] [--actor A]` (`jira preview` for the facts; when the mapping makes a
# milestone a release, `show` of the item and of its milestone, and `jira apply --item <milestone>` for a release with
# no `version_id`; then `jira apply --item`; the default actor is `agent:sofa-setup`; it gives `stage`, `item`, `key`,
# `url`, `outcome`, `facts`, `release` and `checklist`), `trial confirm parent|child`, `trial problem` (stage `start`,
# `problem: true`, the keys stay, `enabled` false), `enable --fingerprint HASH` (a new check, preview and `jira
# candidates`; refused until the parent is confirmed, and the child when Plan proposes one; with `parent: null` no
# trial is necessary) and `disable` (no Plan profile necessary; the trial goes back to `start`). The trial stages are
# `start`, `parent-published`, `parent-confirmed`, `child-published` and `child-confirmed`. The target is the
# workspace ID, the site, the project and the SHA-256 of `.claude/plan-jira.json`. A trial or an approval of another
# hash does not count: `status` gives `blocked` for an enabled publication, and the trial is at `start`. A credential
# file for another site than the mapping file gives `blocked`. Each Plan call gets the location in
# `PLAN_JIRA_CREDENTIALS`. An error shows only the `error` text of a Plan JSON reply, and the location is removed from
# each Plan text. `jira_guarded_run` is the guard of `sofa-plan jira <leaf>` and of the Jira round: it refuses
# `--mapping` and `--credentials`; `apply --item` (with no `--fingerprint`) needs an approved target or a trial in
# progress, and during a trial it takes only the parent and the child of the trial and the release of each; each other
# `apply` needs `enabled` and the approved target, and writes `last_attempt` (`verified` for `published: true`, `held`
# for `complete: true` with `published: false`, `partial`, `failed`) and, only for `verified`, `last_verified`.
# `../references/jira-publication.md` gives the journey. Tests: `../tests/test_jira_publication.py`.
PROVIDERS = ("github", "jira")


def now():
    return datetime.now(timezone.utc).isoformat()


def state_path(root):
    return root / ".sofa" / STATE_FILE


def read_state(root):
    path = state_path(root)
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return {"schema_version": 1, "enabled": False}
    except (OSError, ValueError):
        raise PlanFailure("cannot read publication approval; run /sofa:setup") from None
    if (not isinstance(data, dict) or data.get("schema_version") != 1
            or type(data.get("enabled")) is not bool
            or (data["enabled"] and not isinstance(data.get("target"), dict))
            or not isinstance(data.get("last_attempt", {}), dict)
            or data.get("last_attempt", {}).get("status", "ready") not in {"ready", "verified", "partial", "failed"}):
        raise PlanFailure("invalid publication approval; run /sofa:setup")
    return data


def write_state(root, data):
    write_private_json(state_path(root), data)


def write_private_json(path, data):
    """Replace the file in 1 step. `mkstemp` makes the file with mode 600."""
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    fd, name = tempfile.mkstemp(dir=path.parent, prefix="publication-")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as stream:
            json.dump(data, stream, sort_keys=True)
            stream.write("\n")
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(name, path)
    finally:
        if os.path.exists(name):
            os.unlink(name)


@contextmanager
def publication_lock(root, name="github-publication.lock"):
    """Serialize enable, disable, and apply on this machine, without waiting. Each provider has its own lock file."""
    folder = root / ".sofa"
    folder.mkdir(mode=0o700, parents=True, exist_ok=True)
    fd = os.open(folder / name, os.O_CREAT | os.O_RDWR, 0o600)
    try:
        try:
            fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            raise PlanFailure("publication is busy; try again after the current operation") from None
        yield
    finally:
        os.close(fd)


def app_identity(root):
    """Read only public App identifiers, never the private-key location."""
    path = root / ".sofa/state.db"
    not_configured = "factory GitHub App is not configured; run /sofa:setup"
    if not path.exists():
        raise PlanFailure(not_configured)
    try:
        with closing(open_read(path)) as db:
            rows = dict(db.execute("SELECT key, value FROM kv WHERE key IN (?, ?, ?)",
                                  tuple("machine.github-app." + key for key in ("app-id", "installation-id", "slug"))))
    except sqlite3.Error as e:
        raise PlanFailure(not_configured if "no such table" in str(e)
                          else f"the state store cannot be read: {e}") from None
    identity = {key: rows.get("machine.github-app." + key) for key in ("app-id", "installation-id", "slug")}
    if any(not isinstance(value, str) or not value for value in identity.values()):
        raise PlanFailure("factory GitHub App is incomplete; run /sofa:setup")
    return identity


def app_environment(root):
    helper = [str(SCRIPTS / "sofa-github"), "--db", str(root / ".sofa/state.db")]
    code, out, _ = run([*helper, "check"], cwd=root)
    if code:
        raise PlanFailure("factory GitHub App access check failed; no personal-login fallback")
    permissions = next((line.removeprefix("permissions: ") for line in out.splitlines()
                        if line.startswith("permissions: ")), "").split()
    if not {"issues=write", "organization_projects=write"}.issubset(permissions):
        raise PlanFailure("factory App needs Issues and Organization projects read and write permissions")
    code, out, _ = run([*helper, "settings"], cwd=root)
    try:
        settings = json.loads(out) if code == 0 else None
        if "env" not in settings:
            raise ValueError
        environment = validation_environment(root, settings)
    except (ValueError, KeyError, TypeError, PlanFailure):
        raise PlanFailure("factory GitHub App settings failed; no personal-login fallback") from None
    # Only the shim can supply credentials to Plan's gh child.
    for key in ("GH_TOKEN", "GITHUB_TOKEN", "GH_ENTERPRISE_TOKEN", "GITHUB_ENTERPRISE_TOKEN", "GH_HOST"):
        environment.pop(key, None)
    return environment


def plan_json(plan, arguments, environment=None):
    code, out, _ = run([*plan.command, *arguments, "--json"], cwd=plan.root, env=environment)
    try:
        result = json.loads(out)
    except (ValueError, TypeError):
        raise PlanFailure("Plan publication command failed or did not return JSON; inspect before retry") from None
    if code:
        raise PlanFailure("Plan publication check failed; inspect the selected workspace and GitHub access")
    return code, result


def target(plan):
    description = plan.describe(error_details=True)
    records = plan.read("list", "--type", "Project", error_details=True)
    if not isinstance(records, list):
        raise PlanFailure("Plan did not return work records")
    projects = [r for r in records if isinstance(r, dict) and r.get("fields", {}).get("type") == "Project"]
    if len(projects) != 1:
        raise PlanFailure("publication requires exactly one Plan Project")
    config = projects[0]["fields"].get("github")
    if not isinstance(config, dict) or any(config.get(key) in (None, "") for key in TARGET_KEYS):
        raise PlanFailure("configure the existing GitHub Project through Plan before enabling publication")
    identity = app_identity(plan.root)
    if config["writer"] != identity["slug"] + "[bot]":
        raise PlanFailure("Plan writer differs from the factory App; publication is blocked")
    if not description.get("workspace_id"):
        raise PlanFailure("Plan did not return a workspace identity")
    return {"workspace_id": description["workspace_id"], "project": projects[0]["id"],
            "github": {key: config[key] for key in TARGET_KEYS}, "app": identity}


def status(plan):
    saved = read_state(plan.root)
    result = {"enabled": saved["enabled"], "status": "disabled", "last_verified": saved.get("last_verified")}
    if saved["enabled"]:
        try:
            if target(plan) != saved["target"]:
                raise PlanFailure("publication target changed; run /sofa:setup before writing")
            result["status"] = saved.get("last_attempt", {}).get("status", "ready")
        except PlanFailure as exc:
            result.update(status="blocked", reason=str(exc))
    return result


def checked_preview(plan):
    environment = app_environment(plan.root)
    before = target(plan)
    _, preview = plan_json(plan, ["github", "preview"], environment)
    if (not isinstance(preview, dict) or preview.get("mode") != "preview"
            or not isinstance(preview.get("fingerprint"), str)
            or not isinstance(preview.get("items"), list) or preview.get("writer") != before["github"]["writer"]):
        raise PlanFailure("Plan returned an unsupported publication preview")
    if target(plan) != before:
        raise PlanFailure("publication target changed during preview; preview again")
    approval = hashlib.sha256(json.dumps({"target": before, "preview": preview["fingerprint"]},
                                        sort_keys=True).encode()).hexdigest()
    return {"target": before, "approval_fingerprint": approval, "preview": preview}


def disable(root):
    """Stop future writes even when the Plan profile or App is unavailable."""
    with publication_lock(root):
        saved = read_state(root)
        saved["enabled"] = False
        write_state(root, saved)
    return {"enabled": False, "status": "disabled"}


def provider_of(arguments):
    """Give (provider, the other arguments). `--provider` is the first option of `publication`; the default is github."""
    if arguments and arguments[0].split("=", 1)[0] == "--provider":
        if "=" in arguments[0]:
            name, rest = arguments[0].split("=", 1)[1], list(arguments[1:])
        else:
            name, rest = (arguments[1] if len(arguments) > 1 else ""), list(arguments[2:])
        if name not in PROVIDERS:
            raise PlanFailure("--provider is github or jira")
        return name, rest
    return "github", list(arguments)


def configure_publication(plan, arguments):
    provider, arguments = provider_of(arguments)
    if provider == "jira":
        return configure_jira(plan, arguments)
    parser = argparse.ArgumentParser(prog="sofa-plan publication", allow_abbrev=False)
    commands = parser.add_subparsers(dest="action", required=True)
    for name in ("status", "preview", "disable"):
        commands.add_parser(name, allow_abbrev=False)
    enable = commands.add_parser("enable", allow_abbrev=False)
    enable.add_argument("--fingerprint", required=True, help="approval fingerprint of the checked preview")
    args = parser.parse_args(arguments)
    if args.action == "status":
        return status(plan)
    if args.action == "preview":
        return checked_preview(plan)
    if args.action == "disable":
        return disable(plan.root)
    with publication_lock(plan.root):
        previous = read_state(plan.root)
        checked = checked_preview(plan)
        if args.fingerprint != checked["approval_fingerprint"]:
            raise PlanFailure("setup preview changed; obtain approval of a new preview")
        # A new approval is ready, not evidence that a publication succeeded.
        saved = {"schema_version": 1, "enabled": True, "target": checked["target"],
                 "approved_at": now(), "approval_fingerprint": args.fingerprint,
                 "last_attempt": {"status": "ready", "at": now()}}
        if previous.get("target") == checked["target"] and previous.get("last_verified"):
            saved["last_verified"] = previous["last_verified"]
        write_state(plan.root, saved)
    return {"enabled": True, "status": "ready"}


def command_words(arguments):
    """Find Plan command words, including its accepted global option prefixes."""
    words = []
    i = 0
    while i < len(arguments) and len(words) < 2:
        arg = arguments[i]
        if words == ["publication"] and arg.split("=", 1)[0] == "--provider":
            # `publication --provider NAME <word>`: the option of this script, not a Plan option.
            if "=" not in arg:
                i += 1
        elif arg.startswith("--"):
            flag = arg.split("=", 1)[0]
            matches = [name for name in ("--actor", "--bd", "--json", "--help", "--version") if name.startswith(flag)]
            if len(matches) != 1:
                raise PlanFailure("use complete Plan global option names before the command")
            if matches[0] in {"--actor", "--bd"} and "=" not in arg:
                i += 1
        elif arg == "-h":
            return words
        else:
            words.append(arg)
            if words[0] not in {"github", "jira", "publication"}:
                return words
        i += 1
    return words


def guarded_run(plan, arguments, *, limit=None, runner=None):
    """Run GitHub commands with factory controls; retain Plan's reply and timeout type."""
    runner = runner or run
    words = command_words(arguments)
    args = [*arguments] if "--json" in arguments else [*arguments, "--json"]

    def execute():
        environment = app_environment(plan.root)
        return runner([*plan.command, *args], cwd=plan.root, env=environment, limit=limit)

    if words != ["github", "apply"]:
        return execute()
    with publication_lock(plan.root):
        saved = read_state(plan.root)
        if not saved["enabled"]:
            raise PlanFailure("publication is disabled; enable it through /sofa:setup")
        try:
            if target(plan) != saved["target"]:
                raise PlanFailure("publication target changed; run /sofa:setup before writing")
            code, out, err = execute()
            try:
                result = json.loads(out)
            except (ValueError, TypeError):
                result = None
            if "--item" in args:
                # PLAN-STORY-988: an item apply gives an outcome word, not published and complete. It never moves
                # last_verified, because it does not verify the full publication.
                done = isinstance(result, dict) and code == 0 and result.get("outcome") in ("published", "same")
                saved["last_attempt"] = {"status": "partial" if isinstance(result, dict) and code in (0, 1) and not done
                                         else "verified" if done else "failed", "at": now()}
                write_state(plan.root, saved)
                return code, out, err
            valid = (isinstance(result, dict) and type(result.get("published")) is bool
                     and type(result.get("complete")) is bool)
            verified = valid and code == 0 and result["published"] and result["complete"]
            partial = valid and not verified and code in (0, 1)
            saved["last_attempt"] = {"status": "verified" if verified else "partial" if partial else "failed", "at": now()}
            if verified:
                saved["last_verified"] = {"at": now(), "fingerprint": result.get("fingerprint")}
            write_state(plan.root, saved)
            # The batch publisher classifies raw errors and retry details. Do not replace them.
            return code, out, err
        except PlanFailure:
            saved["last_attempt"] = {"status": "failed", "at": now()}
            write_state(plan.root, saved)
            raise


def github_command(plan, arguments, leaf):
    """Run the guarded command through the public Plan wrapper."""
    import sys

    code, out, err = guarded_run(plan, arguments)
    if leaf == "apply" and code == 0:
        try:
            result = json.loads(out)
        except (ValueError, TypeError):
            result = None
        if not isinstance(result, dict) or type(result.get("published")) is not bool or type(result.get("complete")) is not bool:
            raise PlanFailure("Plan returned an unsupported publication result; inspect before retry")
    sys.stdout.write(out or "")
    sys.stderr.write(err or "")
    return code if code >= 0 else 128 - code


# ---- Jira (PLAN-FEATURE-99, spec section 7) ----
# Sofa keeps the approval, the location of the credential file and the trial. Plan owns the mapping file, each Jira
# call and each binding. Sofa never opens the credential file: it reads only its lstat, and gives Plan the location.

JIRA_STATE_FILE = "jira-publication.json"
JIRA_LOCK_FILE = "jira-publication.lock"
JIRA_MAPPING = ".claude/plan-jira.json"
JIRA_CREDENTIALS_ENV = "PLAN_JIRA_CREDENTIALS"
JIRA_SETUP = "run /sofa:setup"
JIRA_SETUP_ACTOR = "agent:sofa-setup"
JIRA_TARGET_KEYS = ("site", "project", "mapping_hash")
# The Plan commands that read the mapping file: each gets `--mapping-hash`. `credentials` and `discover` read no file.
JIRA_MAPPING_LEAVES = ("check", "preview", "candidates", "apply", "find")
# The text of Plan when the mapping file has another hash than the hash of `--mapping-hash`.
JIRA_MAPPING_CHANGED = "the mapping file changed after the approval; preview and approve again"
TRIAL_STAGES = ("start", "parent-published", "parent-confirmed", "child-published", "child-confirmed")
PARENT_CONFIRMED = ("parent-confirmed", "child-published", "child-confirmed")
# The 2 items of a trial. A publish closes the slot of its item (`closed: true`): `trial publish --item` then takes
# only that item. `trial problem`, `disable` and a change of the mapping file open both slots again (`open_slots`).
TRIAL_SLOTS = ("parent", "child")
TRIAL_BASIS = ("mapping_hash", "site", "project", "credentials", "credentials_file")
# The number of different items that the trials of 1 site and project publish for each slot. `trial problem` opens the
# slots, so without this number each `trial problem` and `trial publish --item` pair makes 1 more issue while the
# publication is off. The count is `trial_items` of the state file, 1 entry for each pair of site and project. It is
# not in the trial: `disable` and a change of the mapping file keep it. Only an `enable` that passes starts it again.
TRIAL_ITEMS = 3
# The outcome words of `jira apply --item` that mean: the issue is in Jira and has a binding.
ITEM_PUBLISHED = ("created", "updated", "same", "adopted")
# The outcome words of an item that Plan holds: nothing is written for the item.
ITEM_HELD = ("board-change", "needs-target", "needs-migration")
ITEM_ID = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789._:-"
# The points that the person checks in Jira (spec section 8). The trial step shows them as they are.
TRIAL_CHECKLIST = {
    "parent": ("issue type", "title and text", "status", "release and labels", "required field values", "reporter",
               "not on the active board", "no notice that the team does not want"),
    "child": ("issue type", "parent", "the parent lists it", "status", "the parent did not change"),
}


def jira_state_path(root):
    return root / ".sofa" / JIRA_STATE_FILE


def read_jira_state(root):
    try:
        data = json.loads(jira_state_path(root).read_text(encoding="utf-8"))
    except FileNotFoundError:
        return {"schema_version": 1, "enabled": False}
    except (OSError, ValueError):
        raise PlanFailure("cannot read the Jira publication approval; " + JIRA_SETUP) from None
    trial = data.get("trial") if isinstance(data, dict) else None
    if (not isinstance(data, dict) or data.get("schema_version") != 1
            or type(data.get("enabled")) is not bool
            or (data["enabled"] and not isinstance(data.get("target"), dict))
            or not isinstance(data.get("credentials", ""), str)
            or not (trial is None or (isinstance(trial, dict) and trial.get("stage") in TRIAL_STAGES))
            or not isinstance(data.get("last_attempt", {}), dict)):
        raise PlanFailure("invalid Jira publication approval; " + JIRA_SETUP)
    return data


def write_jira_state(root, data):
    write_private_json(jira_state_path(root), data)


def jira_lock(root):
    return publication_lock(root, JIRA_LOCK_FILE)


def jira_mapping(root):
    """The site, the project and the hash of the mapping file. The file is in git and holds no credential."""
    try:
        raw = (root / JIRA_MAPPING).read_bytes()
    except FileNotFoundError:
        raise PlanFailure(f"the mapping file {JIRA_MAPPING} is missing; " + JIRA_SETUP) from None
    except OSError:
        raise PlanFailure(f"cannot read the mapping file {JIRA_MAPPING}") from None
    try:
        data = json.loads(raw)
    except ValueError:
        data = None
    if not isinstance(data, dict) or any(not isinstance(data.get(key), str) or not data[key] for key in ("site", "project")):
        raise PlanFailure(f"the mapping file {JIRA_MAPPING} has no site or no project")
    return {"site": data["site"], "project": data["project"], "mapping_hash": hashlib.sha256(raw).hexdigest()}


def credential_problem(root, value):
    """The file check of the credential file, with lstat only. Give None, or a text that does not hold the location."""
    if not isinstance(value, str) or not value:
        return "the Jira credential file is not configured"
    path = Path(value)
    if not path.is_absolute():
        return "the location of the Jira credential file must be an absolute path"
    try:
        found = os.lstat(path)
    except OSError:
        return "the Jira credential file is missing"
    if not stat.S_ISREG(found.st_mode) or found.st_uid != os.getuid() or stat.S_IMODE(found.st_mode) != 0o600:
        return "the Jira credential file must be a regular file of this user with mode 600"
    real, repository = Path(os.path.realpath(path)), Path(os.path.realpath(root))
    if real == repository or repository in real.parents:
        return "the Jira credential file must be outside the repository"
    return None


def same_site(credentials_site, site):
    """True when the credential file can be for the site of the mapping file. The compare does not see the letter
    case or a `/` at the end. With no saved site, Plan decides."""
    if not isinstance(credentials_site, str):
        return True
    return credentials_site.rstrip("/").casefold() == site.rstrip("/").casefold()


def jira_environment(root, saved):
    """Give (the environment of a Plan Jira command, the location of the credential file)."""
    problem = credential_problem(root, saved.get("credentials"))
    if problem:
        raise PlanFailure(f"{problem}; {JIRA_SETUP}")
    return dict(os.environ) | {JIRA_CREDENTIALS_ENV: saved["credentials"]}, saved["credentials"]


def scrub(text, credentials):
    """Remove the location of the credential file from a text that Plan printed: the location as it is, and its 2
    forms in a JSON text (Plan prints JSON, and JSON escapes a quote, a backslash and a letter that is not ASCII)."""
    if not text or not credentials:
        return text
    forms = {credentials, json.dumps(credentials)[1:-1], json.dumps(credentials, ensure_ascii=False)[1:-1]}
    for form in sorted(forms, key=len, reverse=True):
        text = text.replace(form, "<credential file>")
    return text


def plan_error(out, err, credentials=None):
    """The `error` text of a Plan JSON error reply, or None. A line that is not such a reply is not shown. The
    location of the credential file is removed from the full text before the spaces change and before the cut at 300
    characters, so no part of a long location stays."""
    for text in [*reversed((err or "").splitlines()), out or ""]:
        try:
            found = json.loads(text)
        except (ValueError, TypeError):
            continue
        if isinstance(found, dict) and isinstance(found.get("error"), str):
            return " ".join(scrub(found["error"], credentials).split())[:300]
    return None


def with_hash(arguments, mapping_hash):
    """The arguments of a Plan Jira command with the hash of the mapping file that sofa checked. Plan reads the file
    again, and stops when its bytes have another hash: a change between the 2 reads is seen (JIRA_MAPPING_CHANGED)."""
    return [*arguments, "--mapping-hash", mapping_hash]


def jira_json(plan, arguments, saved, mapping_hash=None):
    """Run 1 `plan.py jira` command with the saved credential location. Give its JSON object. Plan gives exit 0 for
    each item outcome, and exit 1 with an error text for a stop (an unknown create, a gone issue, a Jira failure).
    `mapping_hash` is the hash that sofa checked, for each command that reads the mapping file."""
    environment, credentials = jira_environment(plan.root, saved)
    if mapping_hash is not None:
        arguments = with_hash(arguments, mapping_hash)
    code, out, err = run([*plan.command, *arguments, "--json"], cwd=plan.root, env=environment)
    try:
        result = json.loads(out)
    except (ValueError, TypeError):
        result = None
    if code or not isinstance(result, dict) or "error" in result:
        call = " ".join(arguments[:2])
        raise PlanFailure(plan_error(out, err, credentials)
                          or f"Plan {call} failed or did not return JSON; inspect before retry")
    return result


def jira_target(plan):
    mapping = jira_mapping(plan.root)
    description = plan.describe(error_details=True)
    if not description.get("workspace_id"):
        raise PlanFailure("Plan did not return a workspace identity")
    return {"workspace_id": description["workspace_id"], **mapping}


def credential_identity(value):
    """[device, inode, change time in ns] of the credential file from `lstat`, or None when it is missing. Sofa does
    not open the file: another file at the same location, or new content, gives another value."""
    try:
        found = os.lstat(value) if isinstance(value, str) and value else None
    except OSError:
        found = None
    return None if found is None else [found.st_dev, found.st_ino, found.st_ctime_ns]


def trial_basis(saved, mapping):
    """The 5 values that the confirmations of a trial are for: the hash, the site and the project of the mapping file,
    the location of the credential file, and the identity of that file (`credential_identity`). `mapping` is the result
    of `jira_mapping`, or None with no mapping file."""
    return {**{key: (mapping or {}).get(key) for key in TRIAL_BASIS[:3]}, "credentials": saved.get("credentials"),
            "credentials_file": credential_identity(saved.get("credentials"))}


def items_key(mapping):
    """The key of the item count in `trial_items`: the site and the project of the mapping file."""
    return f"{str((mapping or {}).get('site')).rstrip('/').casefold()} {(mapping or {}).get('project')}"


def jira_trial(saved, mapping):
    """The trial for the mapping file and the credential file of now. The stage and the confirmations count only while
    the 5 values of `trial_basis` are the values that the trial has. With another value, or with no credential file,
    the trial is at the start: it keeps its items and its keys, and each slot takes another item again.
    `disable` does not change the trial, so an `enable` after it needs no new trial when nothing changed (answer of the owner, 2026-12-12)."""
    trial = dict(saved.get("trial") or {})
    basis = trial_basis(saved, mapping)
    if basis["credentials_file"] is None or any(trial.get(key) != basis[key] for key in TRIAL_BASIS):
        trial.update(stage="start", **basis)
        open_slots(trial)
        trial.pop("paused", None)
    trial.setdefault("stage", "start")
    return trial


def open_slots(trial):
    """A reset of the trial: each slot takes another item again. The items and their keys stay."""
    for which in TRIAL_SLOTS:
        if isinstance(trial.get(which), dict):
            trial[which] = {key: value for key, value in trial[which].items() if key != "closed"}
    trial.pop("pending", None)


def trial_view(trial):
    return {key: trial[key] for key in ("stage", "parent", "child", "problem") if key in trial}


def jira_status(root):
    """One of disabled, blocked, trial, ready, verified. It reads only local files and makes no Plan call."""
    saved = read_jira_state(root)
    result = {"enabled": saved["enabled"], "status": "disabled", "last_verified": saved.get("last_verified")}
    try:
        mapping, cause = jira_mapping(root), None
    except PlanFailure as exc:
        mapping, cause = None, str(exc)
    stored = saved.get("trial") or {}
    trial = jira_trial(saved, mapping)
    result["trial"] = trial_view(trial)
    if saved["enabled"]:
        if mapping and any(saved["target"].get(key) != mapping[key] for key in JIRA_TARGET_KEYS):
            cause = f"the mapping file changed after the approval; do the trial and enable again ({JIRA_SETUP})"
        cause = cause or credential_problem(root, saved.get("credentials"))
        if not cause and not same_site(saved.get("credentials_site"), mapping["site"]):
            cause = "the credential file is for another site than the mapping file"
        if cause:
            result.update(status="blocked", reason=cause)
        else:
            # A partial or failed attempt does not stop the next round: only these 2 words mean "can publish".
            result["status"] = "verified" if saved.get("last_attempt", {}).get("status") == "verified" else "ready"
    elif (stored.get("stage", "start") != "start" or stored.get("problem")) and not stored.get("paused"):
        # After `disable` the status is `disabled`: the trial is kept, and it is not in progress. `paused` is read
        # from the stored trial: `jira_trial` removes it from its copy when a value of the basis changed.
        result["status"] = "trial"
    return result


def count(value):
    """A count of a Jira preview: Plan gives `creates`, `updates` and `unchanged` as numbers."""
    return value if isinstance(value, int) and not isinstance(value, bool) else None


def checked_jira_preview(plan, saved):
    """Run `check` and `preview`. Give the target, the counts and the approval fingerprint. It changes nothing."""
    before = jira_target(plan)
    if not same_site(saved.get("credentials_site"), before["site"]):
        raise PlanFailure("the credential file is for another site than the mapping file; no request sent")
    approved = before["mapping_hash"]
    check = jira_json(plan, ["jira", "check"], saved, approved)
    problems = check.get("problems")
    if type(check.get("ok")) is not bool or not isinstance(problems, list):
        raise PlanFailure("Plan returned an unsupported mapping check")
    stops = [row for row in problems if not isinstance(row, dict) or row.get("level") != "warn"]
    if stops or not check["ok"]:
        texts = "; ".join(f"{row.get('kind')}: {row.get('text')}" for row in stops if isinstance(row, dict))
        raise PlanFailure(f"the mapping check stops publication ({len(stops)} problems): {texts}"[:600])
    preview = jira_json(plan, ["jira", "preview"], saved, approved)
    counts = {key: count(preview.get(key)) for key in ("creates", "updates", "unchanged")}
    if (not isinstance(preview.get("fingerprint"), str) or not preview["fingerprint"] or None in counts.values()
            or not isinstance(preview.get("skipped"), list)):
        raise PlanFailure("Plan returned an unsupported publication preview")
    counts["skipped"] = len(preview["skipped"])
    if jira_target(plan) != before:
        raise PlanFailure("publication target changed during preview; preview again")
    approval = hashlib.sha256(json.dumps({"provider": "jira", "target": before, "preview": preview["fingerprint"]},
                                        sort_keys=True).encode()).hexdigest()
    return {"target": before, "approval_fingerprint": approval, "warnings": problems,
            "counts": counts, "preview": preview}


def candidates(plan, saved, mapping_hash):
    """The trial items that Plan proposes. A result with no `parent` or no `child` key is not read as "no item"."""
    found = jira_json(plan, ["jira", "candidates"], saved, mapping_hash)
    for key in ("parent", "child"):
        if key not in found or not (found[key] is None or (isinstance(found[key], dict) and item_id(found[key].get("id")))):
            raise PlanFailure("Plan returned an unsupported list of trial items")
    return found


def item_id(value):
    """True for an item ID that is safe as 1 argument of a Plan command: it does not start with `-`."""
    return (isinstance(value, str) and 0 < len(value) <= 80 and value[0] not in "-._:"
            and all(char in ITEM_ID for char in value))


def trial_publish(plan, which, item, actor):
    with jira_lock(plan.root):
        saved = read_jira_state(plan.root)
        mapping = jira_mapping(plan.root)
        mapping_hash = mapping["mapping_hash"]
        trial = jira_trial(saved, mapping)
        if which == "child" and trial["stage"] not in PARENT_CONFIRMED:
            raise PlanFailure("publish and confirm the trial parent before the trial child")
        if item is not None and not item_id(item):
            raise PlanFailure("--item takes 1 Plan item ID")
        # After `trial problem`, the same item is published again: the saved item comes before a new proposal.
        kept = (trial.get(which) or {}).get("item")
        if item is not None and kept is not None and item != kept and (trial.get(which) or {}).get("closed"):
            # 1 trial makes 1 parent issue and 1 child issue. The same item again updates the same issue. The rule
            # does not read the stage: a new publish of the same parent does not open the slot of the child.
            raise PlanFailure(f"the trial {which} is {kept}; --item takes another item only after trial problem, "
                              "or a change of the mapping file or of the credential file")
        item = item or kept
        first = None
        parent = (trial.get("parent") or {}).get("item")
        pair = trial.get("proposed") if isinstance(trial.get("proposed"), dict) else {}
        if item is None and which == "child" and pair.get("parent") == parent and item_id(pair.get("child")):
            # The child that Plan proposed together with the parent of this trial. A new proposal can be a pair with
            # another parent, because the parent has its issue now (a milestone that is an issue type).
            item, first = pair["child"], pair.get("release")
        if item is None:
            found = candidates(plan, saved, mapping_hash)
            proposed = found[which]
            if proposed is None:
                raise PlanFailure(f"Plan proposes no {which} item for the trial")
            if which == "child" and (found["parent"] or {}).get("id") != parent:
                raise PlanFailure(f"Plan proposes a child of {(found['parent'] or {}).get('id')}, and the trial parent is {parent}; "
                                  f"give --item with a child of {parent}")
            # Plan names the milestone that the proposed parent needs first, also when an ancestor gives it.
            item, first = proposed["id"], proposed.get("release")
            if which == "parent":
                child = found["child"] or {}
                trial["proposed"] = {"parent": item, "child": child.get("id"), "release": child.get("release")}
        if not item_id(item):
            raise PlanFailure("--item takes 1 Plan item ID")
        counts = saved.get("trial_items") if isinstance(saved.get("trial_items"), dict) else {}
        count = counts.get(items_key(mapping)) if isinstance(counts.get(items_key(mapping)), dict) else {}
        taken = [x for x in count.get(which, []) if isinstance(x, str)]
        if item not in taken and len(taken) >= TRIAL_ITEMS:
            raise PlanFailure(f"the trials of this site and project published {TRIAL_ITEMS} {which} items "
                              f"({', '.join(taken)}); publish 1 of them again and finish the trial")
        rows = jira_json(plan, ["jira", "preview"], saved, mapping_hash).get("items")
        row = next((x for x in rows if isinstance(x, dict) and x.get("id") == item), {}) if isinstance(rows, list) else {}

        def keep(release):
            # The release is in Jira now. Save it before the item, so the trial keeps it when the item stops. For an
            # item that is not the item of the slot, it goes to `pending`: the slot keeps its item and its key until
            # the new item is published.
            if kept in (None, item):
                trial[which] = {**(trial.get(which) or {}), "item": item, "release": release}
            else:
                trial["pending"] = {"item": item, "release": release}
            saved["trial"] = trial
            write_jira_state(plan.root, saved)

        def publish():
            return jira_json(plan, ["jira", "apply", "--item", item, "--actor", actor], saved, mapping_hash)

        release = trial_release(plan, saved, item, actor, mapping_hash, first)
        if release:
            keep(release)
        result = publish()
        if result.get("outcome") == "needs-target" and release is None and item_id(result.get("target")):
            # The item takes its milestone from an ancestor: Plan names the record that needs a binding first. Plan
            # wrote nothing. A milestone that is a release is published now; an issue is not, because it would be a
            # third issue that no person confirmed.
            release = trial_release(plan, saved, item, actor, mapping_hash, result["target"])
            if release is None:
                raise PlanFailure(f"the trial {which} {item} is not published: needs-target; publish "
                                  f"{result['target']} first, or select another item; the trial stage did not change")
            keep(release)
            result = publish()
        outcome, key, url = result.get("outcome"), result.get("key"), result.get("url")
        if outcome not in ITEM_PUBLISHED or not isinstance(key, str) or not key:
            word = outcome if outcome in ITEM_HELD else "an outcome that sofa does not know"
            raise PlanFailure(f"the trial {which} {item} is not published: {word}; the trial stage did not change")
        if which == "parent" and kept is not None and kept != item:
            trial.pop("child", None)  # the child of the parent of before is not a trial item of this parent
        trial.update(stage=which + "-published")
        trial[which] = {"item": item, "key": key, "url": url, "outcome": outcome, "at": now(), "closed": True}
        if release:
            trial[which]["release"] = release
        saved["trial_items"] = {**counts, items_key(mapping): {**count, which: [*taken, *([] if item in taken else [item])]}}
        trial.pop("problem", None)
        trial.pop("pending", None)
        trial.pop("paused", None)
        saved["trial"] = trial
        write_jira_state(plan.root, saved)
    facts = {key: row.get(key) for key in ("issue_type", "parent", "status")}
    facts.update({key: result.get(key) for key in ("written", "board_changes", "warnings")})
    return {"stage": trial["stage"], "item": item, "key": key, "url": url, "outcome": outcome, "facts": facts,
            "release": release, "checklist": list(TRIAL_CHECKLIST[which])}


def trial_release(plan, saved, item, actor, mapping_hash, reference=None):
    """The milestone of a trial item, when the mapping file makes a milestone a release. A release with no binding is
    published first, because the item needs it. Give {item, name, outcome}, or None when the item has no release.
    `reference` is the record that Plan named as the target of the item (`target` of a `needs-target` outcome, or
    `release` of the proposed parent). With none, the milestone is `fields.milestone` of the item itself. A reference
    that is not a milestone gives None."""
    try:
        mapping = json.loads((plan.root / JIRA_MAPPING).read_bytes())
        kinds = mapping.get("kinds")
    except (OSError, ValueError, AttributeError):
        mapping, kinds = {}, None
    milestone = kinds.get("milestone") if isinstance(kinds, dict) else None
    if not isinstance(milestone, dict) or milestone.get("as") != "release":
        return None
    named = reference is not None
    if not named:
        record = plan.read("show", item, error_details=True)
        reference = record.get("fields", {}).get("milestone") if isinstance(record, dict) else None
    if not isinstance(reference, str) or not reference or reference.startswith("-"):
        return None
    found = plan.read("show", reference, error_details=True)
    fields = found.get("fields") if isinstance(found, dict) else None
    if not isinstance(fields, dict) or not item_id(found.get("id")):
        raise PlanFailure(f"Plan did not return the milestone of the trial item {item}")
    if named and fields.get("type") != "Milestone":
        return None
    binding = fields.get("jira") if isinstance(fields.get("jira"), dict) else {}
    release = {"item": found["id"], "name": binding.get("name") or fields.get("title"), "outcome": "same"}
    # Plan takes a release binding only for the site and the project of the mapping file.
    ours = (binding.get("version_id") and binding.get("project") in (None, mapping.get("project"))
            and same_site(binding.get("site"), str(mapping.get("site"))))
    if not ours:
        result = jira_json(plan, ["jira", "apply", "--item", found["id"], "--actor", actor], saved, mapping_hash)
        if result.get("outcome") not in ITEM_PUBLISHED:
            word = result.get("outcome") if result.get("outcome") in ITEM_HELD else "an outcome that sofa does not know"
            raise PlanFailure(f"the release {found['id']} of the trial item {item} is not published: {word}")
        release.update(outcome=result["outcome"], name=fields.get("title") or release["name"])
    return release


def trial_items(trial):
    """The items that `jira apply --item` takes during a trial: the parent, the child, and the release of each."""
    found = set()
    for which in TRIAL_SLOTS:
        entry = trial.get(which) if isinstance(trial.get(which), dict) else {}
        found.add(entry.get("item"))
        found.add((entry.get("release") or {}).get("item"))
    # The release of an item that the trial did not publish yet: it is in Jira, and the item is not a trial item.
    pending = trial.get("pending") if isinstance(trial.get("pending"), dict) else {}
    found.add((pending.get("release") or {}).get("item"))
    return found - {None}


def trial_confirm(root, which):
    with jira_lock(root):
        saved = read_jira_state(root)
        trial = jira_trial(saved, jira_mapping(root))
        if trial["stage"] != which + "-published":
            raise PlanFailure(f"publish the trial {which} before you confirm it (the trial stage is {trial['stage']})")
        trial.update(stage=which + "-confirmed")
        trial.pop("paused", None)
        trial[which] = {**trial.get(which, {}), "confirmed_at": now()}
        saved["trial"] = trial
        write_jira_state(root, saved)
    return {"stage": trial["stage"], "trial": trial_view(trial)}


def trial_problem(root):
    """The person saw a problem in Jira. The trial starts again with the same Jira issues, and publication is off.
    The stage `start` holds no confirmation, so no later `disable` and `enable` can use a confirmation of before."""
    with jira_lock(root):
        saved = read_jira_state(root)
        trial = dict(saved.get("trial") or {})
        trial.update(stage="start", problem=True)
        trial.pop("paused", None)
        open_slots(trial)
        saved.update(enabled=False, trial=trial)
        write_jira_state(root, saved)
    return {"enabled": False, "status": "trial", "trial": trial_view(trial)}


def enable_jira(plan, fingerprint):
    with jira_lock(plan.root):
        saved = read_jira_state(plan.root)
        checked = checked_jira_preview(plan, saved)
        proposed = candidates(plan, saved, checked["target"]["mapping_hash"])
        trial = jira_trial(saved, checked["target"])
        stage = trial["stage"]
        # With no item that becomes an issue, no trial is possible and none is needed.
        if proposed["parent"] is not None:
            if stage not in PARENT_CONFIRMED:
                raise PlanFailure("the trial is not confirmed: publish and confirm the trial parent before enable")
            if proposed["child"] is not None and stage != "child-confirmed":
                raise PlanFailure("the trial is not confirmed: publish and confirm the trial child before enable")
        if fingerprint != checked["approval_fingerprint"]:
            raise PlanFailure("setup preview changed; obtain approval of a new preview")
        previous_target = saved.get("target")
        saved.update(enabled=True, target=checked["target"], approved_at=now(), approval_fingerprint=fingerprint,
                     last_attempt={"status": "ready", "at": now()})
        if saved.get("trial"):
            trial.pop("paused", None)
            saved["trial"] = trial
        # A person approved the publication to this site and project: the count of its trial items starts again.
        if isinstance(saved.get("trial_items"), dict):
            saved["trial_items"] = {key: value for key, value in saved["trial_items"].items()
                                    if key != items_key(checked["target"])}
        if previous_target != checked["target"]:
            saved.pop("last_verified", None)
        write_jira_state(plan.root, saved)
    return {"enabled": True, "status": "ready"}


def disable_jira(root):
    """Stop future writes, also with no Plan profile. It deletes nothing in Jira, and Plan keeps each binding.
    The trial keeps its stage: a later `enable` needs a new preview and its fingerprint, and it needs a new trial only
    when a value of `trial_basis` changed, or after `trial problem` (answer of the owner, 2026-12-12). `paused` says that the trial is not in
    progress: the status is `disabled`, and the pass-through takes no trial item. The count of the items stays."""
    with jira_lock(root):
        saved = read_jira_state(root)
        saved["enabled"] = False
        if saved.get("trial"):
            saved["trial"] = {**saved["trial"], "paused": True}
        write_jira_state(root, saved)
    return {"enabled": False, "status": "disabled"}


def configure_credentials(plan, value):
    """Save the location of the credential file, and the site that it names. Sofa checks the location with lstat, and
    Plan checks the file (`jira credentials`, no network call). Sofa does not open the file."""
    root = plan.root
    path = os.path.abspath(os.path.expanduser(value))
    with jira_lock(root):
        saved = read_jira_state(root)
        problem = credential_problem(root, path)
        if problem:
            raise PlanFailure(problem)
        checked = jira_json(plan, ["jira", "credentials"], {"credentials": path})
        if checked.get("ok") is not True or not isinstance(checked.get("site"), str) or not checked["site"]:
            raise PlanFailure("Plan returned an unsupported check of the credential file")
        saved.update(credentials=path, credentials_site=checked["site"])
        write_jira_state(root, saved)
    return {"credentials": "saved", "site": checked["site"]}


def configure_jira(plan, arguments):
    parser = argparse.ArgumentParser(prog="sofa-plan publication --provider jira", allow_abbrev=False)
    commands = parser.add_subparsers(dest="action", required=True)
    for name in ("status", "check", "preview", "disable"):
        commands.add_parser(name, allow_abbrev=False)
    configure = commands.add_parser("configure", allow_abbrev=False)
    configure.add_argument("--credentials", required=True, help="location of the credential file; sofa does not open it")
    discover = commands.add_parser("discover", allow_abbrev=False)
    discover.add_argument("--site", required=True)
    discover.add_argument("--project", required=True)
    steps = commands.add_parser("trial", allow_abbrev=False).add_subparsers(dest="step", required=True)
    steps.add_parser("propose", allow_abbrev=False)
    steps.add_parser("problem", allow_abbrev=False)
    publish = steps.add_parser("publish", allow_abbrev=False)
    publish.add_argument("which", choices=("parent", "child"))
    publish.add_argument("--item")
    publish.add_argument("--actor", default=JIRA_SETUP_ACTOR)
    steps.add_parser("confirm", allow_abbrev=False).add_argument("which", choices=("parent", "child"))
    enable = commands.add_parser("enable", allow_abbrev=False)
    enable.add_argument("--fingerprint", required=True, help="approval fingerprint of the checked preview")
    args = parser.parse_args(arguments)
    root = plan.root
    if args.action == "status":
        return jira_status(root)
    if args.action == "configure":
        return configure_credentials(plan, args.credentials)
    if args.action == "disable":
        return disable_jira(root)
    if args.action == "enable":
        return enable_jira(plan, args.fingerprint)
    if args.action == "trial":
        if args.step == "publish":
            return trial_publish(plan, args.which, args.item, args.actor)
        if args.step == "confirm":
            return trial_confirm(root, args.which)
        if args.step == "problem":
            return trial_problem(root)
    saved = read_jira_state(root)
    if args.action == "trial":
        found = candidates(plan, saved, jira_mapping(root)["mapping_hash"])
        return {"parent": found["parent"], "child": found["child"]}
    if args.action == "discover":
        if any(value.startswith("-") for value in (args.site, args.project)):
            raise PlanFailure("--site and --project take a value that does not start with -")
        return jira_json(plan, ["jira", "discover", "--site", args.site, "--project", args.project], saved)
    if args.action == "check":
        return jira_json(plan, ["jira", "check"], saved, jira_mapping(root)["mapping_hash"])
    return checked_jira_preview(plan, saved)


def jira_guarded_run(plan, arguments, *, limit=None, runner=None):
    """Run a `jira` command of Plan with the saved credential location, and with the factory controls of an apply.
    It keeps the reply of Plan and the timeout type, as `guarded_run` does."""
    runner = runner or run
    words = command_words(arguments)
    flags = [arg.split("=", 1)[0] for arg in arguments if arg.startswith("--")]
    if any(len(flag) > 2 and name.startswith(flag) for flag in flags
           for name in ("--mapping", "--mapping-hash", "--credentials")):
        raise PlanFailure("the factory selects the mapping file and the credential file; "
                          "do not pass --mapping, --mapping-hash or --credentials")
    first = read_jira_state(plan.root)
    environment, credentials = jira_environment(plan.root, first)

    def execute(mapping_hash=None):
        """Run the command. `mapping_hash` is the hash that sofa checked: Plan stops when the file has another one."""
        argv = [*arguments] if mapping_hash is None else with_hash(arguments, mapping_hash)
        if "--json" not in argv:
            argv.append("--json")
        code, out, err = runner([*plan.command, *argv], cwd=plan.root, env=environment, limit=limit)
        return code, scrub(out, credentials), scrub(err, credentials)

    if words != ["jira", "apply"]:
        if len(words) == 2 and words[1] in JIRA_MAPPING_LEAVES:
            # An enabled publication reads with the approved mapping file (the preview of the Jira round). Before the
            # approval, the hash is the hash of now: it shows a change between this read and the read of Plan.
            approved = first["target"].get("mapping_hash") if first["enabled"] else None
            return execute(approved if isinstance(approved, str) else jira_mapping(plan.root)["mapping_hash"])
        return execute()
    with jira_lock(plan.root):
        saved = read_jira_state(plan.root)
        current = jira_target(plan)
        approved = saved["enabled"] and saved.get("target") == current
        if "--item" in flags and "--fingerprint" not in flags:
            if not approved:
                trial = jira_trial(saved, current)
                if trial["stage"] == "start" or trial.get("paused"):
                    raise PlanFailure("Jira publication is not enabled and no trial is in progress; " + JIRA_SETUP)
                # During a trial, only the trial items: each other item waits for the approval of a person.
                values = [arg.split("=", 1)[1] if "=" in arg else (arguments[index + 1:index + 2] or [None])[0]
                          for index, arg in enumerate(arguments) if arg.split("=", 1)[0] == "--item"]
                if len(values) != 1 or values[0] not in trial_items(trial):
                    raise PlanFailure("during a trial, jira apply --item takes only the parent and the child of the "
                                      "trial and the release of each; " + JIRA_SETUP)
            return execute(current["mapping_hash"])
        # Each other form of apply is a full publication: it needs the approval of the target of now.
        if not saved["enabled"]:
            raise PlanFailure("Jira publication is disabled; enable it through /sofa:setup")
        if not approved:
            raise PlanFailure("the Jira publication target changed; do the trial and enable again through /sofa:setup")
        try:
            code, out, err = execute(saved["target"]["mapping_hash"])
            try:
                result = json.loads(out)
            except (ValueError, TypeError):
                result = None
            valid = (isinstance(result, dict) and type(result.get("published")) is bool
                     and type(result.get("complete")) is bool)
            verified = valid and code == 0 and result["published"] and result["complete"]
            # Complete with held items: each other item is in Jira, and the held items wait for a person.
            held = valid and code == 0 and result["complete"] and not result["published"]
            partial = valid and not verified and not held and code in (0, 1)
            word = "verified" if verified else "held" if held else "partial" if partial else "failed"
            saved["last_attempt"] = {"status": word, "at": now()}
            if verified:
                saved["last_verified"] = {"at": now(), "fingerprint": result.get("fingerprint")}
            write_jira_state(plan.root, saved)
            return code, out, err
        except PlanFailure:
            saved["last_attempt"] = {"status": "failed", "at": now()}
            write_jira_state(plan.root, saved)
            raise


def jira_command(plan, arguments, leaf):
    """Run the guarded Jira command through the public Plan wrapper."""
    import sys

    code, out, err = jira_guarded_run(plan, arguments)
    if leaf == "apply" and code == 0 and not any(arg.split("=", 1)[0] == "--item" for arg in arguments):
        try:
            result = json.loads(out)
        except (ValueError, TypeError):
            result = None
        if not isinstance(result, dict) or type(result.get("published")) is not bool or type(result.get("complete")) is not bool:
            raise PlanFailure("Plan returned an unsupported publication result; inspect before retry")
    sys.stdout.write(out or "")
    sys.stderr.write(err or "")
    return code if code >= 0 else 128 - code
