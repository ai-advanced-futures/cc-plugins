#!/usr/bin/env python3
"""Check the setup of the person who runs it for work with the sofa team of a repository.

    onboarding_check.py [--repo PATH] [--json]

It prints 1 row for each setup item: id, area, status, blocks_start, detail, fix (the shape of
readiness.py). status is ok, missing, wrong or unknown. blocks_start is always false, because the
check starts nothing. With --json, 1 JSON object for each line. When the person has no person page,
it also prints 1 object with the id "draft": the batch line and the text of a request for a page.

It writes nothing: no file, no store, no git fetch, no gh write, no plugin install.
It reads .claude/settings.json of the repository only, not a user or local settings file.

Exit 0 when it ran to the end, also with rows that are not ok. Exit 2 when --repo is not in a git
repository, or the repository has no docs/adlc.md.

The commands come from the environment, so tests can replace them:
READINESS_GH (default gh) and READINESS_CLAUDE (default claude).
"""
import argparse
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
import readiness as rd  # noqa: E402

# Claude Code knows this marketplace with no extraKnownMarketplaces entry.
OFFICIAL_MARKETPLACE = "claude-plugins-official"
TEAM_REQUEST = "send the request on the route of the draft request (team request)"
SOURCE_KEYS = {"github": "repo", "git": "url", "url": "url", "directory": "path", "file": "path"}


def run_in(args, cwd, timeout=60):
    """Run a command in the folder cwd. Returns (exit code, stdout, stderr). Never raises."""
    try:
        p = subprocess.run(args, capture_output=True, text=True, timeout=timeout, cwd=cwd)
        return p.returncode, p.stdout, p.stderr
    except FileNotFoundError:
        return 127, "", f"{args[0]}: not found"
    except subprocess.TimeoutExpired:
        return 124, "", f"{args[0]}: timeout"
    except OSError as e:
        return 126, "", str(e)


def row(id_, area, status, detail="", fix=""):
    return rd.item(id_, area, status, detail, fix)


def first_line(text):
    return next((line.strip() for line in text.splitlines() if line.strip()), "no output")


def repo_slug(value):
    """owner/name from the Repository value of section 1 (a slug or a GitHub URL), or None."""
    value = rd.first_token(value or "").strip().rstrip("/")
    if value.endswith(".git"):
        value = value[:-4]
    for prefix in ("https://github.com/", "http://github.com/", "git@github.com:", "github.com/"):
        if value.startswith(prefix):
            value = value[len(prefix):]
    parts = value.split("/")
    if len(parts) == 2 and all(parts) and not value.startswith("<"):
        return value
    return None


def chat_value(values):
    """The Slack value of section 1: (kind, channel). kind is channel, none or placeholder."""
    slack = rd.first_token(values.get("Slack", "none") or "none")
    if slack.startswith("<"):
        return "placeholder", ""
    if not slack or slack.lower() == "none":
        return "none", ""
    return "channel", slack


# --- access ---

def check_gh(repo):
    rc, out = repo.gh_status()
    if rc == 127:
        return None, row("gh-login", "access", "missing", "gh is not on the PATH",
                         "install the GitHub CLI (gh), then gh auth login")
    login = rd.gh_person(out)
    if login is None:
        return None, row("gh-login", "access", "missing",
                         "gh auth status names no active account of a person "
                         "(no account, an App login, or a text that is not a GitHub login)",
                         "gh auth login with your own GitHub account")
    return login, row("gh-login", "access", "ok", f"gh is logged in as {login}")


