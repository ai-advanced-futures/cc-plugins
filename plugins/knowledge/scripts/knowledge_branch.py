#!/usr/bin/env python3
# /// script
# requires-python = ">=3.9"
# dependencies = []
# ///
"""The generic knowledge graph on its own branch, with no pull request. Standard library only.

NOTES
The registry entry `knowledge` of `.claude/knowledge.json` says where the graph is kept:
- no `branch` key: the person did not choose yet. The session-start hook recommends
  /knowledge:setup, and changes nothing.
- `"branch": null`: the default branch keeps the graph, as before. This script does nothing.
- `"branch": "<name>"`: the branch <name> of the remote keeps the graph, and the default branch
  never gets it. The lane files are each file below the container (the parent folder of the
  bundle path) except `<container>/AGENTS.md`. The default branch ignores them (`.gitignore`),
  so each worktree holds its own copy of them as plain files. This script keeps that copy and
  the branch together. It uses an index of its own in the git folder of the worktree, so it
  never changes HEAD, the index or a tracked file of the worktree.

Commands (each takes --root, the git root):
- `session`: the SessionStart hook. With no choice, it prints the recommendation of setup. On a
  branch, it runs `sync` and prints its line for the context of the session.
- `sync`: fetch the branch and bring the copy to its head. A copy with changes stays as it is;
  `--discard` drops the changes. A copy with no file (a new worktree) is not a change. It writes
  `<container>/.ignore` (`!*`), so that ripgrep searches the files although git ignores them.
  `--hook-input` reads a hook input and syncs each worktree that it names (the EnterWorktree
  hook: a session that enters a worktree gets no session start there).
- `begin`: the first step of knowledge:learn and knowledge:forget. It prints the storage and the
  files that the copy already changed, so that the skill asks to keep them or to drop them.
- `save --message <text>`: the last step of knowledge:learn and knowledge:forget. It puts each
  change of the copy on the branch:
  1. Take the changed files (the copy against the commit that it came from). Refuse a symlink,
     a mode change, more than --max-files files, and more than --max-deletes deletes.
  2. Fetch the branch, and merge each changed file onto its head, 1 file at a time. Generated
     files (`index.md`, `links.tsv`) take the head, and pages are compared with their generated
     `LINKS` block left out, because the regen writes both again. A text file that both sides
     changed gets a 3-way merge; a conflict refuses the save, and the copy stays as it was.
     After this step the copy holds the merged files on the head of the branch.
  3. Write the result into the copy, then run the regen and both checks. A check refuses the
     save when it exits 1 with an `ERROR: <path>:<line> [` line for a file that the copy or the
     branch changed. After a refusal the copy keeps the merged files: correct them and save again.
  4. Refuse an empty file below `<container>/raw/`.
  5. Commit on top of the head and push, with no force. When the branch moved, start again
     from step 2, at most --tries times.
- `stop`: the Stop hook. It saves nothing. When the copy has changes that no learn saved, it
  tells the session 1 time for each state of the copy which steps save them.
- `status`: the commit of the copy, the head of the branch, and the changed files.
- `migrate [--branch <name>]`: the step of knowledge:setup that moves the graph to a branch. It
  makes the branch from the committed lane files (from the files on disk for a graph that no
  commit has yet), pushes it with no force, stops tracking the lane files, adds the ignore lines
  and writes the registry key. The person commits that change and merges it.
- `keep`: the step of knowledge:setup that keeps the graph on the default branch (`"branch": null`).

1 other step runs `begin` first and `save` last: a step that adds a batch of person pages that a
person confirmed, for example step 6 of /sofa:setup (ADR-0060). Each other step does not save.

In a checkout whose HEAD still tracks lane files (before the migration is merged), `sync` and
`stop` do nothing, and `save` refuses. Each hook exits 0 and reads the registry before any git
call, so a project with no branch pays no git call and no fetch.
Each command except `session`, `sync` and `stop` prints 1 JSON line. Exit 0: done. Exit 1: the
content was refused; correct it and save again. Exit 2: bad arguments, an unknown caller
folder (1 line on stderr, no JSON), or a storage or a checkout that the command does not fit. Exit 3: a command of the run failed (git, the regen, a check that
cannot run, the branch moved in each try). Tests: `tests/test_knowledge_branch.py`.
END NOTES
"""
import argparse
import json
import os
import posixpath
import re
import subprocess
import sys
import tempfile

