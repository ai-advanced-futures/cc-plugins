"""One read of GitHub, as a plain dictionary.

`github plan` is a pure function of the pages and this dictionary. A test
therefore drives a recorded file and needs no network. `fetch` is the only
part that talks to GitHub. It makes one GraphQL call for each 100 issues,
one REST call, one GraphQL call for the Project fields, and one GraphQL call
for each 100 Project cards.
"""
import json
import os
import stat
import tempfile
from pathlib import Path

from . import UsageError
from .ghmodel import marker_target, page_id_of
from .textsafe import escape_controls

# The API rejects a query that declares a variable it does not use, with
# `variableNotUsed`. The Project number is not part of this query, so it is
# not a variable of it. [inferred]
ISSUE_QUERY = """
query($owner: String!, $name: String!, $after: String,
      $firstPage: Boolean = true) {
  repository(owner: $owner, name: $name) {
    id
    labels(first: 100) @include(if: $firstPage) { totalCount nodes { name } }
    issueTypes(first: 20) @include(if: $firstPage) {
      totalCount nodes { id name }
    }
    issues(first: 100, after: $after, states: [OPEN, CLOSED]) {
      totalCount
      pageInfo { hasNextPage endCursor }
      nodes {
        number id url title body state stateReason
        issueType { name }
        viewerCanType
        milestone { number }
        labels(first: 50) { nodes { name } }
        assignees(first: 10) { nodes { login } }
        parent { number id }
        blockedBy(first: 50) { totalCount nodes { number id } }
        timelineItems(last: 1, itemTypes: [CLOSED_EVENT]) {
          nodes { ... on ClosedEvent { actor { __typename login } } }
        }
        statusEvents: timelineItems(last: 1,
            itemTypes: [PROJECT_V2_ITEM_STATUS_CHANGED_EVENT]) {
          nodes {
            ... on ProjectV2ItemStatusChangedEvent {
              status actor { __typename login } project { number }
            }
          }
        }
      }
    }
  }
}
"""

# The issues page, one query for each 100. The labels, the issue types and
# the milestones do not page yet. A list that comes back full is a snapshot
# that misses a pushed page, and `plan` would make a second issue for it, so
# the read refuses instead. [inferred]
PAGE_SIZE = {"labels": 100, "issueTypes": 20, "milestones": 100}
# The blockers of one issue. The field name and its connection shape come
# from the spec table, and the probe checks them (D37). [inferred]
BLOCKERS_PAGE = 50


def load(path: Path) -> dict:
    return json.loads(Path(path).read_text(encoding="utf-8"))


def check_save_path(path) -> None:
    """Refuse a save path before the first GitHub call, so a wrong path costs
    no GitHub read (STORY-498)."""
    path = Path(path)
    folder = path.parent
    try:
        # os.stat, not Path.is_dir: on Python 3.14, Path.is_dir gives False
        # for each OSError, so a failed stat would pass as "does not exist".
        try:
            folder_mode = os.stat(folder).st_mode
        except (FileNotFoundError, NotADirectoryError):
            folder_mode = 0
        if not stat.S_ISDIR(folder_mode):
            raise UsageError(
                f"--save-snapshot names a file in {escape_controls(folder)}, "
                f"and that folder does not exist. Make the folder, or name a "
                f"file in a folder that exists.")
        if not os.access(folder, os.W_OK | os.X_OK):
            raise UsageError(
                f"--save-snapshot names a file in {escape_controls(folder)}, "
                f"and this process cannot write in that folder. Name a file "
                f"in a folder that you can write.")
        # The folder first: in a folder that the process cannot search, a
        # stat of the path fails.
        try:
            path_mode = os.stat(path).st_mode
        except FileNotFoundError:
            path_mode = 0
        if stat.S_ISDIR(path_mode):
            raise UsageError(f"--save-snapshot names the folder "
                             f"{escape_controls(path)}. Name a file.")
    except OSError as error:
        # A stat that fails (a folder above that the process cannot search,
        # a name that is too long) is a wrong path too, not a traceback.
        raise UsageError(
            f"--save-snapshot names {escape_controls(path)}, and this process "
            f"cannot check that path: {escape_controls(error.strerror or error)}. "
            f"Name a file in a folder that you can write.") from error