def check_repo_access(root, values, login):
    slug = repo_slug(values.get("Repository", ""))
    if login is None:
        return row("repo-access", "access", "unknown", "needs gh-login", "fix gh-login first")
    if slug is None:
        return row("repo-access", "access", "unknown", "section 1 of docs/adlc.md has no Repository value")
    fix = f"ask a person with admin rights on {slug} for write access (admin step)"
    rc, out, err = run_in([rd.cmd_name("READINESS_GH", "gh"), "api", f"repos/{slug}"], root)
    if rc != 0:
        if "HTTP 404" in err or "HTTP 404" in out:
            return row("repo-access", "access", "missing", f"{login} cannot see {slug}", fix)
        return row("repo-access", "access", "unknown", f"gh api repos/{slug}: {first_line(err or out)}")
    try:
        perms = json.loads(out).get("permissions")
    except (ValueError, AttributeError):
        return row("repo-access", "access", "unknown", f"gh api repos/{slug} gave output that is not JSON")
    if not isinstance(perms, dict):
        return row("repo-access", "access", "unknown", f"gh api repos/{slug} gave no permissions")
    if any(perms.get(k) is True for k in ("push", "maintain", "admin")):
        return row("repo-access", "access", "ok", f"{login} can write to {slug}")
    return row("repo-access", "access", "wrong", f"{login} can read {slug} but cannot write to it", fix)


# --- plugins ---

def project_settings(root):
    """The object of .claude/settings.json: {} when the file is missing, None when it does not parse."""
    path = Path(root) / ".claude" / "settings.json"
    if not path.exists():
        return {}
    try:
        data = rd.read_json(path)
    except ValueError:
        return None
    return data if isinstance(data, dict) else None


def enabled_plugins(settings):
    """The keys of enabledPlugins with the value true, as (plugin, marketplace)."""
    plugins = settings.get("enabledPlugins")
    if not isinstance(plugins, dict):
        return []
    pairs = []
    for key, on in plugins.items():
        name, sep, market = str(key).rpartition("@")
        if on is True and sep and name and market:
            pairs.append((name, market))
    return pairs


def claude_json(root, *args):
    """The JSON list of a claude command, or None when claude is missing or the output is no list."""
    rc, out, _ = run_in([rd.cmd_name("READINESS_CLAUDE", "claude"), *args, "--json"], root)
    if rc != 0:
        return None
    try:
        data = json.loads(out)
    except ValueError:
        return None
    return data if isinstance(data, list) else None


def marketplace_source(settings, name):
    """The source text of the extraKnownMarketplaces entry of a marketplace, or None."""
    extra = settings.get("extraKnownMarketplaces")
    entry = extra.get(name) if isinstance(extra, dict) else None
    source = entry.get("source") if isinstance(entry, dict) else None
    if not isinstance(source, dict):
        return None
    key = SOURCE_KEYS.get(source.get("source"))
    value = source.get(key) if key else None
    return value if isinstance(value, str) and value else None


