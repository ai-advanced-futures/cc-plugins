"""Publish a fixed Plan source to GitHub. The caller holds the workspace lock.

PRD sources are read-only. Product roadmap files stay unchanged.
GitHub is a view, never a work-state source.
"""
from __future__ import annotations

import copy
import json
import posixpath
import re
import time
from contextlib import contextmanager
from dataclasses import dataclass
from bisect import bisect_left, bisect_right
from datetime import datetime, timezone
from html import escape
from html.parser import HTMLParser
from urllib.parse import unquote, urlsplit

import mistune
from mistune.block_parser import BLOCK_TAGS
from mistune.renderers.markdown import MarkdownRenderer
from mistune.plugins.math import math_in_list, math_in_quote
from mistune.util import unescape

from . import ItemError, PlanError, model, queue
from .proc import CommandError, capture
from .sources import PRD, TRACE_TYPES
from .workspace import StoreBusy, late_busy_text

MAX_PAGES = 100
HOUR = 3600
WRITE_GAP = 1.0        # seconds between the starts of 2 writes
WRITES_PER_HOUR = 400  # writes in each 3,600 seconds; GitHub allows 500 content writes an hour
BATCH = 10             # writes between 2 checkpoints
PART_WRITES = 40       # default writes of 1 part
# PLAN-STORY-985 (D-11169): a part has no time budget. The 90 s budget was only for the store lock, and the GitHub calls of
# apply now hold no store lock.
PUB_CHANGED = "publication changed during apply; preview again before writing"
MAX_WAIT = 60          # the longest wait for a rate limit, in seconds
MARKER_MARGIN = 120    # seconds that a marker read looks before the pending mark, in GitHub time
DATE_BOUND = 86_400    # seconds: a `Date` further than this from the machine clock is not GitHub time (PLAN-STORY-650)
CONFIG_KEYS = ("repo", "owner", "number", "writer", "type_mode")
SETTLE = 30            # seconds from the start of an apply to the marker read of a prior create; GitHub ends a request after 10 seconds
RATE_KINDS = {"secondary-rate-limit", "rate-limit"}
SECONDARY = re.compile(r"secondary rate limit|abuse detection|submitted too quickly", re.IGNORECASE)
PRIMARY = re.compile(r"API rate limit (?:already )?exceeded", re.IGNORECASE)
GITHUB_TIMEOUT = re.compile(r"couldn't respond to your request in time", re.IGNORECASE)
NETWORK = re.compile(r"dial tcp|connection (?:reset|refused)|no such host|TLS handshake|i/o timeout|unexpected EOF", re.IGNORECASE)
HTTP_SUFFIX = re.compile(r"\(HTTP (\d{3})\)")
STATUS_LINE = re.compile(r"HTTP/\S+ (\d{3})")
# The IMF-fixdate form of a `Date` header (RFC 9110 section 5.6.7), for example `Tue, 17 Nov 2026 13:06:08 GMT`.
HTTP_DATE = re.compile(r"(Mon|Tue|Wed|Thu|Fri|Sat|Sun), ([0-9]{2}) (Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec) "
                       r"([0-9]{4}) ([0-9]{2}):([0-9]{2}):([0-9]{2}) GMT", re.ASCII)
MONTHS = ("Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec")
NEXT_PAGE = re.compile(r'<https://api\.github\.com/([^>]+)>;\s*rel="next"')
WORK = set(model.WORK_TYPES)
DATES = {"planned_start_date": "Planned start", "planned_end_date": "Planned end",
         "actual_start_date": "Actual start", "actual_end_date": "Actual end"}
CLOSED = {"done", "released", "cancelled"}
# A Bug or a SecurityFinding is never published (ADR-0059), so its prefix is not a reference kind of a body.
REFERENCE_KINDS = "|".join(sorted({*(prefix for kind, prefix in model.PREFIXES.items() if kind not in model.RECORD_TYPES),
                                 *(kind.upper() for kind in TRACE_TYPES),
                                 "CAP", "REQUIREMENT", "AC"}, key=len, reverse=True))
REFERENCE_ID = re.compile(r"(?i:(?:RUN-\d{8}-\d{6}-[0-9a-f]{4}|(?:PLAN-)?(?:" + REFERENCE_KINDS + r")-\d+))")
REFERENCE_NAME = re.compile(r"(?:[A-Z][A-Z0-9]*(?:-[A-Za-z0-9]+)+|(?i:(?:PLAN-)?(?:" + REFERENCE_KINDS + r")-[A-Za-z0-9]+(?:-[A-Za-z0-9]+)*))\Z")
# The local part and the scheme have a length limit (RFC 5321: 64 characters; a scheme of 31 characters or less),
# so a long run of such characters costs 1 scan per start, not 1 scan to the end of the run (issue 3088).
EMAIL = (r"[a-zA-Z0-9.!#$%&'*+\/=?^_`{|}~-]{1,64}@"
         r"[a-zA-Z0-9](?:[a-zA-Z0-9-]{0,61}[a-zA-Z0-9])?"
         r"(?:\.[a-zA-Z0-9](?:[a-zA-Z0-9-]{0,61}[a-zA-Z0-9])?)*")
URL = re.compile(r"[A-Za-z][A-Za-z0-9+.-]{0,30}://[^\s<>]+|(?i:mailto):[^\s<>]+|(?<!\w)(?i:www\.)[^\s<>]+|" + EMAIL)
MARKDOWN_LITERAL = re.compile(r"([\\`*_{}\[\]<>!|~&$])")
LITERAL_HTML = r'''(?i:<(?P<publication_literal_tag>code|pre|script|style)(?=[\s/>])(?:[^>"']|"[^"]*"|'[^']*')*>)'''
HTML_PROSE_STYLES = frozenset({"abbr", "b", "bdi", "bdo", "big", "cite", "data", "del", "dfn", "em", "font", "i",
                               "ins", "kbd", "label", "mark", "q", "rp", "rt", "ruby", "s", "samp", "small", "span",
                               "strike", "strong", "sub", "sup", "time", "tt", "u", "var", "wbr"})
