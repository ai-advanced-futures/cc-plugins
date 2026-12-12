"""The tracker providers of Plan behind 1 interface (PLAN-STORY-1067): GitHub and Jira.

`plan.py` calls the `preview` and `apply` leaves of both groups through this table. Each function takes the workspace and
the parsed arguments of the command, and gives the result of the command. A function reads its provider module at call
time, so a GitHub command does not load the Jira module. The Jira module imports 1 function of the GitHub module (the
acceptance criteria of each item), as spec section 9 permits.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Callable


def _github_configure(workspace, args):
    from . import github
    return github.configure(workspace, args.repo, args.owner, args.number, args.writer, type_mode=args.type_mode)


def _github_preview(workspace, args=None):
    from . import github
    return github.preview(workspace)


def _github_preview_item(workspace, args):
    from . import github
    return github.preview_item(workspace, args.item)


def _github_apply(workspace, args):
    from . import github
    return github.apply(workspace, args.fingerprint, args.writer, part=args.part, max_writes=args.max_writes)


def _github_apply_item(workspace, args):
    from . import github
    return github.apply_item(workspace, args.item, args.writer, overwrite=args.overwrite)


def _github_lock(beads_dir):
    from . import workspace
    return workspace.github_lock(beads_dir)


def jira_mapping(workspace, args):
    from . import jira
    return jira.load_mapping(jira.mapping_path(workspace, getattr(args, "mapping", None)),
                             getattr(args, "mapping_hash", None))


def jira_client(site, args):
    from . import jira
    return jira.connect(site, getattr(args, "credentials", None))


def _jira_preview(workspace, args=None):
    from . import jira
    return jira.preview(workspace, jira_mapping(workspace, args))


def _jira_preview_item(workspace, args):
    from . import jira
    return jira.preview_item(workspace, jira_mapping(workspace, args), args.item)


def _jira_apply(workspace, args):
    from . import jira
    mapping = jira_mapping(workspace, args)
    return jira.apply(workspace, mapping, jira_client(mapping.site, args), args.fingerprint, part=args.part,
                      max_writes=args.max_writes)


def _jira_apply_item(workspace, args):
    from . import jira
    mapping = jira_mapping(workspace, args)
    return jira.apply_item(workspace, mapping, jira_client(mapping.site, args), args.item, overwrite=args.overwrite)


def _jira_lock(beads_dir):
    from . import workspace
    return workspace.jira_lock(beads_dir)


@dataclass(frozen=True)
class Provider:
    """1 tracker provider: its name, the key of its binding in `fields`, its lock, and its 4 publication functions.
    `preview` needs no arguments for GitHub; Jira reads its mapping path from them."""
    name: str
    binding: str
    lock_file: str
    lock: Callable[[Any], Any]
    preview: Callable[[Any, Any], dict]
    preview_item: Callable[[Any, Any], dict]
    apply: Callable[[Any, Any], dict]
    apply_item: Callable[[Any, Any], dict]
    configure: Callable[[Any, Any], dict] | None = None  # only a provider that keeps its target in the store has it


PROVIDERS = {
    "github": Provider("github", "github", "plan-github.lock", _github_lock, _github_preview, _github_preview_item,
                       _github_apply, _github_apply_item, _github_configure),
    "jira": Provider("jira", "jira", "plan-jira.lock", _jira_lock, _jira_preview, _jira_preview_item, _jira_apply,
                     _jira_apply_item),
}


def provider(name: str) -> Provider:
    return PROVIDERS[name]
