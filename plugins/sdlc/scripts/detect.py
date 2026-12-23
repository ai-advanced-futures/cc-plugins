#!/usr/bin/env python3
"""Tell what a repository has of the built-in SDLC setup of Claude Code. It changes nothing.

  detect.py [--json | --table | --fit] [--area AREA] [--root DIR]

--json   1 JSON object for each item: id, area, status, detail, fix. This is the default.
--table  the same items as a Markdown table.
--fit    1 line for each area: fits, partly fits, does not fit here, or unknown, with the cause.

status is `ok`, `missing`, `wrong` or `unknown`. `unknown` means that the script could not read the answer,
and `detail` gives the cause. The exit code is 0 for each result that it can print, and 2 for bad arguments.
The script reads the repository, `git`, `gh`, and `claude --version`. It reads no file of the user, and it prints no
value of a variable and no remote URL, because each can hold a secret.
"""
import argparse
import json
import os
import re
import signal
import stat
import subprocess
import sys
import unicodedata
from pathlib import Path
from urllib.parse import quote

AREAS = ("base", "run", "review", "shipping", "gate")
LIMIT_S = 20
MAX_INCLUDES = 8
MAX_TOTAL_BYTES = 150_000
MAX_SKILL_BYTES = 30_000
MAX_LINKS = 64
CHECK_NAME = "Claude Approvals"
CHECK_APP_ID = 1236702
BLOCK_START = "<!-- code-review:router start -->"
CLOUD_SWITCHES = ("CLAUDE_CODE_USE_BEDROCK", "CLAUDE_CODE_USE_VERTEX", "CLAUDE_CODE_USE_FOUNDRY")
KEY_VARIABLES = ("ANTHROPIC_API_KEY", "ANTHROPIC_AUTH_TOKEN", "CLAUDE_CODE_OAUTH_TOKEN")
# The first Claude Code version with /ship and /steward, for each kind of host.
SHIP_VERSION = {"github": (2, 1, 333), "gitlab": (2, 1, 348), "bitbucket": (2, 1, 348), "azure": (2, 1, 348)}
MIN_GIT = (2, 38)
MIN_GH = (2, 63)
SKILL_INCLUDE = re.compile(r"\.claude/skills/[^/\s]+/SKILL\.md")


def run(root, *command):
    """Return (exit code, stdout, stderr). The code is None when the program is missing or passes the time limit."""
    env = dict(os.environ, GIT_TERMINAL_PROMPT="0", GH_PROMPT_DISABLED="1", NO_COLOR="1", LC_ALL="C")
    try:
        child = subprocess.Popen(command, cwd=root, env=env, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                                 stderr=subprocess.PIPE, text=True, errors="replace", start_new_session=True)
    except OSError:
        return None, "", f"{command[0]} is not on the PATH"
    try:
        out, err = child.communicate(timeout=LIMIT_S)
        return child.returncode, out.strip(), err.strip()
    except subprocess.TimeoutExpired:
        try:
            os.killpg(child.pid, signal.SIGKILL)
        except (ProcessLookupError, PermissionError):
            pass
        try:
            child.communicate(timeout=5)
        except subprocess.TimeoutExpired:
            pass
        return None, "", f"{command[0]} gave no answer in {LIMIT_S} s"


# Persian words and joined emojis need these 2 format characters.
JOINERS = "\u200c\u200d"


def clean(text):
    """The text with a `?` for each control character and each half of a surrogate pair.

    A file of the repository can hold them, and they can change the terminal or make a false line."""
    return "".join("?" if unicodedata.category(char) in ("Cc", "Cf", "Cs", "Zl", "Zp") and char not in JOINERS else char for char in text)


def version_of(text):
    match = re.search(r"(\d+)\.(\d+)(?:\.(\d+))?", text)
    return tuple(int(part or 0) for part in match.groups()) if match else None


def dotted(version):
    return ".".join(str(part) for part in version)