GRAPH = "knowledge"
REGISTRY = os.path.join(".claude", "knowledge.json")
LOCAL_ONLY = (".ignore", ".DS_Store")  # files of the copy that never go to the branch
GENERATED = ("index.md", "links.tsv")
REGULAR_MODES = ("100644", "100755")
DEFAULT_BRANCH = "context/knowledge"
SCRIPTS = os.path.dirname(os.path.abspath(__file__))
FINDING_RE = re.compile(r"^ERROR: (.+):[0-9]+ \[")
LINKS_RE = re.compile(rb"<!-- LINKS:START.*?<!-- LINKS:END -->", re.S)
LINKS_MARK = b"<!-- LINKS (knowledge branch) -->"
KEEP = object()  # the head of the branch already holds the right file
RECOMMEND = ("This version of the knowledge plugin can keep the knowledge graph on its own branch, "
             "with no pull request for each learn. Run /knowledge:setup to choose where to keep it.")


class Refused(Exception):
    """The content cannot be saved. The text is the reason."""


class Fault(Exception):
    """The run cannot complete. The content is not judged."""


class Usage(Exception):
    """Bad arguments, or a storage or a checkout that the command does not fit."""


def read_registry(root):
    """The data of the registry file, or None when it is absent or cannot be read."""
    try:
        with open(os.path.join(root, REGISTRY), encoding="utf-8") as handle:
            data = json.load(handle)
    except (OSError, ValueError):
        return None
    return data if isinstance(data, dict) and isinstance(data.get("graphs"), dict) else None


def storage(root):
    """(state, branch, container). state: none (no local graph `knowledge`), unset, default, branch."""
    data = read_registry(root)
    entry = data["graphs"].get(GRAPH) if data else None
    if not isinstance(entry, dict) or entry.get("repo") or not isinstance(entry.get("path"), str):
        return "none", None, None
    container = posixpath.dirname(entry["path"].strip().strip("/").removeprefix("./"))
    if "branch" not in entry:
        return ("unset" if entry.get("git", True) is not False else "none"), None, container
    if entry["branch"] is None:
        return "default", None, container
    if not isinstance(entry["branch"], str) or not entry["branch"].strip():
        raise Usage(f"the branch key of {GRAPH} in {REGISTRY} is not a branch name or null")
    return "branch", entry["branch"].strip(), container


def write_branch(root, value):
    data = read_registry(root)
    if data is None or not isinstance(data["graphs"].get(GRAPH), dict):
        raise Usage(f"{REGISTRY} has no graph {GRAPH}")
    data["graphs"][GRAPH]["branch"] = value  # every other key stays
    write_bytes(os.path.join(root, REGISTRY), (json.dumps(data, indent=2) + "\n").encode("utf-8"))


