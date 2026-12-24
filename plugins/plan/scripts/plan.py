#!/usr/bin/env python3
# /// script
# requires-python = ">=3.11"
# dependencies = ["PyYAML>=6.0,<7", "mistune>=3.4,<4"]
# ///
"""Plan: one explicit local Beads workspace with Product-compatible planning rules."""
from __future__ import annotations

import argparse
import errno
import json
import os
import re
import stat
import sys
import tempfile
from pathlib import Path

import yaml

if __name__ == "__main__":
    sys.dont_write_bytecode = True  # the imports write no cache file into the plugin folder

from planlib import ItemError, NoTextError, PlanError, model
from planlib.proc import scrub
from planlib.beads import BeadsError, has_marker
from planlib import compact as store_compact
from planlib.migration import apply as import_snapshot, preview
from planlib.service import Service
from planlib.sources import PRD, _json_value, snapshot
from planlib.workspace import SKIP_PREFIX, Workspace, integrity_warning, missed_warning


class Parser(argparse.ArgumentParser):
    """A parser that takes no abbreviation of a long option and scrubs its error text (PLAN-STORY-1027, D-11553, D-11556).

    `add_subparsers` gives this class to each subparser, so the error of a subcommand comes here too."""

    def __init__(self, *args, **kwargs):
        kwargs["allow_abbrev"] = False
        super().__init__(*args, **kwargs)

    def error(self, message):
        self.print_usage(sys.stderr)
        # The "argument NAME: " prefix of argparse is not a secret pair; scrub only the text after it.
        name = re.match(r"argument [^:]+: ", message)
        head = name.group(0) if name else ""
        self.exit(2, f"{self.prog}: error: {head}{scrub(message[len(head):], paths=False)}\n")


def token_options(cmd, legacy=True):
    """`--claim-token-file PATH`, and `--claim-token` of the old callers, in 1 mutually exclusive group (PLAN-STORY-1026)."""
    group = cmd.add_mutually_exclusive_group()
    if legacy:
        group.add_argument("--claim-token")
    group.add_argument("--claim-token-file", type=Path, metavar="PATH",
                       help="read the claim token from this 0600 file (claim writes it); the output holds no token")


