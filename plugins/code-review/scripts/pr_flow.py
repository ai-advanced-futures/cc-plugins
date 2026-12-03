#!/usr/bin/env python3
"""Read the PR flow section of the code-review contract, and decide an approval or a review request.

Usage:
  pr_flow.py section --contract PATH
  pr_flow.py approve --repo OWNER/NAME --pr N --me LOGIN --contract REPO_PATH
  pr_flow.py route   --repo OWNER/NAME --pr N --me LOGIN --contract REPO_PATH [--now ISO] [--wait-seconds S]

approve and route read the contract at REPO_PATH from the base branch of the PR (gh api contents),
never from the working tree, so a PR cannot change the gate of its own approval.

Each command prints 1 JSON object. Exit 0 with a result, exit 2 for bad arguments.
A read that fails gives "approve": false (approve) or "action": "escalate" (route), with a reason.

The format of the section is in references/pr-flow.md. This file holds the only CODEOWNERS matcher of the
plugin: the patterns of CODEOWNERS, of Allowed paths, and of Code-owner protection all use it.
"""
import argparse
import base64
import json
import re
import subprocess
import sys
from datetime import datetime, timezone
from urllib.parse import quote

TIMEOUT = 60
PAGE = 100
FILE_LIMIT = 3000
HTTP = re.compile(r"HTTP (\d{3})")
CODEOWNERS_PATHS = (".github/CODEOWNERS", "CODEOWNERS", "docs/CODEOWNERS")
KEYS = {
    "unattended approval": "level",
    "allowed paths": "allowed",
    "code-owner protection": "protection",
    "review route": "route",
}
LEVELS = ("advisory", "owner-safe", "full")
HEADING = re.compile(r"^##\s+(?:\d+\.\s*)?PR flow\s*$", re.I)
BULLET = re.compile(r"^\s*[-*]\s*([A-Za-z][A-Za-z -]*?)\s*:\s*(.*?)\s*$")


# --- gh -------------------------------------------------------------------------------------------

class ReadError(Exception):
    """A gh api call that failed. `status` is the HTTP code, or None. `cause` is a short text."""

    def __init__(self, status, cause):
        super().__init__(cause)
        self.status = status
        self.cause = cause


def gh_api(path):
    """Return the JSON answer of `gh api <path>`, or raise ReadError."""
    try:
        done = subprocess.run(["gh", "api", path], capture_output=True, text=True, timeout=TIMEOUT)
    except FileNotFoundError:
        raise ReadError(None, "gh is not on PATH") from None
    except subprocess.TimeoutExpired:
        raise ReadError(None, f"gh did not answer in {TIMEOUT} s") from None
    if done.returncode != 0:
        found = HTTP.search(done.stderr)
        status = int(found.group(1)) if found else None
        message = ""
        try:
            message = json.loads(done.stdout).get("message", "")
        except (ValueError, AttributeError):
            pass
        if not message:
            lines = [line.strip() for line in done.stderr.splitlines() if line.strip()]
            message = lines[0] if lines else f"gh exited {done.returncode}"
            message = re.sub(r"^gh:\s*", "", message)
            message = re.sub(r"\s*\(HTTP \d{3}\)\s*$", "", message)
        cause = f"HTTP {status}: {message}" if status else message
        raise ReadError(status, cause)
    try:
        return json.loads(done.stdout)
    except ValueError:
        raise ReadError(None, "the answer is not JSON") from None


def gh_pages(path, api):
    """Read each page of a list endpoint with per_page and page, and return all entries."""
    out = []
    page = 1
    while True:
        sep = "&" if "?" in path else "?"
        data = api(f"{path}{sep}per_page={PAGE}&page={page}")
        if not isinstance(data, list):
            raise ReadError(None, f"{path}: the answer is not a list")
        out.extend(data)
        if len(data) < PAGE:
            return out
        page += 1


# --- the section ----------------------------------------------------------------------------------