def is_on(name):
    return os.environ.get(name, "").strip().lower() not in ("", "0", "false", "no", "off")


def read_text(path):
    """Return (text, problem). The text is None when the file is absent or cannot be read."""
    try:
        return path.read_text(encoding="utf-8-sig"), ""
    except FileNotFoundError:
        return None, ""
    except UnicodeDecodeError:
        return None, "it is not UTF-8 text"
    except OSError as error:
        return None, f"cannot read it ({type(error).__name__})"


def bad_file(name, problem, fix="correct the file by hand"):
    """The result for a file with a problem: `unknown` when it cannot be read, or `wrong`."""
    return "unknown" if problem.startswith("cannot read") else "wrong", f"{name}: {problem}", fix


def is_file(path):
    """True for a file. It raises PermissionError when a folder of the path cannot be read."""
    try:
        return stat.S_ISREG(path.stat().st_mode)
    except (FileNotFoundError, NotADirectoryError):
        return False


def read_object(path):
    """Return (object, problem). The object is None when the file is absent, cannot be read, or holds no JSON object."""
    text, problem = read_text(path)
    if text is None:
        return None, problem
    try:
        data = json.loads(text)
    except (ValueError, RecursionError):
        return None, "it is not valid JSON"
    return (data, "") if isinstance(data, dict) else (None, "it does not hold a JSON object")


def split_remote(url):
    """Return (host, path) of a remote URL. It leaves out the user and the password, also when the password has an `@`.

    The host is empty when the URL has no form that is safe to print."""
    match = re.match(r"[A-Za-z][\w+.-]*://([^/]*)/(.*)", url)
    if match:
        host = re.sub(r":\d*$", "", match.group(1).rpartition("@")[2])
        if "@" in match.group(2):  # a password with a `/` puts a part of itself in the path
            host = ""
    else:
        match = re.match(r"(?:[^:/\s]*@)?([^:@/\s]+):(?!//)(.*)", url)
        host = match.group(1) if match else ""
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9.-]+", host):
        return "", ""
    return host.lower(), match.group(2).strip("/").removesuffix(".git")


def kind_of(host):
    # An SSH alias such as `github.com-work` still names github.com.
    if re.fullmatch(r"(ssh\.)?github\.com(-[\w-]+)?", host):
        return "github"
    if host == "gitlab.com" or host.startswith("gitlab."):
        return "gitlab"
    if host in ("bitbucket.org", "altssh.bitbucket.org"):
        return "bitbucket"
    if host in ("dev.azure.com", "ssh.dev.azure.com") or host.endswith(".visualstudio.com"):
        return "azure"
    return ""


def folder_of(start):
    """The nearest folder with a `.git` entry, or the start folder. For a repository that git does not read."""
    here = Path(start).resolve()
    return next((folder for folder in (here, *here.parents) if (folder / ".git").exists()), here)


