"""The Jira projection of the Plan roadmap (PLAN-FEATURE-99): a second tracker provider next to GitHub.

The publication goes one way, and the Plan value wins for each managed key. The module adds no new dependency: its
client uses the Python standard library. The mapping file says how each Plan kind shows in the Jira project. The
credential file holds the account email and the API token; no output, no error text, no log and no binding holds one of
them.
"""
from __future__ import annotations

import base64
import copy
import hashlib
import http.client
import json
import os
import re
import stat
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

from . import ItemError, PlanError, model
from .github import _criteria

BINDING = "jira"
RENDER = "1"            # a new value with each change of the wanted value of an item
PROPERTY = "plan"       # the issue property that holds the workspace ID and the record ID (contracts-16)
MAPPING_FILE = ".claude/plan-jira.json"
CREDENTIALS_ENV = "PLAN_JIRA_CREDENTIALS"
KINDS = ("milestone", "epic", "feature", "story", "task")
CHAIN = ("epic", "feature", "story", "task")  # the parent chain of the Plan work kinds, top first
FORMS = {"milestone": ("release", "issue_type", "label", "none"), "epic": ("issue_type", "label", "none"),
         "feature": ("issue_type", "label", "none"), "story": ("issue_type", "none"),
         "task": ("issue_type", "checklist", "none")}  # nothing is below a task, so a task is no label
MANAGED = ("summary", "description", "parent", "labels", "fixVersions", "status")
RELEASE_KEYS = ("name", "releaseDate")
CREATE_WAIT = 60        # seconds that a create with an unknown outcome waits for the search index (spec section 5)
PART_ITEMS = 10         # the default item limit of 1 part
MAX_PART_ITEMS = 100
OTHER_SITE = "the credential file is for another site; no request sent"
TIMEOUT = 30            # seconds for 1 Jira request
MAX_PAGES = 20
RETRY_DEFAULT = 60      # seconds, when a 429 answer has no usable Retry-After
RETRY_MAX = 3600
UNCERTAIN = {"network", "server"}  # the failure kinds of a create that give no clear answer
FINGERPRINT_CHANGED = "publication fingerprint changed; preview again before writing"
MAPPING_CHANGED = "the mapping file changed after the approval; preview and approve again"
# The holds of an issue that exists and has a managed key that cannot get the Plan value. They do not hold its children.
SOFT = ("status-unreachable", "read-back-differs")
SITE = re.compile(r"https://[A-Za-z0-9](?:[A-Za-z0-9.-]*[A-Za-z0-9])?(?::[0-9]{1,5})?")
PROJECT = re.compile(r"[A-Z][A-Z0-9_]{0,31}")
SECRET_KEY = re.compile(r"(?i)e-?mail|token|password|passwd|secret|credential|authorization|api[_-]?key")
COMMENT = re.compile(r"<!--.*?-->", re.S)
# The fields that the publisher or Jira fills at a create: they are not a missing value of the mapping.
FILLED = frozenset({"summary", "description", "issuetype", "project", "parent", "labels", "fixVersions", "reporter"})
_MISSING = object()
_clock = time.time      # a test replaces it


class JiraFailure(PlanError):
    """A Jira request that gave no result. `kind` is auth, forbidden, not-found, rate-limit, server, network, redirect
    or refused."""

    def __init__(self, kind, text, status=None, retry_after=None):
        super().__init__(text)
        self.kind, self.status, self.retry_after = kind, status, retry_after


# Credential ------------------------------------------------------------------------------------------------------

def credentials_path(option=None):
    """The path of the credential file: `--credentials PATH`, else PLAN_JIRA_CREDENTIALS."""
    path = option or os.environ.get(CREDENTIALS_ENV)
    if not path:
        raise PlanError(f"Jira needs a credential file; give --credentials PATH or set {CREDENTIALS_ENV}")
    return Path(path)


def _check_credential_stat(info, path):
    if not stat.S_ISREG(info.st_mode):
        raise PlanError(f"Jira credential file is not a regular file: {path}")
    if info.st_uid != os.getuid():
        raise PlanError(f"Jira credential file is not owned by the user: {path}")
    if info.st_mode & 0o777 != 0o600:
        raise PlanError(f"Jira credential file mode is {info.st_mode & 0o777:04o}, not 0600: {path}; run chmod 600 on the file")


def load_credentials(path):
    """The site, the email and the token of a 0600 regular file of the user. An error text names the path and never
    the content. The site is the only host that gets the credential (D-11765)."""
    path = Path(path)
    try:
        info = os.lstat(path)
    except FileNotFoundError:
        raise PlanError(f"Jira credential file not found: {path}") from None
    if stat.S_ISLNK(info.st_mode):
        raise PlanError(f"Jira credential file is a symbolic link: {path}")
    _check_credential_stat(info, path)
    try:
        # O_NONBLOCK: a FIFO that replaces the file after the lstat does not stop the command; the fstat refuses it.
        handle = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    except OSError as exc:
        raise PlanError(f"Jira credential file cannot be read: {path}: {exc.strerror}") from None
    with os.fdopen(handle, "r", encoding="utf-8", errors="replace") as source:
        _check_credential_stat(os.fstat(source.fileno()), path)
        text = source.read(65536)
    try:
        data = json.loads(text)
    except ValueError:
        data = None
    if (not isinstance(data, dict) or any(not isinstance(data.get(key), str) or not data[key].strip()
                                          for key in ("site", "email", "token"))):
        raise PlanError(f'Jira credential file must be a JSON object with "site", "email" and "token": {path}')
    if not SITE.fullmatch(data["site"].strip().rstrip("/")):
        raise PlanError(f'Jira credential file: "site" must be an https URL with a host and no path: {path}')
    return data["site"].strip().rstrip("/"), data["email"].strip(), data["token"].strip()


def credentials(option=None):
    """The check of the credential file with no network call: `ok` and the site of the file."""
    site, _email, _token = load_credentials(credentials_path(option))
    return {"ok": True, "site": site}


# Client ----------------------------------------------------------------------------------------------------------

def site_url(value):
    text = str(value or "").strip().rstrip("/")
    if not SITE.fullmatch(text):
        raise PlanError("Jira site must be an https address with no path, for example https://example.atlassian.net")
    return text


def project_key(value):
    text = str(value or "").strip()
    if not PROJECT.fullmatch(text):
        raise PlanError("Jira project must be a project key, for example DEMO")
    return text


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    """The client follows no redirect: urllib would send the Authorization header to the new address. With no new
    request, urllib gives the 3xx answer as an error, and the client reports it."""

    def redirect_request(self, *args, **kwargs):
        return None


def _open(method, url, headers, data, timeout):
    """The real transport: 1 HTTPS request. It gives the status, the headers and the body, also for an error status."""
    request = urllib.request.Request(url, data=data, headers=headers, method=method)
    try:
        with urllib.request.build_opener(_NoRedirect).open(request, timeout=timeout) as response:
            return response.status, dict(response.headers.items()), response.read()
    except urllib.error.HTTPError as answer:
        return answer.code, dict(answer.headers.items()) if answer.headers else {}, answer.read()


def _detail(raw):
    """The error lines of a Jira answer, as 1 short line."""
    try:
        data = json.loads(raw)
    except (ValueError, TypeError):
        return ""
    if not isinstance(data, dict):
        return ""
    lines = [str(x) for x in data.get("errorMessages") or []]
    errors = data.get("errors")
    if isinstance(errors, dict):
        lines += [f"{key}: {value}" for key, value in errors.items()]
    return " ".join("; ".join(lines).split())[:500]