def parse_section(text):
    """Return the settings of the PR flow section. text None means no contract file."""
    out = {"present": False, "source": "default", "level": "owner-safe", "allowed": [],
           "protection": ["codeowners"], "route": [], "notes": []}
    if text is None:
        out["notes"].append("no contract file: owner-safe")
        return out
    text = re.sub(r"<!--.*?-->", "", text, flags=re.S)
    lines = text.splitlines()
    start = next((i for i, line in enumerate(lines) if HEADING.match(line)), None)
    if start is None:
        out["notes"].append("no PR flow section: owner-safe")
        return out
    out["present"] = True
    out["source"] = "contract"
    seen = set()
    for line in lines[start + 1:]:
        if line.startswith("## "):
            break
        found = BULLET.match(line.replace("`", ""))
        if not found:
            continue
        name, value = found.group(1), found.group(2).strip()
        key = KEYS.get(name.lower())
        if key is None:
            out["notes"].append(f"unknown key {name!r} skipped")
            continue
        if key in seen:
            out["notes"].append(f"second {name!r} line skipped")
            continue
        seen.add(key)
        if key == "level":
            if value.lower() in LEVELS:
                out["level"] = value.lower()
            else:
                out["notes"].append(f"unknown level {value!r}: owner-safe")
            continue
        items = [] if value.lower() in ("", "none") else [v.strip() for v in value.split(",") if v.strip()]
        if key == "route":
            items = [v.lstrip("@") for v in items]
        out[key] = items
    return out


def read_section(path):
    try:
        with open(path, encoding="utf-8") as handle:
            return parse_section(handle.read())
    except FileNotFoundError:
        return parse_section(None)


def read_base_section(repo, base, path, api):
    """Return the PR flow section of the contract on the base branch, never the copy of the PR head.

    A PR that changes its own contract must not change the gate of its own approval."""
    try:
        data = api(f"repos/{repo}/contents/{quote(path)}?ref={quote(base, safe='')}")
    except ReadError as err:
        if err.status == 404:
            return parse_section(None)
        raise ReadError(err.status, f"contract read at {path}: {err.cause}") from None
    try:
        return parse_section(base64.b64decode(data.get("content", "")).decode("utf-8"))
    except (ValueError, AttributeError, UnicodeDecodeError):
        raise ReadError(None, f"contract at {path} cannot be decoded") from None


# --- CODEOWNERS -----------------------------------------------------------------------------------

def pattern_regex(pattern):
    """Return the regex of 1 CODEOWNERS pattern (GitHub docs, "About code owners")."""
    anchored = pattern.startswith("/")
    body_text = pattern.lstrip("/")
    dir_only = body_text.endswith("/")
    body_text = body_text.rstrip("/")
    if "/" in body_text:
        anchored = True
    last = body_text.split("/")[-1]
    body = ""
    i = 0
    while i < len(body_text):
        if body_text.startswith("**/", i):
            body += "(?:.*/)?"
            i += 3
        elif body_text.startswith("**", i):
            body += ".*"
            i += 2
        elif body_text[i] == "*":
            body += "[^/]*"
            i += 1
        elif body_text[i] == "?":
            body += "[^/]"
            i += 1
        else:
            body += re.escape(body_text[i])
            i += 1
    prefix = "" if anchored else "(?:.*/)?"
    # A last segment with no "*" names a file or a folder, so it owns the folder contents too.
    # A last segment with "*" matches that level only: docs/* owns docs/a.md, not docs/b/c.md.
    suffix = "/.*" if dir_only else ("" if "*" in last else "(?:/.*)?")
    return re.compile("^" + prefix + body + suffix + "$")


def parse_codeowners(text):
    rules = []
    for raw in text.splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or line.startswith("!"):
            continue
        tokens = line.split()
        owners = []
        for token in tokens[1:]:
            if token.startswith("#"):
                break
            owners.append(token)
        try:
            rules.append((pattern_regex(tokens[0]), owners))
        except re.error:
            continue  # GitHub skips a line with bad syntax.
    return rules


def owners_of(rules, path):
    """The owners of the last matching rule. A rule with no owner gives no owner."""
    hit = []
    for regex, owners in rules:
        if regex.match(path):
            hit = owners
    return hit


def matches(globs, path):
    return any(pattern_regex(g).match(path) for g in globs)


def read_codeowners(repo, base, api):
    """Return the rules of the CODEOWNERS file of the base branch, or None when no file exists."""
    for location in CODEOWNERS_PATHS:
        try:
            data = api(f"repos/{repo}/contents/{location}?ref={quote(base, safe='')}")
        except ReadError as err:
            if err.status == 404:
                continue
            raise ReadError(err.status, f"CODEOWNERS read at {location}: {err.cause}") from None
        try:
            text = base64.b64decode(data.get("content", "")).decode("utf-8")
        except (ValueError, AttributeError, UnicodeDecodeError):
            raise ReadError(None, f"CODEOWNERS at {location} cannot be decoded") from None
        return parse_codeowners(text)
    return None


# --- the PR ---------------------------------------------------------------------------------------

