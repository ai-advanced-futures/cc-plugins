#!/usr/bin/env python3
# NOTES (moved from reference.md; a new note goes as a comment at its test case or function, not here)
# `readiness.py`: checks if a repository is ready for a sofa team.
# The item `teams` (area human, `check_teams`) runs `sofa-chat show` and `sofa-chat check` (timeout 60 s) only when the state store of the main folder exists; exit 3 of `check` is `missing`, exit 1 is `wrong`, and it blocks the start only when the target is `teams`.
# The item `chat-adapter` (area human, `check_chat_adapter`) runs only `sofa-chat show` and `sofa-chat adapter status`, never `adapter check`; it blocks the start only when the target is `generic`.
# A repository has 1 factory on 1 machine.
# The item `factory-machine` (area team, `check_factory_machine`) reads the row `Factory` of `docs/adlc.md` section 1 and the key `machine.github-app.slug` of the state store of the main folder (a read with `open_read` of `sofa_store.py`, no git call and no network call; the letter case does not count).
# It is `ok` with no row (`docs/adlc.md has no Factory row`), with `none` (`the Factory row is none (a team with no App)`), and with the slug of this machine (`this machine is the factory <slug>`).
# It is `unknown`, and does not block, for a placeholder (`the Factory row is a placeholder`).
# It is `wrong`, and blocks the start, when the row names a slug and this machine has another slug or none: the detail is `this repository's factory is <slug>; this machine is <other slug|not set up>`, and the fix is `start the factory only on its machine (/sofa:setup, step 2.4)`.
# It is also `wrong`, and blocks the start, when the state store cannot be read: the detail is `the state store cannot be read: <error>`, and the fix is to make the store file readable.
# It is a check and no lock.
# For a selected Plan whose profile has a `sharing` block, `roadmap-backend` is `wrong` with the detail `the Plan profile is still shared` and the fix `sofa-plan unshare (see references/planning.md)`; the item reads the profile JSON and makes no Plan call.
# The item `operator-page` takes the login only from the active account of `gh auth status`; it does not read the key `machine.instance` of an older store, so it is `unknown` (not blocking) in a team session.
# The optional `github-publication` item reports disabled, ready, verified, partial, failed, or blocked publication separately and does not block local factory work.
# The script changes no file that git tracks (the `github-app` item writes the token cache in `.sofa/`).
#
# `readiness.py`, item `cross-session-inbound` (area claude, PLAN-STORY-628): the effective `crossSessionInbound` value of Claude Code, from `sofa_inbound.py` (loaded with `SourceFileLoader`).
# It never blocks.
# When `sofa_inbound.py` is not there, the item is `unknown` with the fix `update the sofa plugin`.
#
# `readiness.py`, item `enterworktree-allow` (area claude, PLAN-STORY-1258, PLAN-STORY-1282): the 3 entries `EnterWorktree`, `ExitWorktree` and `Bash(git worktree list:*)` in `permissions.allow` of `.claude/settings.local.json` of the main folder, from `sofa_worktree_allow.py` (loaded with `SourceFileLoader`).
# It is `ok`, `missing`, `wrong` (the file cannot be used) or `unknown`, it never blocks, and its detail names each missing entry and says that in the tested forms an entry removes no question.
# When `sofa_worktree_allow.py` is not there, the item is `unknown` with the fix `update the sofa plugin`.
#
# `readiness.py`, item `definition-of-done` (slice H of the sofa Board): the file that `gates.file` or the row `Done checklist file` names passes the strict reader of `sofa_board.py` (`missing`, `wrong` or `unknown`; the fix is `/sofa:setup`, step 5.9; it never blocks, makes no Plan or GitHub call and writes no file).
# `skills/setup/SKILL.md` asks for it in step 3 (the rows `Definition of done` and `Exemptions`) and in step 5.9, in plain words.
#
# `readiness.py`, needed items and pending tasks (PLAN-STORY-1097): an item blocks the start (`blocks_start` true) only when its id is in `NEEDED_IDS` and its status is a stop of that item; `item()` sets `blocks_start` false for each other id.
# A pending task is an item that is not `ok`, does not block, and has a fix; `PENDING_KIND` gives its kind (`repository change`), and an id that is not in it is a `user step`.
# `--pending` prints only the pending tasks, 1 line each: `- <id> · <kind> · <detail> · fix: <fix>`, and exits 0.
# END NOTES
"""Check if a repository is ready for a sofa team. It changes no file that git tracks.

The 1 write is the token cache of the GitHub App check (.sofa/github-app-token.json).

    readiness.py [--repo PATH] [--json | --pending]

Prints one item per check. With --json, one JSON object per line:
{id, area, status, blocks_start, detail, fix}. Without it, an aligned table.
With --pending, only the pending tasks, 1 line each:
- <id> · <kind> · <detail> · fix: <fix>
status is ok, missing, wrong or unknown. A check that fails with an error
gives unknown, with the error in detail.

Exit 0, or 2 when the repository path is not a git repository.

The commands it runs come from the environment, so tests can replace them:
READINESS_CLAUDE (default claude), READINESS_GH (gh), READINESS_CRONTAB (crontab),
READINESS_SOFA_GITHUB (scripts/sofa-github).

The item teams runs scripts/sofa-chat show and scripts/sofa-chat check, only when the state store of the
main folder exists. sofa-chat check makes 1 messenger poll, so it reads the answers of the mailbox.
"""
import argparse
import json
import os
import re
import shutil
import sqlite3
import subprocess
import sys
from datetime import datetime, timedelta
from pathlib import Path, PurePosixPath

sys.path.insert(0, str(Path(__file__).resolve().parent))
from sofa_plan import STILL_SHARED, Plan, PlanFailure, legacy_roadmap, selection, still_shared, validation_environment
from sofa_store import open_read

PLUGIN_ROOT = Path(__file__).resolve().parent.parent
CODE_SUFFIXES = {".py", ".ts", ".tsx", ".js", ".go", ".rs", ".java", ".rb", ".sh"}
SKIP_FOLDERS = {"node_modules", "vendor", "dist", "build"}
MAX_DEPTH = 3
MAX_ROUTER_LINES = 30
UNATTENDED_MODES = {"auto", "bypassPermissions", "dontAsk"}
BRAIN_FIX = {
    "knowledge": "/knowledge:setup",
    "adr": "/architecture:setup",
    "system-design": "/system-design:setup",
    "ddd": "/business-domain:setup",
    "prd": "/product:setup",
    "roadmap": "/product:setup",
}
# The items that the start strictly needs (spec PLAN-STORY-1097, section 2.1). Only these can block the start.
# "brains" is the guard item of run_checks when check_roadmap_backend fails.
NEEDED_IDS = frozenset({"claude-cli", "adlc", "adlc-version", "factory-machine", "gh-auth", "roadmap-backend",
                        "brains", "teams", "chat-adapter", "github-app"})
# The kind of a pending task. A team role writes the fix of these as a PR with no person. Each other id is a user step.
PENDING_KIND = {i: "repository change" for i in (
    "root-claude-md", "folder-routers", "router-length", "gitignore", "verify-skill", "factory-skills",
    "floor-config", "board-config", "definition-of-done")}
# Skills that Claude Code has built in, so no plugin or skill folder is necessary.
BUILT_IN_SKILLS = {"verify", "simplify", "security-review", "loop"}
# Skills of the sofa plugin (each folder of skills/ with a SKILL.md, for example station
# and chat-watch). The other skills of the roles table are not in the plugin,
# so the check reports them as missing when they are not installed. The factory skills
# (references/factory-skills.txt: wrapup, rebase, bg-watch, osaat, find-docs,
# systematic-debugging) have their own check, check_factory_skills.
OWN_SKILLS = {p.parent.name for p in (PLUGIN_ROOT / "skills").glob("*/SKILL.md")}
# The words of a row of references/factory-skills.txt. The first character of a skill
# and of a source is a letter or a digit, so the CLI never reads a word as an option or a path.
FACTORY_SKILLS_FILE = PLUGIN_ROOT / "references" / "factory-skills.txt"
FACTORY_WORD = (r"[A-Za-z0-9][A-Za-z0-9._-]*",
                r"[A-Za-z0-9][A-Za-z0-9._-]*/[A-Za-z0-9][A-Za-z0-9._-]*",
                r"MIT|Apache-2\.0",
                r"[0-9a-f]{40}")
# Tool names that are a command on the PATH. Other values are services, so a
# PATH check cannot judge them.
CLI_TOOLS = {"gh", "jira", "linear", "semgrep", "snyk", "sonar-scanner", "gitleaks", "trivy"}
NOT_A_TOOL = {"built-in", "none", "files", ""}


# --- helpers ---

def cmd_name(var, default):
    return os.environ.get(var) or default


def run(args, timeout=30):
    """Run a command. Returns (exit code, stdout+stderr). Never raises."""
    try:
        p = subprocess.run(args, capture_output=True, text=True, timeout=timeout)
        return p.returncode, p.stdout + p.stderr
    except FileNotFoundError:
        return 127, f"{args[0]}: not found"
    except subprocess.TimeoutExpired:
        return 124, f"{args[0]}: timeout"
    except OSError as e:
        return 126, str(e)


def item(id_, area, status, detail="", fix="", blocks_start=False):
    return {"id": id_, "area": area, "status": status, "blocks_start": bool(blocks_start) and id_ in NEEDED_IDS,
            "detail": detail, "fix": fix}


def read_text(path):
    return Path(path).read_text(encoding="utf-8", errors="replace")


def read_json(path):
    return json.loads(read_text(path))


def strip_ticks(s):
    return s.replace("`", "").strip()