class Client:
    """The Jira Cloud REST API v3 of 1 site with basic authentication. `opener(method, url, headers, data, timeout)`
    gives `(status, headers, body)`; a test passes a fake. Each text that leaves the client has no email and no token."""

    def __init__(self, site, email, token, opener=None, timeout=TIMEOUT):
        self.site = site_url(site)
        pair = base64.b64encode(f"{email}:{token}".encode()).decode()
        self._secrets = sorted({email, token, pair}, key=len, reverse=True)
        self._headers = {"Authorization": "Basic " + pair, "Accept": "application/json"}
        self.opener, self.timeout = opener, timeout

    def __repr__(self):
        return f"Client({self.site!r})"

    def mask(self, text):
        for secret in self._secrets:
            if secret:
                text = text.replace(secret, "<credential>")
        return text

    def request(self, method, path, body=None, query=None, what="do the request"):
        url = self.site + path + ("?" + urllib.parse.urlencode(query) if query else "")
        headers = dict(self._headers)
        data = None
        if body is not None:
            data = json.dumps(body, ensure_ascii=False).encode()
            headers["Content-Type"] = "application/json"
        try:
            status, heads, raw = (self.opener or _open)(method, url, headers, data, self.timeout)
        except (OSError, http.client.HTTPException) as exc:
            raise JiraFailure("network", self.mask(f"Jira gave no answer to {what} ({type(exc).__name__}); "
                                                   "check the site address and the network")) from None
        if 200 <= status < 300:
            if not raw:
                return None
            try:
                return json.loads(raw)
            except ValueError:
                raise JiraFailure("server", f"Jira gave an answer that is not JSON to {what} (HTTP {status})",
                                  status) from None
        detail = self.mask(_detail(raw))
        tail = f": {detail}" if detail else ""
        if 300 <= status < 400:
            raise JiraFailure("redirect", f"Jira answered with a redirect (HTTP {status}); the client follows no redirect; "
                                          "correct the site address", status)
        if status == 401:
            raise JiraFailure("auth", "Jira refused the credential (HTTP 401); correct the email and the API token in "
                                      "the credential file", status)
        if status == 403:
            raise JiraFailure("forbidden", f"Jira does not permit this account to {what} (HTTP 403); give the account "
                                           f"the permission in the Jira project{tail}", status)
        if status == 404:
            raise JiraFailure("not-found", f"Jira cannot {what}: not found (HTTP 404); check the site address and the "
                                           "project key, and that the account can read the project", status)
        if status == 429:
            wait = _retry_after(heads)
            raise JiraFailure("rate-limit", f"Jira rate limit (HTTP 429); try again after {wait} seconds", status, wait)
        if status >= 500:
            raise JiraFailure("server", f"Jira server error (HTTP {status}); Jira did not confirm that it could {what}",
                              status)
        raise JiraFailure("refused", f"Jira refused to {what} (HTTP {status}){tail}", status)

    def get(self, path, query=None, what="read"):
        return self.request("GET", path, query=query, what=what)

    def post(self, path, body, what="write"):
        return self.request("POST", path, body=body, what=what)

    def put(self, path, body, what="write"):
        return self.request("PUT", path, body=body, what=what)


def _retry_after(headers):
    value = next((str(v).strip() for k, v in (headers or {}).items() if str(k).lower() == "retry-after"), "")
    if value.isascii() and value.isdigit() and len(value) <= 6:
        return max(1, min(int(value), RETRY_MAX))
    return RETRY_DEFAULT


def connect(site, credentials=None, opener=None):
    """A client for the site with the credential file of `--credentials` or PLAN_JIRA_CREDENTIALS. The site must be the
    site of the credential file: a `--site` or a mapping site of another host gets no request."""
    allowed, email, token = load_credentials(credentials_path(credentials))
    if site_url(site) != allowed:
        raise PlanError(OTHER_SITE)
    return Client(allowed, email, token, opener)


def _segment(value):
    return urllib.parse.quote(str(value), safe="")


# Mapping ---------------------------------------------------------------------------------------------------------

class Mapping:
    """The checked content of the mapping file."""

    def __init__(self, data, digest, path=None):
        self.site, self.project = data["site"], data["project"]
        self.kinds, self.statuses, self.field_values = data["kinds"], data["statuses"], data["field_values"]
        self.hash, self.path = digest, path

    def form(self, kind):
        return self.kinds[kind]["as"]

    def issue(self, kind):
        return self.form(kind) == "issue_type"


def mapping_path(workspace, option=None):
    """`--mapping PATH`, else `.claude/plan-jira.json` in the source root."""
    return Path(option) if option else Path(workspace.source_root) / MAPPING_FILE


def _secret_keys(value, found):
    if isinstance(value, dict):
        for key, item in value.items():
            if SECRET_KEY.search(str(key)):
                found.append(str(key))
            _secret_keys(item, found)
    elif isinstance(value, list):
        for item in value:
            _secret_keys(item, found)
    return found


def parse_mapping(data, digest="", path=None):
    """Check the shape of a mapping and give it with each default. The text of an error names what to correct."""
    name = f"Jira mapping {path}" if path else "Jira mapping"
    if not isinstance(data, dict):
        raise PlanError(f"{name}: the file must hold 1 JSON object")
    secrets = _secret_keys(data, [])
    if secrets:
        raise PlanError(f"{name}: the mapping file is shared in git and must hold no credential; remove the key "
                        f"{secrets[0]} and put the email and the token in the credential file")
    if data.get("version") != 1:
        raise PlanError(f"{name}: version must be 1")
    try:
        site, project = site_url(data.get("site")), project_key(data.get("project"))
    except PlanError as exc:
        raise PlanError(f"{name}: {exc}") from None
    kinds = data.get("kinds")
    if not isinstance(kinds, dict):
        raise PlanError(f"{name}: kinds must be an object with milestone, epic, feature, story and task")
    checked = {}
    for kind in KINDS:
        entry = kinds.get(kind)
        if not isinstance(entry, dict) or entry.get("as") not in FORMS[kind]:
            raise PlanError(f"{name}: kinds.{kind}.as must be one of: {', '.join(FORMS[kind])}")
        checked[kind] = {"as": entry["as"]}
        if entry["as"] == "issue_type":
            if not isinstance(entry.get("name"), str) or not entry["name"].strip():
                raise PlanError(f"{name}: kinds.{kind}.name must be the name of a Jira issue type")
            checked[kind]["name"] = entry["name"].strip()
    unknown = sorted(set(kinds) - set(KINDS))
    if unknown:
        raise PlanError(f"{name}: kinds has an unknown kind: {', '.join(unknown)}")
    statuses = data.get("statuses")
    if not isinstance(statuses, dict):
        raise PlanError(f"{name}: statuses must be an object with 1 Jira status name for each Plan state")
    for state in model.STATES:
        if not isinstance(statuses.get(state), str) or not statuses[state].strip():
            raise PlanError(f"{name}: statuses.{state} must be the name of a Jira status")
    values = data.get("field_values", {})
    if not isinstance(values, dict) or any(not isinstance(item, dict) for item in values.values()):
        raise PlanError(f"{name}: field_values must be an object with 1 object of field values for each issue type")
    return Mapping({"site": site, "project": project, "kinds": checked,
                    "statuses": {state: statuses[state].strip() for state in model.STATES},
                    "field_values": copy.deepcopy(values)}, digest, path)


def load_mapping(path, approved=None):
    """Read and check the mapping file. `approved` is the sha256 of the file bytes at the approval (`--mapping-hash`):
    a file with other bytes stops the command here, before each request and each write."""
    path = Path(path)
    try:
        raw = path.read_bytes()
    except FileNotFoundError:
        raise PlanError(f"Jira mapping file not found: {path}; run jira discover, then write the mapping file") from None
    digest = hashlib.sha256(raw).hexdigest()
    if approved is not None and approved != digest:
        raise PlanError(MAPPING_CHANGED)
    try:
        data = json.loads(raw.decode("utf-8"))
    except ValueError:
        raise PlanError(f"Jira mapping {path}: the file is not valid JSON") from None
    return parse_mapping(data, digest, path)


# Discovery -------------------------------------------------------------------------------------------------------

def _project(client, key):
    return client.get(f"/rest/api/3/project/{_segment(key)}", what=f"read the project {key}")


def _issue_types(client, project):
    found = client.get("/rest/api/3/issuetype/project", {"projectId": project["id"]},
                       what=f"read the issue types of the project {project['key']}")
    types = []
    for entry in found or []:
        level = entry.get("hierarchyLevel")
        level = level if type(level) is int else (-1 if entry.get("subtask") else 0)
        types.append({"name": entry["name"], "id": str(entry["id"]), "level": level, "subtask": bool(entry.get("subtask"))})
    return types


def _create_fields(client, key, type_id):
    fields, start = [], 0
    for _page in range(MAX_PAGES):
        page = client.get(f"/rest/api/3/issue/createmeta/{_segment(key)}/issuetypes/{_segment(type_id)}",
                          {"startAt": start, "maxResults": 50}, what=f"read the create fields of the project {key}") or {}
        got = page.get("fields") or page.get("values") or []
        fields += got
        start += len(got)
        if not got or start >= (page.get("total") or 0):
            break
    return fields