class Repo:
    def __init__(self, start):
        code, top, err = run(start, "git", "rev-parse", "--show-toplevel")
        self.is_git = code == 0 and bool(top)
        # git can also refuse a repository, for example one with another owner. That is not "no repository".
        self.git_problem = "" if self.is_git or "not a git repository" in err else "git gave an error: " + (err.splitlines() or ["no output"])[0]
        self.root = Path(top) if self.is_git else folder_of(start)
        _, url, _ = run(self.root, "git", "remote", "get-url", "origin") if self.is_git else (None, "", "")
        self.has_origin = bool(url)
        self.host, self.path = split_remote(url)
        self.kind = kind_of(self.host)
        self._branch = None

    def no_host(self, fix):
        """Return the result of an item that needs a remote, or None when there is a remote."""
        if self.why_no_host():
            return ("unknown", self.git_problem, "") if self.git_problem else ("missing", self.why_no_host(), fix)
        return None

    def why_no_host(self):
        if self.git_problem:
            return self.git_problem
        if not self.is_git:
            return "this folder is not in a git repository"
        return "" if self.has_origin else "the repository has no remote `origin`"

    def gh_json(self, path):
        """Return (value, problem) of 1 read of the GitHub API."""
        code, out, err = run(self.root, "gh", "api", path)
        if code is None:
            return None, err
        if code != 0:
            status = re.search(r"HTTP (\d{3})", err)
            return None, f"gh api failed ({'HTTP ' + status.group(1) if status else 'no login or no network'})"
        try:
            return json.loads(out), ""
        except (ValueError, RecursionError):
            return None, "gh api gave no JSON"

    def branch(self):
        """Return (facts, problem). facts: name, classic, rules, checks. It reads GitHub 1 time."""
        if self._branch is None:
            self._branch = self._read_branch()
        return self._branch

    def _read_branch(self):
        if self.kind != "github":
            return None, self.why_no_host() or f"the host {self.host or 'of a local path'} is not github.com"
        repo, problem = self.gh_json(f"repos/{self.path}")
        if problem:
            return None, problem
        name = repo.get("default_branch") or ""
        branch, problem = self.gh_json(f"repos/{self.path}/branches/{quote(name, safe='')}")
        if problem:
            return None, problem
        rules, problem = self.gh_json(f"repos/{self.path}/rules/branches/{quote(name, safe='')}?per_page=100")
        if problem:
            return None, problem
        classic = branch.get("protection") or {}
        checks = [(c.get("context"), c.get("app_id"))
                  for c in (classic.get("required_status_checks") or {}).get("checks") or []]
        for rule in rules:
            if rule.get("type") == "required_status_checks":
                checks += [(c.get("context"), c.get("integration_id"))
                           for c in (rule.get("parameters") or {}).get("required_status_checks") or []]
        return {"name": name, "classic": bool(classic.get("enabled")), "rules": rules, "checks": checks}, ""


# Each check returns (status, detail, fix).

def claude_md(repo):
    for name in ("CLAUDE.md", ".claude/CLAUDE.md", "AGENTS.md"):
        if is_file(repo.root / name):
            return "ok", name, ""
    return "missing", "no CLAUDE.md and no AGENTS.md", "/init"


def project_settings(repo):
    data, problem = read_object(repo.root / ".claude/settings.json")
    if problem:
        return bad_file(".claude/settings.json", problem)
    if data is None:
        return "missing", "no .claude/settings.json", "/update-config"
    return "ok", ".claude/settings.json", ""


def permissions_allow(repo):
    data, problem = read_object(repo.root / ".claude/settings.json")
    if problem:
        return bad_file(".claude/settings.json", problem)
    permissions = (data or {}).get("permissions")
    allow = permissions.get("allow") if isinstance(permissions, dict) else None
    if isinstance(allow, list) and allow:
        return "ok", f"{len(allow)} allow rule(s)", ""
    return "missing", "no permissions.allow rule in the project settings", "/update-config"


def local_settings_ignored(repo):
    if not repo.is_git:
        return "unknown", repo.why_no_host(), ""
    code, _, err = run(repo.root, "git", "check-ignore", "-q", ".claude/settings.local.json")
    if code == 0:
        return "ok", "git ignores .claude/settings.local.json", ""
    if code == 1:
        return "missing", "git does not ignore .claude/settings.local.json", "add the line `.claude/settings.local.json` to .gitignore"
    return "unknown", err.splitlines()[0] if err else "git check-ignore failed", ""


def is_wsl():
    if os.environ.get("WSL_DISTRO_NAME"):
        return True
    text, _ = read_text(Path("/proc/version"))
    return "microsoft" in (text or "").lower()


def browser_chrome_possible(_repo):
    if is_wsl():
        return "wrong", "Claude in Chrome does not work on WSL", "use Playwright"
    switches = [name for name in CLOUD_SWITCHES if is_on(name)]
    if switches:
        return "wrong", f"{', '.join(switches)} is set, and Claude in Chrome needs a direct Anthropic plan", "use Playwright"
    keys = [name for name in KEY_VARIABLES if is_on(name)]
    if keys:
        return "unknown", f"{', '.join(keys)} is set, and Claude in Chrome needs a sign-in with /login", "/login"
    return "ok", "no known block on this machine", ""