def read_pr(repo, number, api):
    try:
        pr = api(f"repos/{repo}/pulls/{number}")
    except ReadError as err:
        raise ReadError(err.status, f"PR read failed: {err.cause}") from None
    if not isinstance(pr, dict) or "base" not in pr:
        raise ReadError(None, "PR read failed: the answer has no base")
    return pr


def read_paths(repo, number, pr, api):
    """Each filename and each previous_filename of the PR. Raise ReadError when the list is not complete."""
    want = pr.get("changed_files")
    if not isinstance(want, int):
        raise ReadError(None, "PR read failed: the answer has no changed_files")
    if want > FILE_LIMIT:
        raise ReadError(None, f"file list incomplete: GitHub lists at most {FILE_LIMIT} files of a PR")
    try:
        files = gh_pages(f"repos/{repo}/pulls/{number}/files", api)
    except ReadError as err:
        raise ReadError(err.status, f"file list read failed: {err.cause}") from None
    if len(files) < want:
        raise ReadError(None, f"file list incomplete: {len(files)} of {want} files")
    paths = []
    for entry in files:
        for key in ("filename", "previous_filename"):
            value = entry.get(key)
            if value and value not in paths:
                paths.append(value)
    return paths


# --- approve --------------------------------------------------------------------------------------

def membership(team, me, api, cache):
    """Return (state, cause) for team "org/slug": "member", "not-member", or "unreadable"."""
    if team in cache:
        return cache[team]
    org, _, slug = team.partition("/")
    try:
        data = api(f"orgs/{org}/teams/{slug}/memberships/{me}")
        state = data.get("state") if isinstance(data, dict) else None
        if state == "active":
            result = ("member", "")
        elif state == "pending":
            result = ("not-member", "")
        else:
            result = ("unreadable", f"unknown state {state!r}")
    except ReadError as err:
        if err.status == 404:
            try:
                api(f"orgs/{org}/teams/{slug}")
                result = ("not-member", "")
            except ReadError as team_err:
                result = ("unreadable", team_err.cause)
        else:
            result = ("unreadable", err.cause)
    cache[team] = result
    return result


def why_owner(owners, me, api, cache):
    """The reason that a path is protected by its CODEOWNERS owners, or None."""
    for owner in owners:
        if not owner.startswith("@"):
            if "@" in owner:
                return "email owner"
            continue
        name = owner[1:]
        if "/" in name:
            state, cause = membership(name, me, api, cache)
            if state == "member":
                return f"team @{name}: member"
            if state == "unreadable":
                return f"team @{name}: membership cannot be read ({cause})"
        elif name.lower() == me.lower():
            return f"owner @{name}"
    return None


def decide_approve(contract, repo, number, me, api=gh_api):
    try:
        pr = read_pr(repo, number, api)
        section = read_base_section(repo, pr["base"]["ref"], contract, api)
    except ReadError as err:
        return {"approve": False, "level": "owner-safe", "source": "default", "paths": [],
                "reason": f"PR flow check failed: {err.cause}", "notes": []}
    level = section["level"]
    out = {"approve": False, "level": level, "source": section["source"], "paths": [], "reason": "",
           "notes": list(section["notes"])}
    if level == "advisory":
        out["reason"] = "PR flow is advisory"
        return out
    globs = [g for g in section["protection"] if g.lower() != "codeowners"]
    use_codeowners = level == "owner-safe" and any(g.lower() == "codeowners" for g in section["protection"])
    if not globs and not use_codeowners:
        out["approve"] = True
        return out
    try:
        paths = read_paths(repo, number, pr, api)
        rules = read_codeowners(repo, pr["base"]["ref"], api) if use_codeowners else None
    except ReadError as err:
        out["reason"] = f"PR flow check failed: {err.cause}"
        return out
    cache = {}
    for path in paths:
        if matches(section["allowed"], path):
            continue
        why = None
        if rules:
            why = why_owner(owners_of(rules, path), me, api, cache)
        if why is None and matches(globs, path):
            why = "protection glob"
        if why:
            out["paths"].append({"path": path, "why": why})
    out["approve"] = not out["paths"]
    return out


# --- route ----------------------------------------------------------------------------------------

def parse_time(text):
    return datetime.fromisoformat(text.replace("Z", "+00:00"))


def is_bot(user):
    """A bot account: its type is Bot, or its login ends in [bot] (letter case ignored)."""
    user = user or {}
    return (user.get("type") or "").lower() == "bot" or (user.get("login") or "").lower().endswith("[bot]")