def parser():
    root = Parser(description=__doc__)
    root.add_argument("--workspace", type=Path, default=os.environ.get("PLAN_WORKSPACE"), help="explicit profile path; no cwd store discovery")
    root.add_argument("--bd", default=os.environ.get("PLAN_BD", "bd"), help="Beads executable")
    root.add_argument("--actor", default=os.environ.get("PLAN_ACTOR"), help="human:<name> or agent:<id>")
    root.add_argument("--json", action="store_true", help="emit compact JSON (all output is structured)")
    root.add_argument("--version", action="version", version="plan 0.18.5")
    commands = root.add_subparsers(dest="command", required=True)

    def command(name, help_text, mutation=False):
        result = commands.add_parser(name, help=help_text)
        for flag, extra in (("--workspace", {"type": Path}), ("--bd", {}), ("--actor", {}), ("--json", {"action": "store_true"})):
            result.add_argument(flag, default=argparse.SUPPRESS, **extra)
        if mutation:
            result.add_argument("--expected-revision", type=int)
            result.add_argument("--request-id", help="repeat-safe identity for this exact operation")
        return result

    setup = command("setup", "bind a profile to an explicitly initialized local Beads workspace")
    setup.add_argument("--beads-dir", type=Path, required=True)
    setup.add_argument("--source-root", type=Path, required=True)
    restore = command("restore", "make the store of a new machine from the Plan backup on its Git remote")
    restore.add_argument("--beads-dir", type=Path, required=True)
    restore.add_argument("--source-root", type=Path, required=True)
    restore.add_argument("--timeout", type=float, default=1800,
                         help="the limit of each bd and git child of the restore, in seconds (default 1800)")
    command("unshare", "convert a profile and a store from the removed shared mode to local, one time")
    backup = command("backup", "push the Plan data to one Git remote, or save the automatic push setting")
    backup.add_argument("report", nargs="?", choices=("pushes",),
                        help="pushes: show the push log (plan-lock/pushes.jsonl); take no lock and push nothing")
    backup.add_argument("--hours", type=int, help="the window of backup pushes in hours, 1 to 720 (default 24)")
    backup.add_argument("--remote", help="name of the Git remote that receives refs/dolt/data; default: the profile's backup remote")
    backup.add_argument("--timeout", help="time limit of this push in seconds, from 1 to 3600; "
                                          "default: 2 times the longest of the last 5 good pushes, from "
                                          "PLAN_BACKUP_TIMEOUT to PLAN_BACKUP_MAX_TIMEOUT; in the embedded form, "
                                          "PLAN_BACKUP_TIMEOUT")
    backup.add_argument("--auto", choices=("on", "off"),
                        help="save the remote and the automatic push after each content write; no push now")
    compact = command("compact", "make the local store smaller and replace the backup ref with 1 forced push; "
                                 "only the operator runs it (PLAN-STORY-1191)")
    compact.add_argument("--remote", help="the backup remote; it must be the backup remote of the profile when "
                                           "the profile has one; default: that remote")
    compact.add_argument("--timeout", help="the limit of each of the 2 pushes in seconds, from 1 to 3600; "
                                           "default: PLAN_BACKUP_MAX_TIMEOUT, 180 when it is not set")
    compact.add_argument("--confirm-replace-backup", action="store_true",
                         help="confirm the replacement of refs/dolt/data on the remote")
    command("describe", "show selected store identity and supported operations")
    prd = command("prd", "read Product requirements without running Product")
    prd.add_argument("id", nargs="?")
    listing = command("list", "list work records from Beads")
    listing.add_argument("--type")
    listing.add_argument("--milestone")
    listing.add_argument("--no-lock", action="store_true",
                         help="never take the store lock: stop with an error when only a read in the lock is possible")
    token_options(listing, legacy=False)
    for name in ("show", "history"):
        cmd = command(name, "read one record by ID or TYPE NUMBER")
        cmd.add_argument("target", nargs="+")
        if name == "show":
            token_options(cmd, legacy=False)
    new = command("new", "create one typed record in backlog")
    new.add_argument("--request-id", help="repeat-safe identity for this exact operation")
    new.add_argument("type")
    new.add_argument("--title", help="required for each type but security-finding, whose title Plan writes")
    new.set_defaults(new_parser=new)
    new.add_argument("--description", default="")
    new.add_argument("--body-file", type=Path)
    for key in ("parent", "milestone", "item", "target-date", "spec", "size"):
        new.add_argument("--" + key)
    new.add_argument("--trace", action="append", default=[])
    new.add_argument("--link", action="append", default=[], metavar="FIELD=TARGET")
    new.add_argument("--set", action="append", default=[], metavar="FIELD=YAML")
    setter = command("set", "change a checked non-state field", mutation=True)
    setter.add_argument("id")
    setter.add_argument("field")
    setter.add_argument("value")
    setter.add_argument("--approved-by", help="with closed_at: the close evidence, in the form of status --approved-by")
    token_options(setter)
    body = command("body", "replace record text without writing a Markdown file", mutation=True)
    body.add_argument("id")
    body.add_argument("--file", type=Path, required=True)
    token_options(body)
    for name in ("link", "unlink"):
        cmd = command(name, "change one typed relationship", mutation=True)
        cmd.add_argument("id")
        cmd.add_argument("relation", choices=sorted(model.RELATIONS))
        cmd.add_argument("target")
        token_options(cmd)
    accept = command("accept-drift", "accept a reviewed change of 1 traced PRD page", mutation=True)
    accept.add_argument("id")
    accept.add_argument("target")
    accept.add_argument("--approved-by")
    token_options(accept)
    assign = command("assign", "assign work: TYPE NUMBER OWNER or ID OWNER", mutation=True)
    assign.add_argument("target", nargs="+")
    status = command("status", "read or change work state: TYPE NUMBER [STATE]", mutation=True)
    status.add_argument("target", nargs="+")
    status.add_argument("--approved-by")
    token_options(status)
    for name in ("claim", "heartbeat", "release", "expire"):
        cmd = command(name, "manage a single-item claim; release does not mark released", mutation=True)
        cmd.add_argument("target", nargs="+")
        cmd.add_argument("--lease", default="30m")
        if name == "expire":
            cmd.add_argument("--claim-token")
        else:
            token_options(cmd)
    ready = command("ready", "list eligible work using Product state and spec rules")
    ready.add_argument("--type")
    ready.add_argument("--milestone")
    token_options(ready, legacy=False)
    command("check", "validate the work graph and its requirement traces")
    command("recover", "finish each recorded incomplete write of a stopped command")
    migrate = command("migrate", "preview or copy a fixed roadmap snapshot; never modify source")
    migrate.add_argument("--source", type=Path)
    migrate.add_argument("--revision", help="source Git commit/ref; defaults to HEAD for Git sources")
    migrate.add_argument("--fingerprint", help="refuse when the preview fingerprint changed")
    migrate.add_argument("--apply", action="store_true", help="copy into the selected empty/incomplete workspace")
    github = command("github", "publish a Plan view to the configured GitHub Project")
    board_commands = github.add_subparsers(dest="github_command", required=True)
    configure = board_commands.add_parser("configure", help="check and save the existing board and named publisher")
    configure.add_argument("--repo", required=True, help="GitHub owner/repository")
    configure.add_argument("--owner", required=True, help="GitHub Project owner")
    configure.add_argument("--number", type=int, required=True, help="existing Project number")
    configure.add_argument("--writer", required=True, help="GitHub login authorized to publish")
    configure.add_argument("--type-mode", choices=("labels", "issue_types"))
    board_preview = board_commands.add_parser("preview", help="read a fixed Plan and board view without publishing")
    board_preview.add_argument("--item", help="compare 1 item with the value that was published last; no board read")
    board_apply = board_commands.add_parser("apply", help="apply the accepted preview as the configured publisher")
    board_apply.add_argument("--fingerprint", help="the fingerprint of the accepted preview; required without --item")
    board_apply.add_argument("--item", help="publish 1 item: read it, compare each key, write, and save its binding")
    board_apply.add_argument("--overwrite", action="append", default=[],
                             help="with --item: write this key over a board change (repeat for each key)")
    board_apply.add_argument("--writer", required=True)
    board_apply.add_argument("--part", action="store_true",
                             help="send at most --max-writes writes, save a checkpoint, and exit 0 with complete: false when work is left")
    board_apply.add_argument("--max-writes", type=int, default=None,
                             help="the write limit of 1 part, 1 to 400, default 40; only with --part")
    board_due = board_commands.add_parser("due", help="list the items whose wanted value changed; files only, no store lock")
    board_due.add_argument("--json", action="store_true", help="print JSON (the default form of Plan output)")
    board_due.add_argument("--rebuild", action="store_true", help="write the queue file again from 1 store read")
    board_sweep = board_commands.add_parser("sweep", help="read the full board and mark each item that differs from Plan; "
                                            "no store lock, no GitHub write")
    board_sweep.add_argument("--json", action="store_true", help="print JSON (the default form of Plan output)")
    board_mark = board_commands.add_parser("mark", help="mark items as due for the next item apply")
    board_mark.add_argument("ids", nargs="+")
    board_mark.add_argument("--reason", required=True)
    jira = command("jira", "publish a Plan view to a Jira project with a checked-in mapping file")
    jira_commands = jira.add_subparsers(dest="jira_command", required=True)
    jira_credentials = jira_commands.add_parser("credentials", help="check the credential file; no network call")
    jira_discover = jira_commands.add_parser("discover", help="read the Jira project and propose a mapping; no change")
    jira_discover.add_argument("--site", required=True, help="the Jira site, for example https://example.atlassian.net")
    jira_discover.add_argument("--project", required=True, help="the Jira project key")
    jira_check = jira_commands.add_parser("check", help="compare the mapping file with a new discovery")
    jira_preview = jira_commands.add_parser("preview", help="compare each projected record with the value published last; "
                                            "no Jira read")
    jira_preview.add_argument("--item", help="the same compare for 1 item")
    jira_candidates = jira_commands.add_parser("candidates", help="propose the 2 trial items; no Jira read")
    jira_apply = jira_commands.add_parser("apply", help="publish 1 item, or each due item of the accepted preview")
    jira_apply.add_argument("--fingerprint", help="the fingerprint of the accepted preview; required without --item")
    jira_apply.add_argument("--item", help="publish 1 item: find or create its issue, compare each key, write, save its binding")
    jira_apply.add_argument("--overwrite", action="append", default=[],
                            help="with --item: write this key over a board change (repeat for each key)")
    jira_apply.add_argument("--part", action="store_true",
                            help="write at most --max-writes items and exit 0 with complete: false when work is left")
    jira_apply.add_argument("--max-writes", type=int, default=None,
                            help="the item limit of 1 part, 1 to 100, default 10; only with --part")
    jira_find = jira_commands.add_parser("find", help="look for the Jira issue of 1 item; no change")
    jira_find.add_argument("id")
    jira_leaves = (jira_credentials, jira_discover, jira_check, jira_preview, jira_candidates, jira_apply, jira_find)
    for leaf in jira_leaves:
        leaf.add_argument("--mapping", type=Path, metavar="PATH",
                          help="the mapping file; default: .claude/plan-jira.json in the source root")
        leaf.add_argument("--credentials", type=Path, metavar="PATH",
                          help="a 0600 JSON file with site, email and token; default: PLAN_JIRA_CREDENTIALS")
    for leaf in (jira_check, jira_preview, jira_candidates, jira_apply, jira_find):
        leaf.add_argument("--mapping-hash", metavar="HASH",
                          help="the sha256 of the mapping file at the approval; a file with other bytes stops the "
                               "command before each request and each write")
    server = command("server", "show, stop, or move to the local server store (dolt 2.2.0)")
    server_commands = server.add_subparsers(dest="server_command", required=True)
    server_status = server_commands.add_parser("status", help="show the server state; take no lock and start nothing")
    server_stop = server_commands.add_parser("stop", help="stop the store server under plan.lock")
    server_move = server_commands.add_parser(
        "move", help="move the embedded store to the server form, 1 time, with the team stopped")
    server_move.add_argument("--timeout", type=float, default=1800,
                             help="the limit of each bd child of the move, in seconds (default 1800)")
    lock = command("lock", "show the record of the store lock")
    lock_commands = lock.add_subparsers(dest="lock_command", required=True)
    lock_waits = lock_commands.add_parser(
        "waits", help="show the waits for the store lock; take no lock and start nothing")
    lock_waits.add_argument("--hours", type=int, default=24, help="the window in hours, 1 to 720 (default 24)")
    for leaf in (configure, board_preview, board_apply, *jira_leaves, server_status, server_stop, server_move, lock_waits):
        for flag, extra in (("--workspace", {"type": Path}), ("--bd", {}), ("--actor", {}),
                            ("--json", {"action": "store_true"})):
            leaf.add_argument(flag, default=argparse.SUPPRESS, **extra)
        leaf.add_argument("--request-id")
    return root