def save(data: dict, path) -> None:
    """Write 1 fetched snapshot, so the plans of 1 sync read the file and
    fetch no second time (STORY-498). The file holds the dictionary of
    `fetch` in its own key order, so `load` gives the same dictionary and
    the same plan. It holds the text of each issue, so only its owner can
    read it (mode 0600). A temporary file and a rename keep a reader from a
    half-written file."""
    path = Path(path)
    # ASCII JSON: each other character is written as \uXXXX, so no text of
    # an issue can stop the write.
    text = json.dumps(data, indent=1) + "\n"
    temp = None
    try:
        handle, temp = tempfile.mkstemp(dir=path.parent,
                                        prefix=f".{path.name}.", suffix=".tmp")
        with os.fdopen(handle, "w", encoding="utf-8", newline="\n") as stream:
            stream.write(text)
        os.replace(temp, path)
    except OSError as error:
        if temp:
            Path(temp).unlink(missing_ok=True)
        raise UsageError(
            f"cannot write the snapshot file {escape_controls(path)}: "
            f"{escape_controls(error.strerror or error)}. The command read "
            f"GitHub and changed nothing.") from error
    except BaseException:
        # A Ctrl-C is no OSError. The temporary file holds the text of each
        # issue, so remove it on each other exit too.
        if temp:
            Path(temp).unlink(missing_ok=True)
        raise


def issues_by_page(data: dict, stored: dict | None = None,
                   refusals: list | None = None,
                   pages: set | None = None) -> dict:
    """page ID -> the issue record (STORY-37).

    `stored` maps an issue number to the page whose `github` field names it.
    The stored number of a page wins: a page with a number gets only the
    issue with that number, also when that issue has no marker, a marker of
    another page, or a marker of no page. A person who can edit an issue can
    write a marker, so a marker in another issue binds nothing.

    A marker binds only a page with no stored number, and only when 1 issue
    holds it. An issue whose number is the number of another page binds no
    page by its marker. `_issue` reads the marker out of the body one time,
    into `okf`, so that key is the only source of the marker here.

    2 marker issues of 1 page give a refusal in `refusals`, only for a work
    item page in `pages`: a marker of no page must not stop each plan."""
    stored = stored or {}
    issues = data.get("issues") or []
    found = {}
    for issue in issues:
        page = stored.get(issue["number"])
        if page:
            found[page] = issue
    numbered = set(stored.values())
    by_marker: dict[str, list[dict]] = {}
    for issue in issues:
        target = issue.get("okf")
        if not target or issue["number"] in stored:
            continue
        page = page_id_of(target)
        if page not in numbered:
            by_marker.setdefault(page, []).append(issue)
    for page, candidates in sorted(by_marker.items()):
        if len(candidates) == 1:
            found[page] = candidates[0]
        elif refusals is not None and pages is not None and page in pages:
            refusals.append(_marker_refusal(page, candidates))
    return found


def _marker_refusal(page: str, candidates: list) -> str:
    numbers = sorted(issue["number"] for issue in candidates)
    held = " and ".join(f"#{escape_controls(n)}" for n in numbers)
    page = escape_controls(page)
    return (f"{page} has no issue number, and issues {held} hold its "
            f"marker. Write the number of its issue in the `github` field "
            f"of the page, or remove the marker from the other issue.")


def refs(data: dict, stored: dict | None = None) -> dict:
    """page ID -> GitHub number, for issues and for milestones."""
    numbers = {page: issue["number"]
               for page, issue in issues_by_page(data, stored).items()}
    for milestone in data.get("milestones") or []:
        target = milestone.get("okf")
        if target:
            numbers[page_id_of(target)] = milestone["number"]
    return numbers