def discover(client, project):
    """Read the project: its types with levels, the required fields, the statuses and the releases. It changes nothing."""
    key = project_key(project)
    found = _project(client, key)
    types = _issue_types(client, found)
    releases = False
    for entry in types:
        fields = _create_fields(client, key, entry["id"])
        entry["required"] = [{"id": field.get("fieldId") or field.get("key"), "name": field.get("name")}
                             for field in fields
                             if field.get("required") and not field.get("hasDefaultValue")
                             and (field.get("fieldId") or field.get("key")) not in FILLED]
        if entry["level"] >= 0 and any((field.get("fieldId") or field.get("key")) == "fixVersions" for field in fields):
            releases = True
    statuses = {}
    for group in client.get(f"/rest/api/3/project/{_segment(key)}/statuses",
                            what=f"read the statuses of the project {key}") or []:
        for status in group.get("statuses") or []:
            statuses.setdefault(status["name"], (status.get("statusCategory") or {}).get("key"))
    result = {"project": {"key": found.get("key", key), "id": str(found["id"]), "style": found.get("style")},
              "issue_types": types, "statuses": [{"name": name, "category": category} for name, category in statuses.items()],
              "releases": releases}
    result["proposal"] = propose(result, client.site)
    result["milestone_options"] = milestone_options(result)
    return result


def propose(discovery, site):
    """A full mapping for the project, with a reason for each kind (spec section 3, the rules of the prototype)."""
    types = discovery["issue_types"]
    kinds = {}

    def at(level):
        return [entry for entry in types if entry["level"] == level]

    def named(entries, *words):
        return next((entry for entry in entries if any(word in entry["name"].lower() for word in words)), None)

    base = at(0)
    story = named(base, "story", "requirement")
    if story:
        kinds["story"] = {"as": "issue_type", "name": story["name"],
                          "reason": f'The type "{story["name"]}" is at level 0, and its name says story or requirement.'}
    elif (story := next((entry for entry in base if entry["name"] == "Task"), None)):
        kinds["story"] = {"as": "issue_type", "name": "Task",
                          "reason": 'The project has no story type. "Task" is the work type at level 0.'}
    elif base:
        story = base[0]
        kinds["story"] = {"as": "issue_type", "name": story["name"],
                          "reason": f'The project has no story type and no "Task" type. "{story["name"]}" is the first type at level 0.'}
    else:
        kinds["story"] = {"as": "none", "reason": "The project has no type at level 0."}
    feature = None
    if story:
        above = at(story["level"] + 1)
        feature = named(above, "feature") or (above[0] if above else None)
    if feature:
        kinds["feature"] = {"as": "issue_type", "name": feature["name"],
                            "reason": f'The type "{feature["name"]}" is 1 level above "{story["name"]}".'}
    else:
        kinds["feature"] = {"as": "label", "reason": "The project has no type 1 level above the story type. A label keeps the group."}
    epic = at(feature["level"] + 1)[0] if feature and at(feature["level"] + 1) else None
    if epic:
        kinds["epic"] = {"as": "issue_type", "name": epic["name"],
                         "reason": f'The type "{epic["name"]}" is 1 level above "{feature["name"]}".'}
    else:
        kinds["epic"] = {"as": "label", "reason": "The project has no type 1 level above the feature type. A label keeps the group."}
    sub = at(-1)
    if sub and story:
        kinds["task"] = {"as": "issue_type", "name": sub[0]["name"],
                         "reason": f'The type "{sub[0]["name"]}" is the first type at level -1.'}
    else:
        kinds["task"] = {"as": "checklist", "reason": "The project has no type at level -1. The tasks are a list in the story text."}
    # The milestone: a proposal and not a rule. The person selects the target in the setup (`milestone_options`).
    top = epic or feature or story
    over = at(top["level"] + 1) if top else []
    if over:
        kinds["milestone"] = {"as": "issue_type", "name": over[0]["name"],
                              "reason": f'The type "{over[0]["name"]}" is 1 level above "{top["name"]}", the top issue type '
                                        "of this proposal. A release, a label or no projection are valid too."}
    elif discovery["releases"]:
        kinds["milestone"] = {"as": "release", "reason": "Releases are on in the project, and no type is 1 level above the "
                                                         "top issue type of this proposal. A label or no projection are valid too."}
    else:
        kinds["milestone"] = {"as": "label", "reason": "Releases are off in the project, and no type is 1 level above the "
                                                       "top issue type of this proposal. A label keeps the group. No projection is valid too."}
    by_category = {}
    for status in discovery["statuses"]:
        by_category.setdefault(status["category"], []).append(status["name"])

    def first(category):
        return (by_category.get(category) or [None])[0]

    done = by_category.get("done") or []
    cancelled = next((name for name in done if "won't" in name.lower() or "cancel" in name.lower()), first("done"))
    statuses = {"backlog": first("new"), "ready": first("new"), "claimed": first("indeterminate"),
                "in_progress": first("indeterminate"), "in_review": first("indeterminate"),
                "blocked": first("indeterminate"), "done": first("done"), "released": first("done"), "cancelled": cancelled}
    return {"version": 1, "site": site, "project": discovery["project"]["key"],
            "kinds": {kind: kinds[kind] for kind in KINDS}, "field_values": {}, "statuses": statuses}


def milestone_options(discovery):
    """Each target that a Milestone can have in this project, with a reason. Plan does not prescribe the target: the
    person selects 1 in the setup, and `check` tests the selection."""
    options = [{"as": "issue_type", "name": entry["name"], "level": entry["level"],
                "reason": f'The type "{entry["name"]}" is at level {entry["level"]}. It fits when the top kind below the '
                          f'milestone that is an issue type has a type at level {entry["level"] - 1}.'}
               for entry in discovery["issue_types"] if entry["level"] >= 1]
    if discovery["releases"]:
        options.append({"as": "release", "reason": "Releases are on in the project. Each issue of the milestone gets the "
                                                   "release as fix version."})
    options.append({"as": "label", "reason": "Each issue of the milestone gets the label of the milestone."})
    options.append({"as": "none", "reason": "The milestone is not projected."})
    return options


def _top_kind(mapping):
    """The top kind of the Plan chain that is an issue type, or None: its issues are the children of a Milestone issue."""
    return next((kind for kind in CHAIN if mapping.issue(kind)), None)


def _ancestor_kind(mapping, kind):
    """The nearest kind above `kind` that is an issue type, or None: a kind above it in the Plan chain, or the milestone
    for the top issue kind of the chain when the milestone is an issue type."""
    if kind not in CHAIN:
        return None
    for above in reversed(CHAIN[:CHAIN.index(kind)]):
        if mapping.issue(above):
            return above
    return "milestone" if mapping.issue("milestone") and mapping.issue(kind) else None


def check(mapping, client):
    """Compare the mapping with a new discovery. `ok` is true with no `stop` row. This build has no `warn` row."""
    discovery = discover(client, mapping.project)
    types = {entry["name"]: entry for entry in discovery["issue_types"]}
    names = {status["name"] for status in discovery["statuses"]}
    rows = []

    def row(level, kind, text):
        rows.append({"level": level, "kind": kind, "text": text})

    for kind in KINDS:
        form, title = mapping.form(kind), kind.capitalize()
        if form == "release" and not discovery["releases"]:
            row("stop", kind, f"{title}: releases are off in the project {mapping.project}; set the milestone to label or none")
        if form != "issue_type":
            continue
        name = mapping.kinds[kind]["name"]
        found = types.get(name)
        if found is None:
            row("stop", kind, f'{title}: the project {mapping.project} has no issue type "{name}"; use a type of the discovery')
            continue
        values = mapping.field_values.get(name) or {}
        for field in found["required"]:
            if values.get(field["id"]) is None:
                row("stop", kind, f'{title}: the issue type "{name}" requires the field "{field["name"]}" ({field["id"]}); '
                                  f'give it a value in field_values')
        above = _ancestor_kind(mapping, kind)
        parent = types.get(mapping.kinds[above]["name"]) if above else None
        if parent is not None and parent["level"] != found["level"] + 1 and above == "milestone":
            # The level rule of each kind, for a Milestone issue: its type is exactly 1 level above the type below it.
            row("stop", "milestone", f'{name} cannot be below {parent["name"]} in this project; give milestone another '
                                     f'target or do not project it')
        elif parent is not None and parent["level"] != found["level"] + 1:
            row("stop", kind, f'{name} cannot be below {parent["name"]} in this project; give {kind} another target or do '
                              f'not project it')
        elif above is None and found["level"] < 0:
            row("stop", kind, f'{title}: the type "{name}" is at level -1 and needs a parent issue, but no kind above it is an issue type')
    for state in model.STATES:
        if mapping.statuses[state] not in names:
            row("stop", "status", f'Status: the project {mapping.project} has no status "{mapping.statuses[state]}" '
                                  f'for the Plan state {state}')
    return {"ok": not any(entry["level"] == "stop" for entry in rows), "problems": rows, "site": mapping.site,
            "project": mapping.project, "mapping_hash": mapping.hash}