def _security_type(name):
    try:
        return model.type_name(name) == "SecurityFinding"
    except PlanError:
        return False


def target(parts):
    if len(parts) == 1:
        return parts[0], None
    if len(parts) == 2:
        return parts[1], model.type_name(parts[0])
    raise PlanError("target must be ID or TYPE NUMBER")


def value(text):
    try:
        return _json_value(yaml.safe_load(text))
    except yaml.YAMLError as exc:
        raise PlanError("value is not valid YAML/JSON") from exc


_TOKEN_TEXT = re.compile(r"[0-9a-fA-F]{32}")


def _check_token_stat(info, path):
    if not stat.S_ISREG(info.st_mode):
        raise PlanError(f"claim token file is not a regular file: {path}")
    if info.st_uid != os.getuid():
        raise PlanError(f"claim token file is not owned by the user: {path}")
    if info.st_mode & 0o777 != 0o600:
        raise PlanError(f"claim token file mode is {info.st_mode & 0o777:04o}, not 0600: {path}")


def check_token_path(path):
    """Refuse a claim token file before the store read or write of the command (PLAN-STORY-1026, D-11551)."""
    path = Path(path)
    if not path.parent.is_dir():
        raise PlanError(f"claim token file folder not found: {path}")
    try:
        info = os.lstat(path)
    except FileNotFoundError:
        return
    if stat.S_ISLNK(info.st_mode):
        raise PlanError(f"claim token file is a symbolic link: {path}")
    _check_token_stat(info, path)


