#!/usr/bin/env python3
"""Tell if the base branch of a PR asks for up-to-date branches (the strict rule).

Usage: base_strict.py --repo OWNER/NAME --base BRANCH

Prints 1 JSON line: {"update": bool, "strict": "on"|"off"|"unknown", "source": text, "report": text}.
Exit 0 with a result, exit 2 for bad arguments.

The checks, in this order:
1. The rules of the branch (rulesets), in pages of 100 rules, at most 10 pages. A required_status_checks
   rule with strict_required_status_checks_policy true gives "on". More than 10 pages give "unknown".
2. The branch. protection.enabled false gives "off".
3. The required status checks of the classic branch protection. 200 gives strict on or off, 404 gives "off".
A read that fails, or an answer that this script cannot read, gives "unknown". "unknown" updates the branch,
and the report text names the cause, because an update that is not necessary costs less than a branch that
GitHub does not merge.
"""
import argparse
import json
import re
import subprocess
import sys

TIMEOUT = 60
PAGE = 100
MAX_PAGES = 10
HTTP = re.compile(r"HTTP (\d{3})")


class ReadError(Exception):
    """A gh api call that failed. `status` is the HTTP code, or None."""

    def __init__(self, status, line):
        super().__init__(line)
        self.status = status
        self.line = line


def gh_api(path):
    """Return the JSON answer of `gh api <path>`, or raise ReadError."""
    try:
        done = subprocess.run(["gh", "api", path], capture_output=True, text=True, timeout=TIMEOUT)
    except FileNotFoundError:
        raise ReadError(None, "gh is not on PATH") from None
    except subprocess.TimeoutExpired:
        raise ReadError(None, f"gh did not answer in {TIMEOUT} s") from None
    if done.returncode != 0:
        lines = [line.strip() for line in done.stderr.splitlines() if line.strip()]
        first = lines[0] if lines else f"gh exited {done.returncode}"
        found = HTTP.search(done.stderr)
        raise ReadError(int(found.group(1)) if found else None, first)
    try:
        return json.loads(done.stdout)
    except ValueError:
        raise ReadError(None, "the answer is not JSON") from None


def result(strict, source, report=""):
    return {"update": strict != "off", "strict": strict, "source": source, "report": report}


def decide(repo, base, api=gh_api):
    rules_report = f"the rules of `{base}` could not be read"
    for page in range(1, MAX_PAGES + 1):
        try:
            rules = api(f"repos/{repo}/rules/branches/{base}?per_page={PAGE}&page={page}")
        except ReadError as error:
            return result("unknown", "rulesets", f"{rules_report}: {error.line}")
        if not isinstance(rules, list) or not all(isinstance(rule, dict) for rule in rules):
            return result("unknown", "rulesets", f"{rules_report}: the answer is not a list of rules")
        if not rules:
            break
        for rule in rules:
            parameters = rule.get("parameters") or {}
            strict = parameters.get("strict_required_status_checks_policy") is True
            if rule.get("type") == "required_status_checks" and strict:
                return result("on", f"ruleset {rule.get('ruleset_id', '?')}")
    else:
        limit = f"the script reads at most {MAX_PAGES} pages of {PAGE} rules"
        return result("unknown", "rulesets", f"{rules_report}: {limit}")

    branch_report = f"the branch `{base}` could not be read"
    try:
        branch = api(f"repos/{repo}/branches/{base}")
    except ReadError as error:
        return result("unknown", "branch", f"{branch_report}: {error.line}")
    protection = branch.get("protection") if isinstance(branch, dict) else None
    if not isinstance(protection, dict) or not isinstance(protection.get("enabled"), bool):
        return result("unknown", "branch", f"{branch_report}: the answer has no protection.enabled")
    if not protection["enabled"]:
        return result("off", "no strict rule in the rulesets, no classic branch protection")

    classic_report = f"the classic branch protection of `{base}` could not be read"
    try:
        checks = api(f"repos/{repo}/branches/{base}/protection/required_status_checks")
    except ReadError as error:
        if error.status == 404:
            return result("off", "classic branch protection with no required status checks")
        code = f"HTTP {error.status}" if error.status else error.line
        return result("unknown", "classic branch protection", f"{classic_report} ({code})")
    strict = checks.get("strict") if isinstance(checks, dict) else None
    if not isinstance(strict, bool):
        return result("unknown", "classic branch protection", f"{classic_report} (the answer has no strict value)")
    return result("on" if strict else "off", "classic branch protection")


def main(argv=None):
    parser = argparse.ArgumentParser(description="Tell if the base branch asks for up-to-date branches.")
    parser.add_argument("--repo", required=True, help="OWNER/NAME")
    parser.add_argument("--base", required=True, help="the base branch of the PR")
    args = parser.parse_args(argv)
    if not re.fullmatch(r"[\w.-]+/[\w.-]+", args.repo) or not args.base or args.base.startswith("-"):
        parser.error("--repo must be OWNER/NAME and --base a branch name")
    print(json.dumps(decide(args.repo, args.base)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