def parse_tables(text):
    """Each pipe table of a markdown text: {"headers": [...], "rows": [[...]], "section": "1"}.

    A table is a header line, a |---| line, then rows until a line that does
    not start with |. Cells keep their backticks; the callers strip them.
    A `\\|` inside a cell is a pipe, not a cell border.
    """
    def cells(line):
        return [c.replace("\\|", "|").strip() for c in re.split(r"(?<!\\)\|", line.strip())[1:-1]]

    tables = []
    section = ""
    lines = text.splitlines()
    i = 0
    while i < len(lines):
        line = lines[i]
        m = re.match(r"^##\s+(\d+)", line)
        if m:
            section = m.group(1)
        if line.startswith("|") and i + 1 < len(lines) and re.match(r"^\|\s*:?-+", lines[i + 1]):
            headers = cells(line)
            rows = []
            i += 2
            while i < len(lines) and lines[i].startswith("|"):
                rows.append(cells(lines[i]))
                i += 1
            tables.append({"headers": headers, "rows": rows, "section": section})
            continue
        i += 1
    return tables


def find_table(tables, *needed, section=None):
    for t in tables:
        if all(h in t["headers"] for h in needed) and (section is None or t["section"] == section):
            return t
    return None


def table_dict(table, value_col):
    """{first-column value: cell of value_col}, backticks stripped from the key."""
    out = {}
    if table is None:
        return out
    ki, vi = 0, table["headers"].index(value_col)
    for row in table["rows"]:
        if len(row) > max(ki, vi):
            out[strip_ticks(row[ki])] = row[vi]
    return out


def first_token(cell):
    """The first backticked value of a cell, or the whole cell without backticks."""
    m = re.search(r"`([^`]*)`", cell)
    return m.group(1).strip() if m else cell.strip()


def is_placeholder(cell):
    """The value of the cell is a placeholder: the cell starts with `<`, also in backticks. An example in the
    explanation after the value does not count."""
    return cell.lstrip(" `").startswith("<")


def template_version(text):
    m = re.search(r"sofa-template-version:\s*(\d+)", text)
    return m.group(1) if m else None


class Repo:
    def __init__(self, root):
        self.root = Path(root)
        self.adlc = self.root / "docs" / "adlc.md"
        self.template = PLUGIN_ROOT / "templates" / "ADLC.md"
        self._tables = None
        self._adlc_text = None
        self._gh = None

    def adlc_text(self):
        if self._adlc_text is None:
            self._adlc_text = read_text(self.adlc) if self.adlc.exists() else ""
        return self._adlc_text

    def gh_status(self):
        """The exit code and the output of `gh auth status`. It runs 1 time, for the items gh-auth and operator-page."""
        if self._gh is None:
            self._gh = run([cmd_name("READINESS_GH", "gh"), "auth", "status"])
        return self._gh

    def tables(self):
        """Tables of docs/adlc.md, or of the template when docs/adlc.md is missing."""
        if self._tables is None:
            text = self.adlc_text() or (read_text(self.template) if self.template.exists() else "")
            self._tables = parse_tables(text)
        return self._tables

    def setup_values(self):
        """Section 1 values of docs/adlc.md. Empty when the file is missing: the
        template holds only placeholders, and the adlc item reports the file."""
        if not self.adlc.exists():
            return {}
        return table_dict(find_table(self.tables(), "Key", "Value", section="1"), "Value")

    def roles(self):
        return find_table(self.tables(), "Role", "Model")

    def tools_per_role(self):
        # The first column is "Tool of" (template 6) or "Role" (older files).
        if not self.adlc.exists():
            return {}
        return table_dict(find_table(self.tables(), "Tool", section="1"), "Tool")


# --- checks: each one returns a list of items ---

def check_claude(repo):
    items = []
    claude = cmd_name("READINESS_CLAUDE", "claude")
    rc, out = run([claude, "--help"])
    if rc == 127:
        items.append(item("claude-cli", "claude", "missing", out, "install Claude Code", True))
    else:
        lost = [f for f in ("--bg", "--autocompact") if f not in out]
        if lost:
            items.append(item("claude-cli", "claude", "wrong", f"claude --help has no {' '.join(lost)}",
                              "update Claude Code", True))
        else:
            items.append(item("claude-cli", "claude", "ok", "--bg and --autocompact exist"))

    settings_path = Path.home() / ".claude" / "settings.json"
    settings = {}
    if settings_path.exists():
        try:
            settings = read_json(settings_path)
        except ValueError as e:
            items.append(item("settings-json", "claude", "wrong", f"{settings_path}: {e}", "fix the JSON"))
            settings = {}

    if settings.get("autoCompactEnabled") is False:
        items.append(item("autocompact", "claude", "wrong", "autoCompactEnabled is false in ~/.claude/settings.json",
                          "set autoCompactEnabled to true, or remove it"))
    else:
        items.append(item("autocompact", "claude", "ok", "autoCompactEnabled is not false"))

    mode = settings.get("permissions", {}).get("defaultMode") if isinstance(settings.get("permissions"), dict) else None
    source = "~/.claude/settings.json"
    if mode is None:
        for name in ("settings.json", "settings.local.json"):
            p = repo.root / ".claude" / name
            if p.exists():
                try:
                    perms = read_json(p).get("permissions", {})
                    if isinstance(perms, dict) and perms.get("defaultMode"):
                        mode, source = perms["defaultMode"], f".claude/{name}"
                        break
                except ValueError:
                    pass
    if mode is None:
        items.append(item("permission-mode", "claude", "unknown", "no permissions.defaultMode in the settings",
                          "/auto-mode-setup"))
    elif mode in UNATTENDED_MODES:
        items.append(item("permission-mode", "claude", "ok", f"defaultMode {mode} in {source}"))
    else:
        items.append(item("permission-mode", "claude", "wrong", f"defaultMode {mode} in {source} needs a person",
                          "/auto-mode-setup"))

    advisor = settings.get("advisor")
    if isinstance(advisor, dict) and "enabled" in advisor:
        advisor = advisor["enabled"]
    elif "advisorEnabled" in settings:
        advisor = settings["advisorEnabled"]
    elif isinstance(settings.get("advisorModel"), str) and settings["advisorModel"].strip():
        advisor = True
    if advisor is None or isinstance(advisor, dict):
        items.append(item("advisor", "claude", "unknown", "no advisor key in ~/.claude/settings.json", "/advisor"))
    elif advisor:
        items.append(item("advisor", "claude", "ok", "advisor is on"))
    else:
        items.append(item("advisor", "claude", "wrong", "advisor is off", "/advisor"))
    items.append(inbound_item(repo))
    items.append(worktree_allow_item(repo))
    return items


def inbound_item(repo):
    """The item cross-session-inbound (PLAN-STORY-628): the effective crossSessionInbound value of Claude Code."""
    import importlib.machinery
    import importlib.util
    script = Path(__file__).resolve().parent / "sofa_inbound.py"
    try:
        loader = importlib.machinery.SourceFileLoader("sofa_inbound_readiness", str(script))
        spec = importlib.util.spec_from_loader(loader.name, loader)
        mod = importlib.util.module_from_spec(spec)
        loader.exec_module(mod)
    except (OSError, SyntaxError, ImportError, AttributeError):
        return item("cross-session-inbound", "claude", "unknown", "sofa_inbound.py is not beside readiness.py",
                    "update the sofa plugin")
    try:
        status, detail, fix = mod.item_for(mod.read_scopes(Path(main_folder(repo.root) or repo.root)))
    except Exception as err:  # the guard of run_checks, for 1 item
        return item("cross-session-inbound", "claude", "unknown",
                    "cannot check crossSessionInbound: %s" % type(err).__name__, "report the error")
    return item("cross-session-inbound", "claude", status, detail, fix)


def worktree_allow_item(repo):
    """The item enterworktree-allow (PLAN-STORY-1258, PLAN-STORY-1282): the 3 worktree entries of the main folder."""
    import importlib.machinery
    import importlib.util
    script = Path(__file__).resolve().parent / "sofa_worktree_allow.py"
    try:
        loader = importlib.machinery.SourceFileLoader("sofa_worktree_allow_readiness", str(script))
        spec = importlib.util.spec_from_loader(loader.name, loader)
        mod = importlib.util.module_from_spec(spec)
        loader.exec_module(mod)
    except (OSError, SyntaxError, ImportError, AttributeError):
        return item("enterworktree-allow", "claude", "unknown", "sofa_worktree_allow.py is not beside readiness.py",
                    "update the sofa plugin")
    try:
        status, detail, fix = mod.item_for(Path(main_folder(repo.root) or repo.root))
    except Exception as err:  # the guard of run_checks, for 1 item
        return item("enterworktree-allow", "claude", "unknown",
                    "cannot check the worktree entries: %s" % type(err).__name__, "report the error")
    return item("enterworktree-allow", "claude", status, detail, fix)


def code_folders(root):
    """Folders below root that hold code files, up to MAX_DEPTH, with the skips."""
    found = []
    for dirpath, dirnames, filenames in os.walk(root):
        rel = os.path.relpath(dirpath, root)
        depth = 0 if rel == "." else rel.count(os.sep) + 1
        dirnames[:] = sorted(d for d in dirnames
                             if not d.startswith(".") and d not in SKIP_FOLDERS and depth < MAX_DEPTH)
        if rel != "." and any(Path(f).suffix in CODE_SUFFIXES for f in filenames):
            found.append(rel)
    return found


def proofs_folder(repo):
    """The path parts of the row `Proofs folder` of docs/adlc.md, or () when no folder is to be skipped.

    PLAN-STORY-1269 (D-12657): the item `folder-routers` skips this folder and each folder below it, because nobody
    reads a router in each proof folder. The row counts only when docs/adlc.md has it: the template row never counts,
    so an empty file gives (). A value that is not a folder below the root (empty, `.`, an absolute path, or a path
    with `..`) also gives (), because it must not hide a code folder.
    """
    if not repo.adlc_text():
        return ()
    path = PurePosixPath(first_token(repo.setup_values().get("Proofs folder", "")))
    return () if path.is_absolute() or ".." in path.parts else path.parts