def read_token(path):
    """The claim token of a 0600 file of the user; a link or another file is refused, and no content is printed."""
    check_token_path(path)
    try:
        handle = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
    except FileNotFoundError:
        raise PlanError(f"claim token file not found: {path}") from None
    except OSError as exc:
        if exc.errno == errno.ELOOP:
            raise PlanError(f"claim token file is a symbolic link: {path}") from None
        raise PlanError(f"claim token file cannot be read: {path}: {exc.strerror}") from None
    with os.fdopen(handle, "r", encoding="utf-8", errors="replace") as source:
        _check_token_stat(os.fstat(source.fileno()), path)
        text = source.read(100)
    token = text.removesuffix("\n")
    if not _TOKEN_TEXT.fullmatch(token):
        raise PlanError("claim token file does not hold a claim token")
    return token


def write_token(path, token):
    """Write the token and 1 line break to a 0600 temporary file in the same folder, then replace the path."""
    path = Path(path)
    handle, temporary = tempfile.mkstemp(dir=path.parent, prefix="." + path.name + ".", suffix=".tmp")
    try:
        with os.fdopen(handle, "w", encoding="utf-8") as target_file:
            target_file.write(token + "\n")
            target_file.flush()
            os.fsync(target_file.fileno())
        os.replace(temporary, path)
    except BaseException:
        try:
            os.unlink(temporary)
        except OSError:
            pass
        raise


def found_token(value):
    if isinstance(value, dict):
        if isinstance(value.get("claim_token"), str):
            return value["claim_token"]
        values = value.values()
    elif isinstance(value, list):
        values = value
    else:
        return None
    for item in values:
        token = found_token(item)
        if token:
            return token
    return None


def without_tokens(value):
    """The result with no `claim_token` key at any depth (PLAN-STORY-1026, D-11552)."""
    if isinstance(value, dict):
        return {key: without_tokens(item) for key, item in value.items() if key != "claim_token"}
    if isinstance(value, list):
        return [without_tokens(item) for item in value]
    return value


def require_profile(args):
    if not args.workspace:
        raise PlanError("select --workspace PROFILE or PLAN_WORKSPACE; no store was selected automatically")
    return Path(args.workspace)