def check_plugins(root, settings):
    if settings is None:
        cause = ".claude/settings.json does not parse, or is not a JSON object"
        return [row("settings-marketplace", "plugins", "unknown", cause),
                row("plugins", "plugins", "unknown", cause, "correct .claude/settings.json")]
    pairs = enabled_plugins(settings)
    markets = sorted({m for _, m in pairs})
    rows, missing_markets = [], set()
    known = claude_json(root, "plugin", "marketplace", "list")
    for name in markets:
        if known is None:
            rows.append(row(f"marketplace-{name}", "plugins", "unknown",
                            "claude plugin marketplace list --json did not run or gave no JSON list"))
            continue
        if any(isinstance(m, dict) and m.get("name") == name for m in known):
            rows.append(row(f"marketplace-{name}", "plugins", "ok", f"the marketplace {name} is known"))
            continue
        missing_markets.add(name)
        source = marketplace_source(settings, name)
        fix = (f"claude plugin marketplace add {source}" if source else
               f"ask the operator of the factory for the source of the marketplace {name} (operator step)")
        rows.append(row(f"marketplace-{name}", "plugins", "missing", f"the marketplace {name} is not known", fix))

    extra = settings.get("extraKnownMarketplaces")
    extra = extra if isinstance(extra, dict) else {}
    no_entry = [m for m in markets if m != OFFICIAL_MARKETPLACE and m not in extra]
    if no_entry:
        rows.append(row("settings-marketplace", "plugins", "unknown",
                        "known value, not a fault: .claude/settings.json has no extraKnownMarketplaces entry for "
                        + ", ".join(no_entry),
                        "ask the team to add the entry, so that a new clone gets the marketplace; " + TEAM_REQUEST))
    else:
        rows.append(row("settings-marketplace", "plugins", "ok",
                        "each marketplace of enabledPlugins has an extraKnownMarketplaces entry"))

    listed = claude_json(root, "plugin", "list")
    real_root = os.path.realpath(root)

    def counts(obj, plugin_id):
        if not isinstance(obj, dict) or obj.get("id") != plugin_id or obj.get("enabled") is not True:
            return False
        project = obj.get("projectPath")
        return not project or os.path.realpath(project) == real_root

    for name, market in pairs:
        plugin_id = f"{name}@{market}"
        if listed is None:
            rows.append(row(f"plugin-{plugin_id}", "plugins", "unknown",
                            "claude plugin list --json did not run or gave no JSON list"))
        elif any(counts(o, plugin_id) for o in listed):
            rows.append(row(f"plugin-{plugin_id}", "plugins", "ok", f"{plugin_id} is installed and enabled"))
        else:
            fix = f"claude plugin install {plugin_id} --scope project"
            if market in missing_markets:
                fix = f"first add the marketplace {market}, then {fix}"
            rows.append(row(f"plugin-{plugin_id}", "plugins", "missing",
                            f"{plugin_id} is not installed and enabled for this folder", fix))
    return rows


# --- tools ---

def check_uv():
    if shutil.which("uv"):
        return row("uv", "tools", "ok", "uv is on the PATH")
    return row("uv", "tools", "missing", "uv is not on the PATH; the brain scripts of the plugins run with uv",
               "install uv (https://docs.astral.sh/uv/)")


# --- human ---

def check_person(root, login, chat_kind):
    """The rows person-page, person-chat-id and person-owns, and the person page or None."""
    try:
        path, fault = rd.knowledge_entry(root)
    except (ValueError, AttributeError):
        cause = ".claude/knowledge.json does not parse"
        return [row(i, "human", "unknown", cause) for i in ("person-page", "person-chat-id", "person-owns")], None, False
    if login is None:
        cause = "needs gh-login"
        return [row(i, "human", "unknown", cause) for i in ("person-page", "person-chat-id", "person-owns")], None, False
    if not path:
        cause = fault or "the repository has no knowledge brain"
        return [row(i, "human", "unknown", cause) for i in ("person-page", "person-chat-id", "person-owns")], None, False
    ref = rd.default_branch(root)
    rc, _ = rd.run(["git", "-C", str(root), "rev-parse", "--verify", "--quiet", f"{ref}^{{commit}}"])
    if rc != 0:
        return [row(i, "human", "unknown", f"cannot read {ref}", "git fetch origin, then run the check again")
                for i in ("person-page", "person-chat-id", "person-owns")], None, False
    pages = rd.branch_person_pages(root, ref, path)
    page = next((p for p in pages if p.get("github", "").casefold() == login.casefold()), None)
    if page is None:
        no_page = "no person page"
        return [row("person-page", "human", "missing",
                    f"no person page on {ref} has the tag github:{login} (from {ref} of the last fetch)",
                    "see the draft request below; when the page is merged, git fetch origin, then run the check again"),
                row("person-chat-id", "human", "unknown", no_page),
                row("person-owns", "human", "unknown", no_page)], None, True
    rows = [row("person-page", "human", "ok",
                f"{path}/entities/{page['slug']}.md has the tag github:{page['github']} (from {ref} of the last fetch)")]
    if chat_kind != "channel":
        rows.append(row("person-chat-id", "human", "ok", "the repository has no Slack channel"))
    elif page.get("slack_id"):
        rows.append(dict(row("person-chat-id", "human", "ok", "your page has a Slack ID"), slack_id=page["slack_id"]))
    else:
        rows.append(row("person-chat-id", "human", "missing", "a card for you cannot mention you in Slack",
                        "ask the team to add your Slack ID to your page; " + TEAM_REQUEST))
    if page.get("owns"):
        rows.append(row("person-owns", "human", "ok", "your page names " + ", ".join(page["owns"])))
    else:
        rows.append(row("person-owns", "human", "unknown",
                        "known value, not a fault: your page names no decision area that you own; "
                        "the team sends you no card of a decision area"))
    return rows, page, False