HTML_PROSE_TAGS = HTML_PROSE_STYLES | {"a"}
STYLE_HTML = re.compile(r'''(?i:</?(?:''' + "|".join(sorted(HTML_PROSE_STYLES)) + r''')(?=[\s/>])(?:[^>"']|"[^"]*"|'[^']*')*>)''')
LITERAL_CLOSE = {tag: re.compile(r"</" + tag + r"\s*>", re.I) for tag in ("code", "pre", "script", "style")}
LOGIN = re.compile(r"[A-Za-z0-9][A-Za-z0-9-]*(?:\[bot\])?")
REPO = re.compile(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+")

RIGHTS = '''query PlanRights($owner:String!, $name:String!, $board:String!, $number:Int!) {
 viewer { login }
 rateLimit { remaining resetAt }
 repository(owner:$owner,name:$name) { id viewerCanCreateIssues }
 repositoryOwner(login:$board) { ... on ProjectV2Owner {
  projectV2(number:$number) { id viewerCanUpdate fields(first:100) { totalCount nodes {
   ... on ProjectV2Field { id name dataType }
   ... on ProjectV2SingleSelectField { id name dataType options { id name } }
   ... on ProjectV2IterationField { id name dataType }
  } } }
 } }
}'''
CARDS = '''query PlanCards($board:String!, $number:Int!, $after:String) {
 repositoryOwner(login:$board) { ... on ProjectV2Owner { projectV2(number:$number) {
  items(first:100, after:$after) { totalCount pageInfo { hasNextPage endCursor } nodes {
   id
   content { ... on Issue { number repository { nameWithOwner } } }
   fieldValues(first:100) { totalCount nodes {
    ... on ProjectV2ItemFieldSingleSelectValue { name field { ... on ProjectV2FieldCommon { name } } }
    ... on ProjectV2ItemFieldDateValue { date field { ... on ProjectV2FieldCommon { name } } }
   } }
  } }
 } } }
}'''
ISSUES = '''query PlanIssues($owner:String!, $name:String!, $after:String, $firstPage:Boolean!) {
 repository(owner:$owner,name:$name) {
  labels(first:100) @include(if:$firstPage) { totalCount nodes { name } }
  issueTypes(first:20) @include(if:$firstPage) { totalCount nodes { id name } }
  issues(first:100,after:$after,states:[OPEN,CLOSED]) {
   totalCount pageInfo { hasNextPage endCursor } nodes {
    id number url title body state stateReason viewerCanUpdate viewerCanType author { login __typename }
    issueType { id name } milestone { number } parent { id }
    labels(first:100) { totalCount nodes { name } }
    assignees(first:100) { totalCount nodes { login } }
    blockedBy(first:100) { totalCount nodes { id } }
    subIssues(first:100) { totalCount nodes { id } }
   }
  }
 }
}'''



def _chain(depth):
    """The `parent` chain of the `ITEM` query: each level gives its node, number, repository and sub-issue count."""
    chain = ""
    for _ in range(depth):
        chain = "parent { id number repository { nameWithOwner } subIssues { totalCount } " + chain + "}"
    return chain


# 1 issue by number and its card, with no board read (PLAN-STORY-987, decision 2). `hasIssue` false reads only the labels
# and the issue types of the repository, for a create.
ITEM = '''query PlanItem($owner:String!, $name:String!, $number:Int!, $hasIssue:Boolean!) {
 repository(owner:$owner,name:$name) {
  labels(first:100) { totalCount nodes { name } }
  issueTypes(first:20) { totalCount nodes { id name } }
  issue(number:$number) @include(if:$hasIssue) {
   id number url title body state stateReason viewerCanUpdate viewerCanType author { login __typename }
   issueType { id name } milestone { number }
   labels(first:100) { totalCount nodes { name } }
   assignees(first:100) { totalCount nodes { login } }
   blockedBy(first:100) { totalCount nodes { id } }
   subIssues { totalCount }
   ''' + _chain(8) + '''
   projectItems(first:20) { totalCount nodes { id project { id number }
    fieldValues(first:100) { totalCount nodes {
     ... on ProjectV2ItemFieldSingleSelectValue { name field { ... on ProjectV2FieldCommon { name } } }
     ... on ProjectV2ItemFieldDateValue { date field { ... on ProjectV2FieldCommon { name } } }
    } }
   } }
  }
 }
}'''

# The cards of the issues that the Project items list does not show (PLAN-STORY-787, decision 3): at most ISSUE_CARDS_IDS ids for
# each query. The GitHub GraphQL docs give no own limit for `nodes(ids:)`; 100 is the limit of each connection, and 100 issues
# with 20 cards of 100 field values each are 200,000 nodes, below the 500,000 nodes of 1 call.
ISSUE_CARDS_IDS = 100
RATE = '''query PlanRate { rateLimit { remaining resetAt } }'''
ISSUE_CARDS = '''query PlanIssueCards($ids:[ID!]!) {
 nodes(ids:$ids) { ... on Issue { id number
  projectItems(first:20) { totalCount nodes { id isArchived project { id number }
   fieldValues(first:100) { totalCount nodes {
    ... on ProjectV2ItemFieldSingleSelectValue { name field { ... on ProjectV2FieldCommon { name } } }
    ... on ProjectV2ItemFieldDateValue { date field { ... on ProjectV2FieldCommon { name } } }
   } }
  } }
 } }
}'''


@dataclass
class Completed:
    returncode: int
    stdout: str
    stderr: str = ""


def _run(args, payload=None):
    try:
        result = capture(["gh", *args], cwd=None, env=None, own_group=False,  # stays in the group of Plan: a stop of it stops gh
                         stdin=json.dumps(payload) if payload is not None else None)
    except CommandError as exc:
        if isinstance(exc.__cause__, OSError):
            raise PlanError("GitHub CLI could not start; no result was confirmed") from None
        raise PlanError("GitHub CLI did not end before the time limit; inspect the publication before retry") from None
    return Completed(result.returncode, result.stdout, result.stderr)


def _nodes(connection, name):
    if not isinstance(connection, dict) or not isinstance(connection.get("nodes"), list):
        raise PlanError(f"GitHub returned an invalid {name} list")
    nodes = connection["nodes"]
    if type(connection.get("totalCount")) is not int or connection["totalCount"] != len(nodes):
        raise PlanError(f"GitHub {name} list is incomplete; publication is blocked")
    return nodes


class GhFailure(PlanError):
    """A failed gh call. It holds only parsed values, never the text of gh or of GitHub."""
    def __init__(self, prefix, kind, status=None, retry_after=None, reset=None):
        self.kind, self.status, self.retry_after, self.reset = kind, status, retry_after, reset
        parts = [kind] + ([f"HTTP {status}"] if status else []) + ([f"retry-after {retry_after} s"] if retry_after is not None else [])
        super().__init__(f"{prefix} ({', '.join(parts)}); its outcome is not confirmed")

    def wait(self, now):
        """Seconds to wait before the call runs again. `now` is GitHub time (`Gh.rate_wait`), as `x-ratelimit-reset` is."""
        if self.retry_after is not None:
            return self.retry_after
        if self.reset is not None:
            return max(self.reset - now + 30, 0)
        return 60

    def summary(self):
        return {"kind": self.kind, "status": self.status, "retry_after": self.retry_after}


def _created(item):
    try:
        return datetime.strptime(item["created_at"], "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc).timestamp()
    except (KeyError, TypeError, ValueError):
        return None


def _author(item):
    """The login of the account that made an issue (REST `user`, GraphQL `author`) or a milestone (REST `creator`), in the form of
    the configured writer. None when GitHub gives no account (a deleted account)."""
    actor = item.get("user") or item.get("creator") or item.get("author")
    if not isinstance(actor, dict) or not isinstance(actor.get("login"), str):
        return None
    login = actor["login"]
    if actor.get("__typename") == "Bot" and not login.endswith("[bot]"):
        login += "[bot]"  # GraphQL gives the login of an App with no [bot]; REST and the viewer give it with [bot]
    return login


def _by_writer(login, writer):
    """True when the login is the configured writer, with the exact compare that apply uses for the viewer."""
    return isinstance(login, str) and isinstance(writer, str) and login == writer


class RefusedCreate(Exception):
    """A create ends with a proven rate-limit refusal. It is not a PlanError, so the unknown-outcome path does not catch it."""
    def __init__(self, failure):
        super().__init__(failure.kind)
        self.failure = failure


class PartEnd(Exception):
    """The pace ends a call before a write. It is not a PlanError, so no handler of a failed call catches it."""
    def __init__(self, stopped, next_at):
        super().__init__(stopped)
        self.stopped, self.next_at = stopped, next_at


def _utc(epoch):
    return datetime.fromtimestamp(epoch, timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


class Pacer:
    """At least WRITE_GAP seconds between 2 writes, at most WRITES_PER_HOUR writes in 3,600 seconds."""
    def __init__(self, clock=None, sleep=None, monotonic=None):
        self.clock = clock or time.time
        self.sleep = sleep or time.sleep
        # Waits are measured with a clock that a change of the machine time cannot move (issue 2900). A caller that gives its own
        # `clock` and no `monotonic` (a test) gets that clock for both.
        self.monotonic = monotonic or (self.clock if clock else time.monotonic)
        self.history, self.limit, self.sent, self.on_batch = [], None, 0, None

    def load(self, times):
        floor = self.clock() - HOUR
        self.history = sorted(x for x in times if type(x) in (int, float) and x > floor)

    def times(self):
        floor = self.clock() - HOUR
        return [x for x in self.history if x > floor]

    def before_write(self):
        if self.limit is not None and self.sent >= self.limit:
            raise PartEnd("part-limit", None)
        self.history = self.times()
        if len(self.history) >= WRITES_PER_HOUR:
            raise PartEnd("hour-budget", _utc(self.history[0] + HOUR))
        if self.history:
            wait = self.history[-1] + WRITE_GAP - self.clock()
            if wait > 0:
                self.sleep(wait)
        self.history.append(self.clock())

    def after_write(self):
        self.sent += 1
        if self.sent % BATCH == 0 and self.on_batch:
            self.on_batch()


def _split(stdout):
    """Split the output of `gh api --include` into (status, headers, body)."""
    start = STATUS_LINE.match(stdout)
    if not start:
        return None, {}, stdout
    blank = re.search(r"\r?\n\r?\n", stdout)
    head, body = (stdout[:blank.start()], stdout[blank.end():]) if blank else (stdout, "")
    headers = {}
    for line in head.splitlines()[1:]:
        name, _, value = line.partition(":")
        headers[name.strip().lower()] = value.strip()
    return int(start.group(1)), headers, body


def _digits(value):
    """The number of a header value of 1 to 10 ASCII digits, else none. A header comes from GitHub, so it is not trusted."""
    return int(value) if isinstance(value, str) and re.fullmatch(r"[0-9]{1,10}", value) else None


def _github_time(value):
    """The epoch seconds of a `Date` header in the IMF-fixdate form, else none. A header comes from GitHub, so it is not trusted.

    The day and month names come from fixed tables, not from the locale, and the date must be a real calendar date.
    """
    found = HTTP_DATE.fullmatch(value) if isinstance(value, str) else None
    if not found:
        return None
    _day_name, day, month, year, hour, minute, second = found.groups()
    try:
        moment = datetime(int(year), MONTHS.index(month) + 1, int(day), int(hour), int(minute), int(second), tzinfo=timezone.utc)
    except ValueError:
        return None
    return int(moment.timestamp())


def _checked_time(value, now):
    """The epoch seconds of a `Date` header (`_github_time`) when they are within DATE_BOUND seconds of `now`, else none.

    `now` is the machine clock (the wall clock, not the monotonic clock). GitHub sends `Date` and `created_at` from 1 clock, so
    a `Date` far from the machine clock comes from a reply that is not from GitHub (a proxy, a wrong host), and it can hide an
    issue from the marker read (PLAN-STORY-650, issue 2852).
    """
    stamp = _github_time(value)
    return stamp if stamp is not None and abs(stamp - now) <= DATE_BOUND else None


def _classify(prefix, result):
    """Give the kind of a failed call from its head, its body and its stderr. Keep no text of them."""
    status, headers, body = _split(result.stdout)
    try:
        parsed = json.loads(body) if body.strip() else None
    except ValueError:
        parsed = None
    errors = [x for x in (parsed.get("errors") if isinstance(parsed, dict) else None) or [] if isinstance(x, dict)]
    messages = [str(x.get("message", "")) for x in errors]
    if isinstance(parsed, dict) and isinstance(parsed.get("message"), str):
        messages.append(parsed["message"])
    types = [str(x.get("type", "")) for x in errors]
    text = "\n".join([result.stderr or "", *messages])
    if status is None:
        suffix = HTTP_SUFFIX.search(result.stderr or "")
        status = int(suffix.group(1)) if suffix else None
    retry_after, reset = _digits(headers.get("retry-after")), _digits(headers.get("x-ratelimit-reset"))
    if headers.get("x-ratelimit-remaining") == "0" or "RATE_LIMITED" in types:
        kind = "rate-limit"
    elif (status in (403, 429) and "retry-after" in headers) or SECONDARY.search(text):
        kind = "secondary-rate-limit"
    elif PRIMARY.search(text):
        kind = "rate-limit"
    elif GITHUB_TIMEOUT.search(text):
        kind = "timeout"
    elif status and status >= 400:
        kind = "http"
    elif status == 200 and errors:
        kind = "graphql"
    elif status is None and NETWORK.search(result.stderr or ""):
        kind = "network"
    else:
        kind = "other"
    return GhFailure(prefix, kind, status, retry_after, reset)


class Gh:
    """Run the gh on PATH, including the Sofa App shim. Never print its errors."""
    def __init__(self, runner=None, pacer=None):
        self.runner = runner or _run
        self.pacer = pacer or Pacer()
        self.repository_ids = {}
        self.seen = None  # (GitHub epoch seconds, clock of the pacer) of the newest reply with a valid `Date`

    def _repository_id(self, repo):
        """The numeric ID of the repository, read 1 time for each repository."""
        if repo not in self.repository_ids:
            value = self._call(f"repos/{repo}")[1]
            if not isinstance(value, dict) or type(value.get("id")) is not int:
                raise PlanError("GitHub returned an invalid repository")
            self.repository_ids[repo] = value["id"]
        return self.repository_ids[repo]

    def _next_page(self, repo, endpoint, link):
        """The path of the next page. GitHub sends `repositories/<id>/<endpoint>?...`. The path must stay in the repository and in the same list, because the path goes to `gh api` and a path that starts with "-" reads as an option."""
        path = link.group(1)
        if path.startswith(f"repos/{repo}/{endpoint}?"):
            return path
        numbered = re.match(rf"repositories/([0-9]{{1,20}})/{endpoint}\?", path)
        if numbered and int(numbered.group(1)) == self._repository_id(repo):
            return path
        raise PlanError("GitHub returned an unexpected next page link")

    def _exchange(self, path, method, data, graphql):
        prefix = "GitHub GraphQL request failed" if graphql else "GitHub request failed"
        args = ["api", path, "--method", method, "--include"]
        if data is not None:
            args += ["--input", "-"]
        result = self.runner(args, data)
        status, headers, body = _split(result.stdout)
        now = self.pacer.clock()
        stamp = _checked_time(headers.get("date"), now) if status is not None else None
        if stamp is not None:  # a failed reply has a head too; a `Date` out of the bound keeps the older value, as a bad `Date` does
            self.seen = (stamp, now)
        if result.returncode:
            raise _classify(prefix, result)
        if status is None:
            raise GhFailure(prefix, "other")
        try:
            parsed = json.loads(body) if body.strip() else None
        except (ValueError, TypeError):
            raise PlanError("GitHub returned invalid JSON; its outcome is not confirmed") from None
        if graphql and (not isinstance(parsed, dict) or parsed.get("errors") or not isinstance(parsed.get("data"), dict)):
            raise _classify(prefix, result)
        return headers, parsed

    def _call(self, path, method="GET", data=None, retry=True, graphql=False):
        write = method != "GET" and not (graphql and not data["query"].lstrip().startswith("mutation"))

        def once():
            if write:
                self.pacer.before_write()
            reply = self._exchange(path, method, data, graphql)
            if write:
                self.pacer.after_write()
            return reply
        try:
            return once()
        except GhFailure as failure:
            if not retry or failure.kind not in RATE_KINDS:
                raise
            wait = self.rate_wait(failure)
            if wait > MAX_WAIT:
                raise
            self.pacer.sleep(wait)
            return once()

    def github_now(self):
        """The time of GitHub now, in epoch seconds: the newest valid `Date` plus the seconds that passed on this machine since that reply. None when no reply had one."""
        if self.seen is None:
            return None
        return self.seen[0] + self.pacer.clock() - self.seen[1]

    def rate_wait(self, failure):
        """Seconds to wait after the rate-limit refusal `failure`, now. `x-ratelimit-reset` is GitHub time, so the wait counts from
        GitHub time (PLAN-STORY-648), and from the machine clock only when no reply of this call had a valid `Date`."""
        now = self.github_now()
        return failure.wait(self.pacer.clock() if now is None else now)

    def request(self, path, method="GET", data=None, retry=True):
        return self._call(path, method, data, retry)[1]

    def graphql(self, query, retry=True, **variables):
        return self._call("graphql", "POST", {"query": query, "variables": variables}, retry, graphql=True)[1]["data"]

    def marker_issue(self, config, marker, since, milestone=False):
        """Find the 1 issue (or milestone) of the configured writer that holds the exact marker. Skip an item of another account. Read the newest issues back to the time of `since`, in GitHub time. With `since` None, read each page."""
        repo = config["repo"]
        path = (f"repos/{repo}/milestones?state=all&per_page=100" if milestone
                else f"repos/{repo}/issues?state=all&sort=created&direction=desc&per_page=100")
        if since is not None and since > self.pacer.clock() + DATE_BOUND:
            since = None  # a mark that an earlier apply saved from a far `Date` (plan 0.10.0 and earlier) is not GitHub time
        found = []
        for _ in range(MAX_PAGES):
            headers, items = self._call(path)
            if not isinstance(items, list):
                raise PlanError("GitHub returned an invalid issue list")
            for item in items:
                created = None if milestone else _created(item)
                if created is not None and since is not None and created < since - MARKER_MARGIN:
                    path = None
                    break
                if "pull_request" in item:
                    continue
                if marker in ((item.get("description" if milestone else "body")) or "") and _by_writer(_author(item), config["writer"]):
                    found.append(item)
            if path is None:
                break
            following = NEXT_PAGE.search(headers.get("link", ""))
            if not following:
                break
            path = self._next_page(repo, "milestones" if milestone else "issues", following)
        else:
            raise PlanError("GitHub issue list exceeds the supported page limit")
        if len({x.get("number") for x in found}) > 1:
            raise PlanError("issue binding and markers are ambiguous")
        return found[0] if found else None

    def _cards(self, config):
        """Read each card of the Project, 100 at a time, with the exact field names. Give {issue number: card}."""
        cards, seen, cursor, total = [], set(), None, None
        for _ in range(MAX_PAGES):
            data = self.graphql(CARDS, board=config["owner"], number=config["number"], after=cursor)
            connection = ((data.get("repositoryOwner") or {}).get("projectV2") or {}).get("items") or {}
            page = connection.get("nodes")
            if not isinstance(page, list) or type(connection.get("totalCount")) is not int:
                raise PlanError("GitHub returned an invalid Project items page")
            if total is not None and total != connection["totalCount"]:
                raise PlanError("GitHub Project items changed during pagination; read again")
            total = connection["totalCount"]
            cards.extend(page)
            info = connection.get("pageInfo") or {}
            if info.get("hasNextPage") is False:
                break
            cursor = info.get("endCursor")
            if not isinstance(cursor, str) or not cursor or cursor in seen:
                raise PlanError("GitHub Project pagination did not advance")
            seen.add(cursor)
        else:
            raise PlanError("GitHub Project pagination exceeds the supported page limit")
        if len(cards) != total:
            raise PlanError("GitHub Project items read is incomplete")
        by_issue = {}
        for card in cards:
            value = _card(card)
            content = card.get("content") or {}
            number = content.get("number")
            if type(number) is not int or (content.get("repository") or {}).get("nameWithOwner") != config["repo"]:
                continue
            if number in by_issue:
                raise PlanError("GitHub Project has duplicate cards for one issue")
            by_issue[number] = value
        return by_issue

    def item(self, config, number, project_id):
        """Read 1 issue by its number with the `ITEM` query (PLAN-STORY-987, decision 2): no board read. Give (issue or None,
        repository labels, issue types). With number None, read only the labels and the issue types."""
        owner, name = config["repo"].split("/")
        data = self.graphql(ITEM, owner=owner, name=name, number=number or 0, hasIssue=number is not None).get("repository") or {}
        labels = [x["name"] for x in _nodes(data.get("labels"), "repository labels")]
        types = {x["name"]: x["id"] for x in _nodes(data.get("issueTypes"), "issue types")}
        issue = data.get("issue")
        if not number or not issue:
            return None, labels, types
        cards = [x for x in _nodes(issue.get("projectItems"), "issue Project items") if (x.get("project") or {}).get("id") == project_id]
        if len(cards) > 1:
            raise PlanError("GitHub Project has duplicate cards for one issue")
        chain, node = [], issue.get("parent")
        while node:
            chain.append({"id": node.get("id"), "number": node.get("number"),
                          "repo": (node.get("repository") or {}).get("nameWithOwner"),
                          "children": (node.get("subIssues") or {}).get("totalCount")})
            node = node.get("parent")
        normalized = {key: value for key, value in issue.items() if key not in ("projectItems", "subIssues")}
        normalized.update({"labels": [x["name"] for x in _nodes(issue.get("labels"), "issue labels")],
                           "assignees": [x["login"] for x in _nodes(issue.get("assignees"), "issue assignees")],
                           "blocked_by": [x["id"] for x in _nodes(issue.get("blockedBy"), "issue blockers")],
                           "children": (issue.get("subIssues") or {}).get("totalCount"),
                           "parent": (issue.get("parent") or {}).get("id"), "chain": chain,
                           "milestone": (issue.get("milestone") or {}).get("number"),
                           "card": _card(cards[0]) if cards else None, "author": _author(issue)})
        return normalized, labels, types

    def issue_cards(self, config, ids, project_id):
        """The card of each issue in `ids` (node ids), from the `projectItems` of the issue (PLAN-STORY-787). Give
        {issue id: card value or None}. 1 query for each group of ISSUE_CARDS_IDS ids; an archived card does not count."""
        cards = {}
        ids = list(ids)
        for start in range(0, len(ids), ISSUE_CARDS_IDS):
            group = ids[start:start + ISSUE_CARDS_IDS]
            nodes = self.graphql(ISSUE_CARDS, ids=group).get("nodes")
            if not isinstance(nodes, list) or len(nodes) != len(group):
                raise PlanError("GitHub did not return the issue cards that Plan asked for")
            for asked, node in zip(group, nodes):
                if not isinstance(node, dict) or node.get("id") != asked:
                    raise PlanError("GitHub did not return the issue cards that Plan asked for")
                items = node.get("projectItems") or {}
                if not isinstance(items.get("nodes"), list) or items.get("totalCount") != len(items["nodes"]):
                    raise PlanError("GitHub Project items of an issue are incomplete")
                own = [x for x in items["nodes"]
                       if (x.get("project") or {}).get("id") == project_id and x.get("isArchived") is not True]
                if len(own) > 1:
                    raise PlanError("GitHub Project has duplicate cards for one issue")
                cards[asked] = _card(own[0]) if own else None
        return cards

    def _rights(self, config):
        """The `PlanRights` query and its checks: give the login, the repository and the Project."""
        owner, name = config["repo"].split("/")
        rights = self.graphql(RIGHTS, owner=owner, name=name, board=config["owner"], number=config["number"])
        self.rate_limit = rights.get("rateLimit")  # the GraphQL budget of the viewer (PLAN-STORY-989 decision 4)
        repository = rights.get("repository") or {}
        project = (rights.get("repositoryOwner") or {}).get("projectV2") or {}
        if repository.get("viewerCanCreateIssues") is not True or project.get("viewerCanUpdate") is not True:
            raise PlanError("GitHub requires Issues: write and Projects: write permissions")
        login = (rights.get("viewer") or {}).get("login")
        if not isinstance(login, str) or not LOGIN.fullmatch(login) or not repository.get("id") or not project.get("id"):
            raise PlanError("GitHub did not identify the viewer, repository and Project")
        return login, repository, project

    def viewer(self, config):
        """The login of the GitHub viewer, from the `PlanRights` query alone: the writer check of a queue part (PLAN-STORY-754)."""
        return self._rights(config)[0]

    def snapshot(self, config, rights=None):
        owner, name = config["repo"].split("/")
        login, repository, project = rights or self._rights(config)
        issues, seen, cursor, total = [], set(), None, None
        labels, types = [], {}
        for _ in range(MAX_PAGES):
            data = self.graphql(ISSUES, owner=owner, name=name, after=cursor, firstPage=total is None).get("repository") or {}
            if total is None:
                labels = [x["name"] for x in _nodes(data.get("labels"), "repository labels")]
                types = {x["name"]: x["id"] for x in _nodes(data.get("issueTypes"), "issue types")}
            connection = data.get("issues") or {}
            page = connection.get("nodes")
            if not isinstance(page, list) or type(connection.get("totalCount")) is not int:
                raise PlanError("GitHub returned an invalid issues page")
            if total is not None and total != connection["totalCount"]:
                raise PlanError("GitHub issues changed during pagination; read again")
            total = connection["totalCount"]
            issues.extend(page)
            info = connection.get("pageInfo") or {}
            if info.get("hasNextPage") is False:
                break
            cursor = info.get("endCursor")
            if not isinstance(cursor, str) or not cursor or cursor in seen:
                raise PlanError("GitHub issue pagination did not advance")
            seen.add(cursor)
        else:
            raise PlanError("GitHub issue pagination exceeds the supported page limit")
        if len(issues) != total or len({x["id"] for x in issues}) != len(issues):
            raise PlanError("GitHub issues read is incomplete or has duplicate identities")
        field_map = _field_map(project)
        by_issue = self._cards(config)
        normalized = []
        for issue in issues:
            normalized.append({**issue, "labels": [x["name"] for x in _nodes(issue.get("labels"), "issue labels")],
                               "assignees": [x["login"] for x in _nodes(issue.get("assignees"), "issue assignees")],
                               "blocked_by": [x["id"] for x in _nodes(issue.get("blockedBy"), "issue blockers")],
                               "sub_issues": [x["id"] for x in _nodes(issue.get("subIssues"), "sub-issues")],
                               "parent": (issue.get("parent") or {}).get("id"),
                               "milestone": (issue.get("milestone") or {}).get("number"),
                               "card": by_issue.get(issue["number"]), "author": _author(issue)})
        milestones = []
        for page_number in range(1, MAX_PAGES + 1):
            page = self.request(f"repos/{config['repo']}/milestones?state=all&per_page=100&page={page_number}")
            if not isinstance(page, list):
                raise PlanError("GitHub returned an invalid milestones list")
            milestones.extend({**x, "author": _author(x)} if isinstance(x, dict) else x for x in page)
            if len(page) < 100:
                break
        else:
            raise PlanError("GitHub milestone pagination exceeds the supported page limit")
        return {"login": login, "repo_id": repository["id"], "project_id": project["id"], "fields": field_map,
                "labels": labels, "issue_types": types, "issues": normalized, "milestones": milestones}

    def create(self, config, snapshot, record, body, title):
        fields = record["fields"]
        if fields["type"] == "Milestone":
            return self.request(f"repos/{config['repo']}/milestones", "POST", {"title": title, "description": body}, retry=False)
        result = self.graphql('''mutation PlanCreate($repositoryId:ID!,$title:String!,$body:String!){
          createIssue(input:{repositoryId:$repositoryId,title:$title,body:$body}){issue{id number url}}
        }''', retry=False, repositoryId=snapshot["repo_id"], title=title, body=body)
        return result["createIssue"]["issue"]

    def update(self, config, issue, payload, milestone=False):
        endpoint = "milestones" if milestone else "issues"
        return self.request(f"repos/{config['repo']}/{endpoint}/{issue['number']}", "PATCH", payload)

    def relation(self, operation, issue, target):
        key = "blockingIssueId" if "BlockedBy" in operation else "subIssueId"
        data = self.graphql(f'''mutation PlanRelation($issue:ID!,$target:ID!){{
          {operation}(input:{{issueId:$issue,{key}:$target}}){{clientMutationId}}
        }}''', issue=issue, target=target)
        if operation not in data:
            raise PlanError("GitHub did not confirm the relationship operation")

    def card(self, project, issue):
        data = self.graphql('''mutation PlanCard($project:ID!,$issue:ID!){
          addProjectV2ItemById(input:{projectId:$project,contentId:$issue}){item{id}}
        }''', project=project, issue=issue)
        return data["addProjectV2ItemById"]["item"]["id"]

    def field(self, project, item, field, value):
        if value is None:
            query = '''mutation PlanField($project:ID!,$item:ID!,$field:ID!){
              clearProjectV2ItemFieldValue(input:{projectId:$project,itemId:$item,fieldId:$field}){projectV2Item{id}}
            }'''
            self.graphql(query, project=project, item=item, field=field)
        else:
            query = '''mutation PlanField($project:ID!,$item:ID!,$field:ID!,$value:ProjectV2FieldValue!){
              updateProjectV2ItemFieldValue(input:{projectId:$project,itemId:$item,fieldId:$field,value:$value}){projectV2Item{id}}
            }'''
            self.graphql(query, project=project, item=item, field=field, value=value)

    def issue_type(self, config, issue, type_name):
        result = self.update(config, issue, {"type": type_name})
        if not isinstance(result, dict) or (result.get("type") or {}).get("name") != type_name:
            raise PlanError("GitHub did not confirm the native issue type; push access is required")


def _card(card):
    """The field values of 1 Project item, with the exact field names."""
    values = card.get("fieldValues") or {}
    if not isinstance(values.get("nodes"), list) or values.get("totalCount") != len(values["nodes"]):
        raise PlanError("GitHub Project item field values are incomplete")
    value = {"id": card["id"], "Status": None}
    for node in values["nodes"]:
        field = (node.get("field") or {}).get("name")
        if field is None:
            continue
        value[field] = node.get("name") if "name" in node else node.get("date")
    return value


def _field_map(project):
    field_map = {}
    for field in _nodes(project.get("fields"), "Project fields"):
        if field["name"] in field_map:
            raise PlanError("GitHub Project has duplicate field names")
        field_map[field["name"]] = {"id": field["id"], "type": field["dataType"],
                                    "options": {x["name"]: x["id"] for x in field.get("options") or []}}
    return field_map


def _project(records):
    projects = [r for r in records if r["fields"]["type"] == "Project"]
    if len(projects) != 1:
        raise PlanError("GitHub publication requires exactly one Plan Project")
    return projects[0]


def _config(records):
    github = _project(records)["fields"].get("github") or {}
    if not isinstance(github, dict):
        raise PlanError("Project github must be an object")
    if not REPO.fullmatch(str(github.get("repo", ""))) or not LOGIN.fullmatch(str(github.get("owner", ""))):
        raise PlanError("configure the Project github.repo and github.owner before publication")
    if type(github.get("number")) is not int or github["number"] <= 0 or not LOGIN.fullmatch(str(github.get("writer", ""))):
        raise PlanError("configure the Project github.number and named github.writer before publication")
    if github.get("type_mode") not in {"labels", "issue_types"}:
        raise PlanError("configure Project github.type_mode as labels or issue_types")
    return copy.deepcopy(github)


def _save(workspace, records, record, github, event=None):
    candidate = copy.deepcopy(record)
    candidate["fields"]["github"] = copy.deepcopy(github)
    event = event or {"operation": "github-binding", "actor": workspace.actor, "at": model.timestamp()}
    saved = workspace.commit(candidate, records, event)
    records[:] = [saved if r["id"] == record["id"] else r for r in records]
    return saved


def configure(workspace, repo, owner, number, writer, client=None, type_mode=None):
    """Bind the existing Project. Caller holds the write lock; no network writes."""
    records = workspace.records()
    project = _project(records)
    current = project["fields"].get("github") or {}
    config = {**current, "repo": repo, "owner": owner, "number": number, "writer": writer,
              "type_mode": type_mode or current.get("type_mode", "labels")}
    candidate = copy.deepcopy(project)
    candidate["fields"]["github"] = config
    _config([candidate])
    for key in ("repo", "owner", "number", "writer", "type_mode"):
        if current.get(key) is not None and current[key] != config[key]:
            raise PlanError(f"Project github.{key} is already configured; changing it requires a separate agreed migration")
    snapshot = (client or Gh()).snapshot(config)
    if current.get("node_id") and current["node_id"] != snapshot["project_id"]:
        raise PlanError("configured Project identity differs from GitHub")
    config["node_id"] = snapshot["project_id"]
    if config != current:
        _save(workspace, records, project, config)
    return {"configured": True, "project": project["id"], "repo": repo, "owner": owner, "number": number, "writer": writer}


CLAIM_TIMES = {"heartbeat_at", "lease_expires_at"}  # a lease renewal changes no board value (PLAN-STORY-981)


def _plan_fields(fields):
    kept = {k: v for k, v in fields.items() if k not in ("github", "jira")}  # no binding of a tracker provider
    if isinstance(kept.get("claim"), dict):
        kept["claim"] = {k: v for k, v in kept["claim"].items() if k not in CLAIM_TIMES}
    return kept


def _bindings(records):
    """The binding of each record: the only content that apply writes outside the source (PLAN-STORY-981, decision 2)."""
    return {r["id"]: model.digest(r["fields"].get("github")) for r in records}


def _source(records, prd_hash):
    # Publication checkpoints change revisions and bindings, not planning content.
    return model.digest({"prd": prd_hash, "plan": [
        {"id": r["id"], "path": r.get("path"), "body": r.get("body", ""),
         "fields": _plan_fields(r["fields"]),
         "board": ({k: v for k, v in (r["fields"].get("github") or {}).items()
                    if k in {"repo", "owner", "number", "writer", "type_mode"}}
                   if r["fields"]["type"] == "Project" else None)}
        for r in sorted(records, key=lambda x: x["id"])]})


def _title(record, title=None):
    title = record["fields"]["title"] if title is None else title
    return f"{record['id']}: {title}" if record["fields"]["type"] in {"Milestone", "Feature", "Story"} else title


class _PublicationFootnotes:
    """Assign distinct keys across the parts of one issue."""

    def __init__(self):
        self.used, self.next = set(), {}

    def key(self, base):
        unique, number = base, self.next.get(base, 1)
        while unique in self.used:
            unique = f"PLAN-{number}-{base}"
            number += 1
        self.next[base] = number
        self.used.add(unique)
        return unique


def _shown(text):
    """Show a reference in an error: short, with no control character."""
    return ascii(text if len(text) <= 80 else text[:77] + "...")


@contextmanager
def _naming(record):
    """Name the record in a publication error that does not name it yet."""
    try:
        yield
    except PlanError as exc:
        if str(exc).startswith(record["id"] + ":"):
            raise
        raise PlanError(f"{record['id']}: {exc}") from None


def _name_tree(names):
    """Join the names as 1 regex that shares each common prefix (PLAN-STORY-919, D-11436).

    A node with 2 or more children is `(?:child|...)`, sorted by character. A node where a
    name ends and that has children is `(?:children)?`: the greedy `?` tries the longest
    name first, as the flat alternation sorted longest first does. The build uses an
    explicit stack, so a long name does not recurse 1 level for each character."""
    end = object()
    root: dict = {}
    for name in names:
        node = root
        for char in name:
            node = node.setdefault(char, {})
        node[end] = True
    forms: dict = {}
    stack = [(root, False)]
    while stack:
        node, done = stack.pop()
        children = sorted(key for key in node if key is not end)
        if not done:
            stack.append((node, True))
            stack.extend((node[key], False) for key in children)
            continue
        parts = [re.escape(key) + forms.pop(id(node[key])) for key in children]
        if not parts:
            forms[id(node)] = ""
        elif end in node:
            forms[id(node)] = "(?:" + "|".join(parts) + ")?"
        elif len(parts) == 1:
            forms[id(node)] = parts[0]
        else:
            forms[id(node)] = "(?:" + "|".join(parts) + ")"
    return forms[id(root)]


class _PublicationText:
    """Render known references without changing their stored identity."""

    def __init__(self, workspace, records):
        pages = self.prd_pages(workspace)
        self.prd_hash = model.digest(pages)
        self.prd_dirs = {"problems", "personas", "needs", "journeys", "capabilities", "experiences",
                         "scope", "metrics", "business", "gtm", "risks", "constraints", "decisions", "questions"}
        self.prd_dirs.update(page["path"][5:].split("/", 1)[0] for page in pages if "/" in page["path"][5:])
        self.filenames = {}
        self.destination_references = {}
        for page in pages:
            if page["fields"].get("type") in TRACE_TYPES:
                for name in [page["id"], *(page["fields"].get("aliases") or [])]:
                    self.filenames.setdefault(name + ".md", set()).add(page["path"])
        self.references = {}
        self.ambiguous_references = set()
        canonical = {}
        self._labels, self._label_reads, self._reads = {}, {}, []
        # A Bug or a SecurityFinding is never published (ADR-0059): its ID in a body stays plain text, and it is no
        # reference, so its title never reaches an issue and its change makes no issue due.
        records = [record for record in records if record["fields"].get("type") not in model.RECORD_TYPES]
        for record in [*records, *pages]:
            source = (record.get("path") or "").startswith("prd:/")
            if record.get("path"):
                canonical[record["path"]] = record
            if not source:
                canonical[record["id"]] = record
            keys = [] if source else [record["id"]]
            identities = [record["id"], *(record["fields"].get("aliases") or [])]
            for name in identities:
                if "/" not in name:
                    self.destination_references.setdefault(name, set()).add(record.get("path") or record["id"])
            names = [name for name in identities if REFERENCE_NAME.fullmatch(name)]
            keys += names
            keys += [name + ".md" for name in names]
            if record.get("path"):
                keys.append(record["path"])
                if not source:
                    keys.append(record["path"].lstrip("/"))
                if source:
                    relative = record["path"][5:]
                    keys.extend(["/" + relative, relative, "docs/product/prd/" + relative,
                                 "./docs/product/prd/" + relative])
            for key in filter(None, keys):
                if key in self.references and self.references[key] != record:
                    self.ambiguous_references.add(key)
                self.references[key] = record
        self.references.update(canonical)
        self.canonical = canonical
        self.ambiguous_references.difference_update(canonical)
        flat = "|".join(re.escape(key) for key in sorted(self.references, key=len, reverse=True))
        known = _name_tree(self.references)
        path_dirs = self.prd_dirs | {key.lstrip("/").split("/", 1)[0] for key in self.references if key.startswith("/") and "/" in key[1:]}
        roots = "|".join(re.escape(name) for name in sorted(path_dirs))
        # At most 16 `../` steps: a longer run would cost 1 scan to its end from each start (issue 3088).
        prefixes = r"prd:/|(?:\.\.?/){0,16}/?(?:docs/product/)?prd/" + (r"|(?:\.\.?/){0,16}/?(?:" + roots + r")/" if roots else "")
        next_source = r"[,;](?:" + prefixes + "|" + REFERENCE_ID.pattern + ")"
        source_path = r"(?:" + prefixes + r")(?:(?!" + next_source + r")[^\s`<>()\[\]\"'])+"
        source_names = "|".join(re.escape(name[:-3]) for name in sorted(self.filenames, key=len, reverse=True))
        filename = "(?:" + REFERENCE_ID.pattern + ("|" + source_names if source_names else "") + r")\.md(?:[A-Za-z0-9_.-]*[A-Za-z0-9_-])?"
        head, tail = r"(?<![A-Za-z0-9/])(?:" + source_path + "|" + filename + "|", "|" + REFERENCE_ID.pattern + r")(?![A-Za-z0-9])"
        try:
            self.pattern = re.compile(head + known + tail)
        except (re.error, RecursionError, OverflowError):
            # The tree matches the same strings; the flat form is only slower (PLAN-STORY-919, D-11436).
            self.pattern = re.compile(head + flat + tail)
        plugins = ["table", "strikethrough", "task_lists", "footnotes", "math", math_in_quote, math_in_list]
        self.markdown = mistune.create_markdown(renderer=_PublicationMarkdown(self), plugins=plugins)
        self.title_markdown = mistune.create_markdown(renderer="ast", plugins=plugins)
        for parser in (self.markdown, self.title_markdown):
            parser.inline.register("publication_literal_html", LITERAL_HTML, self.literal_html, before="inline_html")
            parser.inline.register("publication_url", URL.pattern, self.literal_url, before="emphasis")

    @staticmethod
    def prd_pages(workspace):
        prd = PRD(workspace.source_root)
        return list({page["path"]: page for page in [*prd.pages(), *prd.indexes()]}.values())

    @classmethod
    def prd_digest(cls, workspace):
        """The PRD hash of the render, from the files only (PLAN-STORY-988 decision 3d)."""
        return model.digest(cls.prd_pages(workspace))

    def literal_url(self, inline, match, state):
        state.append_token({"type": "publication_url", "raw": match[0]})
        return match.end()

    def literal_html(self, inline, match, state):
        closing = LITERAL_CLOSE[match["publication_literal_tag"].lower()].search(state.src, match.end())
        end = closing.end() if closing else len(state.src)
        state.append_token({"type": "inline_html", "raw": state.src[match.start():end]})
        return end

    def title_text(self, record):
        title = record["fields"]["title"]
        for prefix in [record["id"], *(record["fields"].get("aliases") or [])]:
            if title.startswith(prefix + ":"):
                return title[len(prefix) + 1:].strip()
        return title

    def label(self, key, trail=frozenset()):
        record = self.references[key]
        identity = record.get("path") or record["id"]
        if identity in trail:
            raise PlanError("a reference title needs a plain-English description before publication")
        for read in self._reads:  # the refs of PLAN-STORY-988 (decision 3): each identity that a label reads
            read.add(identity)
        if identity in self._labels:
            for read in self._reads:  # a cached label: also the identities that its title read (the C case of Q11)
                read.update(self._label_reads.get(identity, ()))
            return self._labels[identity]
        with self.reading() as inner:
            reader = _PublicationPlain(self, trail | {identity})
            reader.read(self.title_markdown(self.render(self.title_text(record), trail | {identity})))
            reader.close()
        self._label_reads[identity] = inner - {identity}
        for read in self._reads:
            read.update(inner)
        title = " ".join("".join(reader.parts).split())
        if not title:
            raise PlanError("a reference needs an English title before publication")
        self._labels[identity] = _title(record, title)
        return self._labels[identity]

    @contextmanager
    def reading(self):
        """Collect each identity that `label` reads in the block, also through the title of a referenced record."""
        read = set()
        self._reads.append(read)
        try:
            yield read
        finally:
            self._reads.remove(read)

    def reference_key(self, value):
        if value in self.ambiguous_references:
            raise PlanError(f"a published reference is ambiguous; give it a unique source identity (reference: {_shown(value)})")
        key = value if value in self.references else None
        if "/" not in value:
            upper = value.removesuffix(".md").upper() + (".md" if value.endswith(".md") else "")
            if upper in self.ambiguous_references:
                raise PlanError(f"a published reference is ambiguous; give it a unique source identity (reference: {_shown(value)})")
            record = self.references.get(upper)
            if record is not None and not (record.get("path") or "").startswith("prd:/"):
                if key is not None and self.references[key] != record:
                    raise PlanError(f"a published reference is ambiguous; give it a unique source identity (reference: {_shown(value)})")
                key = upper
        return key

    @staticmethod
    def reference_path(value):
        scheme = re.match(r"[A-Za-z][A-Za-z0-9+.-]*:", value)
        if value.startswith("//") or scheme and scheme[0].lower() != "prd:":
            return None
        try:
            parts = urlsplit(value)
        except ValueError:
            raise PlanError("a source destination is invalid; correct it before publication") from None
        if parts.scheme not in {"", "prd"}:
            return None
        if parts.netloc:
            raise PlanError("a source destination is invalid; correct it before publication")
        path = unquote(parts.path)
        encoded_namespace = re.match(r"(?i:prd):", path) if not parts.scheme else None
        if encoded_namespace:
            path = path[encoded_namespace.end():]
            if path.startswith("//"):
                raise PlanError("a source destination is invalid; correct it before publication")
        explicit = None
        for match in re.finditer(r"(?:^|/)prd/", path):
            prefix = posixpath.normpath(path[:match.end()])
            if re.fullmatch(r"/?(?:\.\./)*(?:docs/product/)?prd", prefix):
                explicit = path[match.end():]
                break
        if parts.scheme == "prd" or encoded_namespace or explicit is not None:
            relative = path.lstrip("/") if parts.scheme == "prd" or encoded_namespace else explicit.lstrip("/")
            normalized = posixpath.normpath(relative)
            if normalized == ".." or normalized.startswith("../"):
                raise PlanError("a source destination is invalid; correct it before publication")
            return "prd:/" + normalized
        return posixpath.normpath(path)

    def path_key(self, target, prose=False):
        """Look up an already normalized local path.

        A bare path in prose or in code (`prose=True`) that names a missing page in a PRD folder
        stays text, because another bundle (the domain model) has folders with the same names.
        A link destination, a path with `../` and a path with an explicit PRD prefix still name the PRD.
        """
        if target is None:
            return None
        if target.startswith("prd:/"):
            return target
        explicit = re.fullmatch(r"/?(?:\.\.?/)*(?:docs/product/)?prd/(.+)", target)
        if explicit:
            return "prd:/" + explicit[1]
        relative = re.sub(r"^(?:\.\.?/)+", "", target).removeprefix("/")
        key = self.reference_key(relative) if "/" in relative or relative.endswith(".md") else None
        if key is not None:
            record = self.references[key]
            return record.get("path") or record["id"]
        if relative in self.filenames:
            paths = self.filenames[relative]
            if len(paths) != 1:
                raise PlanError(f"a source filename is ambiguous; use its full PRD path (reference: {_shown(relative)})")
            return next(iter(paths))
        if (relative.endswith(".md") and relative.split("/", 1)[0] in self.prd_dirs
                and (target.startswith("../") or relative.endswith("/index.md")
                     or not prose and REFERENCE_ID.fullmatch(posixpath.basename(relative)[:-3]))):
            return "prd:/" + relative
        return None

    def resolved_parts(self, parts, trail, anchors=None):
        if len(parts) < 2:
            return None
        ends, offset = [], 0
        for part in parts:
            offset += len(part)
            ends.append(offset)
        edits, offset = [], 0
        for value, url in self.segments("".join(parts)):
            if not url:
                edits.extend((start + offset, end + offset, label) for start, end, label in self.reference_edits(value, trail))
            offset += len(value)
        if not edits:
            return None
        result, positions = [[] for _part in parts], [0] * len(parts)
        for start, end, label in edits:
            first, last = bisect_right(ends, start), bisect_left(ends, end)
            left = start - (ends[first - 1] if first else 0)
            right = end - (ends[last - 1] if last else 0)
            result[first].append(parts[first][positions[first]:left])
            anchor = next((index for index in range(first, last + 1) if anchors[index] is not None), first) if anchors else first
            result[anchor].append(label)
            for index in range(first, last):
                positions[index] = len(parts[index])
            positions[last] = right
        return ["".join(chunks) + part[position:] for chunks, part, position in zip(result, parts, positions)]

    @staticmethod
    def segments(text):
        position = 0
        for match in URL.finditer(text):
            yield text[position:match.start()], False
            yield match[0], True
            position = match.end()
        yield text[position:], False

    @classmethod
    def decode_text(cls, text):
        return "".join(value if url else unescape(value) for value, url in cls.segments(text))

    def plain(self, text, trail):
        return "".join(value for value, _url in self.pieces(text, trail))

    def pieces(self, text, trail):
        for value, url in self.segments(text):
            yield value if url else self.replace_references(value, trail), url

    def replace_references(self, text, trail):
        parts, position = [], 0
        for start, end, replacement in self.reference_edits(text, trail):
            parts.extend([text[position:start], replacement])
            position = end
        parts.append(text[position:])
        return "".join(parts)

    def reference_edits(self, text, trail):
        position = 0
        for match in self.pattern.finditer(text):
            if match.start() < position:
                continue
            token, end = match[0], match.end()
            path = token.rstrip(".,;:!?*_}")
            source = self.path_key(self.reference_path(path), prose=True)
            if source is not None:
                replacement = self.trace(source, trail) + token[len(path):]
            elif "/" in token and token not in self.references:
                replacement = token
            else:
                key = self.reference_key(token)
                # No Plan record, PRD page or alias holds the token (for example a made-up RUN-01): it stays text.
                replacement = token if key is None else self.label(key, trail)
                # Product headings already have the title after the ID.
                if key is not None and text.startswith(":", end):
                    rest = text[end:].split("\n", 1)[0]
                    record = self.references[key]
                    if rest[1:].strip() in {record["fields"]["title"], self.title_text(record),
                                            replacement.removeprefix(record["id"] + ": ")}:
                        end += len(rest)
            yield match.start(), end, replacement
            position = end

    def cached_destination(self, address, trail, destinations):
        if address not in destinations:
            destinations[address] = self.destination(address, trail)
        return destinations[address]

    def destination(self, address, trail):
        path = self.reference_path(address)
        if path is None:
            return None
        if path in self.canonical:
            return self.label(path, trail)
        source = self.path_key(path)
        key = self.reference_key(path)
        targets = set(self.destination_references.get(path, ()))
        if source is not None:
            targets.add(source)
        if key is not None:
            record = self.references[key]
            targets.add(record.get("path") or record["id"])
        alias = path.removesuffix(".md")
        for name in {alias, alias.upper()}:
            targets.update(target for target in self.destination_references.get(name, ())
                           if not target.startswith("prd:/"))
        if len(targets) > 1:
            raise PlanError(f"a published reference is ambiguous; give it a unique source identity (reference: {_shown(address)})")
        if targets:
            return self.trace(next(iter(targets)), trail)
        if REFERENCE_ID.fullmatch(path.removesuffix(".md")):
            raise PlanError(f"a referenced source or item is missing; restore it before publication (reference: {_shown(address)})")
        return None

    def retained_references(self, human, references):
        """Keep definitions that human text still uses outside the managed section."""
        if not references or "[" not in human:
            return ""
        _tokens, human_state = self.title_markdown.parse(human)
        human_definitions = human_state.env.get("ref_links", {})
        state = self.title_markdown.block.state_cls()
        state.env["ref_links"] = references | human_definitions
        tokens, _state = self.title_markdown.parse(human, state)
        needed, pending = set(), list(tokens)
        while pending:
            token = pending.pop()
            if token.get("ref"):
                needed.add(token["ref"])
            pending.extend(token.get("children", []))
        renderer = self.markdown.renderer
        definitions = {}
        for key in references:
            if key in needed and key not in human_definitions:
                if self.destination(references[key]["url"], frozenset()) is not None:
                    raise PlanError("a source link outside the managed section needs an external destination before publication")
                attrs = renderer.external_attrs(references[key], frozenset())
                attrs["url"] = "<" + attrs["url"] + ">"
                definitions[key] = attrs
        state.env["ref_links"] = definitions
        return "\n".join(MarkdownRenderer.render_referrences(renderer, state))

    def render(self, text, trail=frozenset(), footnotes=None, references=None):
        state = self.markdown.block.state_cls()
        state.env["publication_footnotes"] = footnotes if footnotes is not None else _PublicationFootnotes()
        state.env["publication_footnote_names"] = {}
        state.env["publication_trail"] = trail
        state.env["publication_destinations"] = {}
        state.env["publication_html"] = _PublicationHTML(self, trail, state.env["publication_destinations"])
        rendered, _state = self.markdown.parse(text, state)
        if references is not None:
            for key, attrs in state.env.get("ref_links", {}).items():
                references.setdefault(key, attrs)
        state.env["publication_html"].close()
        if state.env["publication_html"].suppress:
            raise PlanError("an HTML source link is not closed; close it before publication")
        return (rendered + state.env["publication_html"].take()).strip()

    def title(self, record):
        return self.label(record["id"])

    def trace(self, target, trail=frozenset()):
        if target not in self.references:
            raise PlanError(f"a requirement source is missing; restore it before publication (reference: {_shown(target)})")
        return self.label(target, trail)


class _PublicationPlain(HTMLParser):
    """Read visible title text after reference resolution."""

    tags = HTML_PROSE_STYLES | frozenset(BLOCK_TAGS) | {"a", "img", "br", "code", "pre", "script", "style"}

    def __init__(self, display, trail):
        super().__init__(convert_charrefs=True)
        self.display, self.trail = display, trail
        self.parts, self.links = [], []

    def handle_data(self, data):
        self.parts.append(data)

    def handle_starttag(self, tag, attrs):
        values = dict(attrs)
        if tag == "a":
            self.links.append(values.get("href"))
        elif tag == "img":
            self.parts.append(values.get("alt") or "")
            if values.get("src"):
                self.parts.append(" (" + values["src"] + ")")
        elif tag == "br":
            self.parts.append(" ")
        elif tag not in self.tags:
            self.parts.append(self.display.plain(self.get_starttag_text(), self.trail))

    def handle_endtag(self, tag):
        if tag == "a" and self.links:
            address = self.links.pop()
            if address:
                self.parts.append(" (" + address + ")")
        elif tag in {"div", "p", "pre"}:
            self.parts.append(" ")
        elif tag not in self.tags:
            self.parts.append(self.display.plain("</" + tag + ">", self.trail))

    def read(self, tokens):
        for token in tokens:
            kind = token["type"]
            if kind == "text":
                self.parts.append(unescape(token["raw"]))
            elif kind in {"inline_html", "block_html"}:
                self.feed(token["raw"])
            elif kind in {"codespan", "block_code", "publication_url", "inline_math", "block_math"}:
                self.parts.append(token["raw"])
            elif "children" in token:
                self.read(token["children"])
            if kind in {"link", "image"} and token["attrs"].get("url"):
                self.parts.append(" (" + token["attrs"]["url"] + ")")
            if kind in {"paragraph", "heading", "block_code", "softbreak", "linebreak", "table_cell", "list_item"}:
                self.parts.append(" ")


class _PublicationHTML(HTMLParser):
    """Resolve HTML text and source links without changing literal code."""

    def __init__(self, display, trail, destinations):
        super().__init__(convert_charrefs=True)
        self.display, self.trail, self.destinations = display, trail, destinations
        self.parts, self.literal, self.prose = [], [], []
        self.anchor = None
        self.suppress = False
        self.markdown = False

    def escape_text(self, text):
        return _PublicationMarkdown.prose_literal(text) if self.markdown else escape(text, quote=False)

    def flush(self):
        data = [(value, anchor) for kind, value, anchor in self.prose if kind == "data"]
        resolved = self.display.resolved_parts([value for value, _anchor in data], self.trail,
                                               [anchor for _value, anchor in data])
        values = iter(resolved) if resolved is not None else None
        for kind, value, anchor in self.prose:
            if kind == "data":
                original = value
                value = next(values) if values is not None else self.display.plain(value, self.trail)
                if anchor is not None:
                    anchor["text"] |= bool(original.strip())
                    anchor["visible"] |= bool(value.strip())
                value = self.escape_text(value)
            elif kind == "anchor_end" and anchor["text"] and not anchor["visible"]:
                value = " reference " + value
            self.parts.append(value)
        self.prose = []

    def take(self):
        self.flush()
        result = "".join(self.parts)
        self.parts = []
        return result

    def fragment(self, text, markdown=False):
        self.markdown = markdown
        self.feed(text)
        return self.take()

    def start(self, tag, attrs, closed=False):
        if self.suppress:
            return
        if tag not in HTML_PROSE_TAGS or self.literal:
            self.flush()
        values = dict(attrs)
        address = values.get("href" if tag == "a" else "src") if tag in {"a", "img"} else None
        replacement = self.display.cached_destination(address, self.trail, self.destinations) if address and not self.literal else None
        if replacement is not None:
            self.flush()
            self.parts.append(self.escape_text(replacement))
            self.suppress = tag == "a" and not closed
            return
        rendered = [(key, self.display.plain(value, self.trail) if value is not None
                     and key in {"alt", "title", "aria-label"} and not self.literal else value) for key, value in attrs]
        if rendered == attrs:
            raw = self.get_starttag_text()
        else:
            attributes = "".join(" " + key + ('="' + escape(value, quote=True) + '"' if value is not None else "")
                                 for key, value in rendered)
            raw = "<" + tag + attributes + ("/>" if closed else ">")
        if tag in HTML_PROSE_TAGS and not self.literal:
            self.prose.append(("style", raw, None))
            if tag == "a" and not closed:
                self.anchor = {"text": False, "visible": False}
        else:
            self.parts.append(raw)
            if tag == "img" and self.anchor is not None:
                self.anchor["visible"] = True
        if tag in {"pre", "code", "script", "style"} and not closed:
            self.literal.append(tag)

    def handle_starttag(self, tag, attrs):
        self.start(tag, attrs)

    def handle_startendtag(self, tag, attrs):
        self.start(tag, attrs, closed=True)

    def handle_endtag(self, tag):
        if self.suppress:
            if tag == "a":
                self.suppress = False
            return
        if tag in HTML_PROSE_TAGS and not self.literal:
            kind = "anchor_end" if tag == "a" and self.anchor is not None else "style"
            self.prose.append((kind, "</" + tag + ">", self.anchor))
            if tag == "a":
                self.anchor = None
            return
        self.flush()
        if tag in self.literal:
            del self.literal[len(self.literal) - 1 - self.literal[::-1].index(tag):]
        self.parts.append("</" + tag + ">")

    def handle_data(self, data):
        if self.suppress:
            return
        if self.literal and self.anchor is not None and data.strip():
            self.anchor["visible"] = True
        if self.literal and self.literal[-1] in {"script", "style"}:
            self.parts.append(data)
        elif self.literal:
            self.parts.append(escape(data, quote=False))
        else:
            self.prose.append(("data", data, self.anchor))

    def handle_comment(self, data):
        if not self.suppress:
            comment = "<!--" + data + "-->"
            if self.literal:
                self.parts.append(comment)
            else:
                self.prose.append(("comment", comment, None))

    def handle_decl(self, decl):
        if not self.suppress:
            self.flush()
            self.parts.append("<!" + decl + ">")


class _PublicationHTMLAnchor(HTMLParser):
    """Track external anchors while Markdown text is collected."""

    def __init__(self, display, trail, destinations):
        super().__init__(convert_charrefs=True)
        self.display, self.trail, self.destinations = display, trail, destinations
        self.anchor, self.parts = None, []

    def read(self, token):
        if not re.fullmatch(r'''(?i:</?a(?=[\s/>])(?:[^>"']|"[^"]*"|'[^']*')*>)''', token["raw"]):
            return False
        self.token, self.external = token, False
        self.feed(token["raw"])
        return self.external

    def handle_starttag(self, tag, attrs):
        address = dict(attrs).get("href")
        self.external = not address or self.display.cached_destination(address, self.trail, self.destinations) is None
        self.anchor = id(self.token) if self.external else None
        self.parts = []

    def handle_endtag(self, tag):
        self.external = self.anchor is not None
        if self.external:
            self.token["publication_anchor_parts"] = self.parts
        self.anchor, self.parts = None, []


class _PublicationMarkdown(MarkdownRenderer):
    """Change visible references, not Markdown structure or literal code."""

    def __init__(self, display):
        super().__init__()
        self.display = display

    @staticmethod
    def literal(text):
        return MARKDOWN_LITERAL.sub(r"\\\1", text)

    def destination(self, token, state):
        return self.display.cached_destination(token["attrs"]["url"], state.env["publication_trail"],
                                               state.env["publication_destinations"])

    def text_parts(self, token, state, anchor=None, html_anchors=None):
        if token["type"] == "text":
            if html_anchors is not None and html_anchors.anchor is not None:
                html_anchors.parts.append(token)
                anchor = html_anchors.anchor
            return [(token, _PublicationText.decode_text(token["raw"]), anchor)]
        if token["type"] == "link":
            if self.destination(token, state) is not None:
                return None
            anchor = id(token)
        if token["type"] == "inline_html" and html_anchors is not None and html_anchors.read(token):
            return []
        if token["type"] == "inline_html" and (STYLE_HTML.fullmatch(token["raw"])
                or token["raw"].startswith("<!--") and token["raw"].endswith("-->")):
            return []
        if token["type"] in {"strong", "emphasis", "strikethrough", "mark", "insert", "link"}:
            parts = []
            for child in token["children"]:
                values = self.text_parts(child, state, anchor, html_anchors)
                if values is None:
                    return None
                parts.extend(values)
            return parts
        return None

    @classmethod
    def replace_text(cls, token, values, links):
        if token["type"] == "text":
            raw = values[id(token)]
            return {"type": "publication_text", "raw": raw} if raw else None
        if "children" in token:
            children = [value for child in token["children"] if (value := cls.replace_text(child, values, links)) is not None]
            if token["type"] == "link":
                if not children and id(token) in links:
                    children = [{"type": "publication_text", "raw": " reference "}]
                return {**token, "children": children}
            return {**token, "children": children} if children else None
        parts = token.get("publication_anchor_parts")
        if parts and not any(values.get(id(part), part["raw"]).strip() for part in parts):
            return {**token, "raw": " reference " + token["raw"]}
        return token

    def prose_tokens(self, tokens, state):
        parts = [part for _token, values in tokens for part in values]
        html = state.env["publication_html"]
        anchors = [anchor for _token, _value, anchor in parts]
        resolved = self.display.resolved_parts([value for _token, value, _anchor in parts], state.env["publication_trail"], anchors) if not html.literal and not html.suppress else None
        if resolved is not None:
            values = {id(token): value for (token, _old, _anchor), value in zip(parts, resolved)}
            links = set(anchors) - {None}
            for token, _parts in tokens:
                rendered = self.replace_text(token, values, links)
                if rendered is not None:
                    yield self.render_token(rendered, state)
            return
        pending = []
        for token, _parts in tokens:
            if token["type"] == "text":
                pending.append(token["raw"])
                continue
            if pending:
                yield self.render_token({"type": "text", "raw": "".join(pending)}, state)
                pending = []
            yield self.render_token(token, state)
        if pending:
            yield self.render_token({"type": "text", "raw": "".join(pending)}, state)

    def iter_tokens(self, tokens, state):
        pending = []
        html_anchors = _PublicationHTMLAnchor(self.display, state.env["publication_trail"], state.env["publication_destinations"])
        for token in tokens:
            parts = self.text_parts(token, state, html_anchors=html_anchors)
            if parts is not None:
                pending.append((token, parts))
                continue
            yield from self.prose_tokens(pending, state)
            pending = []
            yield self.render_token(token, state)
        yield from self.prose_tokens(pending, state)

    def render_token(self, token, state):
        html = state.env["publication_html"]
        if html.suppress and token["type"] not in {"inline_html", "block_html"}:
            return self.render_children(token, state) if "children" in token else ""
        return super().render_token(token, state)

    def inline_html(self, token, state):
        return state.env["publication_html"].fragment(token["raw"], markdown=True)

    def block_html(self, token, state):
        return state.env["publication_html"].fragment(token["raw"]) + "\n\n"

    @classmethod
    def url_literal(cls, text):
        return cls.literal(text) if re.fullmatch(EMAIL, text) else text

    def publication_url(self, token, state):
        return self.url_literal(token["raw"])

    @classmethod
    def prose_literal(cls, text):
        return "".join(cls.url_literal(value) if url else cls.literal(value) for value, url in _PublicationText.segments(text))

    def publication_text(self, token, state):
        return self.prose_literal(token["raw"])

    def text(self, token, state):
        if state.env["publication_html"].literal:
            return token["raw"]
        return "".join(self.url_literal(value) if url else self.literal(value) for value, url in self.display.pieces(
            self.display.decode_text(token["raw"]), state.env["publication_trail"]))

    def link(self, token, state):
        replacement = self.destination(token, state)
        if replacement is not None:
            return self.literal(replacement)
        # Inline destinations need no hidden reference names or definitions.
        rendered = {key: value for key, value in token.items() if key not in {"label", "ref"}}
        rendered["attrs"] = self.external_attrs(token["attrs"], state.env["publication_trail"])
        return super().link(rendered, state)

    def external_attrs(self, attrs, trail):
        rendered = dict(attrs)
        rendered["url"] = escape(rendered["url"], quote=False)
        if rendered.get("title"):
            rendered["title"] = escape(self.display.plain(unescape(rendered["title"]), trail), quote=False)
        return rendered

    def image(self, token, state):
        replacement = self.destination(token, state)
        return self.literal(replacement) if replacement is not None else super().image(token, state)

    def codespan(self, token, state):
        raw = token["raw"].strip()
        if self.display.pattern.fullmatch(raw):
            rendered = self.display.plain(raw, state.env["publication_trail"])
            if rendered != raw:
                return self.literal(rendered)
        return super().codespan(token, state)

    def inline_math(self, token, state):
        return "$" + token["raw"] + "$"

    def block_math(self, token, state):
        return "$$\n" + token["raw"] + "\n$$\n\n"

    def footnote_key(self, key, state):
        names = state.env["publication_footnote_names"]
        if key not in names:
            names[key] = state.env["publication_footnotes"].key(key)
        return names[key]

    def footnote_ref(self, token, state):
        return "[^" + self.footnote_key(token["raw"], state) + "]"

    def footnotes(self, token, state):
        return "\n" + self.render_children(token, state)

    def footnote_item(self, token, state):
        lines = self.render_children(token, state).rstrip("\n").splitlines() or [""]
        return "[^" + self.footnote_key(token["attrs"]["key"], state) + "]: " + lines[0] + "\n" + "".join("    " + line + "\n" for line in lines[1:]) + "\n"

    def render_referrences(self, state):
        return ()


def _marker(workspace, record):
    return f"<!-- plan:{workspace.id}:{record['id']} -->"


def _body(workspace, record, display, current="", criteria=()):
    with _naming(record):
        return _managed_body(workspace, record, display, current, criteria)


def _managed_body(workspace, record, display, current, criteria):
    marker = _marker(workspace, record)
    start, end = marker.replace(" -->", ":start -->"), marker.replace(" -->", ":end -->")
    if current.count(start) != current.count(end) or current.count(start) > 1:
        raise PlanError(f"{record['id']}: issue has an invalid managed section")
    if start in current:
        before, _, rest = current.partition(start)
        old, _, after = rest.partition(end)
        if end in before or start in old:
            raise PlanError(f"{record['id']}: issue has an invalid managed section")
        human = before + after
    else:
        # Adopt an existing identity-only marker without copying it a second time.
        human = current.replace(marker, "")
    fields = record["fields"]
    text = record.get("body", "").strip()
    description = fields.get("description", "").strip()
    if record.get("path"):
        legacy = re.compile(r"<!--\s*okf:\s*" + re.escape(record["path"]) + r"\s*-->")
        text, description = legacy.sub("", text).strip(), legacy.sub("", description).strip()
    source = [description] if description and description != text else []
    source.append(text)
    footnotes = _PublicationFootnotes()
    if "[^" in human:
        _tokens, state = display.title_markdown.parse(human)
        footnotes.used.update(state.env.get("ref_footnotes", {}))
    references = {}
    parts = [display.render("\n\n".join(part for part in source if part), footnotes=footnotes, references=references)]
    if (fields.get("owner") or "").startswith("agent:"):
        parts.append(f"Plan owner: `{fields['owner']}`")
    if criteria:
        parts.append("## Acceptance criteria\n\n" + "\n".join(f"- [ ] {display.render(title, footnotes=footnotes, references=references)}" for _identifier, title in criteria))
    if fields.get("traces"):
        parts.append("## Requirements\n\n" + "\n".join(f"- {_PublicationMarkdown.literal(display.trace(entry['to']))}" for entry in fields["traces"]))
    parts.append(display.retained_references(human, references))
    content = "\n\n".join(x for x in parts if x)
    if re.search(r"<!--\s*plan:", content):
        raise PlanError(f"{record['id']}: source text contains a publisher marker")
    managed = start + "\n" + content + "\n" + marker + "\n" + end
    if start in current:
        return before + managed + after
    return human.rstrip() + ("\n\n" if human.strip() else "") + managed + "\n"


class _Markers:
    """The marker index of 1 snapshot (PLAN-STORY-766, decision 1 B). Make 1 for each snapshot object, and drop it with that
    snapshot: it is not in the snapshot dict, so the fingerprint and the checkpoint do not change."""

    def __init__(self, snapshot, writer):
        self.snapshot, self.writer, self.held = snapshot, writer, {}

    def collection(self, milestone):
        held = self.held.get(milestone)
        if held is None:
            by_marker, by_number = {}, {}
            for position, issue in enumerate(self.snapshot["milestones"] if milestone else self.snapshot["issues"]):
                by_number.setdefault(issue["number"], []).append(issue)
                if not _by_writer(issue.get("author"), self.writer):
                    continue
                body = issue.get("description" if milestone else "body") or ""
                start = body.find("<!--")
                while start >= 0:
                    end = body.find("-->", start + 4)
                    if end < 0:
                        break  # no key starts at an unclosed comment; a later closed one has its own start
                    keyed = by_marker.setdefault(body[start:end + 3], {})
                    keyed.setdefault(position, issue)
                    start = body.find("<!--", start + 4)
            held = self.held[milestone] = (by_marker, by_number)
        return held


def _indexed(marker):
    """True when the index finds each copy of the marker: 1 `<!--` at its start and 1 `-->` only at its end."""
    return marker.startswith("<!--") and marker.endswith("-->") and marker.count("<!--") == 1 and marker.count("-->") == 1


def _find(workspace, record, snapshot, writer, index=None, card=True):
    milestone = record["fields"]["type"] == "Milestone"
    collection = snapshot["milestones"] if milestone else snapshot["issues"]
    marker = _marker(workspace, record)
    legacy = record.get("path")
    markers = [marker]
    if legacy:
        markers += [f"<!-- okf: {legacy} -->"]
    matches = []
    by_number = None
    candidates = collection
    if index is not None and index.snapshot is snapshot and index.writer == writer:
        by_marker, by_number = index.collection(milestone)
        if all(_indexed(m) for m in markers):
            # Only an issue of the writer that holds a marker can match; keep the order of the collection.
            held = {}
            for m in markers:
                held.update(by_marker.get(m, {}))
            candidates = [held[position] for position in sorted(held)]
    for issue in candidates:
        if not _by_writer(issue.get("author"), writer):
            continue  # a marker counts only in an item that the writer made (PLAN-STORY-658)
        body = issue.get("description" if milestone else "body") or ""
        hits = sum(body.count(m) for m in markers)
        if hits > 1 and not (body.count(marker) == 1 and len(markers) > 1 and body.count(markers[1]) == 1):
            raise ItemError(record["id"], f"{record['id']}: duplicate issue markers")
        if hits:
            matches.append(issue)
    binding = record["fields"].get("github") or {}
    if binding.get("number"):
        numbered = (by_number.get(binding["number"], []) if by_number is not None
                    else [x for x in collection if x["number"] == binding["number"]])
        matches += numbered
        if not numbered:
            raise ItemError(record["id"], f"{record['id']}: bound GitHub identity is missing; refusing replacement")
    unique = {x["number"]: x for x in matches}
    if len(unique) > 1:
        raise ItemError(record["id"], f"{record['id']}: issue binding and markers are ambiguous")
    issue = next(iter(unique.values()), None)
    if issue and binding.get("node_id") and binding["node_id"] != (issue.get("node_id") or issue.get("id")):
        raise ItemError(record["id"], f"{record['id']}: bound GitHub node identity changed")
    if issue:
        body = issue.get("description" if milestone else "body") or ""
        identities = re.findall(r"<!--\s*plan:([^\s<>]+)\s*-->", body)
        expected = f"{workspace.id}:{record['id']}"
        if any(x not in {expected, expected + ":start", expected + ":end"} for x in identities):
            raise ItemError(record["id"], f"{record['id']}: bound issue holds another Plan identity")
        card_id = binding.get("project_item_id")
        if card and card_id and (issue.get("card") or {}).get("id") != card_id:
            raise ItemError(record["id"], f"{record['id']}: bound Project item identity is missing or changed")
    return issue


def _fill_cards(workspace, client, snapshot, records, config):
    """Set the card of each selected issue that the Project items list does not show, from the `projectItems` of the issue
    (PLAN-STORY-787, decision 1). It changes `snapshot` in place, before each `_find` with the card check on that read. At the
    first error of the checks of `_selection` it stops: `_selection` then raises that error, with the text and the order of
    the errors as before."""
    if all(x.get("card") for x in snapshot["issues"]):
        return  # each issue has its card: no `_find` scan and no query
    index, wanted = _Markers(snapshot, config["writer"]), []
    for record in records:
        if record["fields"]["type"] not in WORK | {"Milestone"}:
            continue
        binding = record["fields"].get("github") or {}
        if binding.get("repo") and binding["repo"] != config["repo"]:
            break
        try:
            issue = _find(workspace, record, snapshot, config["writer"], index, card=False)
        except PlanError:
            break
        if record["fields"]["type"] != "Milestone" and issue and issue.get("card") is None:
            wanted.append(issue)
    if not wanted:
        return
    cards = client.issue_cards(config, list(dict.fromkeys(x["id"] for x in wanted)), snapshot["project_id"])
    for issue in wanted:
        if cards.get(issue["id"]):
            issue["card"] = cards[issue["id"]]


def _selection(workspace, records, snapshot, config):
    selected = [r for r in records if r["fields"]["type"] in WORK | {"Milestone"}]
    found, by_number = {}, {}
    index = _Markers(snapshot, config["writer"])
    for record in selected:
        binding = record["fields"].get("github") or {}
        if binding.get("repo") and binding["repo"] != config["repo"]:
            raise PlanError(f"{record['id']}: issue binding belongs to another repository")
        issue = _find(workspace, record, snapshot, config["writer"], index)
        if issue:
            key = (record["fields"]["type"] == "Milestone", issue["number"])
            if key in by_number:
                raise PlanError("two Plan records bind the same GitHub identity")
            by_number[key] = record["id"]
        found[record["id"]] = issue
    if config.get("node_id") and config["node_id"] != snapshot["project_id"]:
        raise PlanError("configured Project node identity changed")
    return selected, found


def _desired(workspace, records, selected, found, snapshot, config, display):
    records = model.Records(records)
    criteria_by_item = _criteria(records)
    desired = {record["id"]: _wanted(workspace, records, record, found, snapshot, config, display, criteria_by_item)
               for record in selected}
    return _hierarchy(desired, found, snapshot)


def _criteria(records):
    criteria_by_item = {}
    for record in records:
        fields = record["fields"]
        if fields["type"] == "AcceptanceCriterion" and fields.get("item"):
            item = model.resolve(records, fields["item"])["id"]
            criteria_by_item.setdefault(item, []).append((record["id"], fields.get("title", record["id"])))
    return criteria_by_item


def _wanted(workspace, records, record, found, snapshot, config, display, criteria_by_item):
    """The wanted value of 1 publishable record (PLAN-STORY-987, the per-record part of `_desired`)."""
    fields, identifier = record["fields"], record["id"]
    issue = found[identifier]
    milestone = fields["type"] == "Milestone"
    if fields.get("protected"):
        raise PlanError(f"{identifier}: protected work cannot be published automatically")
    if milestone:
        with _naming(record):
            return {"title": display.title(record), "description": _body(workspace, record, display, (issue or {}).get("description") or ""),
                    "due_on": fields.get("target_date") + "T00:00:00Z" if fields.get("target_date") else None}
    if issue and issue.get("viewerCanUpdate") is not True:
        raise PlanError(f"{identifier}: GitHub does not permit issue updates")
    state = model.effective_state(record, records) or "backlog"
    option = state.replace("_", " ").capitalize()
    status = snapshot["fields"].get("Status") or {}
    if option not in status.get("options", {}):
        raise PlanError(f"{identifier}: Project Status lacks the {option} option")
    board = {"Status": option}
    managed_dates = (fields.get("github") or {}).get("plan_dates") or []
    for key, name in DATES.items():
        if fields.get(key) is not None or name in managed_dates:
            field = snapshot["fields"].get(name) or {}
            if field.get("type") != "DATE":
                raise PlanError(f"{identifier}: Project date field {name} is missing or unsupported")
            board[name] = fields.get(key)
    parent = model.resolve(records, fields["parent"])["id"] if fields.get("parent") else None
    if parent and parent not in found:
        raise PlanError(f"{identifier}: issue parent is not publishable work")
    blockers = [model.resolve(records, x)["id"] for x in fields.get("blocked_by") or []]
    if any(x not in found or model.resolve(records, x)["fields"]["type"] not in WORK for x in blockers):
        raise PlanError(f"{identifier}: a blocker is not publishable work")
    milestone_id = model.resolve(records, fields["milestone"])["id"] if fields.get("milestone") else None
    owner = fields.get("owner")
    if owner:
        model.require_actor(owner)
        if owner.startswith("human:") and not LOGIN.fullmatch(owner[6:]):
            raise PlanError(f"{identifier}: owner has no GitHub human login; assignment cannot be omitted")
    labels = set((issue or {}).get("labels") or [])
    previous = set((fields.get("github") or {}).get("plan_labels") or [])
    wanted = set(fields.get("tags") or [])
    if config["type_mode"] == "labels":
        wanted.add("type:" + fields["type"].lower())
        foreign = {x for x in labels if x.startswith("type:")} - wanted
        if foreign:
            raise PlanError(f"{identifier}: live type labels conflict with Plan")
        if issue and fields.get("github", {}).get("pushed_hash") and "type:" + fields["type"].lower() not in labels:
            raise PlanError(f"{identifier}: a published type label was removed")
    elif fields["type"] not in snapshot["issue_types"] or (issue and issue.get("viewerCanType") is not True):
        raise PlanError(f"{identifier}: configured native issue type is unavailable or cannot be assigned")
    if wanted - set(snapshot["labels"]):
        raise PlanError(f"{identifier}: required labels are missing in GitHub; configure them before publication")
    criteria = sorted(criteria_by_item.get(identifier, []))
    with _naming(record):
        title = display.title(record)
    payload = {"title": title, "body": _body(workspace, record, display, (issue or {}).get("body") or "", criteria),
               "state": "closed" if state in CLOSED else "open",
               "state_reason": "not_planned" if state == "cancelled" else "completed" if state in CLOSED else "reopened",
               "assignees": [owner[6:]] if owner and owner.startswith("human:") else [], "labels": sorted((labels - previous) | wanted)}
    return {"issue": payload, "board": board, "parent": parent, "blockers": sorted(blockers),
            "milestone": milestone_id, "type": fields["type"], "managed_labels": sorted(wanted)}


RENDER = "3"  # PLAN-STORY-988 decision 1: a new value with each change of the render source; a test pins that source


def _plan_side(workspace, records, record, config, display, criteria_by_item):
    """The Plan side of the wanted value of 1 publishable record (PLAN-STORY-988 decision 1), and the identities that
    its render read. No board input: no issue, no snapshot, and not the binding keys that an apply writes."""
    fields, identifier = record["fields"], record["id"]
    if fields.get("protected"):
        raise PlanError(f"{identifier}: protected work cannot be published automatically")

    def number(name):
        bound = model.resolve(records, name)["fields"].get("github") or {}
        return bound.get("number")

    with display.reading() as refs:
        with _naming(record):
            title = display.title(record)
            if fields["type"] == "Milestone":
                value = {"title": title, "description": _body(workspace, record, display, ""),
                         "due_on": fields.get("target_date")}
            else:
                state = model.effective_state(record, records) or "backlog"
                labels = set(fields.get("tags") or [])
                if config["type_mode"] == "labels":
                    labels.add("type:" + fields["type"].lower())
                owner = fields.get("owner") or ""
                value = {"title": title, "body": _body(workspace, record, display, "", sorted(criteria_by_item.get(identifier, []))),
                         "state": "closed" if state in CLOSED else "open",
                         "state_reason": "not_planned" if state == "cancelled" else "completed" if state in CLOSED else "reopened",
                         "assignees": [owner[6:]] if owner.startswith("human:") else [], "labels": sorted(labels),
                         "Status": state.replace("_", " ").capitalize(),
                         "dates": {name: fields[key] for key, name in DATES.items() if fields.get(key) is not None},
                         "parent": number(fields["parent"]) if fields.get("parent") else None,
                         "blockers": sorted(number(x) or 0 for x in fields.get("blocked_by") or []),
                         "milestone": number(fields["milestone"]) if fields.get("milestone") else None,
                         "type": fields["type"]}
    return value, sorted(refs - {record.get("path") or identifier})


def plan_hash(value):
    return model.digest({"render": RENDER, "value": value})


def _hierarchy(desired, found, snapshot):
    """The board tail of `_desired`: the sub-issue limit, no cycle, the depth and the cross-repository graph check."""
    nodes = {identifier: (issue["id"] if issue else "plan:" + identifier)
             for identifier, issue in found.items() if identifier in desired and "parent" in desired[identifier]}
    parents = {issue["id"]: issue.get("parent") for issue in snapshot["issues"]}
    for identifier, node in nodes.items():
        parent = desired[identifier]["parent"]
        parents[node] = nodes[parent] if parent else None
    counts = {}
    for parent in parents.values():
        if parent:
            counts[parent] = counts.get(parent, 0) + 1
    if any(counts.get(node, 0) > 100 for node in nodes.values()):
        raise PlanError("GitHub permits at most 100 sub-issues per parent; publication is blocked")
    managed = set(nodes.values())
    foreign_children = {issue["id"] for issue in snapshot["issues"]
                        if set(issue.get("sub_issues") or []) - set(parents)}
    for node in parents:
        seen, current = set(), node
        while current and current in parents:
            if current in seen:
                raise PlanError("GitHub issue hierarchy has a cycle")
            seen.add(current)
            current = parents[current]
        if seen & managed and seen & foreign_children:
            raise PlanError("a related cross-repository sub-issue graph cannot be checked; publication is blocked")
        if seen & managed and (len(seen) > 8 or current is not None):
            raise PlanError("GitHub issue hierarchy exceeds depth 8 or has an unreadable ancestor")
    return desired


def _local(workspace):
    """The steps of `_read` that read only the store and the files: no GitHub call (PLAN-STORY-754)."""
    records = model.Records(workspace.records())
    config = _config(records)
    publication = copy.deepcopy(workspace.control().get("github_publication") or {})
    active = publication.get("active")
    active = _active_records(records, active) if active else None
    intent = (active or {}).get("binding_intent")
    effective = records
    # Preview the checked binding intent and each open batch entry (PLAN-STORY-986) without committing it or old source text.
    opened = {entry["id"]: entry["github"] for entry in [*([intent] if intent else []), *(active or {}).get("binding_batch", [])]}
    if opened:
        bound = {}
        for identifier, binding in opened.items():
            record = copy.deepcopy(model.resolve(records, identifier))
            record["fields"]["github"] = copy.deepcopy(binding)
            bound[record["id"]] = record
        effective = model.Records(bound.get(record["id"], record) for record in records)
    display = _PublicationText(workspace, effective)
    return records, config, publication, active, effective, display


def _read(workspace, client, local=None):
    records, config, publication, active, effective, display = local or _local(workspace)
    snapshot = client.snapshot(config)
    _fill_cards(workspace, client, snapshot, effective, config)
    selected, found = _selection(workspace, effective, snapshot, config)
    desired = _desired(workspace, effective, selected, found, snapshot, config, display)
    return records, config, snapshot, selected, found, desired, publication, active, display


def _comparable(key, value):
    if key == "state":
        return str(value).lower()
    if key in {"labels", "assignees", "blockers"}:
        return sorted(value or [])
    return value


def _view(record, issue, wanted, found, snapshot, config):
    """The (key, board value, wanted value) rows of the check read of 1 item, in the order of the check of 0.6.2. The check read,
    the saved writes of a part and the check of the earlier part use this view (PLAN-STORY-676)."""
    if record["fields"]["type"] == "Milestone":
        return [(key, issue.get(key) or None, value or None) for key, value in wanted.items()]

    def target(name, attribute):
        return ((found[name] or {}).get(attribute) or "plan:" + name) if name else None
    payload, card = wanted["issue"], issue.get("card")
    rows = [(key, _comparable(key, issue.get(key)), _comparable(key, payload[key]))
            for key in ("title", "body", "state", "assignees", "labels")]
    if payload["state"] == "closed":
        rows.append(("state_reason", str(issue.get("stateReason", "")).lower(), payload["state_reason"]))
    rows += [("milestone", issue.get("milestone"), target(wanted["milestone"], "number")),
             ("parent", issue.get("parent"), target(wanted["parent"], "id")),
             ("blockers", sorted(set(issue.get("blocked_by") or [])), sorted({target(x, "id") for x in wanted["blockers"]}))]
    if config["type_mode"] == "issue_types":
        rows.append(("type", (issue.get("issueType") or {}).get("id"), snapshot["issue_types"][wanted["type"]]))
    rows.append(("Project", bool(card), True))
    return rows + [(key, (card or {}).get(key), value) for key, value in wanted["board"].items()]


COMPARED = frozenset({"title", "body", "assignees", "labels", "milestone", "parent", "blockers", "type", "Project", *DATES.values()})


def _section(workspace, record, body):
    """The managed section of a body, from the start marker to the end marker, both included; None with no section."""
    marker = _marker(workspace, record)
    start, end = marker.replace(" -->", ":start -->"), marker.replace(" -->", ":end -->")
    if start not in body or end not in body:
        return None
    return start + body.partition(start)[2].partition(end)[0] + end


def _compared(workspace, record, key, seen, issue, wanted):
    """The value of 1 key that the `published` digest holds (PLAN-STORY-987, decision 4)."""
    if key == "body":
        return _section(workspace, record, issue.get("body") or "")
    if key == "labels":
        managed = set((record["fields"].get("github") or {}).get("plan_labels") or []) | set(wanted["managed_labels"])
        return sorted(x for x in issue.get("labels") or [] if x in managed)
    return seen


def _board_keys(workspace, record, issue, wanted, found, snapshot, config, overwrite=()):
    """The keys of 1 item with a board change (decision 5, case d): a published digest, a board value that is not that digest,
    and a board value that is not the wanted value. A key in `overwrite` is not a board change. A body with no full managed
    section is not a board change: a create writes the marker body first, so Plan writes its section again."""
    published = (record["fields"].get("github") or {}).get("published") or {}
    if not issue or not published or record["fields"]["type"] == "Milestone":
        return []
    return [key for key, seen, want in _view(record, issue, wanted, found, snapshot, config)
            if key in COMPARED and key in published and key not in overwrite and seen != want
            and not (key == "body" and _section(workspace, record, issue.get("body") or "") is None)
            and model.digest(_compared(workspace, record, key, seen, issue, wanted)) != published[key]]


def _published(workspace, record, issue, wanted, found, snapshot, config, board):
    """The `published` map of a check read: the digest of each compared key, and the old digest of each board-change key."""
    old = (record["fields"].get("github") or {}).get("published") or {}
    return {key: old[key] if key in board else model.digest(_compared(workspace, record, key, seen, issue, wanted))
            for key, seen, _want in _view(record, issue, wanted, found, snapshot, config) if key in COMPARED}


def _failure(record, key):
    """The error text of the check read of 0.6.2 for 1 key of `_view`."""
    if record["fields"]["type"] == "Milestone":
        return "milestone verification failed; no publication success checkpoint"
    if key in ("title", "body", "state", "assignees", "labels"):
        return f"GitHub {key} verification failed; no publication success checkpoint"
    return {"state_reason": "close reason verification failed", "milestone": "milestone membership verification failed",
            "parent": "parent verification failed", "blockers": "blocker verification failed",
            "type": "native issue type verification failed"}.get(
        key, "Project card verification failed" if key == "Project" else f"Project field {key} verification failed")


def _written(record, issue, wanted, found, snapshot, config):
    """The keys that the writes of 1 item change: the digest of the board value before the writes and of the written value."""
    return {key: {"before": model.digest(seen), "after": model.digest(want)}
            for key, seen, want in _view(record, issue, wanted, found, snapshot, config) if seen != want}


def _check_earlier(workspace, publication, active, selected, found, desired, snapshot, config, pacer):
    """The check of the earlier part (PLAN-STORY-676). A call that ended before its check read saved, in `unverified`, the keys
    that it wrote. Each saved key is checked once with the start read, and its entry is removed:
    - a new Plan value (the wanted value is not the written value), or the written value on the board: no error;
    - the board value from before the write: GitHub took the write and did not keep it. Save the checkpoint without the entry,
      then raise the error of the check read of 0.6.2. This call writes nothing. The next call writes the item again;
    - another value (a person's edit, or a value that GitHub changed): no error. This call writes the key again and saves it.
    """
    unverified = active.get("unverified") or {}
    for record in selected:
        identifier = record["id"]
        keys, issue = unverified.pop(identifier, None), found[identifier]
        if not keys or not issue:
            continue
        for key, seen, want in _view(record, issue, desired[identifier], found, snapshot, config):
            saved = keys.get(key)
            if saved and seen != want and model.digest(want) == saved["after"] and model.digest(seen) == saved["before"]:
                _checkpoint(workspace, publication, active, pacer.times())
                raise PlanError(f"{identifier}: {_failure(record, key)}")
    active.pop("unverified", None)


def _changes(record, issue, wanted, found, snapshot, config):
    """Public field differences. Hash free text rather than print record content."""
    changes = {}

    def compare(key, before, after):
        if key in {"body", "description", "title"}:
            before, after = model.digest(before), model.digest(after)
        before, after = _comparable(key, before), _comparable(key, after)
        if before != after:
            changes[key] = {"before": before, "after": after}

    issue = issue or {}
    if record["fields"]["type"] == "Milestone":
        for key, value in wanted.items():
            compare(key, issue.get(key), value)
        return changes
    for key, value in wanted["issue"].items():
        if key == "state_reason":
            if wanted["issue"]["state"] == "closed":
                compare(key, str(issue.get("stateReason", "")).lower(), value)
        else:
            compare(key, issue.get(key), value)
    for key, value in wanted["board"].items():
        compare(key, (issue.get("card") or {}).get(key), value)
    for key, attribute in (("parent", "id"), ("milestone", "number")):
        target = wanted[key]
        expected = ((found[target] or {}).get(attribute) or "plan:" + target) if target else None
        compare(key, issue.get(key), expected)
    compare("blockers", issue.get("blocked_by"), [(found[target] or {}).get("id") or "plan:" + target for target in wanted["blockers"]])
    if not issue.get("card"):
        compare("Project", None, snapshot["project_id"])
    if config["type_mode"] == "issue_types":
        compare("type", (issue.get("issueType") or {}).get("id"), snapshot["issue_types"][wanted["type"]])
    return changes


def preview(workspace, client=None):
    """Read a source and live board. No mutation and no token-bearing record output. In the server form the store read
    takes no lock and the GitHub calls run after it; the embedded form runs in the lock (PLAN-STORY-982)."""
    if workspace._locked:
        return _preview(workspace, client)
    if workspace.backend.form != "server":
        with workspace.lock():
            return _preview(workspace, client)
    local = workspace.read(lambda: workspace.epoch_take(lambda: _local(workspace)))
    return _preview(workspace, client, local)


def _preview(workspace, client=None, local=None):
    records, config, snapshot, selected, found, desired, _publication, active, display = _read(workspace, client or Gh(), local)
    source = _source(records, display.prd_hash)
    revisions = {r["id"]: r.get("revision", 0) for r in records}
    bindings = _bindings(records)
    fingerprint = _fingerprint(source, bindings, snapshot, desired, active)
    same_source = active and _same_source(active, source, bindings)
    return {"mode": "preview", "fingerprint": fingerprint, "source_revision": active["source_revision"] if same_source else model.digest(revisions),
            "source": source, "writer": config["writer"], "items": [
                {"id": r["id"], "action": ("update" if changes else "check") if found[r["id"]] else "create",
                 "number": (found[r["id"]] or {}).get("number"), "changes": changes}
                for r in selected
                for changes in [_marked(_changes(r, found[r["id"]], desired[r["id"]], found, snapshot, config),
                                        _board_keys(workspace, r, found[r["id"]], desired[r["id"]], found, snapshot, config))]],
            "warnings": ["GitHub changes cannot be atomic with the Plan store; incomplete publication blocks success"]}


def _marked(changes, board):
    """A board-change key of the preview gives `board: true` with no value (PLAN-STORY-987, decision 6)."""
    return {key: {"board": True} if key in board else value for key, value in changes.items()}


class _Guard:
    """The publication and the Project config that this apply last read or saved (PLAN-STORY-985, D-11166)."""

    def __init__(self, fingerprint, config):
        self.fingerprint, self.config = fingerprint, config


def _held_control(workspace, records=None):
    """Read the control row in a store hold and check the guard of the apply: a recover or another writer of the publication
    in the gap stops the call. The caller holds the hold."""
    control = workspace.control()
    guard = getattr(workspace, "github_guard", None)
    if guard is not None:
        stored = ((control.get("github_publication") or {}).get("active") or {}).get("fingerprint")
        config = _config(records if records is not None else workspace.records())
        if stored != guard.fingerprint or _keys(config) != _keys(guard.config):
            raise PlanError(PUB_CHANGED)
    return control


def _keys(config):
    """The 5 keys of the Project config that `github configure` writes: only a change of these stops the apply."""
    return {key: config.get(key) for key in CONFIG_KEYS}


def _guard_saved(workspace, active):
    guard = getattr(workspace, "github_guard", None)
    if guard is not None:
        guard.fingerprint = (active or {}).get("fingerprint")


@contextmanager
def _hold(workspace, pacer=None):
    """`workspace.hold()` of a store write of `github apply` (PLAN-STORY-1019). When the wait for the store lock ends with a
    busy refusal of `store_lock` after 1 or more GitHub writes of the call, the refusal says that GitHub writes happened and
    names the next step. An error of the body or of the exit of the hold passes with no change. `pacer` is the pacer of
    the call; with no pacer the helper uses the pacer that `apply` or `apply --item` set on the workspace."""
    pacer = pacer if pacer is not None else getattr(workspace, "github_pacer", None)
    held = workspace.hold()
    try:
        held.__enter__()
    except StoreBusy as busy:
        sent = getattr(pacer, "sent", 0) or 0
        if busy.tail is None or sent <= 0:
            raise
        item = getattr(workspace, "github_item", None)
        raise StoreBusy(late_busy_text(sent, busy.tail, item), tail=busy.tail) from None
    with _entered(held):
        yield


@contextmanager
def _entered(held):
    """Exit a context manager that the caller already entered, with the same rules as a `with` statement."""
    try:
        yield
    except BaseException as exc:
        if not held.__exit__(type(exc), exc, exc.__traceback__):
            raise
    else:
        held.__exit__(None, None, None)


def _checkpoint(workspace, publication, active, pace=None, complete=False, records=None):
    """Save the publication in 1 store hold. It changes only `github_publication` and `github_pace` of the row that it read
    in the hold, so a change of another key in the gap stays (D-11166). `records` is a record list that the caller read in
    the same hold."""
    publication["active"] = copy.deepcopy(active)
    with _hold(workspace):
        control = _held_control(workspace, records)
        control["github_publication"] = copy.deepcopy(publication)
        if pace is not None:
            control["github_pace"] = list(pace)
        workspace.save_control(control)
        _guard_saved(workspace, active)
        if complete:
            # Only the hold that saves `complete: true` makes the backup push (ADR-0035 decision 3, D-11171).
            workspace.apply_complete = True


def _same_source(active, source, bindings):
    # A checkpoint of 0.17.27 or earlier has no `bindings` key and does not match (PLAN-STORY-981, decision 4).
    return active.get("source") == source and "bindings" in active and active["bindings"] == bindings


def _fingerprint(source, bindings, snapshot, desired, active=None):
    if active and _same_source(active, source, bindings):
        return active["fingerprint"]
    inputs = {"source": source, "bindings": bindings, "live": snapshot, "desired": desired}
    if active:
        # A replacement preview must also accept the retained recovery evidence.
        inputs["resume"] = active
    return model.digest(inputs)


def _binding_identity(record):
    return model.digest({key: record.get(key) for key in ("id", "path", "native_id", "schema_version", "workspace_id")}
                        | {"type": record["fields"]["type"]})


def _edited_after_intent(current, intent, applied):
    """Check an unchanged binding and history prefix followed by Plan operations."""
    evidence = intent.get("history")
    if not evidence or _binding_identity(current) != evidence["identity"]:
        return False
    count = evidence["count"] + int(applied)
    revision = intent["before_revision"] + int(applied)
    events = current.get("events", [])
    extra = current.get("revision", 0) - revision
    side = "after" if applied else "before"
    return (extra > 0 and len(events) == count + extra
            and model.digest(events[:count]) == evidence[side + "_events"]
            and model.digest(current["fields"].get("github")) == evidence[side + "_binding"]
            and all(event.get("action") and event.get("result", {}).get("id") == current["id"]
                    and event["result"].get("revision") == revision + offset
                    for offset, event in enumerate(events[count:], 1)))


def _active_records(records, active):
    """Resolve a binding intent without accepting a changed binding or history."""
    active = copy.deepcopy(active)
    if set(active["pending_creates"]) - {r["id"] for r in records}:
        raise PlanError("a pending GitHub create has no Plan record; inspect before recovery")
    intent = active.get("binding_intent")
    if intent:
        current = model.resolve(records, intent["id"])
        digest = model.digest(current)
        before_revision = intent["before_revision"]
        if active["revisions"].get(intent["id"]) != before_revision:
            raise PlanError("publication binding intent has an inconsistent source revision")
        if ((current.get("revision", 0) == before_revision and digest == intent["before"])
                or _edited_after_intent(current, intent, False)):
            if "github" in intent:
                if model.digest(intent["github"]) != intent["history"]["after_binding"]:
                    raise PlanError("publication binding differs from its recorded publisher intent; inspect before recovery")
                return active  # Apply the checked binding before replacing its managed-field evidence.
        elif ((current.get("revision") == before_revision + 1 and digest == intent["after"])
              or _edited_after_intent(current, intent, True)):
            active["revisions"][intent["id"]] = before_revision + 1
            active["bindings"] = _bindings(records)
        else:
            raise PlanError("publication binding differs from its recorded publisher intent; inspect before recovery")
        active.pop("binding_intent")
    batch = active.get("binding_batch")
    if batch:
        # PLAN-STORY-986 decision 4: an import can stop after a prefix, so each entry settles alone. A before entry stays for
        # the next call, which saves it in its own batch.
        left = [entry for entry in batch if not _settled_after(records, active, entry)]
        if len(left) < len(batch):
            active["bindings"] = _bindings(records)
        if left:
            active["binding_batch"] = left
        else:
            active.pop("binding_batch")
    return active


def _settled_after(records, active, entry):
    """True when the record of 1 batch entry holds the binding (after), False when it does not (before). Refuse each other
    state, as `binding_intent` does."""
    current = model.resolve(records, entry["id"])
    digest = model.digest(current)
    before_revision = entry["before_revision"]
    if active["revisions"].get(entry["id"]) != before_revision:
        raise PlanError("publication binding intent has an inconsistent source revision")
    if ((current.get("revision", 0) == before_revision and digest == entry["before"])
            or _edited_after_intent(current, entry, False)):
        if model.digest(entry["github"]) != entry["history"]["after_binding"]:
            raise PlanError("publication binding differs from its recorded publisher intent; inspect before recovery")
        return False
    if ((current.get("revision") == before_revision + 1 and digest == entry["after"])
            or _edited_after_intent(current, entry, True)):
        active["revisions"][entry["id"]] = before_revision + 1
        return True
    raise PlanError("publication binding differs from its recorded publisher intent; inspect before recovery")


def _save_heals(workspace, records):
    """Save each heal mark before the first binding intent (PLAN-STORY-991). `finish` keeps the revision, so the checkpoint
    revisions and the fingerprint stay the same. Give the new list.

    The hold reads the stored records again and checks the control (PLAN-STORY-985), as `_binding` does: the heal goes on the
    stored record, so a Plan write of another station during the lockless board read stays. A stored record with no mark
    (another write already saved its heal through `commit`) gets no write. The list that it gives keeps the values of the start
    read, with no mark and the saved revision."""
    saved = list(records)
    if not any("heal" in record for record in saved):
        return saved
    with _hold(workspace):  # a store write of apply has its own short hold (PLAN-STORY-985)
        stored_records = list(workspace.records())
        _held_control(workspace, stored_records)
        revisions = {}
        for index, stored in enumerate(stored_records):
            if "heal" not in stored:
                continue
            healed = copy.deepcopy(stored)
            heal = healed.pop("heal")  # the order of `recover`: remove the mark, then add its event
            queue.stale(workspace)  # a heal makes the queue stale (PLAN-STORY-988 decision 3d)
            healed.setdefault("events", []).append(workspace.heal_event({"heal": heal}))
            stored_records[index] = workspace.finish(healed, stored_records)
            revisions[stored["id"]] = stored_records[index].get("revision", 0)
        current = {record["id"]: record for record in stored_records}
    for index, record in enumerate(saved):
        if "heal" not in record:
            continue
        view = copy.deepcopy(record)
        view.pop("heal")
        stored = current.get(record["id"])
        view["revision"] = revisions.get(record["id"], (stored or record).get("revision", 0))
        saved[index] = view
    return saved


def _binding(workspace, records, record, github, publication, active, pace=None, final=True):
    """Save 1 binding between 2 checkpoints, in 1 store hold. With final=False the second checkpoint is left to the next
    checkpoint of the call: the stored intent then names this binding, and the recovery of `_active_records` accepts its record
    before or after it.

    The hold reads the stored record and the full record list again (PLAN-STORY-985, D-11167): the save puts the new `github`
    field on the stored record, so a Plan write in the gap stays. `records` keeps the values of the start read of the call,
    with the new `github` field and the saved revision, so the call goes on with its wanted values."""
    event = {"operation": "github-binding", "publication": active["fingerprint"],
             "actor": workspace.actor, "at": model.timestamp()}
    with _hold(workspace):
        stored_records = list(workspace.records())
        _held_control(workspace, stored_records)
        # A loop, not `model.resolve`: resolve builds an index of the list (PLAN-STORY-766), and the id is the stored id.
        stored = next((r for r in stored_records if r["id"] == record["id"]), None) or model.resolve(stored_records, record["id"])
        expected = copy.deepcopy(stored)
        expected["fields"]["github"] = copy.deepcopy(github)
        expected["revision"] = stored.get("revision", 0) + 1
        expected["schema_version"], expected["workspace_id"] = 1, workspace.id
        expected["native_id"] = stored.get("native_id") or workspace.native_id(stored["id"])
        expected.setdefault("events", []).append(event)
        # The checkpoint keeps the revision of a record from before a bare revision (a heartbeat keeps the source the same),
        # so set it here: the recovery compares it with before_revision (PLAN-STORY-981, decision 3).
        active["revisions"][record["id"]] = stored.get("revision", 0)
        active["binding_intent"] = {"id": stored["id"], "before_revision": stored.get("revision", 0),
                                    "before": model.digest(stored), "after": model.digest(expected),
                                    "github": copy.deepcopy(github),
                                    "history": {"identity": _binding_identity(expected),
                                                "count": len(stored.get("events", [])),
                                                "before_events": model.digest(stored.get("events", [])),
                                                "after_events": model.digest(expected["events"]),
                                                "before_binding": model.digest(stored["fields"].get("github")),
                                                "after_binding": model.digest(github)}}
        _checkpoint(workspace, publication, active, pace, records=stored_records)
        saved = _save(workspace, stored_records, stored, github, event)
        view = copy.deepcopy(record)
        view["fields"]["github"] = copy.deepcopy(github)
        view["revision"] = saved.get("revision", 0)
        records[:] = [view if r["id"] == record["id"] else r for r in records]
        active["revisions"] = {r["id"]: r.get("revision", 0) for r in records}
        active["bindings"] = _bindings(records)
        active.pop("binding_intent")
        if final:
            _checkpoint(workspace, publication, active, pace, records=stored_records)
    return view


REPORT_FAULTS = ("stale_skipped_ids", "tie_kept_local_ids", "skipped_dependencies", "errors")


def _bindings_batch(workspace, records, entries, publication, active, pace=None):
    """Save many bindings with a fixed count of store calls (PLAN-STORY-986): 1 read, 1 checkpoint, 1 `bd import` of full
    export rows with only `metadata.plan` changed, 1 read-back, 1 checkpoint. A record with a drift or heal mark goes 1 by 1
    through `_binding`. `entries` is a list of (id, binding). `records` gets the new bindings and revisions."""
    if not entries:
        return
    index = {r["id"]: r for r in records}
    marked = {i for i, _g in entries if {"drift", "heal"} & set(index.get(i) or model.resolve(records, i))}
    singles = [(i, g) for i, g in entries if i in marked]
    batch = [(i, g) for i, g in entries if i not in marked]
    for identifier, github in singles:
        _binding(workspace, records, model.resolve(records, identifier), github, publication, active, pace, final=False)
    if not batch:
        _checkpoint(workspace, publication, active, pace)
        return
    now = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    with _hold(workspace):
        issues = workspace.backend.issues()
        rows_by_id = {issue["id"]: issue for issue in issues}
        stored_records = list(workspace.records(issues=issues))
        _held_control(workspace, stored_records)
        by_id = {r["id"]: r for r in stored_records}
        plans, rows, intents, expected_by_id, late = [], [], [], {}, []
        for identifier, github in batch:
            stored = by_id.get(identifier) or model.resolve(stored_records, identifier)
            if {"drift", "heal"} & set(stored):
                # A Beads column changed after the start read: the mark is in the stored record only, so this record goes
                # alone through `_binding` after the hold (PR 4398 review).
                late.append((identifier, github))
                continue
            expected = copy.deepcopy(stored)
            expected["fields"]["github"] = copy.deepcopy(github)
            expected["revision"] = stored.get("revision", 0) + 1
            expected["schema_version"], expected["workspace_id"] = 1, workspace.id
            expected["native_id"] = stored.get("native_id") or workspace.native_id(stored["id"])
            if "title" in expected["fields"]:  # the stored copy has the normal title, as `commit` saves it
                expected["fields"]["title"] = model.normalize_title(expected["fields"]["title"])
            expected.setdefault("events", []).append({"operation": "github-binding", "publication": active["fingerprint"],
                                                      "actor": workspace.actor, "at": model.timestamp()})
            row = copy.deepcopy(rows_by_id[expected["native_id"]])
            row.pop("dependencies", None)
            row.setdefault("metadata", {})
            if not isinstance(row["metadata"], dict):
                row["metadata"] = json.loads(row["metadata"] or "{}")
            native = workspace._native(expected)
            row["metadata"]["plan"] = native["metadata"]["plan"]
            # A title with spaces at its ends: the plan copy gets the normal title, so the title column gets it too, else the
            # next read finds a drift (D-id in the PR).
            row["title"] = native.get("title", row.get("title"))
            row["updated_at"] = now
            rows.append(row)
            expected_by_id[stored["id"]] = expected
            active["revisions"][stored["id"]] = stored.get("revision", 0)
            intents.append({"id": stored["id"], "before_revision": stored.get("revision", 0),
                            "before": model.digest(stored), "after": model.digest(expected), "github": copy.deepcopy(github),
                            "history": {"identity": _binding_identity(expected), "count": len(stored.get("events", [])),
                                        "before_events": model.digest(stored.get("events", [])),
                                        "after_events": model.digest(expected["events"]),
                                        "before_binding": model.digest(stored["fields"].get("github")),
                                        "after_binding": model.digest(github)}})
            plans.append(expected)
        if plans:
            active["binding_batch"] = intents
            _checkpoint(workspace, publication, active, pace, records=stored_records)
            workspace._wrote = True
            report = workspace.backend.import_rows(rows)
            if any(report.get(key) for key in REPORT_FAULTS):
                raise PlanError("Beads read-back of a binding batch did not match; outcome is not confirmed")
            after_issues = workspace.backend.issues()
            after_rows = {issue["id"]: issue for issue in after_issues}
            settled = model.Records(workspace.records(issues=after_issues))
            after = {r["id"]: r for r in settled}
            for expected in plans:
                current = after.get(expected["id"])
                native = after_rows.get(expected["native_id"])
                if (current is None or native is None or model.digest(current) != model.digest(expected)
                        or workspace.field_differences(expected, native)
                        or not workspace.edges_match(expected, settled, native.get("dependencies", []))):
                    raise PlanError("Beads read-back of a binding batch did not match; outcome is not confirmed")
            from . import queue
            for expected in plans:
                queue.update(workspace, after[expected["id"]], settled)
            views = {}
            index = {r["id"]: r for r in records}
            for identifier, github in batch:
                if identifier not in expected_by_id and model.resolve(records, identifier)["id"] not in expected_by_id:
                    continue
                view = copy.deepcopy(index.get(identifier) or model.resolve(records, identifier))
                view["fields"]["github"] = copy.deepcopy(github)
                view["revision"] = after[expected_by_id[view["id"]]["id"]].get("revision", 0)
                views[view["id"]] = view
            records[:] = [views.get(r["id"], r) for r in records]
            active["revisions"] = {r["id"]: r.get("revision", 0) for r in records}
            active["bindings"] = _bindings(records)
            active.pop("binding_batch")
            _checkpoint(workspace, publication, active, pace, records=settled)
    for identifier, github in late:
        _binding(workspace, records, model.resolve(records, identifier), github, publication, active, pace, final=False)
    if late:
        _checkpoint(workspace, publication, active, pace)


def _identity(issue):
    number = issue.get("number")
    node = issue.get("node_id") or issue.get("id")
    if type(number) is not int or number <= 0 or not isinstance(node, str) or not node:
        raise PlanError("GitHub did not return a checked issue identity; inspect before retry")
    return {"number": number, "node_id": node, "url": issue.get("url") or issue.get("html_url")}


def _create(client, workspace, config, snapshot, record, body, title, active):
    """Create 1 issue or milestone. After a rate-limit refusal, wait, look for the marker, then create 1 more time."""
    pacer = client.pacer
    try:
        return client.create(config, snapshot, record, body, title)
    except GhFailure as failure:
        if failure.kind not in RATE_KINDS:
            raise
        first = failure
    wait = client.rate_wait(first)
    if wait > MAX_WAIT:
        raise RefusedCreate(first)
    pacer.sleep(wait)
    try:
        found = client.marker_issue(config, _marker(workspace, record), active["pending_at"][record["id"]],
                                    record["fields"]["type"] == "Milestone")
        return found if found else client.create(config, snapshot, record, body, title)
    except PartEnd:
        raise RefusedCreate(first) from None  # the first create was sent, so its outcome stays unknown
    except GhFailure as failure:
        if failure.kind in RATE_KINDS:
            raise RefusedCreate(failure) from None
        raise


def _pending_mark(client):
    """The pending mark of a create: GitHub time, but never later than the machine clock now. None when no reply of this call had a
    valid `Date`. A `Date` inside DATE_BOUND that does not come from the clock of GitHub can be ahead of it; the machine clock caps
    the mark, so the marker read still reaches the issue (PLAN-STORY-698, issue 3069)."""
    now = client.github_now()
    return None if now is None else min(now, client.pacer.clock())


def _prior_create(client, workspace, config, record, active, started):
    """Settle a create that an earlier call sent and did not confirm. Wait until SETTLE seconds of this call passed, then read the
    marker. Give the 1 issue (or milestone) of the writer that holds it, or None. Each other result ends the call and keeps the create pending."""
    pacer = client.pacer
    wait = started + SETTLE - pacer.monotonic()
    if wait > 0:
        pacer.sleep(wait)
    try:
        return client.marker_issue(config, _marker(workspace, record), active["pending_at"].get(record["id"]),
                                   record["fields"]["type"] == "Milestone")
    except GhFailure:
        raise  # a rate limit ends the call with `rate-limit`; another failure names its kind
    except PlanError as failure:
        raise PlanError(f"{record['id']}: a prior create has an unknown outcome; inspect GitHub before recovery ({failure})") from None


def _board(client, snapshot, card, wanted, new, skip=()):
    """Write the board values of 1 card. A new card gets each value that is not null; an old card gets each difference.
    A key in `skip` (a board change, PLAN-STORY-987) gets no write."""
    for name, value in wanted["board"].items():
        if name in skip or ((value is None) if new else (card.get(name) == value)):
            continue
        field = snapshot["fields"][name]
        typed = ({"singleSelectOptionId": field["options"][value]} if name == "Status" else {"date": value}) if value is not None else None
        client.field(snapshot["project_id"], card["id"], field["id"], typed)


QUEUE_KEYS = ("project_item_id", "plan_labels", "plan_dates", "pushed_hash", "published")  # the keys that the check read adds to a binding


def _queue_ready(local, fingerprint):
    """PLAN-STORY-754, decision 2: True when a `--part` call is a queue part. When only the fingerprint does not match, refuse it
    as a full part does, with no board read."""
    records, _config, _publication, active, _effective, display = local
    if not active or active.get("pending_creates") or active.get("refused_creates") or "unverified" in active:
        return False
    if not _same_source(active, _source(records, display.prd_hash), _bindings(records)):
        return False
    if fingerprint != active["fingerprint"]:
        raise PlanError("publication fingerprint changed; preview again before writing")
    queue = active.get("binding_queue") or {}
    return queue.get("fingerprint") == fingerprint and bool(queue.get("entries"))


def _queue_part(workspace, client, local, fingerprint, writer, pace, max_writes=None):
    """A queue part (PLAN-STORY-754): save the bindings of the binding queue with no full board read and no GitHub write. The
    check read of an earlier part with the same fingerprint found them. The next full part (the last check) reads the board."""
    records, config, publication, active, _effective, _display = local
    pacer = client.pacer
    # The writer check of ADR-0020 decision 5 with the PlanRights query alone. A failed query raises before any checkpoint.
    if writer != config["writer"] or client.viewer(config) != config["writer"]:
        raise PlanError("only the configured writer authenticated as the actual GitHub viewer can publish")
    records = _save_heals(workspace, records)  # Binding commits replace records.
    pacer.load(pace)  # each checkpoint saves the pace: keep the write times
    pacer.sent, pacer.limit = 0, max_writes or PART_WRITES
    workspace.github_pacer = pacer  # a queue part sends no GitHub write, so it keeps the busy text (D-11505)
    workspace.github_item = None
    intent = active.get("binding_intent")
    if intent:
        _binding(workspace, records, model.resolve(records, intent["id"]), intent["github"], publication, active, pacer.times())
    queue, before, bound = active["binding_queue"], active.get("progress") or {}, 0
    entries = queue["entries"]

    def progress():
        return {"writes": before.get("writes", 0), "bindings": before.get("bindings", 0) + bound,
                "calls": before.get("calls", 0) + 1, "at": model.timestamp()}
    error = None
    try:
        if active.get("binding_batch"):  # the before entries of a stopped batch (PLAN-STORY-986 decision 5)
            _bindings_batch(workspace, records, [(e["id"], e["github"]) for e in active["binding_batch"]], publication, active,
                            pacer.times())
        # PLAN-STORY-986 decision 8: the whole queue in 1 batch. An entry that the record already holds gets no row.
        due = []
        for entry in entries:
            current = model.resolve(records, entry["id"])
            binding = {**(current["fields"].get("github") or {}), **{key: entry[key] for key in QUEUE_KEYS if key in entry}}
            if binding != current["fields"].get("github"):
                due.append((entry["id"], binding))
        _bindings_batch(workspace, records, due, publication, active, pacer.times())
        bound = len(due)
        entries.clear()
        if not entries:
            active.pop("binding_queue")
    except BaseException as exc:
        error = exc
        raise
    finally:
        try:
            if error is None:
                # The end checkpoint (D-9221): a call that ends normally with complete: false records it.
                active["progress"] = progress()
                publication["last"] = {"complete": False, "fingerprint": fingerprint, "source_revision": active["source_revision"],
                                       "progress": active["progress"], "at": active["progress"]["at"]}
                _checkpoint(workspace, publication, active, pacer.times())
            else:
                _save_stored(workspace, progress(), pacer.times())
        except Exception:
            if error is None:
                raise
    workspace.apply_complete = False  # the lock makes no backup push for this part (PLAN-STORY-752)
    workspace.part_end()  # 1 push at the end of a part when the last good push is old (PLAN-STORY-759)
    return {"published": False, "complete": False, "fingerprint": fingerprint, "source_revision": active["source_revision"],
            "writes": 0, "items_left": len(entries), "creates_left": 0, "bindings_left": len(entries),
            "stopped": "part-limit", "next_at": None}


def _save_stored(workspace, progress, pace):
    """After an error the stored checkpoint is the proof; change only its progress and the pace, in 1 store hold."""
    with _hold(workspace):
        control = _held_control(workspace)
        stored = (control.get("github_publication") or {}).get("active")
        if stored is not None:
            stored["progress"] = progress
        control["github_pace"] = pace
        workspace.save_control(control)


def apply(workspace, fingerprint, writer, client=None, part=False, max_writes=None):
    """Publish one preview in 3 phases (PLAN-STORY-985, D-11165): (1) a short store hold reads the records, the config and
    the control row; (2) the board read and each GitHub call run with no store lock; (3) each store write runs in its own
    short hold (`workspace.hold()`). The caller holds `plan-github.lock` and no store lock (a caller that holds the store
    lock makes each hold a no-op). A `--part` call with a binding queue of its fingerprint is a queue part (PLAN-STORY-754):
    it saves bindings with no full board read."""
    workspace.github_guard = workspace.github_pacer = workspace.github_item = None
    try:
        return _apply(workspace, fingerprint, writer, client, part, max_writes)
    finally:
        workspace.github_guard = workspace.github_pacer = workspace.github_item = None


def _apply(workspace, fingerprint, writer, client, part, max_writes):
    client = client or Gh()
    pacer = client.pacer
    started = pacer.monotonic()  # the SETTLE wait of a prior create counts from here
    start_time = model.timestamp()  # a mark older than this apply ends with it (PLAN-STORY-988 decision 5)
    with workspace.hold():
        local = _local(workspace)
        pace = workspace.control().get("github_pace") or []
    workspace.github_guard = _Guard((local[2].get("active") or {}).get("fingerprint"), local[1])
    if part and _queue_ready(local, fingerprint):
        return _queue_part(workspace, client, local, fingerprint, writer, pace, max_writes)
    records, config, snapshot, selected, found, desired, publication, active, display = _read(workspace, client, local)
    records = list(records)  # Binding commits replace records; keep the read index immutable.
    by_id = {r["id"]: r for r in records}  # 1 record index for the lookups of this call (PLAN-STORY-766, decision 1 C)

    def current_record(identifier):
        held = by_id.get(identifier)
        return held if held is not None else model.resolve(records, identifier)

    def rebind(record, binding, final=True):
        saved = _binding(workspace, records, record, binding, publication, active, pacer.times(), final=final)
        by_id[saved["id"]] = saved

    def batch(entries):
        _bindings_batch(workspace, records, entries, publication, active, pacer.times())
        by_id.clear()
        by_id.update((r["id"], r) for r in records)
    if writer != config["writer"] or snapshot["login"] != config["writer"]:
        raise PlanError("only the configured writer authenticated as the actual GitHub viewer can publish")
    records[:] = _save_heals(workspace, records)
    by_id.clear()
    by_id.update((r["id"], r) for r in records)
    pacer.load(pace)
    pacer.sent, pacer.limit = 0, ((max_writes or PART_WRITES) if part else None)
    workspace.github_pacer = pacer  # the late busy text of `_hold` (PLAN-STORY-1019)
    workspace.github_item = None
    source = _source(records, display.prd_hash)
    revisions = {r["id"]: r.get("revision", 0) for r in records}
    bindings = _bindings(records)
    if active:
        if fingerprint != _fingerprint(source, bindings, snapshot, desired, active):
            raise PlanError("publication fingerprint changed; preview again before writing")
        # A full part drops the binding queue after the fingerprint check (the fingerprint of a replacement preview holds
        # `active`), and saves a new one only at the end of its own binding loop (PLAN-STORY-754, decision 5).
        active.pop("binding_queue", None)
        if not _same_source(active, source, bindings):
            # Keep uncertain creates and durable bindings; replace only the accepted source.
            active.update(fingerprint=fingerprint, source=source, revisions=revisions, bindings=bindings,
                          source_revision=model.digest(revisions))
        intent = active.get("binding_intent")
        if intent:
            rebind(current_record(intent["id"]), intent["github"])  # _local put it in `effective`: no `rebound`
            if active.get("binding_batch"):
                batch([(entry["id"], entry["github"]) for entry in active["binding_batch"]])
        elif active.get("binding_batch"):  # the before entries of a stopped batch (PLAN-STORY-986 decision 5)
            batch([(entry["id"], entry["github"]) for entry in active["binding_batch"]])
        elif active != publication["active"]:
            _checkpoint(workspace, publication, active, pacer.times())
    else:
        expected = model.digest({"source": source, "bindings": bindings, "live": snapshot, "desired": desired})
        last = publication.get("last") or {}
        # A record of a part that ended with complete: false is no proof; a record of 0.6.2 with no `complete` key is complete.
        replay = (last.get("complete", True) is True and last.get("fingerprint") == fingerprint and last.get("source") == source
                  and "bindings" in last and last["bindings"] == bindings)
        if fingerprint != expected and not replay:
            raise PlanError("publication fingerprint changed; preview again before writing")
        # A board-change key stays unwritten after a complete publication, so it is no change for a replay (PLAN-STORY-987).
        if replay and any(set(_changes(r, found[r["id"]], desired[r["id"]], found, snapshot, config))
                          - set(_board_keys(workspace, r, found[r["id"]], desired[r["id"]], found, snapshot, config))
                          for r in selected):
            raise PlanError("GitHub changed after publication; preview again before writing")
        active = {"fingerprint": fingerprint, "source": source, "revisions": revisions, "bindings": bindings, "pending_creates": [],
                  "source_revision": last["source_revision"] if replay else model.digest(revisions)}
        _checkpoint(workspace, publication, active, pacer.times())
    active.setdefault("refused_creates", [])
    active.setdefault("pending_at", {})
    try:
        queue.active(workspace, True)  # the board is half written until the final hold (PLAN-STORY-989 decision 4)
    except Exception:
        queue.stale(workspace)
    # A key that an earlier part wrote and did not check is our own write, not a board change (PLAN-STORY-987, decision 5).
    rewrite = {identifier: set(keys) for identifier, keys in (active.get("unverified") or {}).items()}
    _check_earlier(workspace, publication, active, selected, found, desired, snapshot, config, pacer)
    before = active.get("progress") or {}
    changed = {r["id"] for r in selected if not found[r["id"]] or _changes(r, found[r["id"]], desired[r["id"]], found, snapshot, config)}
    finished, deferred, made = set(), [], False
    rebound = False  # the record loop saved a binding, so the records differ from the start read (PLAN-STORY-766, decision 1 A)
    due, bound = None, 0  # the bindings that the check found due (None before it), and the bindings of this call
    boards = None  # the board-change keys of each item, after the identities are durable (PLAN-STORY-987)

    def progress():
        return {"writes": before.get("writes", 0) + pacer.sent, "bindings": before.get("bindings", 0) + bound,
                "calls": before.get("calls", 0) + 1, "at": model.timestamp()}

    def save(ended=False):
        active["progress"] = progress()
        if ended:
            # A call that ends normally with complete: false records it (D-9221). Only a complete record can replay.
            publication["last"] = {"complete": False, "fingerprint": fingerprint, "source_revision": active["source_revision"],
                                   "progress": active["progress"], "at": active["progress"]["at"]}
        _checkpoint(workspace, publication, active, pacer.times())

    def save_stored():
        _save_stored(workspace, progress(), pacer.times())

    def left(stopped, next_at, failure=None):
        workspace.apply_complete = False  # the lock makes no backup push for this part (PLAN-STORY-752)
        bindings_left = None if due is None else len(due) - bound
        # An item with no issue or milestone counts 2 times: its create and its other GitHub work (PLAN-STORY-712).
        creates_left = sum(1 for r in selected if not found[r["id"]])
        result = {"published": False, "complete": False, "fingerprint": fingerprint, "source_revision": active["source_revision"],
                  "writes": pacer.sent, "items_left": len(changed - finished) + creates_left + (bindings_left or 0),
                  "creates_left": creates_left, "bindings_left": bindings_left,
                  "stopped": stopped, "next_at": next_at}
        if boards is not None:
            result["board_changes"] = board_changes()
        if failure:
            result["github_error"] = failure.summary()
        return result

    def board_changes():
        return [{"id": identifier, "key": key} for identifier in sorted(boards or {}) for key in sorted(boards[identifier])]

    pacer.on_batch = save
    error, succeeded = None, False
    try:
        for record in selected:
            identifier = record["id"]
            issue = found[identifier]
            if not issue and identifier in active["pending_creates"]:
                # An earlier call sent this create and got no reply: settle it with the marker read.
                issue = _prior_create(client, workspace, config, record, active, started)
                if issue:
                    made = True
                    found[identifier] = issue
            if not issue:
                if identifier in active["refused_creates"]:
                    active["refused_creates"].remove(identifier)
                if identifier not in active["pending_creates"]:
                    active["pending_creates"].append(identifier)
                active["pending_at"][identifier] = _pending_mark(client)
                _checkpoint(workspace, publication, active, pacer.times())
                try:
                    wanted = desired[identifier] if record["fields"]["type"] == "Milestone" else desired[identifier]["issue"]
                    created = _create(client, workspace, config, snapshot, record,
                                      wanted.get("description", wanted.get("body", "")), wanted["title"], active)
                except (PartEnd, RefusedCreate) as stop:
                    active["pending_creates"].remove(identifier)
                    active["pending_at"].pop(identifier, None)
                    if isinstance(stop, RefusedCreate):
                        active["refused_creates"].append(identifier)
                        raise stop.failure from None
                    raise
                except PlanError:
                    # A failed reply is not proof that GitHub did not create the issue.
                    refreshed = client.snapshot(config)
                    issue = _find(workspace, record, refreshed, config["writer"])
                    if issue is None:
                        raise PlanError(f"{identifier}: create outcome is unknown; no duplicate create will be retried") from None
                else:
                    # Persist a confirmed identity before any further GitHub operation.
                    current = current_record(identifier)
                    binding = {**(current["fields"].get("github") or {}), **_identity(created)}
                    rebind(current, binding)
                    rebound = True
                    issue = created
                made = True
                found[identifier] = issue
            current = current_record(identifier)
            binding = {**(current["fields"].get("github") or {}), **_identity(issue)}
            if binding != current["fields"].get("github"):
                rebind(current, binding)
                rebound = True
            leaving = [name for name in ("pending_creates", "refused_creates") if identifier in active[name]]
            if leaving:
                for name in leaving:
                    active[name].remove(identifier)
                active["pending_at"].pop(identifier, None)
                _checkpoint(workspace, publication, active, pacer.times())
        # All identities are durable before any relationship or Project write. A part at its write limit ends here: the
        # next part reads the new identities at its start (PLAN-STORY-712).
        if made and pacer.limit is not None and pacer.sent >= pacer.limit:
            raise PartEnd("part-limit", None)
        if made:
            snapshot = client.snapshot(config)
            _fill_cards(workspace, client, snapshot, records, config)
        if made or rebound:
            # With no create and no saved binding, the inputs are the inputs of the start read, so its values stay.
            selected, found = _selection(workspace, records, snapshot, config)
            if any(found[r["id"]] is None for r in selected):
                raise PlanError("a created identity cannot be read back; inspect before retry")
            desired = _desired(workspace, records, selected, found, snapshot, config, display)
        # The values before the writes. An item is saved in `unverified` only when all its writes were sent (PLAN-STORY-676).
        # The keys with a board change get no write, no check and no new digest (PLAN-STORY-987, decision 6).
        boards = {r["id"]: set(_board_keys(workspace, r, found[r["id"]], desired[r["id"]], found, snapshot, config,
                                         rewrite.get(r["id"], ()))) for r in selected}
        written = {r["id"]: {key: value for key, value in _written(r, found[r["id"]], desired[r["id"]], found, snapshot, config).items()
                             if key not in boards[r["id"]]} for r in selected}

        def sent(identifier):
            finished.add(identifier)
            if written[identifier]:
                active.setdefault("unverified", {})[identifier] = written[identifier]
        # Free every obsolete placement before any insertion, including a swap at the child limit.
        for record in selected:
            if record["fields"]["type"] == "Milestone":
                continue
            identifier = record["id"]
            issue, wanted = found[identifier], desired[identifier]
            parent = found[wanted["parent"]]["id"] if wanted["parent"] else None
            if issue.get("parent") and issue["parent"] != parent and "parent" not in boards[identifier]:
                client.relation("removeSubIssue", issue["parent"], issue["id"])
                issue["parent"] = None
            blockers = {found[x]["id"] for x in wanted["blockers"]}
            if "blockers" in boards[identifier]:
                continue
            for blocker in sorted(set(issue.get("blocked_by") or []) - blockers):
                client.relation("removeBlockedBy", issue["id"], blocker)
                issue["blocked_by"].remove(blocker)
        for record in selected:
            identifier = record["id"]
            issue = found[identifier]
            wanted = desired[identifier]
            milestone = record["fields"]["type"] == "Milestone"
            if milestone:
                patch = {key: value for key, value in wanted.items() if (issue.get(key) or None) != (value or None)}
                if patch:
                    client.update(config, issue, patch, milestone=True)
                sent(identifier)
                continue
            payload = copy.deepcopy(wanted["issue"])
            payload["milestone"] = found[wanted["milestone"]]["number"] if wanted["milestone"] else None
            patch = {}
            board = boards[identifier]
            for key, value in payload.items():
                if key == "state_reason" or key in board:
                    continue
                if _comparable(key, issue.get(key)) != _comparable(key, value):
                    patch[key] = value
            if payload["state"] == "closed" and str(issue.get("stateReason", "")).lower() != payload["state_reason"]:
                patch["state"] = "closed"
            if "state" in patch:
                patch["state_reason"] = payload["state_reason"]
            if patch:
                client.update(config, issue, patch)
            if (config["type_mode"] == "issue_types" and "type" not in board
                    and (issue.get("issueType") or {}).get("id") != snapshot["issue_types"][wanted["type"]]):
                client.issue_type(config, issue, wanted["type"])
            parent = found[wanted["parent"]]["id"] if wanted["parent"] else None
            if parent and issue.get("parent") != parent and "parent" not in board:
                client.relation("addSubIssue", parent, issue["id"])
            blockers = {found[x]["id"] for x in wanted["blockers"]}
            for blocker in sorted(blockers - set(issue.get("blocked_by") or [])) if "blockers" not in board else ():
                client.relation("addBlockedBy", issue["id"], blocker)
            card, new = issue.get("card"), False
            if "Project" in board:
                sent(identifier)
                continue
            if not card:
                try:
                    card, new = {"id": client.card(snapshot["project_id"], issue["id"])}, True
                except PlanError as failure:
                    if isinstance(failure, GhFailure) and failure.kind in RATE_KINDS:
                        raise
                    deferred.append(identifier)  # A board workflow can add it before this mutation.
                    continue
            _board(client, snapshot, card, wanted, new, board)
            sent(identifier)
        if deferred:
            fresh = client.snapshot(config)
            _fill_cards(workspace, client, fresh, selected, config)
            index = _Markers(fresh, config["writer"])
            for record in selected:
                if record["id"] in deferred:
                    card = (_find(workspace, record, fresh, config["writer"], index) or {}).get("card")
                    if not card:
                        raise PlanError(f"{record['id']}: Project membership could not be confirmed")
                    _board(client, snapshot, card, desired[record["id"]], True, boards[record["id"]])
                    sent(record["id"])
        # A checkpoint is a success only after the affected values are read back. A call that wrote nothing to GitHub uses its
        # start read: no write of the call changed the board since then.
        wrote = bool(pacer.sent or deferred)
        if pacer.limit is not None and pacer.sent >= pacer.limit:
            raise PartEnd("part-limit", None)  # at its write limit, the next part reads the board at its start and uses that read
        if active.pop("unverified", None) is not None:
            _checkpoint(workspace, publication, active, pacer.times())  # the check read below checks these writes
        verified = client.snapshot(config) if wrote else snapshot
        if wrote:
            _fill_cards(workspace, client, verified, selected, config)
        due = []
        index = _Markers(verified, config["writer"])
        shown = []  # the queue entries of the check read (PLAN-STORY-988 decision 5)
        for record in selected:
            identifier, wanted = record["id"], desired[record["id"]]
            issue = _find(workspace, record, verified, config["writer"], index)
            if not issue:
                raise PlanError(f"{identifier}: issue is missing at verification")
            board = boards[identifier]
            for key, seen, want in _view(record, issue, wanted, found, verified, config):
                if seen != want and key not in board:
                    raise PlanError(f"{identifier}: {_failure(record, key)}")
            if not board:
                shown.append((identifier, issue, wanted))
            if record["fields"]["type"] == "Milestone":
                continue
            current = current_record(identifier)
            old = current["fields"].get("github") or {}
            # An item with a board change keeps its old `pushed_hash`, so it stays changed for the queue (decision 6, D-11283).
            binding = {**old, "project_item_id": (issue.get("card") or {}).get("id") or old.get("project_item_id"),
                       "plan_labels": wanted["managed_labels"], "plan_dates": [x for x in wanted["board"] if x != "Status"],
                       "pushed_hash": old.get("pushed_hash") if board else model.digest(wanted)}
            published = _published(workspace, current, issue, wanted, found, verified, config, board)
            if board:
                binding["published"] = published  # its written keys need a new digest even with the old `pushed_hash`
            if binding != old:
                # A full apply saves `published` only in a binding that is due for another reason (decision 7).
                due.append((identifier, {**binding, "published": published}))
        # PLAN-STORY-986: the due bindings go in 1 batch with a fixed count of store calls; the batch counts as 1 write.
        batch(due)
        bound = len(due)
        publication["last"] = {"complete": True, "fingerprint": fingerprint, "source": source,
                               "source_revision": active["source_revision"],
                               "revisions": {r["id"]: r.get("revision", 0) for r in records},
                               "bindings": _bindings(records),
                               "at": model.timestamp(), "items": len(selected)}
        _checkpoint(workspace, publication, None, pacer.times(), complete=True)  # its hold makes the backup push
        succeeded = True
        _queue_full(workspace, [current_record(r["id"]) for r in records], config, display, shown, found, verified, start_time)
        return {"published": True, "complete": True, "fingerprint": fingerprint, "source_revision": active["source_revision"],
                "items": len(selected), "writes": pacer.sent, "board_changes": board_changes()}
    except PartEnd as end:
        return left(end.stopped, end.next_at)
    except GhFailure as failure:
        if failure.kind in RATE_KINDS:
            return left("rate-limit", _utc(pacer.clock() + client.rate_wait(failure)), failure)
        error = failure
        raise
    except BaseException as exc:
        error = exc
        raise
    finally:
        if not succeeded:
            try:
                save(ended=True) if error is None else save_stored()
            except Exception:
                if error is None:
                    raise
            if error is None:
                # After the last store hold of a call that ends with complete: false: 1 push when the last good push is
                # old (PLAN-STORY-759, D-11267). A call that stops on an error makes no part push.
                workspace.part_end()


def _queue_entry(workspace, record, issue, wanted, found, snapshot, config, value):
    """The `published.json` entry of 1 item (PLAN-STORY-988 decision 5): the `plan_hash` of the published value, the number,
    the card, and the digest of each compared key and of `state`, `state_reason` and `Status` as the check read saw them."""
    keys = {}
    for key, seen, _want in _view(record, issue, wanted, found, snapshot, config):
        if key in COMPARED or key in ("state", "state_reason", "Status"):
            keys[key] = model.digest(_compared(workspace, record, key, seen, issue, wanted))
    return {"plan_hash": plan_hash(value), "number": issue.get("number"), "card": (issue.get("card") or {}).get("id"),
            "keys": keys}


def _queue_full(workspace, records, config, display, shown, found, snapshot, started):
    """The final hold of a full apply: the `published.json` entry of each item of its check read, and a full `wanted.json`.
    A queue file error never fails the apply: it makes the queue stale."""
    try:
        records = model.Records(records)
        criteria = _criteria(records)
        entries = {}
        for identifier, issue, wanted in shown:
            record = model.resolve(records, identifier)
            value, _refs = _plan_side(workspace, records, record, config, display, criteria)
            entries[identifier] = _queue_entry(workspace, record, issue, wanted, found, snapshot, config, value)
        queue.published(workspace, entries, started)
        queue.active(workspace, False)  # PLAN-STORY-989 decision 4
        # A fresh store read in its own short hold: a Plan write during the apply keeps its `plan_hash` (criterion 333).
        # This hold writes no record, so it keeps the commit result and the push state of the final hold (PLAN-STORY-674).
        committed, complete = workspace.commit_result, workspace.apply_complete
        try:
            with workspace.hold():
                queue.rebuild(workspace, workspace.records())
        finally:
            workspace.commit_result, workspace.apply_complete = committed, complete
    except Exception:
        queue.stale(workspace)
        try:
            queue.active(workspace, False)
        except Exception:
            pass


# The sweep of the full board (PLAN-STORY-989): files and GitHub reads only, no store lock.

SWEEP_FLOOR = 1000  # GraphQL points that the sweep keeps for the publisher (decision 4)
IDENTITY = re.compile(r"<!--\s*plan:([^\s<>]+)\s*-->")


def sweep_form(workspace, identifier, value, config):
    """The compare form of each key of the Plan value of 1 item (decision 2). The sweep makes the same form from the board."""
    record = {"id": identifier}
    if "description" in value:  # a Milestone
        return {"title": value["title"], "description": _section(workspace, record, value["description"] or ""),
                "due_on": value["due_on"]}
    form = {key: _comparable(key, value[key]) for key in ("title", "state", "assignees", "labels")}
    form.update(body=_section(workspace, record, value["body"]), Status=value["Status"], parent=value["parent"],
                blockers=sorted(value["blockers"]), milestone=value["milestone"])
    if value["state"] == "closed":
        form["state_reason"] = value["state_reason"]
    form.update(("date:" + name, date) for name, date in value["dates"].items())
    if config["type_mode"] == "issue_types":
        form["type"] = value["type"]
    return form


def sweep_keys(workspace, identifier, value, config):
    """The `keys` of 1 `wanted.json` entry: the digest of each key of `sweep_form`."""
    return {key: model.digest(form) for key, form in sweep_form(workspace, identifier, value, config).items()}


def _board_form(workspace, identifier, issue, keys, managed, numbers, types):
    """The form of `sweep_form` from the board: the issue, its card, and the issue numbers of the node IDs."""
    record = {"id": identifier}
    if "description" in keys:
        due = issue.get("due_on")
        return {"title": issue.get("title"), "description": _section(workspace, record, issue.get("description") or ""),
                "due_on": due[:10] if isinstance(due, str) else due}
    card = issue.get("card") or {}
    form = {"title": issue.get("title"), "body": _section(workspace, record, issue.get("body") or ""),
            "state": _comparable("state", issue.get("state")), "assignees": sorted(issue.get("assignees") or []),
            "labels": sorted(x for x in issue.get("labels") or [] if x in managed), "Status": card.get("Status"),
            "parent": numbers.get(issue.get("parent"), issue.get("parent")),
            "blockers": sorted(numbers.get(x, 0) for x in issue.get("blocked_by") or []), "milestone": issue.get("milestone")}
    if form["state"] == "closed":
        form["state_reason"] = str(issue.get("stateReason") or "").lower()
    form.update((key, card.get(key[5:])) for key in keys if key.startswith("date:"))
    if "type" in keys:
        form["type"] = types.get((issue.get("issueType") or {}).get("id"))
    return form


def _sweep_differs(workspace, identifier, issue, entry, numbers, types):
    keys = entry["keys"]
    board = _board_form(workspace, identifier, issue, keys, set(entry.get("managed") or []), numbers, types)
    return sorted(key for key in set(keys) | set(board) if keys.get(key) != model.digest(board.get(key)))


def _identities(workspace, items, writer, text):
    """{Plan ID: item} of the items of the writer with a Plan marker of this workspace."""
    found, prefix = {}, workspace.id + ":"
    for item in items:
        if not isinstance(item, dict) or not _by_writer(item.get("author"), writer):
            continue
        for identity in IDENTITY.findall(item.get(text) or ""):
            if identity.startswith(prefix):
                name = identity[len(prefix):].removesuffix(":start").removesuffix(":end")
                found.setdefault(name, item)
    return found


def sweep(workspace, client=None):
    """`plan github sweep`: read the full board, compare it with the `keys` of `wanted.json`, and mark each item that differs.
    No store lock and no GitHub write (decisions 1 to 4)."""
    state = queue.due(workspace)
    if state["full"]:
        return {"sweep": "full", "full": state["full"]}
    if state["stale"]:
        return {"sweep": "stale"}
    wanted, published = queue.sweep_files(workspace)
    if published.get("active"):
        return {"sweep": "active"}
    config = wanted["project"]
    client = client or Gh()
    clock = client.pacer.monotonic
    begin = clock()
    rights = client._rights(config)
    rate = client.rate_limit or {}
    if not isinstance(rate.get("remaining"), int):
        raise PlanError("GitHub did not give the rate limit")
    if rate["remaining"] < SWEEP_FLOOR:
        return {"sweep": "budget", "remaining": rate["remaining"], "reset_at": rate.get("resetAt")}
    snapshot = client.snapshot(config, rights)
    issues = _identities(workspace, snapshot["issues"], config["writer"], "body")
    milestones = _identities(workspace, snapshot["milestones"], config["writer"], "description")
    by_number = {False: {x["number"]: x for x in snapshot["issues"]}, True: {x["number"]: x for x in snapshot["milestones"]}}
    for identifier, entry in wanted["items"].items():  # a bound item: by its saved number, with each author, as `_find`
        bound = by_number["description" in (entry.get("keys") or {})].get(entry.get("number"))
        if bound is not None:
            (milestones if "description" in entry["keys"] else issues)[identifier] = bound
    hidden = [issue["id"] for name, issue in issues.items() if name in wanted["items"] and issue.get("card") is None]
    if hidden:  # the Project items list can leave out a card (PLAN-STORY-787)
        cards = client.issue_cards(config, hidden, snapshot["project_id"])
        for issue in issues.values():
            if cards.get(issue["id"]):
                issue["card"] = cards[issue["id"]]
    numbers = {issue["id"]: issue["number"] for issue in snapshot["issues"]}
    types = {value: name for name, value in snapshot["issue_types"].items()}
    marks, errors = {}, 0
    for identifier, entry in wanted["items"].items():
        if entry.get("plan_hash") is None:
            errors += 1
            continue
        milestone = "description" in entry["keys"]
        issue = (milestones if milestone else issues).get(identifier)
        if issue is None or (not milestone and issue.get("card") is None):
            marks[identifier] = "missing"
        elif _sweep_differs(workspace, identifier, issue, entry, numbers, types):
            marks[identifier] = "sweep"
    orphans = sorted(set(issues) - set(wanted["items"]))
    marked = queue.sweep_mark(workspace, marks)
    if marked is None:
        return {"sweep": "active"}
    end = client.graphql(RATE).get("rateLimit") or {}
    points = rate["remaining"] - end["remaining"] if isinstance(end.get("remaining"), int) else None
    return {"sweep": "swept", "items": len(wanted["items"]), "marked": len(marked),
            "missing": sorted(key for key, reason in marks.items() if reason == "missing"),
            "changed": sorted(key for key, reason in marks.items() if reason == "sweep"), "orphans": orphans,
            "errors": errors, "points": points if points is not None and points >= 0 else None,
            "seconds": round(clock() - begin, 1)}

# The publication of 1 item (PLAN-STORY-987): `github preview --item` and `github apply --item`.

def preview_item(workspace, identifier, client=None):
    """The compare of 1 item with no write: the outcome, the keys to write and the board changes. The lock rule of `preview`."""
    if workspace._locked:
        return _item(workspace, _local(workspace), identifier, None, (), client, False)
    if workspace.backend.form != "server":
        with workspace.lock():
            return _item(workspace, _local(workspace), identifier, None, (), client, False)
    local = workspace.read(lambda: workspace.epoch_take(lambda: _local(workspace)))
    return _item(workspace, local, identifier, None, (), client, False)


def apply_item(workspace, identifier, writer, overwrite=(), client=None):
    """Publish 1 item: read it, compare each key with the value that was published last, write, read back, and save the
    binding. The caller holds `plan-github.lock` and no store lock; each store write has its own short hold."""
    workspace.github_pacer = workspace.github_item = None
    with workspace.hold():
        local = _local(workspace)
    try:
        model.resolve(local[4], identifier)
    except PlanError as exc:
        if not str(exc).endswith("is not found"):
            raise
        # D-11510: the record left the store; no GitHub call, and the next `due` asks for a rebuild.
        queue.stale(workspace)
        return {"item": identifier, "outcome": "gone", "writes": 0, "written": [], "board_changes": []}
    try:
        result = _item(workspace, local, identifier, writer, tuple(overwrite), client, True)
        if result.get("writes") or result.get("written"):
            # An item apply ends with no complete publication: the age rule of the part push (PLAN-STORY-759, D-11273).
            workspace.part_end()
        return result
    except PartEnd as end:  # the item form has no part: a used-up hour budget is an outcome with the time to try again
        record = model.resolve(local[4], identifier)
        return {"item": record["id"], "number": (record["fields"].get("github") or {}).get("number"),
                "outcome": "hour-budget", "next_at": end.next_at, "writes": 0, "written": [], "board_changes": []}
    finally:
        workspace.github_pacer = workspace.github_item = None


def _item(workspace, local, identifier, writer, overwrite, client, write):
    client = client or Gh()
    pacer = client.pacer
    records, config, publication, _active, effective, display = local
    record = model.resolve(effective, identifier)
    kind, identifier = record["fields"]["type"], record["id"]
    if kind not in WORK | {"Milestone"}:
        raise ItemError(identifier, f"{identifier}: only a work item or a milestone can be published")
    binding = record["fields"].get("github") or {}
    result = {"item": identifier, "number": binding.get("number"), "outcome": None, "writes": 0, "written": [], "board_changes": []}
    if publication.get("active"):
        return {**result, "outcome": "full-active"}  # 1 writer of `active` at a time (decision 9)
    if binding.get("repo") and binding["repo"] != config["repo"]:
        raise ItemError(identifier, f"{identifier}: issue binding belongs to another repository")
    if write and not overwrite and binding.get("number") and _same(workspace, effective, record, config, display):
        return {**result, "outcome": "same"}  # no GitHub call (PLAN-STORY-988 decision 6)
    item_start = model.timestamp()
    login, repository, project = client._rights(config)
    if write and (writer != config["writer"] or login != config["writer"]):
        raise PlanError("only the configured writer authenticated as the actual GitHub viewer can publish")
    if config.get("node_id") and config["node_id"] != project["id"]:
        raise PlanError("configured Project node identity changed")
    started = pacer.monotonic()
    if write:
        with workspace.hold():
            pacer.load(workspace.control().get("github_pace") or [])
        pacer.sent, pacer.limit = 0, None
        workspace.github_pacer = pacer  # the late busy text of `_hold` (PLAN-STORY-1019)
        workspace.github_item = identifier  # the item form names its own retry (PLAN-STORY-1023)
    milestone = kind == "Milestone"
    # Each target is found from its saved binding; a target with no binding is `needs-target` (decision 3).
    found = {}
    for other in effective:
        if other["fields"]["type"] in WORK | {"Milestone"}:
            bound = other["fields"].get("github") or {}
            found[other["id"]] = ({"id": bound.get("node_id"), "number": bound.get("number")}
                                  if bound.get("number") and bound.get("node_id") else None)
    fields = record["fields"]
    names = ([fields["parent"]] if fields.get("parent") else []) + list(fields.get("blocked_by") or []) \
        + ([fields["milestone"]] if fields.get("milestone") else [])
    targets = sorted({model.resolve(effective, name)["id"] for name in names} & {key for key, value in found.items() if value is None})
    if targets and not milestone:
        return {**result, "outcome": "needs-target", "targets": targets}
    number = binding.get("number")
    issue, labels, types = (None, [], {}) if milestone else client.item(config, number, project["id"])
    if milestone and number:
        issue = client.request(f"repos/{config['repo']}/milestones/{number}")
        issue = {**issue, "author": _author(issue)} if isinstance(issue, dict) else None
    if number and not issue:
        raise ItemError(identifier, f"{identifier}: bound GitHub identity is missing; refusing replacement")
    snapshot = {"login": login, "repo_id": repository["id"], "project_id": project["id"], "fields": _field_map(project),
                "labels": labels, "issue_types": types, "issues": [] if milestone or not issue else [issue],
                "milestones": [issue] if milestone and issue else []}
    if issue:
        _find(workspace, record, snapshot, config["writer"])  # the checks of the full read on the 1 issue (decision 3)
    found[identifier] = issue
    if not milestone:
        reason = _item_hierarchy(client, config, project, found, record, effective, issue)
        if reason:
            return {**result, "outcome": "needs-full", "reason": reason}
    criteria = _criteria(model.Records(effective))
    wanted = _wanted(workspace, model.Records(effective), record, found, snapshot, config, display, criteria)
    if not issue:
        if not write:
            return {**result, "outcome": "published", "written": ["create"]}
        issue = _item_create(client, workspace, config, snapshot, record, wanted, started)
        binding = {**binding, **_identity(issue)}
        record = _item_save(workspace, record, binding, create_done=True)
        if not milestone:
            issue = client.item(config, issue["number"], project["id"])[0]
            if not issue:
                raise ItemError(identifier, "a created identity cannot be read back; inspect before retry")
            snapshot["issues"] = [issue]
        else:
            snapshot["milestones"] = [issue]
        found[identifier] = issue
        wanted = _wanted(workspace, model.Records(effective), record, found, snapshot, config, display, criteria)
    board = _board_keys(workspace, record, issue, wanted, found, snapshot, config, overwrite)
    rows = _view(record, issue, wanted, found, snapshot, config)
    keys = [key for key, seen, want in rows if seen != want and key not in board]
    outcome = "board-change" if board else "published"
    if not write:
        return {**result, "number": issue.get("number"), "outcome": outcome, "written": keys, "board_changes": board}
    if milestone:
        patch = {key: value for key, value in wanted.items() if (issue.get(key) or None) != (value or None)}
        if patch:
            client.update(config, issue, patch, milestone=True)
        seen = client.request(f"repos/{config['repo']}/milestones/{issue['number']}")
        for key, value in wanted.items():
            if ((seen or {}).get(key) or None) != (value or None):
                raise ItemError(identifier, f"{identifier}: {_failure(record, key)}")
        new = {**binding, **_identity(issue)}
    else:
        _item_write(client, config, snapshot, issue, wanted, found, board)
        seen = client.item(config, issue["number"], project["id"])[0]
        if not seen:
            raise ItemError(identifier, f"{identifier}: issue is missing at verification")
        _find(workspace, record, {**snapshot, "issues": [seen]}, config["writer"]) if binding.get("project_item_id") else None
        for key, value, want in _view(record, seen, wanted, found, snapshot, config):
            if value != want and key not in board:
                raise ItemError(identifier, f"{identifier}: {_failure(record, key)}")
        # The item apply saves `pushed_hash` only when its report is empty (decision 8).
        new = {**binding, **_identity(seen), "project_item_id": (seen.get("card") or {}).get("id") or binding.get("project_item_id"),
               "plan_labels": wanted["managed_labels"], "plan_dates": [x for x in wanted["board"] if x != "Status"],
               "pushed_hash": binding.get("pushed_hash") if board else model.digest(wanted),
               "published": _published(workspace, record, seen, wanted, found, snapshot, config, board)}
        if new.get("pushed_hash") is None:
            new.pop("pushed_hash")
    if new != (record["fields"].get("github") or {}) or pacer.sent:
        _item_save(workspace, record, new, pace=pacer.times())
    if not board:  # the binding hold of an empty report writes the queue entry (decision 5)
        try:
            value, _refs = _plan_side(workspace, model.Records(effective), record, config, display, criteria)
            entry = (_queue_entry(workspace, record, seen, wanted, found, snapshot, config, value) if not milestone
                     else {"plan_hash": plan_hash(value), "number": issue.get("number"), "card": None, "keys": {}})
            queue.published(workspace, {identifier: entry}, item_start)
        except Exception:
            queue.stale(workspace)
    return {**result, "number": issue.get("number"), "outcome": outcome, "writes": pacer.sent, "written": keys,
            "board_changes": board}


def _same(workspace, effective, record, config, display):
    """True when the Plan side of the item has the `plan_hash` that an apply published, and the item has no mark."""
    entry, mark = queue.known(workspace, record["id"])
    if entry is None or mark is not None:
        return False
    try:
        value, _refs = _plan_side(workspace, model.Records(effective), record, config, display, _criteria(effective))
    except PlanError:
        return False
    return entry.get("plan_hash") == plan_hash(value)


def _item_hierarchy(client, config, project, found, record, records, issue):
    """The hierarchy checks of the item form (decision 3): give the `needs-full` reason, or None."""
    parent_id = model.resolve(records, record["fields"]["parent"])["id"] if record["fields"].get("parent") else None
    parent = found[parent_id] if parent_id else None
    if issue:
        if parent and issue.get("parent") != parent["id"]:
            return "parent-change"  # a parent change needs the depth of the subtree of the item
        if any(node["repo"] != config["repo"] for node in issue.get("chain") or []):
            return "foreign-graph"
        return None
    if not parent:
        return None
    above = client.item(config, parent["number"], project["id"])[0]
    if not above:
        raise ItemError(record["id"], f"{parent_id}: bound GitHub identity is missing; refusing replacement")
    if any(node["repo"] != config["repo"] for node in above.get("chain") or []):
        return "foreign-graph"
    if (above.get("children") or 0) >= 100:
        return "child-limit"
    if 1 + len(above.get("chain") or []) >= 8:
        return "depth"
    return None


def _item_write(client, config, snapshot, issue, wanted, found, board):
    """The writes of 1 issue, in the order of the record loop of `apply`: remove, then add. A board-change key gets no write."""
    parent = found[wanted["parent"]]["id"] if wanted["parent"] else None
    if issue.get("parent") and issue["parent"] != parent and "parent" not in board:
        client.relation("removeSubIssue", issue["parent"], issue["id"])
        issue["parent"] = None
    blockers = {found[x]["id"] for x in wanted["blockers"]}
    if "blockers" not in board:
        for blocker in sorted(set(issue.get("blocked_by") or []) - blockers):
            client.relation("removeBlockedBy", issue["id"], blocker)
    payload = copy.deepcopy(wanted["issue"])
    payload["milestone"] = found[wanted["milestone"]]["number"] if wanted["milestone"] else None
    patch = {key: value for key, value in payload.items()
             if key != "state_reason" and key not in board and _comparable(key, issue.get(key)) != _comparable(key, value)}
    if payload["state"] == "closed" and str(issue.get("stateReason", "")).lower() != payload["state_reason"]:
        patch["state"] = "closed"
    if "state" in patch:
        patch["state_reason"] = payload["state_reason"]
    if patch:
        client.update(config, issue, patch)
    if (config["type_mode"] == "issue_types" and "type" not in board
            and (issue.get("issueType") or {}).get("id") != snapshot["issue_types"][wanted["type"]]):
        client.issue_type(config, issue, wanted["type"])
    if parent and issue.get("parent") != parent and "parent" not in board:
        client.relation("addSubIssue", parent, issue["id"])
    if "blockers" not in board:
        for blocker in sorted(blockers - set(issue.get("blocked_by") or [])):
            client.relation("addBlockedBy", issue["id"], blocker)
    if "Project" in board:
        return
    card, new = issue.get("card"), False
    if not card:
        card, new = {"id": client.card(snapshot["project_id"], issue["id"])}, True
    _board(client, snapshot, card, wanted, new, board)


def _item_create(client, workspace, config, snapshot, record, wanted, started):
    """Create 1 issue or milestone with a mark in `github_item_creates` (decision 9): settle an earlier mark with the marker
    read first; after a reply with no result, read the marker; "create outcome is unknown" when neither gives the issue."""
    identifier, milestone = record["id"], record["fields"]["type"] == "Milestone"
    with _hold(workspace):
        mark = (workspace.control().get("github_item_creates") or {}).get(identifier)
    if identifier in ((_held_creates(workspace)) or {}):
        wait = started + SETTLE - client.pacer.monotonic()
        if wait > 0:
            client.pacer.sleep(wait)
        found = client.marker_issue(config, _marker(workspace, record), mark, milestone)
        if found:
            return found
    _mark_create(workspace, identifier, _pending_mark(client))  # capped at the machine clock (PLAN-STORY-698)
    with _hold(workspace):
        mark = (workspace.control().get("github_item_creates") or {}).get(identifier)
    try:
        return client.create(config, snapshot, record, wanted.get("description", wanted.get("body", "")) if milestone
                             else wanted["issue"]["body"], wanted["title"] if milestone else wanted["issue"]["title"])
    except GhFailure as failure:
        if failure.kind in RATE_KINDS:
            raise
        error = failure
    except PlanError as failure:
        error = failure
    found = client.marker_issue(config, _marker(workspace, record), mark, milestone)
    if found is None:
        raise PlanError(f"{identifier}: create outcome is unknown; no duplicate create will be retried") from error
    return found


def _held_creates(workspace):
    with _hold(workspace):
        return workspace.control().get("github_item_creates") or {}


def _mark_create(workspace, identifier, at):
    with _hold(workspace):
        control = workspace.control()
        if (control.get("github_publication") or {}).get("active"):
            raise PlanError("a full publication started during the item apply; run the item apply again")
        control.setdefault("github_item_creates", {})[identifier] = at
        workspace.save_control(control)


def _item_save(workspace, record, github, create_done=False, pace=None):
    """Save the binding of 1 item in 1 store hold. The hold reads the stored record again, so a Plan write in the gap stays."""
    event = {"operation": "github-binding", "actor": workspace.actor, "at": model.timestamp()}
    with _hold(workspace):
        stored_records = list(workspace.records())
        control = workspace.control()
        if (control.get("github_publication") or {}).get("active"):
            raise PlanError("a full publication started during the item apply; run the item apply again")
        stored = next((r for r in stored_records if r["id"] == record["id"]), None) or model.resolve(stored_records, record["id"])
        saved = stored
        if (stored["fields"].get("github") or {}) != github:
            saved = _save(workspace, stored_records, stored, github, event)
        creates = control.get("github_item_creates") or {}
        if (create_done and record["id"] in creates) or pace is not None:
            control = workspace.control()
            if create_done:
                control.get("github_item_creates", {}).pop(record["id"], None)
                if not control.get("github_item_creates"):
                    control.pop("github_item_creates", None)
            if pace is not None:
                control["github_pace"] = list(pace)
            workspace.save_control(control)
    view = copy.deepcopy(record)
    view["fields"]["github"] = copy.deepcopy(github)
    view["revision"] = saved.get("revision", 0)
    return view