def decide_route(contract, repo, number, me, now, wait_seconds, api=gh_api):
    out = {"action": "escalate", "reviewers": [], "reason": "", "notes": []}
    try:
        pr = read_pr(repo, number, api)
        section = read_base_section(repo, pr["base"]["ref"], contract, api)
    except ReadError as err:
        out["reason"] = err.cause
        return out
    out["notes"] = list(section["notes"])
    if pr.get("draft"):
        out["action"] = "stop"
        out["reason"] = f"PR #{number} is a draft: no review request, and the PR stays a draft"
        return out
    owner = repo.split("/")[0]
    author = ((pr.get("user") or {}).get("login") or "").lower()
    us = {author, me.lower()}
    requested = {(r.get("login") or "").lower() for r in pr.get("requested_reviewers") or []}
    requested |= {f"{owner}/{t.get('slug') or ''}".lower() for t in pr.get("requested_teams") or []}
    try:
        reviews = gh_pages(f"repos/{repo}/pulls/{number}/reviews", api)
    except ReadError as err:
        out["reason"] = f"review list read failed: {err.cause}"
        return out
    reviewed = {((r.get("user") or {}).get("login") or "").lower() for r in reviews}
    asked = (requested | reviewed) - us - {""}
    if section["route"]:
        new = [e for e in section["route"] if e.lower() not in asked and e.lower() not in us]
        out["action"] = "request" if new else "loop"
        out["reviewers"] = new
        return out
    people = {(r.get("login") or "").lower() for r in pr.get("requested_reviewers") or [] if not is_bot(r)}
    people |= {f"{owner}/{t.get('slug') or ''}".lower() for t in pr.get("requested_teams") or []}
    people |= {((r.get("user") or {}).get("login") or "").lower() for r in reviews if not is_bot(r.get("user"))}
    if people - us - {""}:
        out["action"] = "loop"
        return out
    try:
        rules = read_codeowners(repo, pr["base"]["ref"], api)
        if rules is None:
            out["reason"] = "no review route and no CODEOWNERS file: nobody to ask"
            return out
        paths = read_paths(repo, number, pr, api)
    except ReadError as err:
        out["reason"] = err.cause
        return out
    if not any(owners_of(rules, p) for p in paths):
        out["reason"] = "CODEOWNERS owns no changed path, so GitHub requests nobody"
        return out
    try:
        events = gh_pages(f"repos/{repo}/issues/{number}/timeline", api)
        times = [e["created_at"] for e in events if e.get("event") == "ready_for_review" and e.get("created_at")]
        ready = parse_time(max(times, key=parse_time) if times else pr["created_at"])
    except (ReadError, KeyError, ValueError, TypeError) as err:
        out["reason"] = f"ready time read failed: {getattr(err, 'cause', err)}"
        return out
    if (now - ready).total_seconds() < wait_seconds:
        out["action"] = "wait"
        return out
    out["reason"] = "no review request came 1 wake after the PR was ready, and no route names a reviewer"
    return out


# --- main -----------------------------------------------------------------------------------------

def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = parser.add_subparsers(dest="command", required=True)
    sec = sub.add_parser("section")
    sec.add_argument("--contract", required=True)
    for name in ("approve", "route"):
        cmd = sub.add_parser(name)
        cmd.add_argument("--repo", required=True)
        cmd.add_argument("--pr", required=True, type=int)
        cmd.add_argument("--me", required=True)
        cmd.add_argument("--contract", required=True)
        if name == "route":
            cmd.add_argument("--now")
            cmd.add_argument("--wait-seconds", type=int, default=1500)
    args = parser.parse_args(argv)
    if args.command != "section" and not re.fullmatch(r"[\w.-]+/[\w.-]+", args.repo):
        parser.error("--repo must be OWNER/NAME")
    if args.command != "section" and not args.me.strip():
        parser.error("--me must name the running account")
    if args.command != "section" and (args.contract.startswith("/") or ".." in args.contract.split("/")):
        parser.error("--contract must be a path in the repository, such as .claude/code-review/contract.md")
    if args.command == "section":
        result = read_section(args.contract)
    elif args.command == "approve":
        result = decide_approve(args.contract, args.repo, args.pr, args.me)
    else:
        try:
            now = parse_time(args.now) if args.now else datetime.now(timezone.utc)
        except ValueError:
            parser.error("--now must be an ISO time")
        result = decide_route(args.contract, args.repo, args.pr, args.me, now, args.wait_seconds)
    print(json.dumps(result))
    return 0


if __name__ == "__main__":
    sys.exit(main())