class Repo:
    """The worktree, with the index and the state files of the copy in its git folder."""

    def __init__(self, cwd, remote, branch=None, container=None):
        self.remote = remote
        self.root = cwd
        self.root = self.git("rev-parse", "--show-toplevel", plain=True).stdout.strip()
        if branch is None:
            state, branch, container = storage(self.root)
            if state != "branch":
                raise Usage(f"the registry does not keep the graph {GRAPH} on a branch")
        if not container:
            raise Usage("the bundle of the graph must be in a folder (the container) below the root")
        self.branch, self.lane = branch, container
        git_dir = self.git("rev-parse", "--absolute-git-dir", plain=True).stdout.strip()
        self.index = os.path.join(git_dir, "knowledge-branch-index")
        self.base_file = os.path.join(git_dir, "knowledge-branch-base")
        self.told_file = os.path.join(git_dir, "knowledge-branch-told")
        # The base before a save that did not push: the files that the branch changed since then
        # stay checked when the save runs again.
        self.pending_file = os.path.join(git_dir, "knowledge-branch-pending")
        self.tip_ref = f"refs/remotes/{remote}/{branch}"

    def in_lane(self, path):
        return path.startswith(self.lane + "/") and path != f"{self.lane}/AGENTS.md" \
            and posixpath.basename(path) not in LOCAL_ONLY

    def git(self, *args, input=None, check=True, plain=False, timeout=None):
        """Run git. Without `plain`, the command uses the index of the copy."""
        env = dict(os.environ, LC_ALL="C", GIT_TERMINAL_PROMPT="0")
        if not plain:
            env["GIT_INDEX_FILE"] = self.index
        text = not isinstance(input, bytes)
        try:
            done = subprocess.run(["git", "-C", self.root, *args], input=input, env=env,
                                  capture_output=True, text=text, timeout=timeout)
        except subprocess.TimeoutExpired:
            raise Fault(f"git {args[0]} did not end in {timeout} s")
        if check and done.returncode != 0:
            err = done.stderr if text else done.stderr.decode("utf-8", "replace")
            raise Fault(f"git {' '.join(args[:2])} failed: {err.strip()[-300:]}")
        return done

    def head_rows(self):
        """The ls-tree rows of the lane files in HEAD."""
        out = self.git("ls-tree", "-r", "-z", "HEAD", "--", self.lane, plain=True, check=False).stdout
        return [row for row in out.split("\0") if row and self.in_lane(row.split("\t", 1)[1])]

    def tracks_lane(self):
        """True when HEAD still holds lane files: the migration is not merged here yet."""
        return bool(self.head_rows())

    def base(self):
        text = read_text(self.base_file)
        return text or None

    def set_base(self, commit):
        write_bytes(self.base_file, (commit + "\n").encode())

    def tree(self, commit):
        if commit is None:
            return self.git("hash-object", "-t", "tree", os.devnull, plain=True).stdout.strip()
        return self.git("rev-parse", f"{commit}^{{tree}}", plain=True).stdout.strip()

    def fetch(self, timeout=None):
        """The head of the branch on the remote, or None when the branch is not there."""
        done = self.git("fetch", "--quiet", "--no-tags", self.remote, f"+refs/heads/{self.branch}:{self.tip_ref}",
                        check=False, plain=True, timeout=timeout)
        if done.returncode != 0:
            if "couldn't find remote ref" in done.stderr:
                return None
            raise Fault(f"git fetch failed: {done.stderr.strip()[-300:]}")
        return self.git("rev-parse", self.tip_ref, plain=True).stdout.strip()

    def snapshot(self):
        """The tree of the lane files of the copy, as they are on disk now."""
        if not os.path.exists(self.index):
            self.git("read-tree", "--empty")
        paths = set(p for p in self.git("ls-files", "-z").stdout.split("\0") if p)
        for folder, _, names in os.walk(os.path.join(self.root, self.lane)):
            for name in names:
                rel = os.path.relpath(os.path.join(folder, name), self.root).replace(os.sep, "/")
                if self.in_lane(rel):
                    paths.add(rel)
        if paths:
            self.git("update-index", "--add", "--remove", "-z", "--stdin", input="\0".join(sorted(paths)) + "\0")
        return self.git("write-tree").stdout.strip()

    def write_ignore(self):
        ignore = os.path.join(self.root, self.lane, ".ignore")
        if not os.path.exists(ignore):
            os.makedirs(os.path.dirname(ignore), exist_ok=True)
            write_bytes(ignore, b"!*\n")

    def checkout(self, commit):
        """Make the copy equal to the commit. Call `snapshot` first: it changes only the
        files that differ from the snapshot."""
        self.git("read-tree", "--reset", "-u", commit)
        self.write_ignore()
        self.set_base(commit)

    def blob(self, treeish, path):
        """The bytes of path in a tree or a commit, or None when the file is not there."""
        if treeish is None:
            return None
        done = self.git("cat-file", "blob", f"{treeish}:{path}", input=b"", check=False, plain=True)
        return done.stdout if done.returncode == 0 else None

    def diff_files(self, old, new):
        """Each changed file as (old mode, new mode, path), with no rename detection."""
        out = self.git("diff", "--no-ext-diff", "--no-color", "--raw", "-z", "--no-renames", "--no-abbrev",
                       old, new, plain=True).stdout
        parts = out.split("\0")
        return [(parts[i].lstrip(":").split()[0], parts[i].lstrip(":").split()[1], parts[i + 1])
                for i in range(0, len(parts) - 1, 2) if parts[i]]

    def changed(self):
        return [f[2] for f in self.diff_files(self.tree(self.base()), self.snapshot())]

    def settle(self):
        """The pending base stays while the copy has unsaved changes, and goes when it has none.
        Each command that can move the copy calls this at its end, however the command ends."""
        try:
            if not self.changed():
                remove(self.pending_file)
        except (Fault, OSError):
            pass  # keep it: a wider check is the safe side