def playwright_mcp(repo):
    data, problem = read_object(repo.root / ".mcp.json")
    if problem:
        return bad_file(".mcp.json", problem)
    servers = (data or {}).get("mcpServers")
    for name, server in (servers.items() if isinstance(servers, dict) else ()):
        if "playwright" in name.lower() or "playwright" in json.dumps(server).lower():
            return "ok", f"the server `{name}` in .mcp.json", ""
    settings, problem = read_object(repo.root / ".claude/settings.json")
    if problem:
        return "unknown", f"no server in .mcp.json, and .claude/settings.json: {problem}", "correct the file by hand"
    plugins = (settings or {}).get("enabledPlugins")
    for name, value in (plugins.items() if isinstance(plugins, dict) else ()):
        if name.lower().startswith("playwright") and value:
            return "ok", f"the plugin `{name}` in the project settings", ""
    return "missing", "no Playwright server or plugin in the project files", "/sdlc:setup run"


def host(repo):
    if repo.kind == "github":
        return "ok", "github.com", ""
    if repo.why_no_host():
        return repo.no_host("add a remote `origin` on github.com")
    if repo.kind:
        return "wrong", f"{repo.host} is not GitHub, and hosted Code Review and Claude Approvals need GitHub", ""
    return "unknown", f"{repo.host or 'a local path'} is not github.com; it can be a GitHub Enterprise Server, where Claude Approvals does not work", "read the docs page `code-review`"


def origin_head(repo):
    if repo.why_no_host():
        return repo.no_host("add a remote `origin`")
    code, name, _ = run(repo.root, "git", "rev-parse", "--verify", "--quiet", "--abbrev-ref", "origin/HEAD")
    if code == 0:
        return "ok", name, ""
    return "missing", "git has no origin/HEAD, and /security-review stops without it", "git fetch origin, then git remote set-head origin --auto"


def includes_of(text):
    """The include lines of a REVIEW.md that are not in a fenced code block, in order. A name can come 2 times."""
    found, fence = [], ""
    for line in text.splitlines():
        # The first line of a fence of backticks has no other backtick, or it is code in a line of text.
        mark = re.match(r"\s{0,3}(`{3,}(?=[^`]*$)|~{3,})", line)
        if fence:
            if mark and mark.group(1).startswith(fence) and line.strip() == mark.group(1):
                fence = ""
        elif mark:
            fence = mark.group(1)
        else:
            match = re.fullmatch(r"@(\S+)", line.strip())
            found += [match.group(1)] if match else []
    return found


def file_links(text):
    """The number of Markdown links to files. Links to web pages, mail addresses and headings do not count."""
    return sum(not re.match(r"(https?:|mailto:|#)", target, re.IGNORECASE) for target in re.findall(r"\]\(\s*<?([^)\s>]+)", text))


def has_symlink(root, name):
    parts = name.split("/")
    return any((root / "/".join(parts[:count])).is_symlink() for count in range(1, len(parts) + 1))


def exact_file(root, name):
    """True when each part of the path has this exact spelling. A Mac file system does not tell upper from lower case."""
    folder = root
    for part in name.split("/"):
        try:
            if part not in os.listdir(folder):
                return False
        except (FileNotFoundError, NotADirectoryError):
            return False
        folder = folder / part
    return is_file(folder)