def fetch(client, context) -> dict:
    """Read GitHub for one snapshot. Every later step reads this
    dictionary."""
    owner, name = context.repo.split("/", 1)
    repo, issue_nodes = _read_repository(client, owner, name)
    # `gh api` sends a POST when it gets a `-f` field and no method. The
    # milestone list is a read, so the call names GET and the fields become
    # query parameters.
    milestones = client.json(
        ["api", f"repos/{context.repo}/milestones", "--method", "GET",
         "-f", "state=all", "-f", f"per_page={PAGE_SIZE['milestones']}"]) or []
    _refuse_full("milestones", len(milestones))
    # One query gives the Project node ID and the fields (STORY-499).
    project = _project(client, context.project_owner, context.project_number)
    cards = _cards(_read_items(client, context.project_owner,
                               context.project_number))
    return {
        "repo": {"full": context.repo, "node_id": context.repo_node_id,
                 "owner_is_org": context.owner_is_org,
                 "owner_node_id": context.owner_node_id},
        # What the token may do (STORY-351). `plan` reads `org_admin` only in
        # the `issue_types` mode. No right changes the mode.
        "rights": {"scopes": (None if context.scopes is None
                              else list(context.scopes)),
                   "org_admin": context.org_admin,
                   "create_issues": context.can_create_issues,
                   "update_project": context.can_update_project},
        # The fallback actor of a pulled state change. A pull that replays
        # this file then names the same person as the live pull.
        "login": context.login,
        "project": {"owner": context.project_owner,
                    "number": context.project_number,
                    "node_id": project.get("id", ""),
                    "fields": _fields(project)},
        "issue_types": {node["name"]: node["id"] for node
                        in _checked("issueTypes", repo.get("issueTypes"))},
        "labels": [node["name"] for node
                   in _checked("labels", repo.get("labels"))],
        "milestones": [_milestone(item) for item in milestones],
        "issues": [_issue(node, cards, context.project_number)
                   for node in issue_nodes],
    }


def _read_repository(client, owner: str, name: str) -> tuple[dict, list]:
    """The first page of the repository read, and the issue nodes of every
    page. Only the first page reads the labels and the issue types. A read
    with fewer issues than the first page counts is refused, as a full list
    is: `plan` would make a second issue for each missing one. [inferred]"""
    first, nodes, cursor, seen = None, [], None, set()
    while True:
        args = ["api", "graphql", "-f", f"query={ISSUE_QUERY}",
                "-f", f"owner={owner}", "-f", f"name={name}"]
        if cursor:
            # `-f`, not `-F`: a cursor is a string, and `-F` changes a
            # value such as `true` or `@file`.
            args += ["-f", f"after={cursor}", "-F", "firstPage=false"]
        result = client.json(args)
        repo = ((result or {}).get("data") or {}).get("repository") or {}
        first = repo if first is None else first
        issues = repo.get("issues") or {}
        nodes += _nodes(issues)
        info = issues.get("pageInfo") or {}
        cursor = info.get("endCursor")
        if not (info.get("hasNextPage") and cursor) or cursor in seen:
            break
        seen.add(cursor)
    total = (first.get("issues") or {}).get("totalCount", 0)
    if len(nodes) < total or info.get("hasNextPage"):
        raise UsageError(
            f"this repository holds {total} issues, and the read got "
            f"{len(nodes)}. The snapshot would be short, and the plan would "
            f"make a second issue for a page that GitHub already holds. Run "
            f"the command again.")
    return first, nodes


def _nodes(value):
    return ((value or {}).get("nodes")) or []


def _checked(name, value):
    """The nodes of a list that did not truncate. [inferred]"""
    _refuse_full(name, (value or {}).get("totalCount", 0))
    return _nodes(value)


def _refuse_full(name, total):
    """Refuse a truncated read. A missing issue reads as a page GitHub does
    not hold, and `plan` would make a second issue for it. [inferred]"""
    if total >= PAGE_SIZE[name]:
        raise UsageError(
            f"this repository holds {total} {name}, and one read takes "
            f"{PAGE_SIZE[name]}. The snapshot would be short, and the plan "
            f"would make a second issue for a page that GitHub already "
            f"holds. Add paging to ghsnapshot.fetch before you sync this "
            f"repository.")


FIELD_QUERY = """
query ProjectFields($owner: String!, $number: Int!) {
  repositoryOwner(login: $owner) {
    ... on ProjectV2Owner {
      projectV2(number: $number) {
        id
        fields(first: 100) {
          nodes {
            __typename
            ... on ProjectV2FieldCommon { id name }
            ... on ProjectV2SingleSelectField { options { id name color description } }
          }
        }
      }
    }
  }
}
"""