# The text of an item: Markdown to Atlassian Document Format ---------------------------------------------------------

def _text(value):
    return [{"type": "text", "text": value}] if value else []


def _paragraph(value):
    return {"type": "paragraph", "content": _text(value)}


def _list(kind, items):
    return {"type": kind, "content": [{"type": "listItem", "content": [_paragraph(item)]} for item in items]}


_HEADING = re.compile(r"(#{1,6})\s+(.*?)\s*#*\s*\Z")
_BULLET = re.compile(r"\s{0,3}[-*+]\s+(.*)\Z")
_ORDERED = re.compile(r"\s{0,3}[0-9]{1,9}[.)]\s+(.*)\Z")
_FENCE = re.compile(r"\s{0,3}(`{3,}|~{3,})\s*([A-Za-z0-9_+.-]*)\s*\Z")


def _blocks(markdown):
    """Paragraphs, headings, lists and code blocks of a Markdown text. Inline marks stay as plain text."""
    blocks, paragraph, items, kind = [], [], [], None

    def flush():
        nonlocal paragraph, items, kind
        if paragraph:
            blocks.append(_paragraph(" ".join(paragraph)))
        if items:
            blocks.append(_list(kind, items))
        paragraph, items, kind = [], [], None

    lines = COMMENT.sub("", markdown or "").splitlines()
    index = 0
    while index < len(lines):
        line = lines[index].rstrip()
        index += 1
        fence = _FENCE.match(line)
        if fence:
            flush()
            code = []
            while index < len(lines) and not lines[index].strip().startswith(fence[1][:3]):
                code.append(lines[index].rstrip("\n"))
                index += 1
            index += 1
            block = {"type": "codeBlock", "content": _text("\n".join(code))}
            if fence[2]:
                block["attrs"] = {"language": fence[2]}
            blocks.append(block)
            continue
        if not line.strip():
            flush()
            continue
        heading = _HEADING.match(line)
        if heading:
            flush()
            blocks.append({"type": "heading", "attrs": {"level": len(heading[1])}, "content": _text(heading[2])})
            continue
        entry = _BULLET.match(line) or _ORDERED.match(line)
        if entry:
            wanted = "bulletList" if _BULLET.match(line) else "orderedList"
            if paragraph or (items and kind != wanted):
                flush()
            kind = wanted
            items.append(entry[1].strip())
            continue
        if items and line.startswith(" "):
            items[-1] = (items[-1] + " " + line.strip()).strip()
            continue
        if items:
            flush()
        paragraph.append(line.strip())
    flush()
    return blocks


def document(markdown, criteria, tasks, identifier):
    """The description of an issue: the Plan text, the acceptance criteria, the task list, and the line `Plan item: <ID>`."""
    content = _blocks(markdown)
    if criteria:
        content.append({"type": "heading", "attrs": {"level": 2}, "content": _text("Acceptance criteria")})
        content.append(_list("bulletList", criteria))
    if tasks:
        content.append({"type": "heading", "attrs": {"level": 2}, "content": _text("Tasks")})
        content.append(_list("bulletList", tasks))
    content.append(_paragraph(f"Plan item: {identifier}"))
    return {"type": "doc", "version": 1, "content": content}


def plain(value):
    """The plain text of a document: 1 line for each text line, no empty line. Jira can change the form of a document, so
    each compare uses this text."""
    lines = []

    def inline(node):
        if not isinstance(node, dict):
            return ""
        if node.get("type") == "text":
            return str(node.get("text", ""))
        if node.get("type") == "hardBreak":
            return "\n"
        return "".join(inline(child) for child in node.get("content") or [])

    def walk(node):
        if not isinstance(node, dict):
            return
        children = node.get("content") or []
        if node.get("type") in {"paragraph", "heading", "codeBlock"} or any(
                isinstance(child, dict) and child.get("type") in {"text", "hardBreak"} for child in children):
            lines.extend(inline(node).split("\n"))
            return
        for child in children:
            walk(child)

    if isinstance(value, str):
        lines = value.split("\n")
    else:
        walk(value)
    return "\n".join(" ".join(line.split()) for line in lines if line.strip())


def _slug(text, fallback):
    slug = re.sub(r"[^a-z0-9]+", "-", str(text).lower()).strip("-")[:200].strip("-")
    return slug or re.sub(r"[^a-z0-9]+", "-", fallback.lower()).strip("-")


# The projection: the Plan side of each record ------------------------------------------------------------------------

def _kind(record):
    return record["fields"]["type"].lower()


def _bound(record):
    """The Jira binding of a record. A value with only `pending_create` is not a binding."""
    value = record["fields"].get(BINDING)
    return value if isinstance(value, dict) else {}


class Projection:
    """The wanted Jira value of each record, from the Plan records and the mapping only. It reads no binding."""

    def __init__(self, workspace, mapping, records):
        self.workspace, self.mapping = workspace, mapping
        self.records = records if isinstance(records, model.Records) else model.Records(records)
        # Protected work is not published: no title of a protected record is a criterion, a checklist line or a label.
        hidden = {record["id"] for record in self.records if record["fields"].get("protected")}
        self.criteria = {item: [entry for entry in entries if entry[0] not in hidden]
                         for item, entries in _criteria(self.records).items()}
        self.tasks = {}
        for record in self.records:
            if record["id"] in hidden:
                continue
            if record["fields"]["type"] == "Task" and record["fields"].get("parent"):
                parent = self._resolve(record["fields"]["parent"])
                if parent is not None:
                    self.tasks.setdefault(parent["id"], []).append(record)

    def _resolve(self, name):
        try:
            return model.resolve(self.records, name)
        except PlanError:
            return None

    def chain(self, record):
        """The records above a record, nearest first."""
        found, seen, current = [], {record["id"]}, record
        while current["fields"].get("parent"):
            current = self._resolve(current["fields"]["parent"])
            if current is None or current["id"] in seen:
                break
            seen.add(current["id"])
            found.append(current)
        return found

    def ancestor(self, record):
        """The nearest record above a record that is a Jira issue, or None. For an issue of the top issue kind of the
        chain, it is the milestone of the record when the milestone is an issue type."""
        above = next((above for above in self.chain(record)
                      if _kind(above) in CHAIN and self.mapping.issue(_kind(above))), None)
        if above is None and self.mapping.issue("milestone") and _kind(record) == _top_kind(self.mapping):
            return self.milestone(record)
        return above

    def depth(self, record):
        """The number of issues above a record: a parent is published before its children."""
        count, above = 0, self.ancestor(record)
        while above is not None and count < len(KINDS):
            count, above = count + 1, self.ancestor(above)
        return count

    def milestone(self, record):
        for holder in [record, *self.chain(record)]:
            if holder["fields"].get("milestone"):
                return self._resolve(holder["fields"]["milestone"])
        return None

    def skip(self, record):
        """The reason why a record gives no Jira item, or None."""
        kind = _kind(record)
        form = self.mapping.form(kind)
        if form == "none":
            return "the mapping does not project this kind"
        if form == "label":
            return "the kind is a label on the issues below it"
        if form == "checklist":
            return "the task is a line in the text of its story"
        if record["fields"].get("protected"):
            return "protected work is not published"
        return None

    def wanted(self, record):
        fields, identifier = record["fields"], record["id"]
        if fields["type"] == "Milestone" and not self.mapping.issue("milestone"):
            return {"kind": "release", "name": fields["title"], "releaseDate": fields.get("target_date") or None}
        labels = []
        for above in self.chain(record):
            if (_kind(above) in CHAIN and self.mapping.form(_kind(above)) == "label"
                    and not above["fields"].get("protected")):
                labels.append(f"{_kind(above)}:{_slug(above['fields']['title'], above['id'])}")
        milestone = self.milestone(record)
        versions = []
        if milestone is not None and milestone["fields"].get("protected") and self.mapping.form("milestone") == "label":
            milestone = None  # no label of a protected milestone; as a release it is a target that has no binding
        if milestone is not None and self.mapping.form("milestone") == "label":
            labels.append(f"milestone:{_slug(milestone['fields']['title'], milestone['id'])}")
        elif milestone is not None and self.mapping.form("milestone") == "release":
            versions = [milestone["fields"]["title"]]
        text = (record.get("body") or "").strip()
        description = (fields.get("description") or "").strip()
        source = "\n\n".join(part for part in ([description] if description and description != text else []) + [text] if part)
        tasks = []
        if fields["type"] == "Story" and self.mapping.form("task") == "checklist":
            for task in sorted(self.tasks.get(identifier, []), key=lambda item: item["id"]):
                mark = "x" if (model.effective_state(task, self.records) or "backlog") in model.CLOSED else " "
                tasks.append(f"[{mark}] {task['fields']['title']}")
        criteria = [title for _identifier, title in sorted(self.criteria.get(identifier, []))]
        adf = document(source, criteria, tasks, identifier)
        above = self.ancestor(record)
        # A Milestone has no work state in Plan, so the status of a Milestone issue is not a managed value: `status` is
        # None, Plan makes no transition for it, and a status that a person sets in Jira is no board change.
        state = None if fields["type"] == "Milestone" else model.effective_state(record, self.records) or "backlog"
        name = self.mapping.kinds[_kind(record)]["name"]
        return {"kind": "issue", "type": name, "summary": fields["title"], "adf": adf, "description": plain(adf),
                "parent": above["id"] if above else None, "labels": sorted(set(labels)), "fixVersions": versions,
                "milestone": milestone["id"] if milestone is not None and versions else None,
                "status": self.mapping.statuses[state] if state else None, "state": state,
                "field_values": copy.deepcopy(self.mapping.field_values.get(name) or {})}