def check_repo(repo):
    items = []
    root = repo.root
    if (root / "CLAUDE.md").exists() or (root / "AGENTS.md").exists():
        items.append(item("root-claude-md", "repo", "ok", "root CLAUDE.md or AGENTS.md exists"))
    else:
        items.append(item("root-claude-md", "repo", "missing", "no CLAUDE.md or AGENTS.md at the root", "/init"))

    folders = code_folders(root)
    proofs = proofs_folder(repo)
    if proofs:
        folders = [f for f in folders if Path(f).parts[:len(proofs)] != proofs]
    without = [f for f in folders if not (root / f / "CLAUDE.md").exists()]
    if not folders:
        items.append(item("folder-routers", "repo", "ok", "no code folder below the root"))
    elif without:
        shown = ", ".join(without[:10]) + (" ..." if len(without) > 10 else "")
        items.append(item("folder-routers", "repo", "wrong", f"{len(without)} code folder(s) without CLAUDE.md: {shown}",
                          "designer, or /sofa:setup"))
    else:
        items.append(item("folder-routers", "repo", "ok", f"{len(folders)} code folder(s) have a CLAUDE.md"))

    long_routers = []
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = [d for d in dirnames if not d.startswith(".") and d not in SKIP_FOLDERS]
        if dirpath != str(root) and "CLAUDE.md" in filenames:
            n = len(read_text(Path(dirpath) / "CLAUDE.md").splitlines())
            if n > MAX_ROUTER_LINES:
                long_routers.append(f"{os.path.relpath(dirpath, root)}/CLAUDE.md ({n} lines)")
    if long_routers:
        items.append(item("router-length", "repo", "wrong", "over 30 lines: " + ", ".join(long_routers[:10]),
                          "shorten the router; move the detail to .claude/rules/"))
    else:
        items.append(item("router-length", "repo", "ok", "each router below the root is 30 lines or fewer"))

    if (root / ".gitignore").exists():
        items.append(item("gitignore", "repo", "ok", ".gitignore exists"))
    else:
        items.append(item("gitignore", "repo", "missing", "no .gitignore", "add a .gitignore for the stack"))

    exclude = root / ".git" / "info" / "exclude"
    if exclude.exists() and re.search(r"^\.sofa/?\s*$", read_text(exclude), re.M):
        items.append(item("git-exclude-sofa", "repo", "ok", ".git/info/exclude has .sofa/"))
    else:
        items.append(item("git-exclude-sofa", "repo", "missing", ".git/info/exclude has no .sofa/ line",
                          "echo .sofa/ >> .git/info/exclude"))

    claude_md = root / "CLAUDE.md"
    names_verify = claude_md.exists() and re.search(r"\bverify\b", read_text(claude_md), re.I)
    if (root / ".claude" / "skills" / "verify").exists():
        items.append(item("verify-skill", "repo", "ok", ".claude/skills/verify exists"))
    elif names_verify:
        items.append(item("verify-skill", "repo", "ok", "CLAUDE.md names how to verify"))
    else:
        items.append(item("verify-skill", "repo", "missing", "no .claude/skills/verify, and CLAUDE.md does not say verify",
                          "add a verify skill, or a verify line in CLAUDE.md"))
    items.append(check_review_contract(root))
    return items


# The paths that code-review:reviewing-prs reads, newest first.
CONTRACT_PATHS = (".claude/code-review/contract.md", ".claude/pr-flow/contract.md")


def default_branch(root):
    """The default branch on origin, as the local ref (origin/HEAD), or origin/main when the ref is not set."""
    rc, out = run(["git", "-C", str(root), "symbolic-ref", "--short", "refs/remotes/origin/HEAD"])
    return out.strip() if rc == 0 and out.strip() else "origin/main"


def check_review_contract(root):
    """The review contract counts only when the default branch on origin has it,
    because each session makes its worktree from origin/main. Reads the local
    origin ref and changes nothing: sofa:start fetches origin before this check."""
    branch = default_branch(root)
    for path in CONTRACT_PATHS:
        rc, _ = run(["git", "-C", str(root), "cat-file", "-e", f"{branch}:{path}"])
        if rc == 0:
            return item("review-contract", "repo", "ok", f"{branch} has {path}")
    local = [p for p in CONTRACT_PATHS if (root / p).exists()]
    if local:
        return item("review-contract", "repo", "wrong",
                    f"{local[0]} is in the working tree, but {branch} does not have it",
                    "land the contract on main through a PR")
    return item("review-contract", "repo", "missing",
                f"no review contract on {branch} ({CONTRACT_PATHS[0]})", "/code-review:setup")


def check_brains(repo):
    items = []
    registry = repo.root / ".claude" / "knowledge.json"
    graphs = {}
    if registry.exists():
        graphs = read_json(registry).get("graphs", {})
    try:
        _, backend, _ = selection(repo.root)
    except PlanFailure:
        backend = "invalid"
    for name, fix in BRAIN_FIX.items():
        if name == "roadmap" and backend != "product":
            continue
        entry = graphs.get(name)
        if entry is None:
            where = "" if registry.exists() else " (no .claude/knowledge.json)"
            items.append(item(f"brain-{name}", "brains", "missing", f"graph {name} not in the registry{where}", fix))
        elif "path" in entry and path_fault(entry["path"]):
            items.append(item(f"brain-{name}", "brains", "wrong", f"graph {name}: {path_fault(entry['path'])}", PATH_FIX))
        elif "path" in entry and not (repo.root / entry["path"]).is_dir():
            items.append(item(f"brain-{name}", "brains", "wrong", f"graph {name}: {entry['path']} is not a folder", fix))
        else:
            items.append(item(f"brain-{name}", "brains", "ok", f"graph {name} is in the registry"))
    return items


def check_team(repo):
    items = []
    if not repo.adlc.exists():
        items.append(item("adlc", "team", "missing", "no docs/adlc.md", "/sofa:setup", True))
    else:
        items.append(item("adlc", "team", "ok", "docs/adlc.md exists"))
        want = template_version(read_text(repo.template)) if repo.template.exists() else None
        have = template_version(repo.adlc_text())
        if want is None:
            items.append(item("adlc-version", "team", "unknown", f"no sofa-template-version in {repo.template}", ""))
        elif have == want:
            items.append(item("adlc-version", "team", "ok", f"sofa-template-version {have}"))
        else:
            items.append(item("adlc-version", "team", "wrong", f"sofa-template-version {have or 'absent'}, the template has {want}",
                              "/sofa:start migrates it", True))
        left = [k for k, v in repo.setup_values().items() if is_placeholder(v)]
        if left:
            items.append(item("adlc-placeholders", "team", "wrong", "placeholders left in section 1: " + ", ".join(left),
                              "/sofa:setup"))
        else:
            items.append(item("adlc-placeholders", "team", "ok", "no placeholder in section 1"))
        items.append(check_factory_machine(repo))

    rc, out = run([cmd_name("READINESS_CRONTAB", "crontab"), "-l"])
    if rc == 127:
        items.append(item("scheduler", "team", "unknown", out, "/sofa:setup scheduler"))
    elif "bg-watch check" in out:
        items.append(item("scheduler", "team", "ok", "crontab has the bg-watch check line"))
    else:
        items.append(item("scheduler", "team", "missing", "crontab -l has no bg-watch check line", "/sofa:setup scheduler"))

    db = Path(main_folder(repo.root) or repo.root) / ".sofa" / "state.db"
    if not db.exists():
        items.append(item("state-store", "team", "missing", "no .sofa/state.db", "sofa-state init"))
    else:
        try:
            con = open_read(db)
            con.execute("select name from sqlite_master limit 1")
            con.close()
            items.append(item("state-store", "team", "ok", ".sofa/state.db opens"))
        except sqlite3.Error as e:
            items.append(item("state-store", "team", "wrong", f".sofa/state.db: {e}", "sofa-state init"))
    return items


APP_SLUG = re.compile(r"[A-Za-z0-9](?:[A-Za-z0-9-]{0,98}[A-Za-z0-9])?")


def store_app_slug(repo):
    """The key machine.github-app.slug of the state store of this machine, read with open_read. None with no store file,
    no kv table or no value. Each other sqlite3.Error goes to the caller."""
    db = Path(main_folder(repo.root) or repo.root) / ".sofa" / "state.db"
    if not db.exists():
        return None
    con = open_read(db)
    try:
        row = con.execute("SELECT value FROM kv WHERE key = 'machine.github-app.slug'").fetchone()
    except sqlite3.OperationalError as e:
        if "no such table" in str(e):
            return None
        raise
    finally:
        con.close()
    value = (row[0] or "") if row else ""
    return value if isinstance(value, str) and APP_SLUG.fullmatch(value) else None


def check_factory_machine(repo):
    """A repository has 1 factory on 1 machine: the row Factory of docs/adlc.md section 1 names the slug of its
    GitHub App. ok when the row is absent or `none` (a team with no App), or names the slug of this machine. wrong,
    and it blocks the start, when the row names a slug and this machine has another slug or none, or when the state
    store cannot be read. It is a check and no lock: it makes no network call and changes no row of the store."""
    values = repo.setup_values()
    if "Factory" not in values:
        return item("factory-machine", "team", "ok", "docs/adlc.md has no Factory row")
    factory = first_token(values["Factory"])
    if factory.startswith("<"):
        return item("factory-machine", "team", "unknown", "the Factory row is a placeholder", "/sofa:setup")
    if factory.casefold() == "none":
        return item("factory-machine", "team", "ok", "the Factory row is none (a team with no App)")
    try:
        mine = store_app_slug(repo)
    except sqlite3.Error as e:
        return item("factory-machine", "team", "wrong", f"the state store cannot be read: {e}",
                    "make .sofa/state.db of the main folder readable (check its permissions and that it is a sofa store), "
                    "then run the check again", True)
    if mine is not None and mine.casefold() == factory.casefold():
        return item("factory-machine", "team", "ok", f"this machine is the factory {factory}")
    return item("factory-machine", "team", "wrong",
                f"this repository's factory is {factory}; this machine is {mine or 'not set up'}",
                "start the factory only on its machine (/sofa:setup, step 2.4)", True)