# `fieldValueByName` reads 1 value, so a page of 100 cards costs 1 point.
# `gh project item-list` read each value of each card: about 600 points for
# 891 cards. The 3 names are `ghplan.STATUS_FIELD` and `ghplan.DATE_FIELDS`,
# and a test holds them equal (STORY-499).
ITEM_QUERY = """
query ProjectItems($owner: String!, $number: Int!, $after: String) {
  repositoryOwner(login: $owner) {
    ... on ProjectV2Owner {
      projectV2(number: $number) {
        items(first: 100, after: $after) {
          totalCount
          pageInfo { hasNextPage endCursor }
          nodes {
            id
            content { ... on Issue { number } ... on PullRequest { number } }
            status: fieldValueByName(name: "Status") {
              ... on ProjectV2ItemFieldSingleSelectValue { name }
            }
            plannedStart: fieldValueByName(name: "Planned start") {
              ... on ProjectV2ItemFieldDateValue { date }
            }
            plannedEnd: fieldValueByName(name: "Planned end") {
              ... on ProjectV2ItemFieldDateValue { date }
            }
          }
        }
      }
    }
  }
}
"""

# The `ProjectFields` query gives the GraphQL type name, not the short name
# the plan compares against. [inferred]
FIELD_TYPES = {"ProjectV2SingleSelectField": "SINGLE_SELECT",
               "ProjectV2Field": "TEXT", "ProjectV2IterationField": "ITERATION"}


def _fields(project: dict) -> dict:
    out = {}
    for field in _nodes(project.get("fields")):
        data_type = field.get("__typename", "")
        out[field["name"]] = {
            "id": field["id"],
            "data_type": FIELD_TYPES.get(data_type, data_type),
            "options": {option["name"]: option["id"]
                        for option in field.get("options") or []},
            # The full options, in the order of GitHub: a change of the
            # option list sends each of them back with its ID (STORY-43).
            "option_list": [{"id": option["id"], "name": option["name"],
                             "color": option.get("color") or "GRAY",
                             "description": option.get("description") or ""}
                            for option in field.get("options") or []],
        }
    return out


def _project_data(client, args) -> dict:
    """The `projectV2` object of a Project query, or {}."""
    result = client.json(args)
    owner = ((result or {}).get("data") or {}).get("repositoryOwner") or {}
    return owner.get("projectV2") or {}


def _project_args(query: str, owner: str, number) -> list:
    # `-f` for the owner: `-F` turns a login of only digits into a number,
    # and the query takes a String! (#197). `-F` for the number, which is an
    # Int!.
    return ["api", "graphql", "-f", f"query={query}",
            "-f", f"owner={owner}", "-F", f"number={number}"]


def _item_page(client, owner: str, number, cursor) -> dict:
    args = _project_args(ITEM_QUERY, owner, number)
    if cursor:
        args += ["-f", f"after={cursor}"]          # A cursor is a string.
    return _project_data(client, args).get("items") or {}


def _read_items(client, owner: str, number) -> list:
    """The Project cards of every page, refused when the read is short (#182).

    A read can give fewer cards than `totalCount`, or 0 cards and a
    `totalCount` of 0, for a Project that holds cards. The plan would then
    read each issue as "not on the Project" and add it a second time. So a
    read with fewer cards than the count of its first page is refused, and an
    empty first page is read again: two empty reads are an empty Project. A
    page that gives the end cursor of an earlier page stops the read, which
    is then short. [inferred]"""
    first = _item_page(client, owner, number, None)
    if not _nodes(first):
        first = _item_page(client, owner, number, None)
    nodes, page, seen = list(_nodes(first)), first, set()
    while True:
        info = page.get("pageInfo") or {}
        cursor = info.get("endCursor")
        if not (info.get("hasNextPage") and cursor) or cursor in seen:
            break
        seen.add(cursor)
        page = _item_page(client, owner, number, cursor)
        nodes += _nodes(page)
    total = first.get("totalCount", len(nodes))
    if len(nodes) < total or info.get("hasNextPage"):
        raise UsageError(
            f"the Project holds {total} items, and the read got {len(nodes)}. "
            f"The plan would add the cards it did not read a second time. "
            f"A GitHub rate limit can cause a short read: wait, then run the "
            f"command again.")
    return nodes


def _cards(items: list) -> dict:
    """The Project card of each issue, keyed by the issue number. Tasks 9, 11,
    15, and 16 all read this value, so `fetch` must fill it. A draft card has
    an empty `content`, and it is skipped. [inferred]"""
    out = {}
    for item in items:
        number = (item.get("content") or {}).get("number")
        if number is None:
            continue
        out[number] = {
            "id": item.get("id", ""),
            "status": (item.get("status") or {}).get("name"),
            # `ProjectItems` gives no actor. `_issue` sets it from the last
            # Status change event of the issue (STORY-106, D-10528).
            "status_actor": None,
            # A date value is `{"date": "2026-11-07"}` (STORY-499).
            "planned_start": (item.get("plannedStart") or {}).get("date"),
            "planned_end": (item.get("plannedEnd") or {}).get("date"),
        }
    return out