def _selected(records):
    """The records that the Jira provider can project: each work item and each milestone."""
    return [record for record in records if record["fields"]["type"] in (*model.WORK_TYPES, "Milestone")]


def _save(workspace, records, record, binding):
    """Write `fields.jira` of 1 record: no other field changes. The caller holds the store lock.

    The event has the form of a Plan operation (`action` and `result` with the ID and the new revision). The recovery of a
    GitHub binding intent takes only such events after the intent, so a Jira write in that gap does not stop it."""
    candidate = copy.deepcopy(record)
    candidate["fields"][BINDING] = copy.deepcopy(binding)
    event = {"operation": "jira-binding", "action": "jira-binding", "actor": workspace.actor, "at": model.timestamp(),
             "result": {"id": record["id"], "revision": record.get("revision", 0) + 1}}
    return workspace.commit(candidate, records, event)


def _side(wanted):
    """The part of a wanted value that the fingerprint holds: no derived document."""
    return {key: value for key, value in wanted.items() if key != "adf"}


def _ours(mapping, binding):
    return binding.get("site") == mapping.site and binding.get("project") == mapping.project


def _comparable(view, record, wanted):
    """The value of each managed key as the binding keeps it. The parent is the Jira key of the nearest issue ancestor."""
    above = view.ancestor(record)
    parent = _bound(above).get("key") if above is not None and _ours(view.mapping, _bound(above)) else None
    return {"summary": wanted["summary"], "description": wanted["description"], "parent": parent,
            "labels": wanted["labels"], "fixVersions": sorted(wanted["fixVersions"]), "status": wanted["status"]}


def _item_hash(mapping, wanted):
    """The hash of the mapping file and of the Plan side of 1 item: a hold mark is valid while it stays the same."""
    return model.digest([mapping.hash, model.digest(_side(wanted))])


def _migration(mapping, binding, wanted):
    """True when the reference is for another site, project or issue type than the mapping file (spec section 2)."""
    if not (binding.get("key") or binding.get("version_id")):
        return False
    return not _ours(mapping, binding) or (wanted["kind"] == "issue" and binding.get("type") not in (None, wanted["type"]))


def _action(view, record, wanted):
    """The action of the next apply for 1 item, from the binding only: no Jira read. It gives the action, the keys of
    an update, and the reason of a hold. `held`: the item is not work for an apply until Plan or the mapping changes."""
    binding = _bound(record)
    published = binding.get("published") if isinstance(binding.get("published"), dict) else {}
    if _migration(view.mapping, binding, wanted):
        return "held", [], "needs-migration"
    mark = binding.get("held")
    if isinstance(mark, dict) and mark.get("hash") == _item_hash(view.mapping, wanted):
        return "held", [], str(mark.get("reason"))
    if wanted["kind"] == "release":
        if not binding.get("version_id"):
            return "create", [], None
        keys = [key for key in RELEASE_KEYS if published.get(key, _MISSING) != wanted[key]]
    else:
        if not binding.get("key"):
            return "create", [], None
        value = _comparable(view, record, wanted)
        keys = [key for key in MANAGED if published.get(key, _MISSING) != value[key]]
    return ("update" if keys else "unchanged"), keys, None


def _plan(workspace, mapping, records):
    view = Projection(workspace, mapping, records)
    items, skipped = [], []
    for record in sorted(_selected(view.records), key=lambda item: item["id"]):
        reason = view.skip(record)
        if reason:
            skipped.append({"id": record["id"], "reason": reason})
        else:
            items.append((record, view.wanted(record)))
    # Releases first, then parents before children.
    items.sort(key=lambda pair: (pair[1]["kind"] != "release", view.depth(pair[0]), pair[0]["id"]))
    fingerprint = model.digest({"render": RENDER, "workspace": workspace.id, "mapping": mapping.hash,
                                "items": {record["id"]: model.digest(_side(wanted)) for record, wanted in items},
                                "skipped": skipped})
    return view, items, skipped, fingerprint


def _records(workspace):
    return model.Records(workspace.records())


def _read_records(workspace):
    return workspace.read(lambda: _records(workspace))


def _classified(view, items):
    """The action of each item, with the rule that a due item is held with `needs-target` when its parent issue or its
    release is held, or has no binding and is not a create of the same plan (for example protected work): the target
    must be correct first. The preview and the apply use the same rule, so a held item is no work. A hold of `SOFT`
    does not hold the children, because the issue is there."""
    rows, holds, creates = [], set(), set()
    for record, wanted in items:
        action, keys, reason = _action(view, record, wanted)
        if action in {"create", "update"} and wanted["kind"] == "issue":
            above = view.ancestor(record)
            if ((above is not None and above["id"] in holds) or wanted["milestone"] in holds
                    or any(target not in creates for target in _targets(view, record, wanted))):
                action, keys, reason = "held", [], "needs-target"
        if action == "held" and reason not in SOFT:
            holds.add(record["id"])
        if action == "create":
            creates.add(record["id"])
        rows.append((record, wanted, action, keys, reason))
    return rows


def preview(workspace, mapping, records=None):
    """Compare each projected record with the value that was published last. It reads no Jira issue and writes nothing.
    A held item is in `held` and in no count: it is no work for an apply."""
    view, items, skipped, fingerprint = _plan(workspace, mapping, records if records is not None else _read_records(workspace))
    rows, held, counts = [], [], {"create": 0, "update": 0, "unchanged": 0}
    for record, wanted, action, keys, reason in _classified(view, items):
        if action == "held":
            held.append({"id": record["id"], "reason": reason})
            continue
        counts[action] += 1
        rows.append({"id": record["id"], "action": action, "kind": wanted["kind"], "issue_type": wanted.get("type"),
                     "parent": wanted.get("parent"), "status": wanted.get("status"), "keys": keys})
    return {"site": mapping.site, "project": mapping.project, "mapping_hash": mapping.hash, "fingerprint": fingerprint,
            "creates": counts["create"], "updates": counts["update"], "unchanged": counts["unchanged"],
            "skipped": skipped, "held": held, "items": rows}


def _targets(view, record, wanted):
    """The IDs of the records that must have a binding first: the nearest issue ancestor, then the milestone that is a
    release (also a milestone that the item takes from an ancestor). A protected milestone is always in the list: its
    release is not published, and its name must not go to Jira as a fix version."""
    found = []
    if wanted["kind"] != "issue":
        return found
    above = view.ancestor(record)
    if above is not None and not (_bound(above).get("key") and _ours(view.mapping, _bound(above))):
        found.append(above["id"])
    if wanted["milestone"]:
        milestone = model.resolve(view.records, wanted["milestone"])
        if (milestone["fields"].get("protected")
                or not (_bound(milestone).get("version_id") and _ours(view.mapping, _bound(milestone)))):
            found.append(milestone["id"])
    return found


def _target(view, record, wanted):
    """The first record of `_targets`, or None when the item needs no other item."""
    return next(iter(_targets(view, record, wanted)), None)


def _target_text(identifier, target, records, mapping):
    release = model.resolve(records, target)["fields"]["type"] == "Milestone" and not mapping.issue("milestone")
    kind = "Jira release" if release else "Jira issue"
    return f"{identifier}: publish {target} first; it has no {kind}"