def review_md(repo):
    if not exact_file(repo.root, "REVIEW.md"):
        return "missing", "no REVIEW.md at the root", "/sdlc:setup review"
    text, problem = read_text(repo.root / "REVIEW.md")
    if text is None:
        return bad_file("REVIEW.md", problem or "cannot read it")
    lines, problems, total, links = includes_of(text), [], len(text.encode()), file_links(text)
    includes = list(dict.fromkeys(lines))
    # A skill line that comes again counts again. A root file counts 1 time.
    count = len(includes) + sum(bool(SKILL_INCLUDE.fullmatch(name)) for name in lines) - sum(bool(SKILL_INCLUDE.fullmatch(name)) for name in includes)
    if count > MAX_INCLUDES:
        problems.append(f"{count} includes, and the limit is {MAX_INCLUDES}")
    for name in includes:
        skill = bool(SKILL_INCLUDE.fullmatch(name))
        if "/" in name and not skill:
            problems.append(f"@{name} is not a root file and not a `.claude/skills/<folder>/SKILL.md` file")
            continue
        if not exact_file(repo.root, name):
            problems.append(f"@{name} names no file")
            continue
        size = (repo.root / name).stat().st_size
        total += size
        if skill and size > MAX_SKILL_BYTES:
            problems.append(f"@{name} has {size} bytes, and the limit is {MAX_SKILL_BYTES}")
        if skill and has_symlink(repo.root, name):
            problems.append(f"@{name} is a symbolic link, and a review does not read it")
        if not skill:
            content, problem = read_text(repo.root / name)
            links += file_links(content or "")
            if problem:
                problems.append(f"@{name}: {problem}")
    if total >= MAX_TOTAL_BYTES:
        problems.append(f"{total} bytes with the includes, and the total must be below {MAX_TOTAL_BYTES}")
    if links > MAX_LINKS:
        problems.append(f"{links} links to files in REVIEW.md and its root files, and the limit is {MAX_LINKS}")
    if problems:
        return "wrong", "; ".join(problems), "correct REVIEW.md"
    return "ok", f"{len(includes)} include(s), {total} bytes in all", ""


def review_md_plugin_block(repo):
    text, problem = read_text(repo.root / "REVIEW.md")
    if problem:
        return "unknown", f"REVIEW.md: {problem}", "correct the file by hand"
    if BLOCK_START in (text or ""):
        return "ok", "the block of the code-review plugin is in REVIEW.md: write only outside it", ""
    return "ok", "no block of the code-review plugin", ""


def default_branch_protected(repo):
    facts, problem = repo.branch()
    if problem:
        return "unknown", problem, ""
    name = facts["name"]
    if facts["classic"]:
        return "ok", f"a classic rule protects {name}", ""
    for rule in facts["rules"]:
        reviews = (rule.get("parameters") or {}).get("required_approving_review_count") or 0
        if rule.get("type") == "update" or (rule.get("type") == "pull_request" and reviews >= 1):
            return "ok", f"a ruleset protects {name}", ""
    fix = f"require a pull request with 1 approval or more on {name}, in the GitHub settings: Rules > Rulesets"
    if facts["rules"]:
        return "wrong", f"the rulesets of {name} require no approval and do not restrict updates, so Code Review does not count them", fix
    return "missing", f"no rule protects {name}", fix


def ship_host(repo):
    if repo.kind:
        return "ok", repo.host, ""
    if repo.why_no_host():
        return repo.no_host("add a remote `origin`")
    return "unknown", f"{repo.host or 'a local path'} is not a known host; it can be a self-hosted server", "read the docs page `ship-command`"


def claude_version(repo):
    code, out, err = run(repo.root, "claude", "--version")
    version = version_of(out) if code == 0 else None
    if not version:
        return "unknown", err or "claude --version gave no version", ""
    need = SHIP_VERSION.get(repo.kind, min(SHIP_VERSION.values()))
    if not repo.kind and repo.has_origin and need <= version < max(SHIP_VERSION.values()):
        return "unknown", f"Claude Code {dotted(version)}, and /ship needs {dotted(max(SHIP_VERSION.values()))} on some hosts", "claude update"
    if version < need:
        return "wrong", f"Claude Code {dotted(version)}, and /ship needs {dotted(need)} on this host", "claude update"
    return "ok", f"Claude Code {dotted(version)}", ""