def check_github_app(repo):
    """The GitHub App of the team (STORY-148). Missing does not block: with no App the team acts as the person.
    Wrong blocks the start, because dispatch.sh and start stop on a broken App (PLAN-STORY-1097).

    Missing when the state store has no App values. Else it runs `sofa-github check --no-cache`, which calls
    GitHub for a new token and writes it to the token cache in .sofa/. This is the 1 write of readiness.py, in
    a file that is not tracked by git. The detail shows the login of the App and no path, no key and no token."""
    fix = "/sofa:setup (step 5.5)"
    db = Path(main_folder(repo.root) or repo.root) / ".sofa" / "state.db"
    if not db.exists():
        return item("github-app", "tools", "missing", "no GitHub App values in the state store", fix)
    command = cmd_name("READINESS_SOFA_GITHUB", str(PLUGIN_ROOT / "scripts" / "sofa-github"))
    rc, out = run([command, "--db", str(db), "check", "--no-cache"])
    lines = [l.strip() for l in out.splitlines() if l.strip()]
    if rc == 3:
        return item("github-app", "tools", "missing", "no GitHub App values in the state store", fix)
    if rc != 0:
        return item("github-app", "tools", "wrong", lines[-1] if lines else f"sofa-github check exit {rc}", fix, True)
    who = next((l.split(":", 1)[1].strip() for l in lines if l.startswith("login:")), "the App")
    perms = next((l for l in lines if l.startswith("permissions:")), "")
    detail = f"the team App {who} gets a token"
    if not re.search(r"\bworkflows=", perms):
        detail += ", no workflows permission"
    return item("github-app", "tools", "ok", detail)


def check_tools(repo):
    items = []
    rc, out = repo.gh_status()
    if rc == 0:
        items.append(item("gh-auth", "tools", "ok", "gh is logged in"))
    elif rc == 127:
        items.append(item("gh-auth", "tools", "missing", "gh is not installed", "install gh, then gh auth login", True))
    else:
        items.append(item("gh-auth", "tools", "wrong", out.strip().splitlines()[-1] if out.strip() else "gh auth status failed",
                          "gh auth login", True))

    items.append(check_github_app(repo))

    if shutil.which("npx"):
        items.append(item("npx", "tools", "ok", "npx is on the PATH (for ctx7)"))
    else:
        items.append(item("npx", "tools", "missing", "npx is not on the PATH, so ctx7 cannot run", "install Node.js"))

    for role, cell in repo.tools_per_role().items():
        value = first_token(cell)
        if value.startswith("<"):
            items.append(item(f"tool-{role}", "tools", "wrong", f"tools per role: {role} is a placeholder", "/sofa:setup"))
            continue
        if value.lower() in NOT_A_TOOL:
            items.append(item(f"tool-{role}", "tools", "ok", f"{role}: {value or 'none'}"))
            continue
        name = value.split()[0].lower()
        if name == "plan":
            items.append(item(f"tool-{role}", "tools", "ok",
                              f"{role}: Plan uses sofa-plan; roadmap-backend checks the selected workspace"))
        elif name not in CLI_TOOLS:
            items.append(item(f"tool-{role}", "tools", "unknown", f"{role}: {value} is not a command this script knows", ""))
        elif shutil.which(name):
            items.append(item(f"tool-{role}", "tools", "ok", f"{role}: {name} is on the PATH"))
        else:
            items.append(item(f"tool-{role}", "tools", "missing", f"{role}: {name} is not on the PATH", f"install {name}"))
    return items


def installed_plugins(claude):
    """Names of the enabled plugins from `claude plugin list`. None when the command fails."""
    rc, out = run([claude, "plugin", "list", "--json"])
    if rc == 127:
        return None
    try:
        data = json.loads(out)
        return {p["id"].split("@")[0] for p in data if p.get("enabled", True)}
    except (ValueError, KeyError, TypeError, AttributeError):
        pass
    rc, out = run([claude, "plugin", "list"])
    return set(re.findall(r"^\s*❯?\s*([\w.-]+)@", out, re.M))


def skill_names(roles):
    """The plugin or skill names of the Skills column, without duplicates."""
    if roles is None or "Skills" not in roles["headers"]:
        return []
    si = roles["headers"].index("Skills")
    names = []
    for row in roles["rows"]:
        if len(row) <= si:
            continue
        for part in strip_ticks(row[si]).split(","):
            part = re.sub(r"\s*\(.*\)\s*$", "", part.strip())
            if not part or part == "—":
                continue
            name = part.split(":")[0].strip()
            if name and name not in names:
                names.append(name)
    return names


def factory_skills():
    """The rows of references/factory-skills.txt: (rows, bad).

    rows is a list of (skill, source, license, commit). A row with no 4 words, or with a word that
    does not match its pattern, is not in rows: bad holds (line number, first word) for it. A missing
    file gives no rows and no bad row. The patterns keep a shell character out of a command that
    setup builds."""
    if not FACTORY_SKILLS_FILE.is_file():
        return [], []
    rows, bad = [], []
    for number, line in enumerate(read_text(FACTORY_SKILLS_FILE).splitlines(), 1):
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        words = line.split()
        if len(words) == 4 and all(re.fullmatch(p, w) for p, w in zip(FACTORY_WORD, words)):
            rows.append(tuple(words))
        else:
            bad.append((number, words[0]))
    return rows, bad


def branch_paths(root, branch):
    """{path: mode} of each file and link under .claude/skills and .agents/skills on the branch (1 git call)."""
    rc, out = run(["git", "-C", str(root), "ls-tree", "-r", branch, "--", ".claude/skills", ".agents/skills"])
    if rc != 0:
        return {}
    return {line.split("\t", 1)[1]: line.split()[0] for line in out.splitlines() if "\t" in line}


def check_factory_skills(repo):
    """1 item for each factory skill. ok when the default branch on origin has the skill, because
    each session makes its worktree from origin/main. Reads the local origin ref and changes nothing."""
    rows, bad = factory_skills()
    items = []
    if bad:
        lines = ", ".join(str(n) for n, _ in bad)
        items.append(item("factory-skills", "skills", "wrong",
                          f"references/factory-skills.txt has a row with a bad word (line {lines})",
                          "correct the row in the sofa plugin"))
    if not rows:
        return items
    root = repo.root
    branch = default_branch(root)
    on_branch = branch_paths(root, branch)
    fix = "/sofa:setup (step 2.5)"
    for name, source, _, commit in rows:
        id_ = f"skill-{name}"
        link = f".claude/skills/{name}"
        target = f".agents/skills/{name}/SKILL.md"
        copy_there = f"{link}/SKILL.md" in on_branch
        link_there = link in on_branch or any(path.startswith(f"{link}/") for path in on_branch)
        if copy_there or (link_there and target in on_branch):
            # The watcher needs the pinned restart protections, not only a skill file.
            # Read the same branch as the skill; an unmerged lockfile proves nothing.
            if name == "bg-watch":
                rc, out = run(["git", "-C", str(root), "show", "--no-show-signature", f"{branch}:skills-lock.json"])
                try:
                    locked = json.loads(out).get("skills", {}).get(name, {})
                except (ValueError, AttributeError):
                    locked = {}
                if (rc != 0 or not isinstance(locked, dict)
                        or locked.get("ref") != commit or locked.get("source") != source):
                    items.append(item(id_, "skills", "wrong",
                                      f"bg-watch on {branch} does not match the factory-skills.txt pin", fix))
                    continue
            items.append(item(id_, "skills", "ok", f"{branch} has {link}"))
        elif on_branch.get(link) == "120000":
            items.append(item(id_, "skills", "wrong", f"the link {link} has no target on {branch}", fix))
        elif (root / link / "SKILL.md").exists():
            items.append(item(id_, "skills", "wrong",
                              f"{name} is only in the working tree, and {branch} does not have it", fix))
        elif (Path.home() / ".claude" / "skills" / name / "SKILL.md").exists():
            items.append(item(id_, "skills", "wrong",
                              f"{name} is only a personal skill: the project and other machines do not have it", fix))
        else:
            items.append(item(id_, "skills", "missing", f"no copy of {name} (source {source})", fix))
    return items


SHARED_SKILL = re.compile(r"skills/([a-z0-9][a-z0-9-]*)")


def shared_skill_item(root, entry):
    """The item of 1 `skills/<name>` entry of the Skills column: a skill that the repository writes
    itself, in the folder skills/ of the main folder (system design: COMPONENT-19). dispatch.sh names
    its SKILL.md in the start prompt of the role, so the file must be there. The form `skills/` is the
    only mark: a plain name stays a plugin or an installed skill, also when skills/ has a folder of
    that name. The item does not block a start, because dispatch.sh leaves a file that is not there
    out of the prompt."""
    column = "the Skills column of docs/adlc.md"
    found = SHARED_SKILL.fullmatch(entry)
    if not found:
        return item(f"shared-skill-{entry[len('skills/'):]}", "skills", "wrong",
                    f"{entry} is not skills/<name> with a-z, 0-9 and -", f"correct the name in {column}")
    name = found.group(1)
    if (root / "skills" / name / "SKILL.md").is_file():
        return item(f"shared-skill-{name}", "skills", "ok", f"the repository has {entry}/SKILL.md")
    return item(f"shared-skill-{name}", "skills", "missing", f"no file {entry}/SKILL.md in the repository",
                f"add {entry}/SKILL.md, or remove {entry} from {column}")


def check_skills(repo):
    items = []
    plugins = installed_plugins(cmd_name("READINESS_CLAUDE", "claude"))
    names = skill_names(repo.roles())
    home_skills = Path.home() / ".claude" / "skills"
    repo_skills = repo.root / ".claude" / "skills"
    rows, bad = factory_skills()
    factory = {row[0] for row in rows} | {word for _, word in bad}
    if not names:
        items.append(item("skills", "skills", "unknown", "no Skills column in the roles table", ""))
        return items
    for name in names:
        if name.startswith("skills/"):
            items.append(shared_skill_item(repo.root, name))
            continue
        if name in BUILT_IN_SKILLS or name in factory:
            continue
        as_skill = (home_skills / name).exists() or (repo_skills / name).exists()
        if name in OWN_SKILLS and (as_skill or (plugins and "sofa" in plugins)):
            continue
        if as_skill or (plugins is not None and name in plugins):
            items.append(item(f"skill-{name}", "skills", "ok", f"{name} is installed"))
        elif plugins is None:
            items.append(item(f"skill-{name}", "skills", "unknown", f"claude plugin list did not run, and no skill folder {name}",
                              f"claude plugin install {name}"))
        else:
            items.append(item(f"skill-{name}", "skills", "missing", f"{name} is not an enabled plugin, and no skill folder",
                              f"claude plugin install {name}"))
    return items