def preview_item(workspace, mapping, identifier, records=None):
    """The compare of 1 item with no Jira call: the outcome and the keys that the next apply writes."""
    view = Projection(workspace, mapping, records if records is not None else _read_records(workspace))
    record = model.resolve(view.records, identifier)
    identifier = record["id"]
    if record["fields"]["type"] not in model.WORK_TYPES and record["fields"]["type"] != "Milestone":
        raise ItemError(identifier, f"{identifier}: only a work item or a milestone can be published")
    reason = view.skip(record)
    if reason:
        return {"item": identifier, "outcome": "skipped", "reason": reason, "keys": []}
    wanted = view.wanted(record)
    action, keys, reason = _action(view, record, wanted)
    if action == "held":
        return {"item": identifier, "outcome": reason, "keys": []}
    target = _target(view, record, wanted)
    if action != "unchanged" and target is not None:
        return {"item": identifier, "outcome": "needs-target", "target": target,
                "text": _target_text(identifier, target, view.records, mapping), "keys": []}
    return {"item": identifier, "outcome": {"unchanged": "same"}.get(action, action), "keys": keys}


def candidates(workspace, mapping, records=None):
    """The trial items: a parent issue and 1 child issue of it. A closed parent with a closed child comes first. A row
    has `release` when the item needs the release of that milestone first. No row needs another item."""
    view = Projection(workspace, mapping, records if records is not None else _read_records(workspace))
    issues = [record for record in sorted(_selected(view.records), key=lambda item: item["id"])
              if view.skip(record) is None and (record["fields"]["type"] != "Milestone" or mapping.issue("milestone"))]

    def closed(record):
        return (model.effective_state(record, view.records) or "backlog") in model.CLOSED

    def row(record, release=None):
        return {"id": record["id"], "title": record["fields"]["title"],
                "state": model.effective_state(record, view.records) or "backlog", "closed": closed(record),
                **({"release": release} if release else {})}

    def needs(record, parent=None):
        """What an item apply of the record needs first, after `parent` has its issue: `(True, release)`, where
        `release` is the ID of a milestone that the trial can publish first, or None. `(False, None)`: the record needs
        an item that the trial cannot publish (an ancestor issue with no binding, or a release that is protected or held)."""
        above = view.ancestor(record)
        release = None
        for target in _targets(view, record, view.wanted(record)):
            if parent is not None and target == parent["id"]:
                continue
            found = model.resolve(view.records, target)
            if ((above is not None and target == above["id"]) or view.skip(found) is not None
                    or _action(view, found, view.wanted(found))[0] == "held"):
                return False, None
            release = target
        return True, release

    pairs = []
    for child in issues:
        parent = view.ancestor(child)
        if parent is None or view.skip(parent) is not None:
            continue
        (free, release), (child_free, child_release) = needs(parent), needs(child, parent)
        if free and child_free:
            pairs.append((not (closed(parent) and closed(child)), not closed(parent), not closed(child),
                          parent["id"], child["id"], parent, child, release,
                          child_release if child_release != release else None))
    if pairs:
        best = min(pairs, key=lambda pair: pair[:5])
        return {"parent": row(best[5], best[7]), "child": row(best[6], best[8])}
    single = sorted(((record, needs(record)) for record in issues), key=lambda pair: (not closed(pair[0]), pair[0]["id"]))
    first = next(((record, release) for record, (free, release) in single if free), None)
    return {"parent": row(*first) if first else None, "child": None}


# Publication -----------------------------------------------------------------------------------------------------

def _now():
    return datetime.fromtimestamp(_clock(), timezone.utc)


class _Gone(ItemError):
    """The bound issue is not in the project: a 404, or an issue that a person moved."""


class _Duplicate(ItemError):
    """2 or more Jira issues hold the Plan item."""


class _Unknown(ItemError):
    """A create with an unknown outcome (spec section 5). A full apply saves no hold mark for it: the next call looks
    for the issue."""


def _unreached(warnings):
    """The hold of an issue whose write left a managed key with a value that is not the Plan value: the reason and the
    names of these keys, or None. The next preview lists the item as held, so no round starts for it (spec section 6)."""
    keys = [("status" if entry["warning"] == "status-unreachable" else entry["key"]) for entry in warnings
            if entry["warning"] in SOFT]
    if not keys:
        return None
    reason = "status-unreachable" if "status" in keys else "read-back-differs"
    return {"reason": reason, "keys": [name for name in MANAGED if name in keys]}