def validate(files, max_files, max_deletes):
    if len(files) > max_files:
        raise Refused(f"{len(files)} files, more than the limit of {max_files}")
    deleted = sum(1 for _, new, _ in files if new == "000000")
    if deleted > max_deletes:
        raise Refused(f"{deleted} deleted files, more than the limit of {max_deletes}. When the copy lost "
                      "files, run `sync --discard`. When the deletes are the change, raise --max-deletes.")
    for old, new, path in files:
        for mode in (old, new):
            if mode != "000000" and mode not in REGULAR_MODES:
                raise Refused(f"{path} is not a regular file (mode {mode})")
        if old != "000000" and new != "000000" and old != new:
            raise Refused(f"{path} changes its mode from {old} to {new}")


def without_links(data):
    """The file with its generated LINKS block as 1 fixed line (None stays None)."""
    return None if data is None else LINKS_RE.sub(LINKS_MARK, data)


def merge_text(path, base, theirs, mine):
    if b"\0" in base + theirs + mine:
        raise Refused(f"the branch and the copy both changed the binary file {path}")
    with tempfile.TemporaryDirectory() as tmp:
        names = []
        for name, data in (("branch", theirs), ("base", base), ("copy", mine)):
            names.append(os.path.join(tmp, name))
            with open(names[-1], "wb") as handle:
                handle.write(data)
        done = subprocess.run(["git", "merge-file", "-p", *names], capture_output=True)
    if done.returncode != 0:
        raise Refused(f"a conflict with the branch in {path}")
    return done.stdout


def merged_file(repo, tip, base, mine_tree, path):
    """The bytes to write for path on top of the head, None to delete it, or KEEP."""
    if posixpath.basename(path) in GENERATED:
        return KEEP
    b, h, m = (without_links(repo.blob(t, path)) for t in (base, mine_tree, tip))
    if h == b or h == m:
        return KEEP
    if m == b:
        return repo.blob(mine_tree, path)
    if h is None or m is None or b is None:
        raise Refused(f"a conflict with the branch in {path} (a delete or an add on 1 side)")
    merged = merge_text(path, b, m, h)
    # The regen writes the block again. Take it from the head, else from the copy, so that the
    # placeholder line never stays in the page.
    links = LINKS_RE.search(repo.blob(tip, path)) or LINKS_RE.search(repo.blob(mine_tree, path))
    return merged.replace(LINKS_MARK, links.group(0) if links else b"")


def default_commands(root):
    """The regen and the 2 checks, as argument lists: no shell, so a Windows path stays whole."""
    script = os.path.join(SCRIPTS, "knowledge_graph.py")
    general = os.path.join(SCRIPTS, "knowledge.py")
    # uv starts in the plugin folder, so it takes no Python of the project.
    plugin = os.path.dirname(SCRIPTS)
    root = os.path.abspath(root)
    return ([["uv", "run", "--quiet", "--directory", plugin, script, "--root", root, "regen"]],
            [["uv", "run", "--quiet", "--directory", plugin, script, "--root", root, "check"],
             ["uv", "run", "--quiet", "--directory", plugin, general, "--root", root, "check", "--graph", GRAPH,
              "--cache-only"]])


def run_command(command, root):
    """A list runs with no shell; a text (--regen, --check) runs in the shell."""
    try:
        return subprocess.run(command, shell=isinstance(command, str), cwd=root, capture_output=True, text=True,
                              env=dict(os.environ, PWD=os.path.abspath(root)))
    except OSError as error:
        raise Fault(f"`{command if isinstance(command, str) else ' '.join(command)}` cannot start: {error}")


def shown(command):
    """A text as it is. A list from its script argument, with no start of uv."""
    if isinstance(command, str):
        return command
    return " ".join(command[next(at for at, word in enumerate(command) if word.endswith(".py")):])


def finding_path(root, path):
    """The path of a finding, relative to the root and with /, in each form that a check prints."""
    path = path.replace("\\", "/")
    top = root.replace("\\", "/").rstrip("/") + "/"
    return path[len(top):] if path.startswith(top) else path.removeprefix("./")


def run_checks(root, regen, checks, changed):
    for command in regen:
        done = run_command(command, root)
        if done.returncode != 0:
            tail = " | ".join((done.stdout + done.stderr).splitlines()[-3:])
            raise Fault(f"the regen failed with exit {done.returncode}: {tail}")
    for command in checks:
        done = run_command(command, root)
        if done.returncode == 0:
            continue
        lines = (done.stdout + done.stderr).splitlines()
        errors = [(finding_path(root, m.group(1)), line) for line in lines if (m := FINDING_RE.match(line))]
        if done.returncode != 1 or not errors:
            raise Fault(f"the check `{shown(command)}` failed with exit {done.returncode}: " + " | ".join(lines[-3:]))
        hits = [line for path, line in errors if path in changed]
        if hits:
            raise Refused(f"the check `{shown(command)}`: " + " | ".join(hits[:3]))