def execute(args):
    profile = require_profile(args)
    token_file = getattr(args, "claim_token_file", None)
    if token_file is not None and args.command == "claim":
        check_token_path(token_file)
    elif token_file is not None and args.command not in {"show", "list", "ready"}:
        args.claim_token = read_token(token_file)
    if args.command == "setup":
        return Workspace.setup(profile, args.beads_dir, args.source_root, args.bd), 0
    if args.command == "restore":
        if not 1 <= args.timeout <= 86400:
            raise PlanError("restore --timeout needs a number of seconds from 1 to 86400")
        return Workspace.restore(profile, args.beads_dir, args.source_root, args.bd, args.timeout), 0
    if args.command == "unshare":
        return Workspace.unshare(profile, args.bd), 0
    if args.command == "migrate":
        # Preview reads only source files and local configuration, not Beads.
        source = args.source
        if source is None:
            config = json.loads(profile.read_text(encoding="utf-8"))
            source = Path(config["source_root"]) / "docs/product/roadmap"
        data = snapshot(source, args.revision)
        if not args.apply:
            return preview(data), 0
        workspace = Workspace(profile, binary=args.bd, actor=args.actor or "agent:plan-migrate",
                              operation="migrate", request_id=getattr(args, "request_id", None),
                              named_actor=args.actor)
        args.plan_workspace = workspace
        return import_snapshot(workspace, data, args.fingerprint), 0
    operation = {"github": lambda: "github-" + args.github_command,
                 "jira": lambda: "jira-" + args.jira_command,
                 "server": lambda: "server-" + args.server_command,
                 "lock": lambda: "lock-" + args.lock_command}.get(args.command, lambda: args.command)()
    workspace = Workspace(profile, binary=args.bd, actor=args.actor or "agent:plan",
                          operation=operation, request_id=getattr(args, "request_id", None), named_actor=args.actor)
    workspace.part = bool(getattr(args, "part", False))
    args.plan_workspace = workspace
    service = Service(workspace, args.actor)
    command = args.command
    if command == "backup":
        if args.report == "pushes":
            if args.remote or args.timeout is not None or args.auto:
                raise PlanError("backup pushes takes only --hours")
            hours = 24 if args.hours is None else args.hours
            if not 1 <= hours <= 720:
                raise PlanError("backup pushes --hours needs a number from 1 to 720")
            return workspace.backup_pushes(hours), 0
        if args.hours is not None:
            raise PlanError("--hours is for backup pushes")
        if args.auto:
            if args.timeout is not None:
                raise PlanError("backup --timeout is for a push; --auto saves a setting and makes no push")
            return workspace.configure_backup(args.remote, args.auto == "on"), 0
        return workspace.backup(args.remote, push_seconds(args.timeout)), 0
    if command == "compact":
        return store_compact.compact(workspace, actor=args.actor, confirm=args.confirm_replace_backup,
                                     remote=args.remote, timeout=compact_seconds(args.timeout)), 0
    if command == "jira":
        return execute_jira(args, workspace)
    if command == "github":
        from planlib import github as board, providers
        # PLAN-STORY-1067: `github` is the entry of the provider table. The preview and apply leaves, the lock and
        # `configure` go through it; `board` is the module, for the commands that only GitHub has.
        github = providers.provider("github")
        if args.github_command in {"configure", "apply"} and not args.actor:
            raise PlanError("GitHub configuration and publication require --actor or PLAN_ACTOR")
        if args.github_command == "apply":
            if args.item and (args.fingerprint or args.part or args.max_writes is not None):
                parser().error("--item cannot be used with --fingerprint, --part or --max-writes")
            if not args.item and not args.fingerprint:
                parser().error("apply needs --fingerprint, or --item for 1 item")
            if args.overwrite and not args.item:
                parser().error("--overwrite needs --item")
            unknown = sorted(set(args.overwrite) - board.COMPARED)
            if unknown:
                parser().error("--overwrite takes only a compared key: " + ", ".join(unknown))
        if args.github_command == "apply" and args.max_writes is not None and (not args.part or not 1 <= args.max_writes <= board.WRITES_PER_HOUR):
            raise PlanError(f"--max-writes needs --part and a value from 1 to {board.WRITES_PER_HOUR}")
        if args.github_command == "sweep":
            return board.sweep(workspace), 0  # the queue files and GitHub only; no store lock (PLAN-STORY-989)
        if args.github_command in {"due", "mark"}:
            from planlib import queue  # the queue files only; no store lock (PLAN-STORY-988 decision 4)
            if args.github_command == "mark":
                return queue.mark(workspace, args.ids, args.reason), 0
            if args.rebuild:
                with workspace.lock():
                    rebuilt = queue.rebuild(workspace, workspace.records())
                return {**queue.due(workspace), "dropped_marks": rebuilt["dropped_marks"]}, 0
            return queue.due(workspace), 0
        if args.github_command == "preview" and args.item:
            return {**github.preview_item(workspace, args), "saved": "local"}, 0
        if args.github_command == "preview":
            # No lock here: preview takes its own store read (PLAN-STORY-982, D-11029).
            return {**github.preview(workspace), "saved": "local"}, 0
        # 1 publisher at a time (PLAN-STORY-985, D-11164). `apply` takes the store lock only for its short store holds,
        # so its GitHub calls run with no store lock (D-11165).
        with github.lock(workspace.beads_dir):
            if args.github_command == "configure":
                with workspace.lock():
                    result = github.configure(workspace, args)
            elif args.item:
                result = github.apply_item(workspace, args)
                return {**result, "saved": "local"}, 0
            else:
                result = github.apply(workspace, args)
                if result.get("complete") is False and not args.part:
                    return {**result, "error": PARTIAL, "saved": "local"}, 1
        return {**result, "saved": "local"}, 0
    if command == "server":
        if args.server_command == "status":
            return workspace.server_status(), 0
        if args.server_command == "stop":
            return workspace.stop_server(), 0
        if not 1 <= args.timeout <= 86400:
            raise PlanError("server move --timeout needs a number of seconds from 1 to 86400")
        return workspace.move_to_server(args.timeout), 0
    if command == "lock":
        if not 1 <= args.hours <= 720:
            raise PlanError("lock waits --hours needs a number from 1 to 720")
        return workspace.lock_waits(args.hours), 0
    if command == "describe":
        with workspace.lock():
            control = workspace.control()
        started = workspace.server_started or {}
        form = workspace.backend.form
        store = {"form": form, "marker": has_marker(workspace.beads_dir), "server": None}
        if form == "server":
            store["server"] = {"state": "running", "started_now": bool(started.get("started_now")),
                               "port": started.get("port"), "bind": started.get("bind")}
        backup = workspace.backup_status()
        slow = integrity_warning(backup["integrity"])  # D-12968
        if slow:
            print(json.dumps({"warning": slow}, ensure_ascii=True), file=sys.stderr)
        return {"provider": "plan", "contract_version": 2, "workspace_id": workspace.id,
                "beads_dir": str(workspace.beads_dir), "source_root": str(workspace.source_root),
                "import_state": control.get("import_state"),
                "writes": "single-machine Plan callers",
                "operations": ["list", "show", "new", "set", "body", "link", "unlink", "accept-drift", "assign",
                               "status", "claim", "heartbeat", "release", "expire", "ready", "check", "migrate",
                               "recover", "unshare", "backup", "compact", "github", "jira", "server", "lock"],
                "group_claims": False, "factory_activated": False, "backup": backup,
                "store": store}, 0
    if command == "prd":
        reader = PRD(workspace.source_root)
        if args.id:
            return reader.get(args.id), 0
        return [{"id": page["id"], "path": page["path"], "type": page["fields"].get("type"),
                 "title": page["fields"].get("title"), "description": page["fields"].get("description"),
                 "hash": page["hash"]} for page in reader.pages()], 0
    if command == "list":
        workspace.no_lock = args.no_lock
        return service.list(args.type, args.milestone), 0
    if command in {"show", "history"}:
        identifier, kind = target(args.target)
        record = service.show(identifier, kind)
        return (record["events"] if command == "history" else record), 0
    if command == "ready":
        return service.ready(args.type, args.milestone), 0
    if command == "check":
        result = service.check()
        return result, int(bool(result["errors"]))
    if command == "recover":
        with workspace.lock():
            fixed = workspace.recover()
        return {"recovered": fixed, "saved": "local"}, 0
    if command == "new":
        links = {key: [getattr(args, key)] for key in ("parent", "milestone", "item") if getattr(args, key)}
        for item in args.link:
            key, separator, val = item.partition("=")
            if not separator:
                raise PlanError("--link requires FIELD=TARGET")
            links.setdefault(key, []).append(val)
        values = {}
        for item in args.set:
            key, separator, raw = item.partition("=")
            if not separator:
                raise PlanError("--set requires FIELD=YAML")
            values[key] = raw if key in model.TIME_FIELDS else value(raw)
        for key in ("target_date", "spec", "size"):
            if getattr(args, key):
                values[key] = getattr(args, key)
        body = args.body_file.read_text(encoding="utf-8") if args.body_file else None
        return service.new(args.type, args.title, args.description, body, links, args.trace, values, args.request_id), 0
    common = {"expected": args.expected_revision, "request_id": args.request_id}
    if command in {"set", "body"}:
        field = args.field if command == "set" else "body"
        if command == "set":
            data = args.value if field in model.TIME_FIELDS else value(args.value)
            return service.edit(args.id, field, data, claim_token=args.claim_token, approved_by=args.approved_by,
                                **common), 0
        return service.edit(args.id, field, args.file.read_text(encoding="utf-8"), claim_token=args.claim_token,
                            **common), 0
    if command in {"link", "unlink"}:
        return service.link(args.id, args.relation, args.target, remove=command == "unlink", claim_token=args.claim_token, **common), 0
    if command == "accept-drift":
        if not args.actor:
            raise PlanError("accept-drift requires --actor or PLAN_ACTOR")
        return service.accept_drift(args.id, args.target, args.approved_by, claim_token=args.claim_token, **common), 0
    if command == "assign":
        if len(args.target) < 2:
            raise PlanError("assign requires ID OWNER or TYPE NUMBER OWNER")
        identifier, kind = target(args.target[:-1])
        return service.assign(identifier, args.target[-1], kind, **common), 0
    if command == "status":
        if len(args.target) == 1 or (len(args.target) == 2 and args.target[0].lower() in {name.lower() for name in model.TYPES}):
            identifier, kind = target(args.target)
            shown = service.show(identifier, kind)
            if workspace.config.get("backup"):
                # A stale backup is visible in a status read (D-9251).
                shown = {**shown, "backup": workspace.backup_status()}
                # PLAN-STORY-960 row 10: 3 or more missed pushes give a warning; the exit code stays 0.
                # PLAN-STORY-1288: so does a push that gets near its largest limit.
                for warning in filter(None, (missed_warning(shown["backup"]["missed"], shown["backup"]["last_push_at"]),
                                             integrity_warning(shown["backup"]["integrity"]))):
                    print(json.dumps({"warning": warning}, ensure_ascii=True), file=sys.stderr)
            return shown, 0
        identifier, kind = target(args.target[:-1])
        if not args.actor:
            raise PlanError("a state change requires --actor or PLAN_ACTOR")
        return service.status(identifier, args.target[-1], kind, args.approved_by, claim_token=args.claim_token, **common), 0
    if command in {"claim", "heartbeat", "release", "expire"}:
        identifier, kind = target(args.target)
        if not args.actor:
            raise PlanError("a claim operation requires a distinct --actor or PLAN_ACTOR")
        if command == "claim":
            result = service.claim(identifier, kind, args.lease, **common)
            if args.claim_token_file is not None:
                try:
                    token = found_token(result)
                    if not token:
                        raise PlanError("the claim result holds no claim token")
                    write_token(args.claim_token_file, token)
                except (OSError, PlanError) as exc:
                    cause = exc.strerror if isinstance(exc, OSError) and exc.strerror else str(exc)
                    raise PlanError(f"claim is saved, but the claim token file was not written: {cause}. "
                                    "Wait for the lease to end, then run expire.") from None
            return result, 0
        if command == "heartbeat":
            return service.heartbeat(identifier, kind, args.lease, args.claim_token, **common), 0
        return service.release(identifier, kind, args.claim_token, expired=command == "expire", **common), 0
    raise PlanError("unsupported operation")