def draft(login, chat_kind, channel):
    batch = {"name": "", "role": "", "owns": [], "escalates_to": "", "slack": "", "slack_id": "", "github": login}
    obj = {"id": "draft", "login": login, "batch": json.dumps(batch),
           "text": (f"Please add a person page for me to the human team. GitHub: {login}. "
                    "Name, role and the areas I own: <fill in>.")}
    if chat_kind == "channel":
        obj.update(route="channel", channel=channel)
    else:
        obj["route"] = "request"
    return obj


def run_checks(root):
    repo = rd.Repo(root)
    values = repo.setup_values()
    chat_kind, channel = chat_value(values)
    login, gh_row = check_gh(repo)
    rows = [gh_row, check_repo_access(root, values, login)]
    rows += check_plugins(root, project_settings(root))
    rows.append(check_uv())
    person_rows, _, no_page = check_person(root, login, chat_kind)
    rows += person_rows
    rows.append(row("chat-channel", "human", "unknown", f"a model step checks this row; Slack: {channel or chat_kind}"))
    rows.append(row("live-links", "team", "unknown", "no tracked file holds the links of the live Board and floor"))
    extra = [draft(login, chat_kind, channel)] if no_page else []
    return rows, extra


def print_table(rows, extra, chat_kind, channel):
    route = "channel" if chat_kind == "channel" else "request"
    ROUTE_TEXT = {"channel": f"post the request text as a top-level message in {channel}.",
                  "request": "give the request text to the operator of the factory, who runs /sofa:request."}
    order = {"missing": 0, "wrong": 0, "unknown": 1, "ok": 2}
    data = [[r["id"], r["status"], r["fix"] or r["detail"]] for r in sorted(rows, key=lambda r: order[r["status"]])]
    print("| Item | Status | Fix |")
    print("|---|---|---|")
    for d in data:
        print("| " + " | ".join(c.replace("|", "\\|") for c in d) + " |")
    if not extra and any("(team request)" in r["fix"] for r in rows if r["status"] != "ok"):
        print()
        print("Route of a team request: " + ROUTE_TEXT[route])
    for obj in extra:
        print()
        print("Draft request for a person page:")
        print(obj["text"])
        print("Batch line (for the session that writes the page): " + obj["batch"])
        print("Route: " + ROUTE_TEXT[route])


def main():
    ap = argparse.ArgumentParser(description="Check your setup for work with the sofa team of a repository.")
    ap.add_argument("--repo", default=".", help="repository path (default: the current folder)")
    ap.add_argument("--json", action="store_true", help="1 JSON object for each line")
    args = ap.parse_args()
    root = rd.git_root(args.repo)
    if root is None:
        print(f"onboarding_check.py: not a git repository: {args.repo}", file=sys.stderr)
        return 2
    if not (Path(root) / "docs" / "adlc.md").exists():
        print("onboarding_check.py: the repository has no docs/adlc.md", file=sys.stderr)
        return 2
    rows, extra = run_checks(root)
    chat_kind, channel = chat_value(rd.Repo(root).setup_values())
    if args.json:
        for obj in rows + extra:
            print(json.dumps(obj, ensure_ascii=False))
    else:
        print_table(rows, extra, chat_kind, channel)
    return 0


if __name__ == "__main__":
    sys.exit(main())
