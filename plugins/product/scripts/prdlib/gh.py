"""The one `gh` process of the round trip, and the preconditions.

Every call to GitHub goes through Gh. The runner is a parameter, so each test
drives a recorded reply and no test touches the network.
"""
import json
import subprocess
import time
from dataclasses import dataclass
from pathlib import Path

from . import DataError, UsageError
from .ids import resolve
from .page import load_page
from .textsafe import escape_controls

PROJECT_PAGE = "PROJECT-01"

# The error code of a GraphQL reply that the rate limit refuses (STORY-497).
RATE_LIMIT_CODE = "graphql_rate_limit"
# The message of such a reply (docs/adlc.md, rule 9).
RATE_LIMIT_TEXT = "api rate limit already exceeded"

# Every scope that a classic token needs, and what each one pays for.
# `project` reads and writes the Project card, the Status option, and the two
# date fields. `repo` makes the issue, the label, and the milestone. A missing
# scope must stop the run before the first write, because a change set that
# fails in the middle leaves some issues made and some not. A GitHub App token
# has no scope list: `preconditions` checks its rights with the viewer fields
# instead. [inferred]
NEEDED_SCOPES = ("project", "repo")

# One GraphQL call gives each right of the token, so the read needs no account
# of the machine. A team session has an empty `GH_CONFIG_DIR`, and
# `gh auth status` exits 1 there (STORY-351).
RIGHTS_QUERY = """
query($owner: String!, $name: String!, $projectOwner: String!, $number: Int!) {
  viewer { login }
  repository(owner: $owner, name: $name) {
    id
    viewerCanCreateIssues
    owner { __typename id login ... on Organization { viewerCanAdminister } }
  }
  repositoryOwner(login: $projectOwner) {
    ... on ProjectV2Owner { projectV2(number: $number) { viewerCanUpdate } }
  }
}
"""


@dataclass(frozen=True)
class Completed:
    returncode: int
    stdout: str
    stderr: str


@dataclass(frozen=True)
class Context:
    login: str
    project_owner: str
    project_number: int
    repo: str
    repo_node_id: str
    owner_node_id: str
    owner_is_org: bool
    # The names of the `X-OAuth-Scopes` header, or None when the reply has no
    # such header (a GitHub App token).
    scopes: tuple | None
    # True when the token may make an issue type of the organization.
    org_admin: bool
    can_create_issues: bool
    can_update_project: bool


def _run(args):
    done = subprocess.run(["gh", *args], capture_output=True, text=True)
    return Completed(done.returncode, done.stdout, done.stderr)


class Gh:
    def __init__(self, runner=_run):
        self.runner = runner

    def call(self, args) -> Completed:
        """Run gh. Each `gh api graphql` call gets `--include`, so a refusal
        of the rate limit gives its reset time (STORY-497)."""
        args = list(args)
        if not _is_graphql(args):
            return self.runner(args)
        asked = "--include" in args
        if not asked:
            args = [*args[:2], "--include", *args[2:]]
        done = self.runner(args)
        headers, body = _split_reply(done.stdout)
        refusal = _rate_limit_refusal(headers, body)
        if refusal:
            raise UsageError(refusal)
        return done if asked else Completed(done.returncode, body, done.stderr)

    def text(self, args) -> str:
        done = self.call(args)
        if done.returncode != 0:
            # An argument holds a title, a body or an owner of a page, and
            # the error text is the text of GitHub. Both are escaped.
            error = (done.stderr or done.stdout).strip()
            hint = ""
            if list(args[:1]) != ["api"] and "rate limit" in error.lower():
                hint = (" GitHub refused the call for a rate limit. This gh "
                        "command shows no reset time.")
            raise UsageError(
                f"`gh {escape_controls(' '.join(args))}` failed: "
                f"{escape_controls(error)}{hint}")
        return done.stdout

    def json(self, args):
        return json.loads(self.text(args) or "null")


def _is_graphql(args) -> bool:
    return args[:1] == ["api"] and "graphql" in args[1:3]


def _split_reply(text: str) -> tuple[dict, str]:
    if text.startswith("HTTP/"):
        return split_include(text)
    return {}, text