PARTIAL = "publication is partial; run apply again with the same fingerprint"


def execute_jira(args, workspace):
    """The `jira` group (PLAN-FEATURE-99). `preview` and `apply` go through the provider table (PLAN-STORY-1067)."""
    from planlib import jira, providers
    tracker = providers.provider("jira")
    leaf = args.jira_command
    if leaf == "apply":
        if not args.actor:
            raise PlanError("Jira publication requires --actor or PLAN_ACTOR")
        if args.item and (args.fingerprint or args.part or args.max_writes is not None):
            parser().error("--item cannot be used with --fingerprint, --part or --max-writes")
        if not args.item and not args.fingerprint:
            parser().error("apply needs --fingerprint, or --item for 1 item")
        if args.overwrite and not args.item:
            parser().error("--overwrite needs --item")
        unknown = sorted(set(args.overwrite) - set(jira.MANAGED))
        if unknown:
            parser().error("--overwrite takes only a managed key: " + ", ".join(unknown))
        if args.max_writes is not None and (not args.part or not 1 <= args.max_writes <= jira.MAX_PART_ITEMS):
            raise PlanError(f"--max-writes needs --part and a value from 1 to {jira.MAX_PART_ITEMS}")
        # 1 Jira publisher at a time. The call holds the store lock only for its short store holds, so no Jira call
        # runs in the store lock (spec section 6).
        with tracker.lock(workspace.beads_dir):
            if args.item:
                return {**tracker.apply_item(workspace, args), "saved": "local"}, 0
            result = tracker.apply(workspace, args)
        if result["complete"] is False and not args.part:
            return {**result, "error": PARTIAL, "saved": "local"}, 1
        return {**result, "saved": "local"}, 0
    if leaf == "credentials":
        return jira.credentials(args.credentials), 0
    if leaf == "discover":
        return jira.discover(providers.jira_client(args.site, args), args.project), 0
    if leaf == "preview":
        if args.item:
            return tracker.preview_item(workspace, args), 0
        return tracker.preview(workspace, args), 0
    mapping = providers.jira_mapping(workspace, args)
    if leaf == "candidates":
        return jira.candidates(workspace, mapping), 0
    client = providers.jira_client(mapping.site, args)
    if leaf == "check":
        result = jira.check(mapping, client)
        return result, 0  # a `stop` row is a result, not a failed command: the caller reads `ok`
    return jira.find(workspace, mapping, client, args.id), 0