def git_version(repo):
    code, out, err = run(repo.root, "git", "--version")
    version = version_of(out) if code == 0 else None
    if not version:
        return "unknown", err or "git --version gave no version", ""
    if version[:2] < MIN_GIT:
        return "wrong", f"git {dotted(version)}, and /ship needs {dotted(MIN_GIT)}", "update git"
    return "ok", f"git {dotted(version)}", ""


def gh_login(repo):
    if repo.kind and repo.kind != "github":
        return "ok", f"not necessary for {repo.host}, but git needs a saved sign-in or a token", ""
    code, out, err = run(repo.root, "gh", "--version")
    version = version_of(out) if code == 0 else None
    if not version:
        return "unknown", err or "gh --version gave no version", "install the GitHub CLI, then: gh auth login"
    if version[:2] < MIN_GH:
        return "wrong", f"gh {dotted(version)}, and /ship needs {dotted(MIN_GH)}", "update gh"
    code, out, err = run(repo.root, "gh", "auth", "status", "--hostname", "github.com")
    if code is None:
        return "unknown", err, ""
    if code != 0:
        if re.search(r"dial tcp|proxyconnect|no such host|refused|timed? ?out|error connecting|x509|tls:", out + err, re.IGNORECASE):
            return "unknown", "gh cannot reach github.com, so it cannot check the login", ""
        return "missing", "gh has no valid login for github.com", "gh auth login"
    return "ok", f"gh {dotted(version)}, with a login", ""


def approvals_yml(repo):
    name = ".claude/approvals.yml"
    text, problem = read_text(repo.root / name)
    if text is None and not problem:  # Approvals reads the other name only when this file is absent
        name = ".claude/approvals.yaml"
        text, problem = read_text(repo.root / name)
    if problem:
        return bad_file(name, problem, "/claude-approvals")
    if text is None:
        return "missing", "no .claude/approvals.yml", "/claude-approvals"
    match = re.search(r"^[\"']?mode[\"']?[ \t]*:[ \t]*(.*)$", text, re.MULTILINE)
    if not match:
        return "ok", "mode: enforce (no mode line)", ""
    mode = re.sub(r"\s+#.*", "", match.group(1)).strip().strip("'\"")
    if mode not in ("observe", "enforce"):
        return "wrong", f"mode: `{mode}` is not `observe` or `enforce`", "/claude-approvals"
    return "ok", f"mode: {mode}", ""


def classifiers(repo):
    folder = repo.root / ".claude/classifiers"
    try:
        names = sorted(name for name in os.listdir(folder) if (folder / name / "def.yml").is_file())
    except (FileNotFoundError, NotADirectoryError):
        names = []
    except OSError as error:
        return "unknown", f"cannot read .claude/classifiers ({type(error).__name__})", ""
    return "ok", "classifiers: " + (", ".join(names) if names else "none"), ""


def approvals_check_required(repo):
    facts, problem = repo.branch()
    if problem:
        return "unknown", problem, ""
    fix = "/sdlc:setup gate"
    sources = [app for context, app in facts["checks"] if context == CHECK_NAME]
    if CHECK_APP_ID in sources:
        return "ok", f"{facts['name']} requires the check `{CHECK_NAME}` from the Claude app", ""
    if sources:
        return "wrong", f"{facts['name']} requires `{CHECK_NAME}`, but not from the Claude app (ID {CHECK_APP_ID})", fix
    return "missing", f"{facts['name']} does not require the check `{CHECK_NAME}`", fix