class _Publisher:
    """The state of 1 `jira apply` call: the records of its start read, the project facts, and the bindings it wrote."""

    def __init__(self, workspace, mapping, client, records):
        if client.site != mapping.site:
            raise PlanError(OTHER_SITE)
        self.workspace, self.mapping, self.client = workspace, mapping, client
        self.records = model.Records(copy.deepcopy(list(records)))
        self.view = Projection(workspace, mapping, self.records)
        self._facts = None
        self._versions = None

    # Project facts, read 1 time for each call.

    def facts(self):
        if self._facts is None:
            project = _project(self.client, self.mapping.project)
            types = {entry["name"]: entry for entry in _issue_types(self.client, project)}
            self._facts = {"id": str(project["id"]), "types": types}
        return self._facts

    def versions(self):
        if self._versions is None:
            key = self.mapping.project
            self._versions = list(self.client.get(f"/rest/api/3/project/{_segment(key)}/version",
                                                  what=f"read the releases of the project {key}") or [])
        return self._versions

    # Store writes: each one in its own short hold.

    def bind(self, record, binding, final=False):
        """Save `fields.jira` of 1 record. The hold reads the stored record again, so a Plan write in the gap stays."""
        workspace = self.workspace
        with workspace.hold():
            stored_records = list(workspace.records())
            stored = model.resolve(stored_records, record["id"])
            if stored["fields"].get(BINDING) != binding:
                _save(workspace, stored_records, stored, binding)
                if final:
                    workspace.apply_complete = True  # the write that completes the call: the backup push follows
        record["fields"][BINDING] = copy.deepcopy(binding)

    # Jira reads and writes.

    def search(self, identifier):
        """The Jira issues that hold a Plan item (spec section 5): by the property `plan`, or by the exact line
        `Plan item: <ID>` when the issue has no property."""
        if '"' in identifier or "\\" in identifier:
            raise ItemError(identifier, f"{identifier}: the ID cannot be used in a Jira search")
        body = {"jql": f'project = "{self.mapping.project}" AND text ~ "\\"{identifier}\\""',
                "fields": ["description"], "properties": [PROPERTY], "maxResults": 50}
        found, token = [], None
        for _page in range(MAX_PAGES):
            page = self.client.post("/rest/api/3/search/jql", {**body, **({"nextPageToken": token} if token else {})},
                                    what=f"search the project {self.mapping.project} for {identifier}") or {}
            for issue in page.get("issues") or []:
                held = (issue.get("properties") or {}).get(PROPERTY)
                if held:
                    if isinstance(held, dict) and held.get("workspace") == self.workspace.id and held.get("id") == identifier:
                        found.append({"key": issue["key"], "id": str(issue["id"]), "property": True})
                elif f"Plan item: {identifier}" in plain((issue.get("fields") or {}).get("description")).split("\n"):
                    found.append({"key": issue["key"], "id": str(issue["id"]), "property": False})
            token = page.get("nextPageToken")
            if not token:
                break
        return sorted(found, key=lambda entry: entry["key"])

    def read(self, key, identifier):
        """The managed values of a bound issue. A 404, or an issue that is now in another project, stops the item."""
        gone = _Gone(identifier, f"{identifier}: the Jira issue {key} is gone; remove the reference or restore the issue")
        try:
            data = self.client.get(f"/rest/api/3/issue/{_segment(key)}",
                                   {"fields": "summary,description,parent,labels,fixVersions,status,issuetype,project",
                                    "properties": PROPERTY}, what=f"read the issue {key} of {identifier}")
        except JiraFailure as failure:
            if failure.kind != "not-found":
                raise
            raise gone from None
        fields = data.get("fields") or {}
        if data.get("key") != key or (fields.get("project") or {}).get("key") != self.mapping.project:
            raise gone  # Jira gives a moved issue under its old key
        return {"summary": fields.get("summary") or "", "description": plain(fields.get("description")),
                "parent": (fields.get("parent") or {}).get("key"), "labels": sorted(fields.get("labels") or []),
                "fixVersions": sorted(version["name"] for version in fields.get("fixVersions") or []),
                "status": (fields.get("status") or {}).get("name"), "type": (fields.get("issuetype") or {}).get("name"),
                "property": (data.get("properties") or {}).get(PROPERTY)}

    def write_property(self, key, identifier):
        self.client.put(f"/rest/api/3/issue/{_segment(key)}/properties/{PROPERTY}",
                        {"workspace": self.workspace.id, "id": identifier}, what=f"write the property of the issue {key}")

    def transition(self, key, wanted):
        """Take the transition whose target has the wanted status name. False: the issue has no such transition."""
        found = self.client.get(f"/rest/api/3/issue/{_segment(key)}/transitions",
                                what=f"read the transitions of the issue {key}") or {}
        for entry in found.get("transitions") or []:
            if (entry.get("to") or {}).get("name") == wanted:
                self.client.post(f"/rest/api/3/issue/{_segment(key)}/transitions", {"transition": {"id": entry["id"]}},
                                 what=f"change the status of the issue {key}")
                return True
        return False

    # 1 item.

    def item(self, identifier, overwrite=(), final=False):
        record = model.resolve(self.records, identifier)
        identifier = record["id"]
        if record["fields"]["type"] not in model.WORK_TYPES and record["fields"]["type"] != "Milestone":
            raise ItemError(identifier, f"{identifier}: only a work item or a milestone can be published")
        reason = self.view.skip(record)
        if reason:
            raise ItemError(identifier, f"{identifier}: this item is not projected to Jira: {reason}")
        binding = _bound(record)
        wanted = self.view.wanted(record)
        result = {"item": identifier, "key": binding.get("key"), "url": binding.get("url"), "outcome": None,
                  "written": [], "board_changes": [], "warnings": []}
        if (binding.get("key") or binding.get("version_id")) and not _ours(self.mapping, binding):
            # The mapping names another site or project than the binding (spec section 2): nothing is read or written.
            return {**result, "outcome": "needs-migration",
                    "text": f"{identifier}: the Jira reference is for another site or project than the mapping file"}
        if wanted["kind"] == "release":
            return self.release(record, wanted, final, result)
        return self.issue(record, wanted, tuple(overwrite), final, result)

    def release(self, record, wanted, final, result):
        """Create the release of a milestone, or adopt the release that has its name."""
        identifier, binding, key = record["id"], _bound(record), self.mapping.project
        value = {name: wanted[name] for name in RELEASE_KEYS}
        versions = self.versions()
        current, outcome, written = None, "same", []
        if binding.get("version_id"):
            current = next((entry for entry in versions if str(entry["id"]) == str(binding["version_id"])), None)
            if current is None:
                # The mark of a gone issue, for a release: the preview lists the item as held, not as work.
                self.bind(record, {**binding, "held": {"hash": _item_hash(self.mapping, wanted), "reason": "gone"}})
                raise _Gone(identifier, f"{identifier}: the Jira release {binding.get('name')} is gone; remove the "
                                        "reference or restore the release")
        else:
            current = next((entry for entry in versions if entry.get("name") == value["name"]), None)
            if current is not None:
                outcome = "adopted"
        if current is None:
            body = {"name": value["name"], "projectId": int(self.facts()["id"])}
            if value["releaseDate"]:
                body["releaseDate"] = value["releaseDate"]
            current = self.client.post("/rest/api/3/version", body, what=f"create the release of {identifier}")
            versions.append(current)
            outcome, written = "created", [name for name in RELEASE_KEYS if value[name] is not None]
        else:
            changes = {name: value[name] for name in RELEASE_KEYS if (current.get(name) or None) != value[name]}
            if changes:
                self.client.put(f"/rest/api/3/version/{_segment(current['id'])}", changes,
                                what=f"change the release of {identifier}")
                current.update(changes)
                written = list(changes)
                outcome = outcome if outcome == "adopted" else "updated"
        self.bind(record, {"version_id": str(current["id"]), "name": value["name"], "site": self.mapping.site,
                           "project": key, "published": value}, final)
        return {**result, "version_id": str(current["id"]), "outcome": outcome, "written": written}

    def issue(self, record, wanted, overwrite, final, result):
        identifier, binding = record["id"], _bound(record)
        target = _target(self.view, record, wanted)
        if target is not None:
            # Nothing is written (spec section 4, step 1).
            return {**result, "outcome": "needs-target", "target": target,
                    "text": _target_text(identifier, target, self.records, self.mapping)}
        value = _comparable(self.view, record, wanted)
        if binding.get("key"):
            return self.update(record, binding, wanted, value, overwrite, final, result)
        found = self.search(identifier)
        if len(found) > 1:
            keys = ", ".join(entry["key"] for entry in found)
            raise _Duplicate(identifier, f"{identifier}: more than 1 Jira issue holds this Plan item ({keys}); "
                                        "remove the duplicate before publication")
        if found:
            key = found[0]["key"]
            adopted = {"key": key, "id": found[0]["id"], "url": f"{self.mapping.site}/browse/{key}",
                       "site": self.mapping.site, "project": self.mapping.project, "published": {}}
            return self.update(record, adopted, wanted, value, overwrite, final,
                               {**result, "key": key, "url": adopted["url"]}, adopting=True)
        pending = model.parse_time(binding.get("pending_create"))
        if pending is not None and (_now() - pending).total_seconds() < CREATE_WAIT:
            # The search is not read-after-write: no second create before the wait ends.
            raise _Unknown(identifier, f"{identifier}: create outcome is unknown; no duplicate create will be retried")
        return self.create(record, wanted, value, final, result)

    def create(self, record, wanted, value, final, result):
        identifier = record["id"]
        kind = self.facts()["types"].get(wanted["type"])
        if kind is None:
            raise ItemError(identifier, f'{identifier}: the project {self.mapping.project} has no issue type '
                                        f'"{wanted["type"]}"; run jira check')
        fields = {**wanted["field_values"], "project": {"key": self.mapping.project}, "issuetype": {"id": kind["id"]},
                  "summary": wanted["summary"], "description": wanted["adf"]}
        if value["labels"]:
            fields["labels"] = value["labels"]
        if value["fixVersions"]:
            fields["fixVersions"] = [{"name": name} for name in value["fixVersions"]]
        if value["parent"]:
            fields["parent"] = {"key": value["parent"]}
        # The mark is saved before the request, so each stop between the request and the binding leaves it.
        self.bind(record, {"pending_create": model.timestamp(_now())})
        try:
            made = self.client.post("/rest/api/3/issue", {"fields": fields}, what=f"create the issue of {identifier}")
        except JiraFailure as failure:
            if failure.kind in UNCERTAIN:
                raise _Unknown(identifier, f"{identifier}: a prior create has an unknown outcome; inspect Jira before recovery") from None
            self.bind(record, None)  # a clear refusal: Jira made no issue, so the mark goes
            raise
        key = made["key"]
        published = {name: value[name] for name in ("summary", "description", "parent", "labels", "fixVersions")}
        binding = {"key": key, "id": str(made["id"]), "url": f"{self.mapping.site}/browse/{key}",
                   "site": self.mapping.site, "project": self.mapping.project, "type": wanted["type"], "published": {}}
        self.bind(record, binding)  # at once after the clear answer: the reference is safe before each other request
        warnings = []
        self.write_property(key, identifier)
        status = self.read(key, identifier)["status"] if value["status"] is not None else None
        if status != value["status"]:
            if self.transition(key, value["status"]):
                status = value["status"]
            else:
                warnings.append({"warning": "status-unreachable", "status": value["status"]})
        published["status"] = status
        unreached = _unreached(warnings)
        mark = {"held": {"hash": _item_hash(self.mapping, wanted), **unreached}} if unreached else {}
        self.bind(record, {**binding, "published": published, **mark}, final)
        written = [name for name in MANAGED if name != "status" or (status is not None and status == value["status"])]
        return {**result, "key": key, "url": binding["url"], "outcome": "created", "written": written, "warnings": warnings}

    def update(self, record, binding, wanted, value, overwrite, final, result, adopting=False):
        identifier, key = record["id"], binding["key"]
        mark = {"hash": _item_hash(self.mapping, wanted)}  # a hold of this value: the preview lists it as held, not as work
        try:
            current = self.read(key, identifier)
        except _Gone:
            if not adopting:
                self.bind(record, {**binding, "held": {**mark, "reason": "gone"}})
            raise
        if current["type"] != wanted["type"]:
            # The type of the issue is not the type of the mapping (spec section 2): nothing is written in Jira.
            # An adopted issue gets no reference: only the mark is saved, next to a `pending_create` of the record.
            kept = {**_bound(record)} if adopting else {**binding, "type": current["type"]}
            self.bind(record, {**kept, "held": {**mark, "reason": "needs-migration"}})
            return {**result, "outcome": "needs-migration",
                    "text": f'{identifier}: the Jira issue {key} has the type "{current["type"]}", and the mapping file '
                            f'says "{wanted["type"]}"'}
        mine = (isinstance(current["property"], dict) and current["property"].get("workspace") == self.workspace.id
                and current["property"].get("id") == identifier)
        if not mine:
            self.write_property(key, identifier)  # also the repair of a stop after the binding of a create
        binding = {**binding, "type": current["type"]}
        if adopting:
            self.bind(record, binding)
        published = dict(binding.get("published") or {})
        made = set(published.get("labels") or [])

        def managed(seen):
            """The Jira value of each managed key. For the labels: only the labels that the publisher made or wants."""
            return {**{name: seen[name] for name in MANAGED},
                    "labels": sorted(set(seen["labels"]) & (made | set(value["labels"]))),
                    **({"status": None} if value["status"] is None else {})}  # no managed status: a Milestone issue

        jira = managed(current)
        write, board = [], []
        for name in MANAGED:
            if jira[name] == value[name]:
                published[name] = value[name]
            elif name in published and jira[name] != published[name] and name not in overwrite:
                board.append(name)  # the value changed in Jira and is not the Plan value: no write
            else:
                write.append(name)
        fields = {}
        if "summary" in write:
            fields["summary"] = wanted["summary"]
        if "description" in write:
            fields["description"] = wanted["adf"]
        if "labels" in write:
            fields["labels"] = sorted((set(current["labels"]) - made) | set(value["labels"]))
        if "fixVersions" in write:
            fields["fixVersions"] = [{"name": name} for name in value["fixVersions"]]
        if "parent" in write:
            fields["parent"] = {"key": value["parent"]} if value["parent"] else None
        warnings, written = [], []
        if fields:
            self.client.put(f"/rest/api/3/issue/{_segment(key)}", {"fields": fields}, what=f"change the issue {key} of {identifier}")
        if "status" in write and not self.transition(key, value["status"]):
            warnings.append({"warning": "status-unreachable", "status": value["status"]})
        if write:
            after = managed(self.read(key, identifier))  # read back
            for name in write:
                published[name] = after[name]
                if after[name] == value[name]:
                    written.append(name)
                elif name != "status":
                    warnings.append({"warning": "read-back-differs", "key": name})
        saved = {**{name: item for name, item in binding.items() if name not in ("pending_create", "held")},
                 "published": published}
        unreached = _unreached(warnings)
        if board:
            saved["held"] = {**mark, "reason": "board-change"}
        elif unreached:
            saved["held"] = {**mark, **unreached}
        self.bind(record, saved, final)
        outcome = "board-change" if board else "adopted" if adopting else "updated" if written else "same"
        return {**result, "outcome": outcome, "written": written, "board_changes": board, "warnings": warnings}