def save(repo, args):
    try:
        return save_once(repo, args)
    finally:
        repo.settle()


def save_once(repo, args):
    if repo.tracks_lane():
        raise Usage("HEAD of this checkout still tracks the knowledge files, so the branch is not in use here. "
                    "Merge the change of knowledge:setup that stops tracking them first.")
    tip = repo.fetch()
    if tip is None:
        raise Usage(f"the branch {repo.branch} is not on the remote {repo.remote}")
    default_regen, default_checks = default_commands(repo.root)
    regen = args.regen if args.regen is not None else default_regen
    checks = args.check if args.check is not None else default_checks
    for attempt in range(1, args.tries + 1):
        base = repo.base()
        before = read_text(repo.pending_file) or base
        if before:
            write_bytes(repo.pending_file, (before + "\n").encode())
        mine = repo.snapshot()
        files = repo.diff_files(repo.tree(base), mine)
        validate(files, args.max_files, args.max_deletes)
        paths = [f[2] for f in files]
        merged = {path: merged_file(repo, tip, base, mine, path) for path in paths}
        # Each file merged with no conflict. From here the copy changes.
        repo.checkout(tip)
        for path, data in merged.items():
            full = os.path.join(repo.root, path)
            if data is None:
                if os.path.lexists(full):
                    os.remove(full)
            elif data is not KEEP:
                os.makedirs(os.path.dirname(full), exist_ok=True)
                with open(full, "wb") as handle:
                    handle.write(data)
        if not any(data is not KEEP for data in merged.values()):
            return {"result": "nothing to save", "commit": tip}
        # An error in a file that either side changed refuses the save: a merge can break a page
        # of the branch, for example a link to a page that the copy deleted.
        theirs = [f[2] for f in repo.diff_files(repo.tree(before), tip)] if before else []
        run_checks(repo.root, regen, checks, set(paths) | set(theirs))
        for path in paths:
            full = os.path.join(repo.root, path)
            if path.startswith(f"{repo.lane}/raw/") and os.path.isfile(full) and os.path.getsize(full) == 0:
                raise Refused(f"{path} is empty")
        result = repo.snapshot()
        if result == repo.tree(tip):
            return {"result": "nothing to save", "commit": tip}
        commit = repo.git("commit-tree", result, "-p", tip, "-F", "-", input=args.message.rstrip() + "\n",
                          plain=True).stdout.strip()
        if args.dry_run:
            return {"result": "would save", "commit": commit, "files": len(repo.diff_files(tip, commit))}
        pushed = repo.git("push", "--quiet", repo.remote, f"{commit}:refs/heads/{repo.branch}", check=False, plain=True)
        if pushed.returncode == 0:
            repo.git("update-ref", repo.tip_ref, commit, plain=True)
            repo.set_base(commit)
            remove(repo.told_file)
            return {"result": "saved", "branch": repo.branch, "commit": commit,
                    "files": len(repo.diff_files(tip, commit)), "tries": attempt}
        moved = repo.fetch()
        if moved == tip:
            raise Fault(f"the push failed: {pushed.stderr.strip()[-300:]}")
        tip = moved
    raise Fault(f"the branch moved in each of {args.tries} tries. Run `save` again.")


def sync(repo, args):
    """Returns the line for the context of the session."""
    if repo.tracks_lane():
        return ""  # the migration is not merged here yet: say nothing at each session start
    try:
        tip = repo.fetch(timeout=args.timeout)
        note = ""
    except Fault as fault:
        done = repo.git("rev-parse", "--verify", "--quiet", repo.tip_ref, plain=True, check=False)
        tip = done.stdout.strip() or None
        note = f" The fetch failed ({str(fault)[:80]}), so the copy can be old."
    if tip is None:
        return f"Knowledge graph: the branch {repo.branch} is not on the remote, so {repo.lane}/ has no graph.{note}"
    base = repo.base()
    mine = repo.snapshot()
    changed = repo.diff_files(repo.tree(base), mine)
    if changed and not args.discard and mine != repo.tree(None):
        note += (f" The copy has {len(changed)} changed file(s) and stays at {str(base)[:9]}."
                 " No step saved them. The next /knowledge:learn asks whether to keep them or to drop them.")
    elif changed or base != tip:
        repo.checkout(tip)
    repo.settle()
    return (f"Knowledge graph: {repo.lane}/ is a copy of the branch {repo.branch} ({tip[:9]}); git ignores it. "
            f"To answer from it, run /knowledge:ask, or search {repo.lane}/. "
            "A change of the graph is permanent only through /knowledge:learn, /knowledge:forget or a step that adds "
            "a confirmed batch of person pages, which save it to the branch with no pull request. "
            f"Any other change of these files stays local.{note}")