# --- the human team: shared with scripts/sofa-people, which imports these functions ---

PERSON_TAG_KEYS = ("role", "owns", "escalates-to", "slack", "slack-id", "github")


PATH_FIX = "set the path of the graph in .claude/knowledge.json to a folder of the repository"


def path_fault(path):
    """Why sofa does not read the registry path of a graph, or None. The rule is the rule of `check_path` of the
    knowledge plugin. The text does not hold the path, because the path can name a folder of the machine."""
    if not isinstance(path, str):
        return "its path in .claude/knowledge.json is not a text"
    if path.startswith("/") or ".." in Path(path).parts:
        return "its path in .claude/knowledge.json goes out of the repository"
    return None


def knowledge_graph(root):
    """The entry of the graph knowledge in the registry, or None. The entry can have a wrong type."""
    registry = Path(root) / ".claude" / "knowledge.json"
    return read_json(registry).get("graphs", {}).get("knowledge") if registry.exists() else None


def knowledge_entry(root):
    """(path, None) for the knowledge brain of the registry, (None, cause) when its path is refused, and (None, None)
    when the registry names no knowledge brain. An empty path names no brain."""
    entry = knowledge_graph(root)
    if not isinstance(entry, dict) or entry.get("path", "") == "":
        return None, None
    fault = path_fault(entry["path"])
    return (None, f"graph knowledge: {fault}") if fault else (entry["path"], None)


def knowledge_path(root):
    """The registry path of the knowledge brain (for example docs/wiki/bundle), or None. None also for a refused path:
    a caller that says why uses knowledge_entry."""
    return knowledge_entry(root)[0]


BRANCH_FIX = "set the key branch of the graph knowledge in .claude/knowledge.json to a branch name or null"


def knowledge_ref(root):
    """(ref, own branch, fault): the ref of origin that holds the person pages. The key branch of the graph knowledge
    names the branch (ADR-0060). With no key, or with null, the ref is the default branch and there is no own branch.
    Each other value that is not a name gives only the fault. Call it after knowledge_entry, which gives a path."""
    branch = knowledge_graph(root).get("branch")
    if branch is None:
        return default_branch(root), None, None
    if not isinstance(branch, str) or not branch.strip():
        return None, None, "the branch key of the graph knowledge in .claude/knowledge.json is not a branch name or null"
    return f"origin/{branch.strip()}", branch.strip(), None


def ref_readable(root, ref):
    """git can read the commit of the local ref."""
    return run(["git", "-C", str(root), "rev-parse", "--verify", "--quiet", f"{ref}^{{commit}}"])[0] == 0


def frontmatter(path):
    """The keys of a page that the save code wrote: scalars, and the block lists tags, aliases and sources."""
    return page_data(read_text(path))


# The key `resource` of an item of `sources`: at the start of a line of the item, or in braces.
SOURCE_KEY = re.compile(r"""(?:- |  )resource:\s*(.*)""")
SOURCE_BRACE = re.compile(r"""[{,]\s*([a-z_]+):\s*('(?:[^']|'')*'|"(?:[^"\\]|\\.)*"|[^,}]*)""")


def page_data(text):
    """The keys of the frontmatter of the text of a page, as frontmatter() gives them."""
    if not text.startswith("---\n"):
        return {}
    data, key = {}, None
    for line in text[4:].split("\n---", 1)[0].splitlines():
        if line.startswith("- ") and key in ("tags", "aliases", "sources"):
            if key != "sources":
                data[key].append(line[2:].strip().strip("'\""))
        elif re.match(r"^[a-z_]+:", line):
            key, _, value = line.partition(":")
            data[key] = [] if value.strip() == "" else value.strip().strip("'\"")
        elif not line.startswith(" "):
            key = None
        if key == "sources" and isinstance(data[key], list):
            found = (next((v for k, v in SOURCE_BRACE.findall(line) if k == "resource"), "") if line.startswith("- {")
                     else (SOURCE_KEY.fullmatch(line) or ["", ""])[1])
            if value := found.strip().strip("'\""):
                data[key].append(value)
    return data


def person_pages(bundle):
    """Each Entity page with entity_kind person: slug, name, aliases, sources, owns, and 1 field for each other tag."""
    people = (person_from(page.stem, frontmatter(page)) for page in sorted((Path(bundle) / "entities").glob("*.md")))
    return [p for p in people if p]


def person_from(slug, data):
    """The person of 1 page, from the keys of its frontmatter, or None for a page that is no person page."""
    if data.get("entity_kind") != "person":
        return None
    person = {"slug": slug, "name": data.get("title", slug), "owns": [],
              "aliases": data.get("aliases", []), "sources": data.get("sources", [])}
    for tag in data.get("tags", []):
        key, sep, value = tag.partition(":")
        if sep and key == "owns":
            person["owns"].append(value)
        elif sep and key in PERSON_TAG_KEYS:
            person[key.replace("-", "_")] = value
    return person


def git_bytes(root, *args, stdin=b""):
    """The output of a git command as bytes, or None when git fails, is not there, or needs more than 30 s. `run` gives
    text, and the size of an object is in bytes, so `run` cannot read the output of `git cat-file --batch`."""
    try:
        p = subprocess.run(["git", "-C", str(root), *args], input=stdin, capture_output=True, timeout=30)
    except (OSError, subprocess.TimeoutExpired):
        return None
    return p.stdout if p.returncode == 0 else None


def branch_person_pages(root, branch, path):
    """The person pages of <branch>:<path>/entities. The pages are the record of the human team (the state store holds
    a read copy), and a page that is only in the working tree of this folder is in no other clone of the repository.
    An empty list when git cannot read that folder on the branch (no origin, or no such folder)."""
    folder = f"{branch}:{path.strip('/')}/entities"
    # -z: git quotes a file name with a letter that is not ASCII in its default output, so a page would not be read.
    names = []
    for line in (git_bytes(root, "ls-tree", "-z", folder) or b"").split(b"\0"):
        head, _, name = line.partition(b"\t")
        if name.endswith(b".md") and head.split()[1] == b"blob":
            names.append((name.decode("utf-8", "replace"), head.split()[2]))
    if not names:
        return []
    names.sort()
    out = git_bytes(root, "cat-file", "--batch", stdin=b"".join(oid + b"\n" for _, oid in names)) or b""
    people, at = [], 0
    for name, oid in names:  # git answers in the order of the request: "<oid> blob <size>", the bytes, a new line
        end = out.find(b"\n", at)
        if end < 0:  # git failed, or its output is cut
            break
        head, at, text = out[at:end].split(), end + 1, ""
        if head[:2] == [oid, b"blob"]:
            size = int(head[2])
            text = out[at:at + size].decode("utf-8", "replace").replace("\r\n", "\n").replace("\r", "\n")
            at += size + 1
        people.append(person_from(name[:-3], page_data(text)))
    return [p for p in people if p]


# --- the human team in the state store: the table people of sofa_state.py, a read copy of the person pages ---

# The kv key that says that the table people holds the human team. sofa_state.py has the same name and sets the key.
PEOPLE_SYNCED = "people.synced_at"
PEOPLE_TEXTS = ("role", "escalates_to", "slack", "slack_id", "github")
PEOPLE_LISTS = ("owns", "aliases", "sources")


def store_path(root):
    """The state store of ROOT, as sofa-state finds it: $SOFA_STATE_DB, else .sofa/state.db of the main folder. None
    outside a git repository with no $SOFA_STATE_DB."""
    if os.environ.get("SOFA_STATE_DB"):
        return Path(os.environ["SOFA_STATE_DB"])
    folder = main_folder(root)
    return Path(folder) / ".sofa" / "state.db" if folder else None


def teams_ids(con):
    """The Teams ID (Entra object ID) of each person that has one, by slug: the column people.teams_id, else the kv key
    chat.entra.<slug> of an earlier version. CON can be a connection of open_read, on a store that does not have the column yet."""
    old = "chat.entra."
    ids = {key[len(old):]: value for key, value in con.execute(
        "SELECT key, value FROM kv WHERE substr(key, 1, ?) = ?", (len(old), old)) if value}
    if "teams_id" in [row[1] for row in con.execute("PRAGMA table_info(people)")]:
        ids.update(con.execute("SELECT slug, teams_id FROM people WHERE teams_id IS NOT NULL").fetchall())
    return ids


def store_teams_ids(db):
    """teams_ids of the state store DB, read with open_read. Empty with no store file or no kv table."""
    if db is None or not Path(db).is_file():
        return {}
    con = open_read(db)
    try:
        return teams_ids(con)
    except sqlite3.OperationalError as e:
        if "no such table" in str(e):
            return {}
        raise
    finally:
        con.close()


def store_people(db):
    """The human team of the state store DB, in the form and the order of person_pages, from 1 query with open_read: no
    git call and no page read. None when the store does not hold the team: no file, or a store that has no key
    PEOPLE_SYNCED (a new store, or a store of an earlier version). The caller then reads the person pages. An empty
    list is a team with no person. Each other sqlite3.Error goes to the caller."""
    if db is None or not Path(db).is_file():
        return None
    con = open_read(db)
    try:
        if con.execute("SELECT 1 FROM kv WHERE key = ?", (PEOPLE_SYNCED,)).fetchone() is None:
            return None
        columns = ("slug", "name", *PEOPLE_TEXTS, *PEOPLE_LISTS)
        rows = [dict(zip(columns, row)) for row in con.execute(f"SELECT {', '.join(columns)} FROM people")]
    except sqlite3.OperationalError as e:
        if "no such table" in str(e):
            return None
        raise
    finally:
        con.close()
    people = []
    # The order of person_pages is the order of the page files, so `a-b.md` is before `a.md`.
    for row in sorted(rows, key=lambda r: r["slug"] + ".md"):
        person = {"slug": row["slug"], "name": row["name"], **{k: json.loads(row[k] or "[]") for k in PEOPLE_LISTS}}
        person.update({k: row[k] for k in PEOPLE_TEXTS if row[k] is not None})
        people.append(person)
    return people


