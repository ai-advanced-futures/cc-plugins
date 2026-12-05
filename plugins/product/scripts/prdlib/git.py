"""The one way this script runs git.

Six call sites ran their own `subprocess.run(["git", ...])`, and they did not
agree on what a missing git means: four caught OSError and two did not, so on
a machine with no git one rule raised a traceback and the rest returned a
verdict. `run` gives every caller the same answer, and `output` gives the
common "the stdout of a command that succeeded, else None" shape.

A command that fails is not an error here. git is absent, the directory is
not a repository, or the repository has no commit yet; each caller decides
what that means for its own rule.

`run` gives each `log` and each `show` the option `--no-show-signature`. With
`log.showSignature=true` in a git setting of the machine, git prints the lines
of the signature check on stdout before the format line of each signed
commit, and a parser reads them as data. The option wins over the setting,
and git then starts no check program (STORY-591). The rule reads only the
first argument, so give the command word first: a git option before it
(`-c`, `-C`, `--no-pager`) hides the command from the rule.

`run` gives each `status` the option `--untracked-files=normal`. With
`status.showUntrackedFiles=no` in a git setting of the machine, `git status`
lists no untracked file, so a dirty check passes, and the rollback command of
`prd.py migrate` (`git clean -fd docs/product`) deletes the file. The option
wins over the setting, and `normal` is the default of git (PLAN-STORY-641).

`run` removes the repository keys (`REPO_ENV_KEYS`) from the environment of
each git call. A git hook or a `git rebase --exec` step sets `GIT_DIR` or
`GIT_INDEX_FILE` for each process that it starts, and git reads these keys
before the working folder. Without them, `root` selects the repository. Each
other variable stays, so a setting of the caller (`GIT_CONFIG_GLOBAL`,
`GIT_CONFIG_PARAMETERS`, `GIT_CONFIG_COUNT`) still applies (PLAN-STORY-643,
the same rule as the sofa-state script, STORY-425).
"""
import os
import subprocess
from pathlib import Path


# The git commands of prdlib that read `log.showSignature`. git also reads it
# for `whatchanged` and `reflog`, which prdlib does not run; `reflog` needs
# another rule, because git stops on `reflog --no-show-signature show`. Only
# these get the option: `rev-parse` prints an unknown option on stdout, and
# `status` and `mv` stop on it (STORY-591).
SIGNATURE_COMMANDS = ("log", "show")

# The keys of `git rev-parse --local-env-vars` other than
# `GIT_CONFIG_PARAMETERS` and `GIT_CONFIG_COUNT`, which hold settings and not
# a repository, and `GIT_NAMESPACE`. The same set as `REPO_ENV_KEYS` of the
# sofa-state script (STORY-425) and of `planlib/proc.py` of the plan plugin.
# STORY-593 asks for the same rule in the other sofa scripts.
REPO_ENV_KEYS = (
    "GIT_ALTERNATE_OBJECT_DIRECTORIES", "GIT_CONFIG", "GIT_OBJECT_DIRECTORY",
    "GIT_DIR", "GIT_WORK_TREE", "GIT_IMPLICIT_WORK_TREE", "GIT_GRAFT_FILE",
    "GIT_INDEX_FILE", "GIT_NO_REPLACE_OBJECTS", "GIT_REPLACE_REF_BASE",
    "GIT_PREFIX", "GIT_SHALLOW_FILE", "GIT_COMMON_DIR", "GIT_NAMESPACE",
)


def run(root: Path, *arguments,
        stdin: str | None = None) -> subprocess.CompletedProcess | None:
    """One git command in `root`, with `stdin` as its input. None when git
    is not on PATH."""
    if arguments and arguments[0] in SIGNATURE_COMMANDS:
        arguments = (arguments[0], "--no-show-signature", *arguments[1:])
    elif arguments and arguments[0] == "status":
        arguments = (arguments[0], "--untracked-files=normal", *arguments[1:])
    environment = {key: value for key, value in os.environ.items()
                   if key not in REPO_ENV_KEYS}
    try:
        return subprocess.run(["git", *arguments], cwd=str(root),
                              capture_output=True, text=True,
                              env=environment, input=stdin)
    except OSError:
        return None


def ok(root: Path, *arguments) -> bool:
    """True when the command ran and succeeded."""
    result = run(root, *arguments)
    return result is not None and result.returncode == 0


def output(root: Path, *arguments) -> str | None:
    """The stripped stdout of a command that succeeded, else None."""
    result = run(root, *arguments)
    if result is None or result.returncode != 0:
        return None
    return result.stdout.strip()


def is_repository(root: Path) -> bool:
    return output(root, "rev-parse", "--is-inside-work-tree") == "true"