def hook_input():
    try:
        data = json.load(sys.stdin)
    except (ValueError, OSError):
        return {}
    return data if isinstance(data, dict) else {}


def hook_folders(data):
    """Each folder that the hook input names: its `cwd`, and each text value at any depth that
    is the path of a folder. The field names of a tool result are not a contract, so the
    function reads no field by name except `cwd`."""
    found = []

    def walk(value):
        if isinstance(value, dict):
            for item in value.values():
                walk(item)
        elif isinstance(value, list):
            for item in value:
                walk(item)
        elif isinstance(value, str) and len(value) < 1000 and os.path.isabs(value) and os.path.isdir(value):
            found.append(value)

    walk(data)
    roots = []
    for folder in found:
        done = subprocess.run(["git", "-C", folder, "rev-parse", "--show-toplevel"], capture_output=True, text=True)
        root = done.stdout.strip()
        if done.returncode == 0 and root and root not in roots:
            roots.append(root)
    return roots


def write_bytes(path, data):
    """Write with LF line ends on each platform: a binary write."""
    with open(path, "wb") as handle:
        handle.write(data)


def read_text(path):
    try:
        with open(path) as handle:
            return handle.read().strip()
    except OSError:
        return ""


def remove(path):
    try:
        os.remove(path)
    except OSError:
        pass


def project_root(folder):
    """The nearest folder at or above folder with a registry or a .git entry. No git call."""
    path = os.path.abspath(folder)
    while True:
        if os.path.exists(os.path.join(path, REGISTRY)) or os.path.exists(os.path.join(path, ".git")):
            return path
        parent = os.path.dirname(path)
        if parent == path:
            return os.path.abspath(folder)
        path = parent


def project_folder(args, data):
    # The cwd of the hook input first: after EnterWorktree it is the worktree, and
    # CLAUDE_PROJECT_DIR stays the folder where the session started.
    return project_root(args.root or data.get("cwd") or os.environ.get("CLAUDE_PROJECT_DIR") or ".")


def session(args):
    """The SessionStart hook. Returns the text to print, or None."""
    data = hook_input()
    folder = project_folder(args, data)
    try:
        state, _, _ = storage(folder)
    except Usage as error:
        return f"Knowledge graph: {error}."
    if state == "unset":
        return json.dumps({"systemMessage": RECOMMEND})  # for the person only, not for the session
    if state != "branch":
        return None
    try:
        return sync(Repo(folder, args.remote), args) or None
    except (Fault, Usage, OSError) as error:
        return f"Knowledge graph: the sync failed ({str(error)[:200]}). The copy can be old."


def stop(args):
    """The Stop hook. Returns the text for the session, or None."""
    data = hook_input()
    folder = project_folder(args, data)
    try:
        if storage(folder)[0] != "branch":
            return None
        repo = Repo(folder, args.remote)
        if repo.tracks_lane():
            return None
        changed = repo.changed()
        state = repo.snapshot()
    except (Fault, Usage, OSError):
        return None
    if not changed:
        remove(repo.told_file)
        return None
    if read_text(repo.told_file) == state:
        return None
    write_bytes(repo.told_file, (state + "\n").encode())
    return (f"{len(changed)} file(s) of the knowledge graph changed outside /knowledge:learn "
            f"({', '.join(changed[:3])}). They are local to this worktree and are NOT saved. "
            "Only /knowledge:learn, /knowledge:forget or a step that adds a confirmed batch of person pages saves "
            "a change of the knowledge graph; it asks first whether to keep these changes or to drop them. "
            "Tell the person.")


def begin(repo_root, args):
    state, branch, _ = storage(repo_root)
    if state != "branch":
        return {"storage": "default-branch" if state == "default" else state}
    repo = Repo(repo_root, args.remote)
    if repo.tracks_lane():
        return {"storage": "default-branch", "note": "HEAD still tracks the knowledge files: the migration "
                "to the branch is not merged here, so this run saves nothing to the branch"}
    tip = repo.fetch(timeout=args.timeout)
    changed = repo.changed()
    if tip and not changed and repo.base() != tip:
        repo.checkout(tip)
    repo.settle()
    return {"storage": "branch", "branch": branch, "commit": repo.base(), "changed": changed}