ANSI_CODE = re.compile(r"\x1b\[[0-9;]*m")
GH_ACCOUNT = re.compile(r"(Logged in to|Failed to log in to|Timeout trying to log in to) (\S+)(?: (?:account|as) (\S+))?")
# ASCII letters, digits and dashes, and at the end of the login of a managed user an underscore and the short code
# of the enterprise (3 to 8 letters and digits). 39 characters at most, with the short code.
GH_LOGIN = re.compile(r"(?=.{1,39}\Z)[A-Za-z0-9](?:[A-Za-z0-9-]*[A-Za-z0-9])?(?:_[A-Za-z0-9]{3,8})?")


def gh_person(out):
    """The active account of a person in the output of `gh auth status`, or None.

    gh 2.40 and later print `Logged in to <host> account <login> (<source>)`, then `- Active account: true` or `false`,
    for each account, with the active account of each host first. A failed account gives `Failed to log in to ...` or
    `Timeout trying to log in to ...`, with `account <login>`, or with `using token (<source>)` and no login. Each of
    these lines opens an account, so its active line does not go to the account before it, and a failed account never
    counts. gh before 2.40 prints `Logged in to <host> as <login> (<source>)`, 1 account for each host and no active
    line, so that account is active. The active account of github.com wins; with no github.com account, the 1 active
    account. None also for an App login (`[bot]`), because the GitHub person is a person, and for each other text
    that is not a GitHub login, because the report prints the login."""
    accounts = []
    for line in ANSI_CODE.sub("", out).splitlines():
        m = GH_ACCOUNT.search(line)
        if m:
            accounts.append({"ok": m.group(1) == "Logged in to" and bool(m.group(3)), "host": m.group(2),
                             "login": m.group(3), "active": True})
        elif accounts and "Active account:" in line:
            accounts[-1]["active"] = line.split("Active account:", 1)[1].strip() == "true"
    active = [a for a in accounts if a["ok"] and a["active"]]
    pick = [a for a in active if a["host"] == "github.com"] or (active if len(active) == 1 else [])
    return pick[0]["login"] if pick and GH_LOGIN.fullmatch(pick[0]["login"]) else None


def operator_page(repo, path, pages):
    """The person who starts the team has a person page: 1 person page on the branch of origin that the registry names
    for the knowledge graph, else on its default branch, has the tag github:<login>, where the login is the active
    account of gh auth status. `pages` are the person pages of the working tree.

    It does not block the start: the team gets it as a pending task, and hitl posts with no mention until the page
    is on that branch. A team session has no account of a person (ADR-0007), so the item is unknown there. The case of the
    letters does not count, because GitHub does not use it in a login."""
    who, source = gh_person(repo.gh_status()[1]), "the active account of gh auth status"
    if who is None:
        return item("operator-page", "human", "unknown",
                    "gh auth status names no active account of a person",
                    "gh auth login, in the session of the person")
    ref, own, fault = knowledge_ref(repo.root)
    if fault:
        return item("operator-page", "human", "unknown", fault, BRANCH_FIX)
    if own:
        if not ref_readable(repo.root, ref):
            return item("operator-page", "human", "unknown", f"cannot read {ref}", "git fetch origin")
        local_fix = no_page_fix = f"/sofa:setup (step 6 saves the page to the branch {own}), then git fetch origin"
    else:
        local_fix = "merge the PR of /sofa:setup step 6, then git fetch origin"
        no_page_fix = "/sofa:setup (step 6, scripts/sofa-people); when its PR is open, merge it, then git fetch origin"

    def tagged(page):
        return page.get("github", "").casefold() == who.casefold()

    page = next((p for p in branch_person_pages(repo.root, ref, path) if tagged(p)), None)
    if page:
        return item("operator-page", "human", "ok",
                    f"{ref} has {path}/entities/{page['slug']}.md with the tag github:{page['github']} ({source})")
    local = next((p for p in pages if tagged(p)), None)
    if local:
        return item("operator-page", "human", "missing",
                    f"{path}/entities/{local['slug']}.md has the tag github:{who} only in the working tree, not on {ref}",
                    local_fix)
    return item("operator-page", "human", "missing",
                f"no person page of {path} on {ref} has the tag github:{who}, {source}",
                no_page_fix)


def local_env_value(root, name):
    """The variable NAME from the environment, else from the env block of .claude/settings.local.json (git ignores it)."""
    if os.environ.get(name):
        return os.environ[name]
    local = Path(root) / ".claude" / "settings.local.json"
    return read_json(local).get("env", {}).get(name) if local.exists() else None


def slack_token(root):
    """SLACK_BOT_TOKEN from the environment, else from the env block of .claude/settings.local.json (git ignores it)."""
    return local_env_value(root, "SLACK_BOT_TOKEN")


def slack_app_token(root):
    """SLACK_APP_TOKEN (the app-level token of Socket Mode) from the same 2 places as slack_token."""
    return local_env_value(root, "SLACK_APP_TOKEN")


SOCKET_FIX = ("in the Slack app: turn on Socket Mode, make an app-level token with the scope connections:write, "
              "subscribe the bot events message.channels, message.groups, reaction_added and reaction_removed "
              "(sofa-slack manifest prints them), and install the app again; then add SLACK_APP_TOKEN to the env "
              "block of .claude/settings.local.json of the main folder")


def check_slack_socket(repo):
    """The item slack-socket: the listener of the Slack watch needs the app-level token. It never prints the value."""
    slack = first_token(repo.setup_values().get("Slack", "none"))
    if not repo.adlc.exists() or slack.startswith("<"):
        return item("slack-socket", "human", "unknown", "the Slack value of docs/adlc.md is not set; see the item slack", "/sofa:setup")
    if slack.lower() == "none":
        return item("slack-socket", "human", "ok", "Slack is none")
    token = slack_app_token(repo.root)
    if not token:
        return item("slack-socket", "human", "missing",
                    "Slack " + slack + ", but SLACK_APP_TOKEN is not in the environment or .claude/settings.local.json", SOCKET_FIX)
    if not token.startswith("xapp-"):
        return item("slack-socket", "human", "wrong",
                    "SLACK_APP_TOKEN is not an app-level token (it must start with xapp-)", SOCKET_FIX)
    return item("slack-socket", "human", "ok", "SLACK_APP_TOKEN is set")


def check_human(repo):
    items = []
    slack = first_token(repo.setup_values().get("Slack", "none"))
    if not repo.adlc.exists():
        items.append(item("slack", "human", "unknown", "no docs/adlc.md, so no Slack value", "/sofa:setup"))
    elif slack.startswith("<"):
        items.append(item("slack", "human", "wrong", "Slack value is a placeholder", "/sofa:setup"))
    elif slack.lower() == "none":
        items.append(item("slack", "human", "ok", "Slack is none"))
    elif slack_token(repo.root):
        items.append(item("slack", "human", "ok", f"Slack {slack}, SLACK_BOT_TOKEN is set"))
    else:
        items.append(item("slack", "human", "missing",
                          f"Slack {slack}, but SLACK_BOT_TOKEN is not in the environment or .claude/settings.local.json",
                          "add SLACK_BOT_TOKEN to the env block of .claude/settings.local.json"))
    items.append(check_slack_socket(repo))
    items.append(check_teams(repo))
    items.append(check_chat_adapter(repo))
    items.append(check_floor_config(repo))
    items.append(check_board_config(repo))
    items.append(check_definition_of_done(repo))
    items.append(check_token_usage(repo))

    path, fault = knowledge_entry(repo.root)
    if not path:
        cause, fix = (fault, PATH_FIX) if fault else ("no knowledge brain in the registry", "/knowledge:setup")
        items += [item(i, "human", "unknown", cause, fix) for i in ("people-page", "operator-page")]
        return items
    brain = repo.root / path
    pages = person_pages(brain)
    if pages:
        items.append(item("people-page", "human", "ok", f"{path} has a person page"))
    elif (brain / "people").is_dir() or (brain / "people.md").exists():
        # The roles read the team with sofa-people list, which reads only Entity person pages.
        items.append(item("people-page", "human", "wrong",
                          f"{path} has the old people/ form, which sofa-people list does not read",
                          "/sofa:setup (step 6, scripts/sofa-people)"))
    else:
        items.append(item("people-page", "human", "missing",
                          f"{path} has no person page (an Entity with entity_kind: person)",
                          "/sofa:setup (step 6, scripts/sofa-people)"))
    items.append(operator_page(repo, path, pages))
    return items


FLOOR_FIX = "/sofa:setup (step 5.7)"
FLOOR_IGNORED = ("git ignores .claude/sofa-floor.json, so a fresh clone or another machine has no floor configuration; "
                 "git check-ignore -v .claude/sofa-floor.json shows the rule")


def check_floor_config(repo):
    """The floor configuration `.claude/sofa-floor.json` of the main folder: ok when the strict reader of sofa-state
    reads it, missing with no file, wrong with the message of the reader. It never blocks the start: with no file the
    floor views and the operating loop are off, and the rest of the team runs. It loads sofa-state as a module and
    calls its reader, so it opens no store and makes no file."""
    import importlib.machinery
    import importlib.util
    main = main_folder(repo.root)
    path = Path(main or repo.root) / ".claude" / "sofa-floor.json"
    if not path.exists():
        return item("floor-config", "team", "missing",
                    "no .claude/sofa-floor.json: the floor views and the operating loop are off", FLOOR_FIX)
    script = Path(__file__).resolve().parent / "sofa-state"
    try:
        loader = importlib.machinery.SourceFileLoader("sofa_state_readiness", str(script))
        spec = importlib.util.spec_from_loader(loader.name, loader)
        mod = importlib.util.module_from_spec(spec)
        loader.exec_module(mod)
    except (OSError, SyntaxError, ImportError):
        return item("floor-config", "team", "unknown", "sofa-state is not beside readiness.py", "update the sofa plugin")
    try:
        sets = mod.read_floor_config(str(path), ".claude/sofa-floor.json")
    except mod.UsageError as err:
        return item("floor-config", "team", "wrong", str(err), FLOOR_FIX)
    # PLAN-STORY-756: exit 0 means that a rule ignores the file. With no --no-index, git does not report a file in
    # the index, so a file that git tracks is ok.
    if main and run(["git", "-C", main, "check-ignore", "-q", ".claude/sofa-floor.json"])[0] == 0:
        return item("floor-config", "team", "wrong", FLOOR_IGNORED, FLOOR_FIX)
    # PLAN-STORY-667 (design 6): a revision 1 file is ok, with a note that names the move to revision 2.
    note = "" if "baseline" in sets else "; revision 1; sofa-state floor migrate gives revision 2"
    return item("floor-config", "team", "ok", ".claude/sofa-floor.json passes the strict reader" + note)