def push_seconds(raw):
    """Read the value of backup --timeout: None, or seconds from 1 to 3600."""
    if raw is None:
        return None
    try:
        value = float(raw)
    except ValueError:
        value = 0.0
    if not 1 <= value <= 3600:
        raise PlanError("backup --timeout needs a number of seconds from 1 to 3600")
    return value


def compact_seconds(raw):
    """Read the value of compact --timeout. A bad value is a refusal (exit 2)."""
    try:
        return push_seconds(raw)
    except PlanError:
        raise store_compact.Refused("compact refused: --timeout needs a number of seconds from 1 to 3600") from None


def main(argv=None):
    args = parser().parse_args(argv)
    if args.command == "new" and args.title is None and not _security_type(args.type):
        # --title is optional in the parser only for a SecurityFinding; each other type keeps the old refusal.
        args.new_parser.error("the following arguments are required: --title")
    try:
        result, code = execute(args)
    except (NoTextError, store_compact.Refused) as exc:
        # Issue 4910: a refusal of free text, before any store write. The exit code is the one of a usage error.
        print(f"plan: {exc}", file=sys.stderr)
        return 2
    except (PlanError, BeadsError, OSError, ValueError) as exc:
        # The text of an error can hold the credentials of a URL, a token, or the home path (PLAN-STORY-675, issue 2860).
        reply = {"error": scrub(str(exc), paths=False), "success": False}
        if isinstance(exc, ItemError):
            reply["item"] = exc.item  # the scope of the failure is 1 record (PLAN-STORY-1022, D-11508)
        print(json.dumps(reply, ensure_ascii=True), file=sys.stderr)
        return 1
    # 1 line for each record whose copies differ; the call passed (PLAN-STORY-959, row 11).
    for warning in (getattr(getattr(args, "plan_workspace", None), "drift_warnings", None) or {}).values():
        print(json.dumps({"warning": warning}, ensure_ascii=True), file=sys.stderr)
    pushed = getattr(getattr(args, "plan_workspace", None), "backup_result", None)
    if pushed is not None and isinstance(result, dict):
        # The write is saved. A failed backup push changes neither the result nor the exit code.
        result = {**result, "backup": pushed}
        if not pushed["pushed"]:
            error = pushed["error"]
            # A skip is no failed push: its warning says so (PLAN-STORY-675, verifier finding).
            warning = ("backup push skipped; the write is saved: " + error[len(SKIP_PREFIX):] if error.startswith(SKIP_PREFIX)
                       else "backup push failed; the write is saved: " + error)
            print(json.dumps({"warning": warning}, ensure_ascii=True), file=sys.stderr)
            missed = missed_warning(pushed.get("missed"), pushed.get("last_push_at"))
            if missed:
                print(json.dumps({"warning": missed}, ensure_ascii=True), file=sys.stderr)
        else:
            slow = args.plan_workspace.round_warning()
            if slow:
                print(json.dumps({"warning": slow}, ensure_ascii=True), file=sys.stderr)
    changed = getattr(getattr(args, "plan_workspace", None), "store_form_change", None)
    if changed is not None and isinstance(result, dict):
        result = {**result, "store_form_change": changed}
    committed = getattr(getattr(args, "plan_workspace", None), "commit_result", None)
    if committed is not None and committed.get("error") and isinstance(result, dict):
        # The writes are durable in the working set. A failed commit changes neither the result nor the exit code.
        result = {**result, "store_commit": committed}
        print(json.dumps({"warning": "the Dolt commit of this apply failed; the writes are saved, and the next commit "
                                     "records them: " + committed["error"]}, ensure_ascii=True), file=sys.stderr)
    if getattr(args, "claim_token_file", None) is not None:
        result = without_tokens(result)
    print(json.dumps(result, ensure_ascii=False, indent=None if args.json else 2, allow_nan=False))
    return code


if __name__ == "__main__":
    import caller_folder
    caller_folder.enter()
    raise SystemExit(main())