def _milestone(item: dict) -> dict:
    return {"number": item["number"], "title": item.get("title", ""),
            "due_on": (item.get("due_on") or "")[:10] or None,
            "state": item.get("state", "open"),
            "okf": marker_target(item.get("description") or "")}


def _actor_login(actor: dict | None) -> str | None:
    """The login of a GraphQL actor, in the form of REST. For a GitHub App,
    GraphQL gives `__typename: Bot` and the slug with no `[bot]`, and REST
    gives `<slug>[bot]`. The pull reads the `[bot]` ending to tell an agent
    from a person, so the reader adds it here, in the one place that reads an
    actor."""
    actor = actor or {}
    login = actor.get("login")
    if login and actor.get("__typename") == "Bot" and not login.endswith("[bot]"):
        return f"{login}[bot]"
    return login


def _status_actor(node: dict, card: dict | None, project_number) -> str | None:
    """The login that set the current card Status, or None. Only an event of
    the Project of the sync with the Status that the card holds now counts:
    an issue on 2 Projects, or a card moved after the event, gives None."""
    events = _nodes(node.get("statusEvents"))
    if not card or not events or project_number is None:
        return None
    event = events[-1]
    if (event.get("project") or {}).get("number") != project_number:
        return None
    if event.get("status") != card.get("status"):
        return None
    return _actor_login(event.get("actor"))


def _issue(node: dict, cards: dict | None = None, project_number=None) -> dict:
    closed = _nodes(node.get("timelineItems"))
    card = (cards or {}).get(node["number"])
    if card is not None:
        # A copy, so the map of `_cards` does not change in place.
        card = dict(card, status_actor=_status_actor(node, card, project_number))
    blockers = node.get("blockedBy") or {}
    if blockers.get("totalCount", 0) >= BLOCKERS_PAGE:
        raise UsageError(
            f"issue #{escape_controls(node['number'])} has "
            f"{blockers['totalCount']} blockers, "
            f"and one read takes {BLOCKERS_PAGE}. The plan would remove the "
            f"blockers it did not read. Add paging to ghsnapshot.fetch "
            f"before you sync this repository.")
    parent = node.get("parent") or {}
    return {
        "number": node["number"], "node_id": node["id"],
        "url": node.get("url", ""), "title": node.get("title", ""),
        "body": node.get("body") or "",
        "type": (node.get("issueType") or {}).get("name"),
        # Without push access GitHub drops a type with no error.
        "can_type": node.get("viewerCanType"),
        "parent": parent.get("number"),
        # removeSubIssue names the old parent by its node ID.
        "parent_id": parent.get("id"),
        "blocked_by": sorted(item["number"] for item in _nodes(blockers)),
        # removeBlockedBy names a blocker by its node ID. The key is a
        # string, so a snapshot file keeps the same map.
        "blocked_by_ids": {str(item["number"]): item["id"]
                           for item in _nodes(blockers)},
        "milestone": (node.get("milestone") or {}).get("number"),
        "labels": [item["name"] for item in _nodes(node.get("labels"))],
        "assignees": [item["login"] for item in _nodes(node.get("assignees"))],
        "state": node.get("state", "OPEN"),
        "state_reason": node.get("stateReason"),
        "okf": marker_target(node.get("body") or ""),
        "closed_by": _actor_login(closed[-1].get("actor")) if closed else None,
        "project_item": card,
    }


def _project(client, owner: str, number) -> dict:
    """The Project node ID and its fields. `fetch` and `fetch_fields` both
    read it, and `apply` compares the two, so the request must be the one
    request: a limit raised here alone would make the second read see fields
    the first did not."""
    return _project_data(client, _project_args(FIELD_QUERY, owner, number))


def fetch_fields(client, snapshot: dict) -> dict:
    """Read the Project field list again. apply calls this after any change of
    the Status options, because an option ID may not survive it (D37)."""
    return _fields(_project(client, snapshot["project"]["owner"],
                            snapshot["project"]["number"]))