BOARD_FIX = "/sofa:setup (step 5.8)"


def check_board_config(repo):
    """The Board configuration `.claude/sofa-board.json` of the main folder (slice G of the sofa Board). `missing` with no
    file (the Board is off); `wrong` when the strict reader of `sofa_board.py` refuses the file, or when the selected
    roadmap backend is not Plan (the Board reads only Plan); `unknown` when `sofa_board.py` is not beside readiness.py, or
    the backend cannot be read; `ok` otherwise. It never blocks the start. It reads the file only: it makes no Plan or
    GitHub call and writes no file, because `roadmap-backend` already checks Plan, and the ids of the file against the
    roadmap are the job of `sofa-board check`."""
    import importlib.machinery
    import importlib.util
    main = Path(main_folder(repo.root) or repo.root)
    if not (main / ".claude" / "sofa-board.json").exists():
        return item("board-config", "team", "missing",
                    "no .claude/sofa-board.json: the Board (the product dashboard) is off", BOARD_FIX)
    script = Path(__file__).resolve().parent / "sofa_board.py"
    try:
        loader = importlib.machinery.SourceFileLoader("sofa_board_readiness", str(script))
        spec = importlib.util.spec_from_loader(loader.name, loader)
        mod = importlib.util.module_from_spec(spec)
        loader.exec_module(mod)
    except (OSError, SyntaxError, ImportError):
        return item("board-config", "team", "unknown", "sofa-board is not beside readiness.py", "update the sofa plugin")
    try:
        mod.read_config(str(main))
    except mod.BoardError as err:
        return item("board-config", "team", "wrong", str(err), BOARD_FIX)
    try:
        backend = selection(main, known_main=True)[1]
    except PlanFailure as err:
        return item("board-config", "team", "unknown", "cannot read the roadmap backend: %s" % err,
                    "see the item roadmap-backend")
    if backend != "plan":
        return item("board-config", "team", "wrong", "the Board reads the Plan roadmap, and the Roadmap backend is %s" % backend,
                    "select Plan (/sofa:setup, step 2.4), then run /sofa:setup step 5.8 again")
    return item("board-config", "team", "ok", ".claude/sofa-board.json passes the strict reader, and Plan is selected")


DOD_FIX = "/sofa:setup (step 5.9)"


def check_definition_of_done(repo):
    """The Definition of done file that the Board reads (slice H of the sofa Board): the file that `gates.file` of
    `.claude/sofa-board.json` names, else the one that the row `Done checklist file` of docs/adlc.md names. `missing` when
    neither names a file; `wrong` when the row is a placeholder, the file cannot be read, or the strict reader of
    `sofa_board.py` refuses it; `unknown` when `sofa_board.py` is not beside readiness.py; `ok` otherwise. With no Board
    file the row alone decides, and a Board file that the reader refuses is the job of `board-config`. It never blocks the
    start, makes no Plan or GitHub call, and writes no file."""
    import importlib.machinery
    import importlib.util
    main = Path(main_folder(repo.root) or repo.root)
    script = Path(__file__).resolve().parent / "sofa_board.py"
    try:
        loader = importlib.machinery.SourceFileLoader("sofa_board_readiness_dod", str(script))
        spec = importlib.util.spec_from_loader(loader.name, loader)
        mod = importlib.util.module_from_spec(spec)
        loader.exec_module(mod)
    except (OSError, SyntaxError, ImportError):
        return item("definition-of-done", "team", "unknown", "sofa-board is not beside readiness.py", "update the sofa plugin")
    cfg = json.loads(json.dumps(mod.DEFAULTS))
    if (main / ".claude" / "sofa-board.json").exists():
        try:
            cfg = mod.read_config(str(main))
        except mod.BoardError:
            pass  # the item board-config reports it; the row of the ADLC decides here
    try:
        path, source = mod.checklist_path(cfg, str(main))
        if path is None:
            return item("definition-of-done", "team", "missing",
                        "the row `Done checklist file` of docs/adlc.md is none or absent, and .claude/sofa-board.json sets no gates.file: "
                        "the Board shows no Definition of done", DOD_FIX)
        mod.load_gates_doc(str(main), cfg)
    except mod.BoardError as err:
        return item("definition-of-done", "team", "wrong", str(err), DOD_FIX)
    return item("definition-of-done", "team", "ok",
                "%s passes the strict reader (from %s)" % (path, "docs/adlc.md" if source == "adlc" else ".claude/sofa-board.json"))


USAGE_FIX = ("check that the sofa mod (hooks/register.tsx) runs sofa-state usage scan at each turn end in each team "
             "session: its errors go to the debug log as `sofa: heartbeat:` lines")


def show_utc(at):
    """2026-12-01T10:00:00Z -> 2026-12-01 10:00 UTC."""
    return f"{at[:10]} {at[11:16]} UTC" if isinstance(at, str) and len(at) >= 16 else str(at)


def check_token_usage(repo):
    """The token usage of the team (PR 0, floor data). The Stop hook of the sofa mod runs `sofa-state usage scan` at
    each turn end; with no scan the cost card of the floor is empty (a second factory: heartbeats and 0 calls). ok with
    no heartbeat (no team session ran), or with an API call in the 24 h before the last heartbeat. wrong otherwise,
    with the count of the session logs of the scan. It compares 2 times of the store and no wall clock, reads the store
    with open_read, and never blocks the start, because the team works with no usage data."""
    db = Path(main_folder(repo.root) or repo.root) / ".sofa" / "state.db"
    if not db.exists():
        return item("token-usage", "team", "unknown", "no state store, so no team session ran here", "sofa-state init")
    try:
        con = open_read(db)
        try:
            beat = con.execute("SELECT MAX(at) FROM heartbeats").fetchone()[0]
            logs = con.execute("SELECT COUNT(*) FROM usage_logs").fetchone()[0]
            last = con.execute("SELECT MAX(at) FROM usage_calls").fetchone()[0]
        finally:
            con.close()
    except sqlite3.Error:
        return item("token-usage", "team", "unknown", "the state store cannot be read for its usage tables",
                    "sofa-state init")
    if not beat:
        return item("token-usage", "team", "ok", "no team session has sent a heartbeat")
    try:
        since = (datetime.strptime(beat[:19], "%Y-%m-%dT%H:%M:%S") - timedelta(hours=24)).strftime("%Y-%m-%dT%H:%M:%SZ")
    except ValueError:
        return item("token-usage", "team", "unknown", "the last heartbeat has no time of the store form", USAGE_FIX)
    if last and last >= since:
        return item("token-usage", "team", "ok", f"the last API call is of {show_utc(last)}")
    if not logs:
        detail = (f"team sessions ran (the last heartbeat is of {show_utc(beat)}), but no session log is registered "
                  "for the usage scan, so the floor has no cost data")
    else:
        detail = (f"{logs} session log{'s are' if logs != 1 else ' is'} registered, but the usage scan recorded no API "
                  f"call in the 24 h before the last heartbeat ({show_utc(beat)}), so the floor has no cost data")
    return item("token-usage", "team", "wrong", detail, USAGE_FIX)


TEAMS_FIX = "/sofa:setup (step 5b)"
CHAT_TIMEOUT = 60


def chat_call(script, root, db, *args):
    """Run sofa-chat ARGS on the store DB. (exit code, stdout, stderr), or None on a timeout or an OS error."""
    env = dict(os.environ, SOFA_STATE_DB=str(db))
    try:
        done = subprocess.run([sys.executable, str(script), *args, "--root", str(root)], cwd=str(root), env=env,
                              capture_output=True, text=True, stdin=subprocess.DEVNULL, timeout=CHAT_TIMEOUT)
    except (OSError, subprocess.TimeoutExpired):
        return None
    return done.returncode, done.stdout, done.stderr


def check_teams(repo):
    """The Teams mailbox of sofa-chat (product-messenger). It blocks the start only when the target is teams.

    ok with no call when the state store does not exist, so readiness never makes a store. unknown, and it does
    not block, when sofa-chat is not beside this script, or show fails, or a call times out."""
    db = Path(main_folder(repo.root) or repo.root) / ".sofa" / "state.db"
    if not db.exists():
        return item("teams", "human", "ok", "Teams is not set up")
    script = Path(__file__).resolve().parent / "sofa-chat"
    if not script.is_file():
        return item("teams", "human", "unknown", "sofa-chat is not beside readiness.py", "update the sofa plugin")
    shown = chat_call(script, repo.root, db, "show")
    try:
        if shown is None or shown[0] != 0:
            raise ValueError
        show = json.loads(shown[1])
        if not isinstance(show, dict):
            raise ValueError
    except ValueError:
        last = [l for l in (shown[2] if shown else "sofa-chat show timed out").splitlines() if l.strip()]
        return item("teams", "human", "unknown", last[-1].strip() if last else "sofa-chat show failed")
    if not show.get("teams"):
        return item("teams", "human", "ok", "Teams is not set up")
    blocks = show.get("target") == "teams"
    checked = chat_call(script, repo.root, db, "check")
    if checked is None:
        return item("teams", "human", "unknown", "sofa-chat check did not end in 60 s", TEAMS_FIX)
    rc, out, err = checked
    if rc == 0:
        return item("teams", "human", "ok", "sofa-chat check passed: product-messenger reads the Teams mailbox")
    status = {3: "missing", 1: "wrong"}.get(rc)
    first = next((l[len("FAIL "):].strip() for l in out.splitlines() if l.startswith("FAIL ")), None)
    if first:
        detail, _, fix = first.rpartition(": ")
        detail, fix = (detail, fix) if detail else (first, TEAMS_FIX)
    else:
        lines = [l.strip() for l in err.splitlines() if l.strip()]
        detail, fix = (lines[-1] if lines else f"sofa-chat check exit {rc}"), TEAMS_FIX
    if status is None:
        return item("teams", "human", "unknown", detail, fix)
    return item("teams", "human", status, detail, fix, blocks)