def status(repo_root, args):
    repo = Repo(repo_root, args.remote)
    if repo.tracks_lane():
        raise Usage("HEAD of this checkout still tracks the knowledge files, so the branch is not in use here")
    done = repo.git("rev-parse", "--verify", "--quiet", repo.tip_ref, plain=True, check=False)
    return {"branch": repo.branch, "copy": repo.base(), "head": done.stdout.strip() or None, "changed": repo.changed()}


def keep(repo_root, args):
    state, _, _ = storage(repo_root)
    if state == "none":
        raise Usage(f"{REGISTRY} has no local graph {GRAPH}")
    if state == "branch":
        raise Usage("the graph is on a branch. Moving it back to the default branch is a step of a person")
    write_branch(repo_root, None)
    return {"result": "kept", "storage": "default-branch"}


def migrate(repo_root, args):
    state, _, container = storage(repo_root)
    if state == "none":
        raise Usage(f"{REGISTRY} has no local graph {GRAPH}")
    if state == "branch":
        raise Usage("the graph is already on a branch")
    if subprocess.run(["git", "check-ref-format", "--branch", args.branch], capture_output=True).returncode != 0:
        raise Usage(f"{args.branch!r} is not a branch name")
    repo = Repo(repo_root, args.remote, args.branch, container)
    there = repo.fetch()
    rows = repo.head_rows()
    if rows:
        out = repo.git("status", "--porcelain", "-z", "--untracked-files=all", "--", repo.lane, plain=True).stdout
        dirty = [e[3:] for e in out.split("\0") if len(e) > 3 and repo.in_lane(e[3:])]
        if dirty:
            raise Usage(f"{len(dirty)} knowledge file(s) are not committed ({', '.join(dirty[:3])}). "
                        "Commit them or drop them first.")
        with tempfile.TemporaryDirectory() as tmp:
            saved, repo.index = repo.index, os.path.join(tmp, "index")
            try:
                repo.git("update-index", "-z", "--index-info", input="\0".join(rows) + "\0")
                tree = repo.git("write-tree").stdout.strip()
            finally:
                repo.index = saved
        source = "the last commit"
    else:
        remove(repo.index)
        tree = repo.snapshot()
        source = "the files on disk"
    files = len(repo.git("ls-tree", "-r", "--name-only", "-z", tree, plain=True).stdout.split("\0")) - 1
    if files < 1:
        raise Usage(f"{repo.lane}/ has no knowledge file to move")
    if there is not None and repo.tree(there) != tree:
        raise Usage(f"the branch {args.branch} is already on the remote {args.remote} with other files. "
                    "Choose another name.")
    message = f"docs(knowledge): the knowledge graph from {source}, as the start of the branch\n"
    commit = there or repo.git("commit-tree", tree, "-F", "-", input=message, plain=True).stdout.strip()
    ignore_lines = [f"/{repo.lane}/*", f"!/{repo.lane}/AGENTS.md"]
    if args.dry_run:
        return {"result": "would move", "branch": args.branch, "files": files, "ignore": ignore_lines}
    if there is None:  # a branch with the same files is the push of an earlier run that stopped
        repo.git("push", "--quiet", repo.remote, f"{commit}:refs/heads/{args.branch}", plain=True)
        repo.git("update-ref", repo.tip_ref, commit, plain=True)
    listed = repo.git("ls-files", "-z", "--", repo.lane, plain=True).stdout.split("\0")
    tracked = [path for path in listed if path and repo.in_lane(path)]  # in HEAD or staged
    if tracked:
        repo.git("rm", "-r", "-q", "--cached", "--ignore-unmatch", "--pathspec-from-file=-", "--pathspec-file-nul",
                 input="\0".join(tracked) + "\0", plain=True)
    gitignore = os.path.join(repo.root, ".gitignore")
    present = read_text(gitignore).splitlines()
    missing = [line for line in ignore_lines if line not in present]
    if missing:
        with open(gitignore, "ab") as handle:
            ends = handle.tell() == 0 or open(gitignore, "rb").read().endswith(b"\n")
            handle.write((("" if ends else "\n") + "\n".join(missing) + "\n").encode("utf-8"))
    remove(repo.index)
    repo.git("read-tree", commit)
    repo.snapshot()
    repo.set_base(commit)
    repo.write_ignore()
    write_branch(repo.root, args.branch)
    return {"result": "moved", "branch": args.branch, "commit": commit, "files": files,
            "untracked": len(tracked), "changed": [".gitignore", REGISTRY.replace(os.sep, "/")]}