def _start(workspace, mapping, client):
    with workspace.hold():
        records = _records(workspace)
    return _Publisher(workspace, mapping, client, records)


HELD = frozenset({"board-change", "needs-target", "needs-migration"})  # the outcomes that hold an item in a full apply
ITEM_FAILURES = frozenset({"forbidden", "refused", "not-found"})  # a Jira refusal of 1 item: the other items continue


def apply_item(workspace, mapping, client, identifier, overwrite=()):
    """Publish 1 item (spec sections 4 and 5). The caller holds `plan-jira.lock` and no store lock."""
    unknown = sorted(set(overwrite) - set(MANAGED))
    if unknown:
        raise PlanError("--overwrite takes only a managed key: " + ", ".join(unknown))
    return _start(workspace, mapping, client).item(identifier, overwrite, final=True)


def apply(workspace, mapping, client, fingerprint, part=False, max_writes=None):
    """Publish each due item of the accepted preview: releases first, then parents before children (spec section 6)."""
    publisher = _start(workspace, mapping, client)
    view, items, _skipped, current = _plan(workspace, mapping, publisher.records)
    if fingerprint != current:
        raise PlanError(FINGERPRINT_CHANGED)
    actions = _classified(view, items)
    due = [record["id"] for record, _wanted, action, _keys, _reason in actions if action in {"create", "update"}]
    limit = (max_writes or PART_ITEMS) if part else None
    done, held, stopped, next_at, tried, wrote = [], [], None, None, 0, 0
    holds = set()

    def hold(identifier, reason, **more):
        if reason not in SOFT:
            holds.add(identifier)  # the children of this item are held with `needs-target`
        held.append({"id": identifier, "reason": reason, **more})

    def mark(record, wanted, reason):
        """Save the hold, so the next preview lists the item as held and not as work. `apply --item` tries it again."""
        publisher.bind(record, {**_bound(record), "held": {"reason": reason, "hash": _item_hash(mapping, wanted)}})

    for record, wanted, action, _keys, reason in actions:
        identifier = record["id"]
        if action == "held":
            hold(identifier, reason)  # held by an earlier apply, or below a held item: no Jira call
            continue
        if action == "unchanged":
            continue
        above = publisher.view.ancestor(record) if wanted["kind"] == "issue" else None
        blocker = next((name for name in ((above or {}).get("id"), wanted.get("milestone")) if name in holds), None)
        if blocker:
            # A child of an item that this call held: its parent, or its release, must be correct first.
            tried += 1
            hold(identifier, "needs-target", text=f"{identifier}: {blocker} is held; publish it first")
            continue
        if limit is not None and wrote >= limit:
            stopped = "part-limit"
            break
        try:
            result = publisher.item(identifier, final=identifier == due[-1])
        except JiraFailure as failure:
            if failure.kind == "rate-limit":
                stopped = "rate-limit"
                next_at = model.timestamp(datetime.fromtimestamp(_clock() + (failure.retry_after or RETRY_DEFAULT), timezone.utc))
                break
            if failure.kind not in ITEM_FAILURES:
                raise
            tried += 1
            mark(record, wanted, "jira-refused")
            hold(identifier, "jira-refused", text=f"{identifier}: {failure}")
            continue
        except _Gone as stop:
            # A gone issue or release: `update` and `release` saved the mark. An issue that the search found and the
            # read did not find gets no mark: the search index is late, and the next call looks again.
            tried += 1
            hold(identifier, "gone", text=str(stop))
            continue
        except _Duplicate as stop:
            tried += 1
            mark(record, wanted, "duplicate")
            hold(identifier, "duplicate", text=str(stop))
            continue
        except _Unknown as stop:
            # A create with an unknown outcome: no mark, because the next call looks for the issue.
            tried += 1
            hold(identifier, "stopped", text=str(stop))
            continue
        except ItemError as stop:
            # Each other stop of 1 item needs a person (for example an issue type that the project does not have): the
            # mark makes it no work for the next preview.
            tried += 1
            mark(record, wanted, "stopped")
            hold(identifier, "stopped", text=str(stop))
            continue
        tried += 1
        unreached = _unreached(result["warnings"])
        if result["outcome"] in HELD:
            hold(identifier, result["outcome"], key=result["key"], board_changes=result["board_changes"],
                 **({"text": result["text"]} if "text" in result else {}))
            wrote += bool(result["written"])  # a board change of 1 key does not stop the write of the other keys
            continue
        if unreached:
            # The issue is there, and 1 or more keys do not have the Plan value: the publication is not complete for it.
            hold(identifier, unreached["reason"], key=result["key"], keys=unreached["keys"], outcome=result["outcome"])
        else:
            done.append({"item": identifier, "key": result["key"], "outcome": result["outcome"], "warnings": result["warnings"]})
        if result["outcome"] != "same" or result["written"]:
            wrote += 1
    complete = stopped is None
    return {"published": complete and not held, "complete": complete, "fingerprint": current,
            "items_left": len(due) - tried, "stopped": stopped, "next_at": next_at, "writes": wrote, "items": done,
            "held": held}


def find(workspace, mapping, client, identifier, records=None):
    """Look for the Jira issue of 1 item. It changes nothing."""
    records = records if records is not None else _read_records(workspace)
    try:
        identifier = model.resolve(records, identifier)["id"]
    except PlanError:
        pass  # a record that left the store can still have an issue
    publisher = _Publisher(workspace, mapping, client, [])
    return {"item": identifier, "found": [{"key": entry["key"], "property": entry["property"]}
                                          for entry in publisher.search(identifier)]}