ITEMS = (
    ("claude-md", "base", claude_md),
    ("project-settings", "base", project_settings),
    ("permissions-allow", "base", permissions_allow),
    ("local-settings-ignored", "base", local_settings_ignored),
    ("browser-chrome-possible", "run", browser_chrome_possible),
    ("playwright-mcp", "run", playwright_mcp),
    ("host", ("review", "shipping", "gate"), host),
    ("origin-head", "review", origin_head),
    ("review-md", "review", review_md),
    ("review-md-plugin-block", "review", review_md_plugin_block),
    ("default-branch-protected", "review", default_branch_protected),
    ("ship-host", "shipping", ship_host),
    ("claude-version", "shipping", claude_version),
    ("git-version", "shipping", git_version),
    ("gh-login", "shipping", gh_login),
    ("approvals-yml", "gate", approvals_yml),
    ("classifiers", "gate", classifiers),
    ("approvals-check-required", "gate", approvals_check_required),
)


def detect(start, areas=AREAS):
    repo = Repo(start)
    rows = []
    for name, area, check in ITEMS:
        owners = area if isinstance(area, tuple) else (area,)
        shown = next((owner for owner in owners if owner in areas), None)
        if shown:
            try:
                status, detail, fix = check(repo)
            except OSError as error:
                status, detail, fix = "unknown", f"cannot read the files ({type(error).__name__})", ""
            rows.append({"id": name, "area": shown, "status": status, "detail": clean(detail), "fix": clean(fix)})
    return rows


def fit(rows):
    """Return (area, verdict, cause) for each of the 5 areas, from the items of all areas."""
    by_id = {row["id"]: row for row in rows}

    def bad(*names):
        return [by_id[name] for name in names if by_id[name]["status"] != "ok"]

    result = [("base", "fits", "each repository can use it")]
    chrome = bad("browser-chrome-possible")
    result.append(("run", "partly fits", chrome[0]["detail"]) if chrome
                  else ("run", "fits", "no known block for a browser tool"))
    where = bad("host")
    plan = "the hosted features need a Team or Enterprise plan with no ZDR, HIPAA or CMEK, which no script can read"
    if where:
        hosted = "; hosted Code Review also works on a GitHub Enterprise Server" if where[0]["status"] == "unknown" else ""
        result.append(("review", "partly fits", f"only the local review skills: {where[0]['detail']}{hosted}"))
    else:
        result.append(("review", "fits", plan))
    ship = bad("ship-host", "claude-version", "git-version", "gh-login")
    if by_id["ship-host"]["status"] == "missing":
        result.append(("shipping", "does not fit here", by_id["ship-host"]["detail"]))
    elif ship:
        result.append(("shipping", "partly fits", "; ".join(row["detail"] for row in ship)))
    else:
        result.append(("shipping", "fits", "the host and the versions are correct"))
    if not where:
        result.append(("gate", "fits", plan))
    else:
        verdict = "unknown" if where[0]["status"] == "unknown" else "does not fit here"
        result.append(("gate", verdict, where[0]["detail"]))
    return result


def cell(text):
    return text.replace("|", "\\|")


def main(argv=None):
    parser = argparse.ArgumentParser(description="Tell what a repository has of the built-in SDLC setup of Claude Code.")
    form = parser.add_mutually_exclusive_group()
    form.add_argument("--json", action="store_true", help="1 JSON object for each item (the default)")
    form.add_argument("--table", action="store_true", help="a Markdown table")
    form.add_argument("--fit", action="store_true", help="how well each area fits")
    parser.add_argument("--area", choices=AREAS)
    parser.add_argument("--root", default=".")
    args = parser.parse_args(argv)
    if not Path(args.root).is_dir():
        parser.error("--root is not a folder")
    if args.fit:
        for area, verdict, cause in fit(detect(args.root)):
            if args.area in (None, area):
                print(f"{area}: {verdict} - {cause}")
        return 0
    rows = detect(args.root, (args.area,) if args.area else AREAS)
    if args.table:
        print("| Area | Item | Status | Detail | Fix |\n|---|---|---|---|---|")
        for row in rows:
            print("| " + " | ".join(cell(row[key]) for key in ("area", "id", "status", "detail", "fix")) + " |")
        return 0
    for row in rows:
        print(json.dumps(row, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