def _rate_limit_refusal(headers: dict, body: str) -> str | None:
    """The message for a reply that the GraphQL rate limit refused, else
    None."""
    try:
        reply = json.loads(body or "null")
    except ValueError:
        return None
    errors = reply.get("errors") if isinstance(reply, dict) else None
    if not errors:
        return None
    coded = any(RATE_LIMIT_CODE in (error.get("code"), error.get("type"),
                                    (error.get("extensions") or {}).get("code"))
                or RATE_LIMIT_TEXT in str(error.get("message", "")).lower()
                for error in errors if isinstance(error, dict))
    if not coded and headers.get("x-ratelimit-remaining") != "0":
        return None
    reset = headers.get("x-ratelimit-reset", "")
    if reset.isdigit():
        when = time.strftime("%Y-%m-%d %H:%M:%S UTC", time.gmtime(int(reset)))
        wait = f"It resets at {when}. Run the command again after that time."
    else:
        wait = "The reply gives no reset time (no X-Ratelimit-Reset header)."
    return (f"GitHub refused a GraphQL call: the GraphQL rate limit "
            f"({RATE_LIMIT_CODE}) is used up. {wait} `gh api rate_limit` "
            f"does not show this limit.")


def project_field(root: Path) -> dict:
    """The `github` mapping of PROJECT-01.md. Raises when a key is absent."""
    try:
        page = load_page(resolve(root, PROJECT_PAGE))
    except DataError as error:
        raise UsageError(str(error))
    field = page.frontmatter.get("github") or {}
    if not field.get("owner") or not field.get("number"):
        name = escape_controls(page.path.name)
        raise UsageError(
            f"{name} has no GitHub Project. Add "
            f"`github: {{ owner: <login>, number: <n> }}` to "
            f"docs/product/roadmap/projects/{name}, where <n> is the "
            f"number in the Project URL.")
    return field


def split_include(text: str) -> tuple[dict, str]:
    """The headers and the body of a `gh api --include` reply. The headers
    end at the first empty line. Each name is in lower case."""
    head, _empty, body = text.replace("\r\n", "\n").partition("\n\n")
    headers = {}
    for line in head.split("\n")[1:]:
        name, colon, value = line.partition(":")
        if colon:
            headers[name.strip().lower()] = value.strip()
    return headers, body


def _rights_data(body: str, stderr: str) -> dict:
    """The `data` of the rights reply. Raises when it holds no repository.
    `gh api` exits 1 for a reply with `errors`, so the caller reads the body
    at any exit code, and the error text comes from the body or from stderr."""
    try:
        reply = json.loads(body) or {}
    except ValueError:
        reply = {}
    data = reply.get("data") or {}
    if not data.get("repository"):
        errors = "; ".join(str(error.get("message", error)) for error
                           in reply.get("errors") or [])
        shown = errors or stderr.strip() or body.strip()
        raise UsageError(
            "the rights read of the token gave no repository: "
            f"{escape_controls(shown[:300])}")
    return data


def preconditions(root: Path, client: Gh) -> Context:
    field = project_field(root)
    repo = client.json(["api", "repos/{owner}/{repo}"])
    full = f"{repo['owner']['login']}/{repo['name']}"
    number = int(field["number"])
    done = client.call([
        "api", "--include", "graphql", "-f", f"query={RIGHTS_QUERY}",
        "-f", f"owner={repo['owner']['login']}", "-f", f"name={repo['name']}",
        "-f", f"projectOwner={field['owner']}", "-F", f"number={number}"])
    headers, body = split_include(done.stdout)
    data = _rights_data(body, done.stderr)
    header = headers.get("x-oauth-scopes")
    scopes = None if header is None else tuple(
        name.strip() for name in header.split(",") if name.strip())
    if scopes is not None:
        for name in NEEDED_SCOPES:
            if name not in scopes:
                raise UsageError(
                    f"the gh token has no `{name}` scope. Run "
                    f"`gh auth refresh -s {name}`.")
    repository = data["repository"]
    if repository.get("viewerCanCreateIssues") is not True:
        raise UsageError(
            f"the token cannot make issues in `{escape_controls(full)}`. "
            f"A GitHub App needs the permission Issues: write.")
    project = (data.get("repositoryOwner") or {}).get("projectV2") or {}
    if project.get("viewerCanUpdate") is not True:
        raise UsageError(
            f"the token cannot write the Project "
            f"`{escape_controls(field['owner'])}/{number}`. A GitHub App "
            f"needs the permission Projects: write.")
    owner = repository.get("owner") or {}
    is_org = owner.get("__typename") == "Organization"
    return Context(
        login=(data.get("viewer") or {})["login"],
        project_owner=field["owner"],
        project_number=number,
        repo=full,
        repo_node_id=repository["id"],
        owner_node_id=owner.get("id", ""),
        owner_is_org=is_org,
        scopes=scopes,
        org_admin=(is_org and owner.get("viewerCanAdminister") is True
                   and (scopes is None or "admin:org" in scopes)),
        can_create_issues=True,
        can_update_project=True,
    )