def main(argv=None):
    parser = argparse.ArgumentParser(description="The generic knowledge graph on its own branch.")
    parser.add_argument("--remote", default="origin")
    sub = parser.add_subparsers(dest="command", required=True)

    def command(name, func, text):
        p = sub.add_parser(name, help=text)
        p.add_argument("--root", help="the git root (default: the current folder, or the folder of the hook)")
        p.set_defaults(func=func, timeout=20, discard=False)
        return p

    command("session", None, "the SessionStart hook")
    p = command("sync", None, "bring the copy to the head of the branch")
    p.add_argument("--timeout", type=int, default=20, help="the limit of the fetch, in seconds")
    p.add_argument("--discard", action="store_true", help="drop the changes of the copy")
    p.add_argument("--hook-input", action="store_true", help="sync each worktree that the hook input names")
    p.add_argument("--quiet", action="store_true", help="print nothing")
    command("begin", begin, "the first step of learn and forget: the storage and the changed files")
    p = command("save", save, "put the changes of the copy on the branch")
    p.add_argument("--message", required=True, help="the commit message (docs(knowledge): ...)")
    p.add_argument("--regen", action="append", help="a shell command in place of the regen")
    p.add_argument("--check", action="append", help="a shell command in place of the 2 checks")
    p.add_argument("--tries", type=int, default=5)
    p.add_argument("--max-files", type=int, default=500)
    p.add_argument("--max-deletes", type=int, default=20)
    p.add_argument("--dry-run", action="store_true", help="merge and check, but push nothing")
    command("stop", None, "the Stop hook: tell the session about changes that no learn saved")
    command("status", status, "print the state of the copy")
    p = command("migrate", migrate, "move the graph to its own branch (a step of knowledge:setup)")
    p.add_argument("--branch", default=DEFAULT_BRANCH)
    p.add_argument("--dry-run", action="store_true")
    command("keep", keep, "keep the graph on the default branch (a step of knowledge:setup)")
    args = parser.parse_args(argv)

    if args.command in ("session", "stop"):
        text = session(args) if args.command == "session" else stop(args)
        if text and args.command == "stop":  # a Stop hook: give the text to the session, which goes on
            text = json.dumps({"decision": "block", "reason": text})
        if text:
            print(text)
        return 0
    if args.command == "sync":
        folders = hook_folders(hook_input()) if args.hook_input else [args.root or "."]
        failures = []
        for folder in folders:
            try:
                line = sync(Repo(folder, args.remote), args)
            except Usage:
                line = ""  # no branch storage in this folder
            except (Fault, OSError) as error:
                line = f"Knowledge graph: the sync failed ({str(error)[:200]}). The copy can be old."
            if line and args.quiet and "failed" in line:  # --quiet drops the normal line, never a failure
                failures.append(line)
            elif line and not args.quiet:
                print(line)
        if failures:  # 1 JSON object: the hook output must parse
            print(json.dumps({"hookSpecificOutput": {"hookEventName": "PostToolUse",
                                                     "additionalContext": " ".join(failures)}}))
        return 0
    if args.command == "save" and (args.tries < 1 or args.max_files < 1 or not args.message.strip()):
        parser.error("--tries and --max-files must be 1 or more, and --message must have text")
    try:
        root = Repo.__new__(Repo)
        root.root = args.root or "."
        top = Repo.git(root, "rev-parse", "--show-toplevel", plain=True).stdout.strip()
        if args.command == "save":
            print(json.dumps(save(Repo(top, args.remote), args)))
        else:
            print(json.dumps(args.func(top, args)))
        return 0
    except Refused as error:
        code, kind, reason = 1, "refused", str(error)
    except Usage as error:
        code, kind, reason = 2, "usage", str(error)
    except (Fault, OSError) as error:
        code, kind, reason = 3, "fault", str(error)
    print(json.dumps({"result": kind, "reason": reason}))
    return code


if __name__ == "__main__":
    sys.dont_write_bytecode = True  # the import writes no cache file into the plugin folder
    import caller_folder
    caller_folder.enter(2)
    sys.exit(main())