ADAPTER_FIX = "/sofa:setup (step 5c)"


def check_chat_adapter(repo):
    """The generic chat adapter of sofa-chat (ADR-0055). It blocks the start only when the target is generic.

    It runs only `sofa-chat show` and `sofa-chat adapter status`, which write nothing. It never runs
    `sofa-chat adapter check`, because that test sends a real post: it reads the result that the last check stored.
    ok with no call when the state store does not exist. unknown, and it does not block, when a call fails."""
    name = "chat-adapter"
    db = Path(main_folder(repo.root) or repo.root) / ".sofa" / "state.db"
    if not db.exists():
        return item(name, "human", "ok", "the generic chat adapter is not set up")
    script = Path(__file__).resolve().parent / "sofa-chat"
    if not script.is_file():
        return item(name, "human", "unknown", "sofa-chat is not beside readiness.py", "update the sofa plugin")
    try:
        shown = chat_call(script, repo.root, db, "show")
        show = json.loads(shown[1]) if shown and shown[0] == 0 else None
        if not isinstance(show, dict):
            raise ValueError
        if not show.get("generic"):
            return item(name, "human", "ok", "the generic chat adapter is not set up")
        got = chat_call(script, repo.root, db, "adapter", "status")
        status = json.loads(got[1]) if got and got[0] == 0 else None
        if not isinstance(status, dict):
            raise ValueError
    except (ValueError, IndexError):
        return item(name, "human", "unknown", "sofa-chat show or sofa-chat adapter status failed", ADAPTER_FIX)
    blocks = show.get("target") == "generic"
    missing = [n for n in status.get("env_missing") or [] if isinstance(n, str)]
    if missing:
        return item(name, "human", "missing", f"the adapter script has no value for {', '.join(missing)}",
                    "add each value to the env block of .claude/settings.local.json of the main folder", blocks)
    check = status.get("check")
    if not isinstance(check, dict):
        return item(name, "human", "wrong", "the conformance test did not run for the start command that is set",
                    ADAPTER_FIX + ": sofa-chat adapter check", blocks)
    if check.get("passed") is not True:
        return item(name, "human", "wrong", f"the conformance test failed at {check.get('at')}",
                    ADAPTER_FIX + ": sofa-chat adapter check", blocks)
    return item(name, "human", "ok", f"the conformance test of the adapter script passed at {check.get('at')}")


def check_roadmap_backend(repo):
    try:
        root, backend, profile = selection(repo.root)
        if backend == "product":
            return [item("roadmap-backend", "brains", "ok", "Product roadmap selected (legacy default)")]
        # Before each Plan call: a profile of an earlier Plan can have a sharing block, and Plan refuses it.
        if still_shared(profile):
            return [item("roadmap-backend", "brains", "wrong", STILL_SHARED,
                         "sofa-plan unshare (see references/planning.md)", True)]
        helper = cmd_name("READINESS_SOFA_GITHUB", str(PLUGIN_ROOT / "scripts/sofa-github"))
        environment = validation_environment(root, {}, helper=[helper, "--db", str(root / ".sofa/state.db")])
        records = Plan(root, profile, env=environment).validate(require_records=legacy_roadmap(root))
        return [item("roadmap-backend", "brains", "ok", f"Plan checks passed; {len(records)} records")]
    except PlanFailure as exc:
        return [item("roadmap-backend", "brains", "wrong", str(exc),
                     "correct the selected Plan workspace; do not initialize or import during readiness", True)]


def check_publication(repo):
    """Publication is optional. Its failure does not stop local factory work."""
    from sofa_publication import read_state, status
    fix = "/sofa:setup (optional GitHub publication)"
    try:
        root, backend, profile = selection(repo.root)
        if backend != "plan":
            return [item("github-publication", "tools", "ok", "not selected; legacy board rules apply")]
        if not read_state(root)["enabled"]:
            return [item("github-publication", "tools", "ok", "disabled; local Plan work is available", fix)]
        result = status(Plan(root, profile))
        label = result["status"]
        return [item("github-publication", "tools", "ok" if label in {"ready", "verified"} else "wrong",
                     result.get("reason", "publication " + label + "; live access is checked before each publish"), fix)]
    except PlanFailure as exc:
        return [item("github-publication", "tools", "wrong", str(exc), fix)]


# The item `jira-publication` (area tools, `check_jira_publication`, PLAN-FEATURE-99) reads `jira_status` of the main
# folder (local files only): `ok` for `disabled` (detail `the Jira publication is off`), `ready` or `verified`,
# `wrong` for `blocked`, an open trial or an approval file that cannot be read. It never blocks the start.
def check_jira_publication(repo):
    """The Jira publication is optional (PLAN-FEATURE-99). It never blocks the start.

    It reads only local files of the main folder: the approval file in .sofa/ and the mapping file. It makes no Plan
    call and no Jira call, and the detail holds no location of the credential file."""
    from sofa_publication import jira_status
    fix = "/sofa:setup (optional Jira publication)"
    root = Path(main_folder(repo.root) or repo.root)
    try:
        result = jira_status(root)
    except PlanFailure as exc:
        return [item("jira-publication", "tools", "wrong", str(exc), fix)]
    label = result["status"]
    if label == "disabled":
        return [item("jira-publication", "tools", "ok", "the Jira publication is off", fix)]
    if label in {"ready", "verified"}:
        return [item("jira-publication", "tools", "ok", f"the Jira publication is {label}")]
    if label == "trial":
        return [item("jira-publication", "tools", "wrong",
                     f"the Jira trial is open (stage {result['trial']['stage']}); publication is off", fix)]
    return [item("jira-publication", "tools", "wrong", result.get("reason", "the Jira publication is blocked"), fix)]


CHECKS = [check_claude, check_repo, check_brains, check_roadmap_backend, check_publication, check_jira_publication, check_team, check_tools, check_skills, check_factory_skills, check_human]
AREAS = {"check_claude": "claude", "check_repo": "repo", "check_brains": "brains", "check_roadmap_backend": "brains", "check_team": "team",
         "check_tools": "tools", "check_publication": "tools", "check_jira_publication": "tools", "check_skills": "skills", "check_factory_skills": "skills", "check_human": "human"}


def run_checks(repo):
    items = []
    for check in CHECKS:
        try:
            items.extend(check(repo))
        except Exception as e:  # a check must never stop the others
            area = AREAS[check.__name__]
            items.append(item(area, area, "unknown", f"{type(e).__name__}: {e}", "",
                              check is check_roadmap_backend))
    return items


def git_root(path):
    rc, out = run(["git", "-C", str(path), "rev-parse", "--show-toplevel"])
    return out.strip() if rc == 0 else None


def main_folder(path):
    """The main folder of the repository: the parent of the common .git folder.

    The same folder in the main checkout and in each worktree. Returns None
    when git fails. When the common folder is not named .git, gives the top level.
    """
    rc, out = run(["git", "-C", str(path), "rev-parse", "--path-format=absolute", "--git-common-dir"])
    if rc != 0:
        return None
    common = Path(out.strip())
    return str(common.parent) if common.name == ".git" else git_root(path)


def print_table(items):
    order = {"missing": 0, "wrong": 0, "unknown": 1, "ok": 2}
    rows = sorted(items, key=lambda x: (x["area"], order[x["status"]], x["id"]))
    cols = ["area", "id", "status", "blocks", "detail", "fix"]
    def short(s, n=80):
        return s if len(s) <= n else s[:n - 3] + "..."
    data = [[r["area"], r["id"], r["status"], "yes" if r["blocks_start"] else "", short(r["detail"]), r["fix"]]
            for r in rows]
    widths = [max(len(c), *(len(d[i]) for d in data)) for i, c in enumerate(cols)]
    fmt = "  ".join("{:<%d}" % w for w in widths)
    print(fmt.format(*cols).rstrip())
    for d in data:
        print(fmt.format(*d).rstrip())
    blocking = [r["id"] for r in rows if r["blocks_start"] and r["status"] != "ok"]
    print()
    print("blocks start: " + (", ".join(blocking) if blocking else "nothing"))
    pending = [r["id"] for r in rows if is_pending(r)]
    print("pending tasks: " + (", ".join(pending) if pending else "nothing"))


def is_pending(it):
    """A pending task: not ok, does not block the start, and has a fix. An item with no fix is in the table only."""
    return it["status"] != "ok" and not it["blocks_start"] and bool(it["fix"])


def pending_lines(items):
    """1 line for each pending task, in the form of the request of /sofa:start (spec PLAN-STORY-1097, section 5.1)."""
    return [f"- {it['id']} · {PENDING_KIND.get(it['id'], 'user step')} · {' '.join(it['detail'].split())} · fix: {it['fix']}"
            for it in items if is_pending(it)]


def main():
    ap = argparse.ArgumentParser(description="Check if a repository is ready for a sofa team.")
    ap.add_argument("--repo", default=".", help="repository path (default: the git top level of the current folder)")
    out = ap.add_mutually_exclusive_group()
    out.add_argument("--json", action="store_true", help="one JSON object per line")
    out.add_argument("--pending", action="store_true", help="only the pending tasks, 1 line each")
    args = ap.parse_args()
    root = git_root(args.repo)
    if root is None:
        print(f"readiness.py: not a git repository: {args.repo}", file=sys.stderr)
        return 2
    items = run_checks(Repo(root))
    if args.pending:
        for line in pending_lines(items):
            print(line)
    elif args.json:
        for it in items:
            print(json.dumps(it, ensure_ascii=False))
    else:
        print_table(items)
    return 0


if __name__ == "__main__":
    sys.exit(main())
