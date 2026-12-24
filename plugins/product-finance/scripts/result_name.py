# /// script
# requires-python = ">=3.11"
# dependencies = []
# ///
"""Print the result file name for one run of an adopting command.

usage: uv run --quiet --directory ${CLAUDE_PLUGIN_ROOT} ${CLAUDE_PLUGIN_ROOT}/scripts/result_name.py <finished_at> <command> <subject> [run_id]
       uv run --quiet --directory ${CLAUDE_PLUGIN_ROOT} ${CLAUDE_PLUGIN_ROOT}/scripts/result_name.py run-id <value>
       uv run --quiet --directory ${CLAUDE_PLUGIN_ROOT} ${CLAUDE_PLUGIN_ROOT}/scripts/result_name.py now

The name is the one that result_file_name() of the checker
scripts/plugin_result/plugin_result_check.py builds. `now` prints the UTC
time to the second. `run-id` prints the value when it is a plain name, and exits 2 when it is not.
The run_id and the command part go into a file name and a folder name, so each must be a plain
name. Standard library only.
"""
import re
import sys
from datetime import datetime, timezone
from pathlib import Path

_NAME_TIME = re.compile(r"^(\d{4})-(\d{2})-(\d{2})T(\d{2}):(\d{2}):(\d{2})")
_SLUG_LIMIT = 40
_PLAIN = re.compile(r"[A-Za-z0-9._-]{1,64}")


def plain_name(value, what):
    """Return value when it is a plain name. fullmatch refuses a final new line, which $ would let through."""
    if not _PLAIN.fullmatch(value) or value in (".", ".."):
        raise ValueError(
            "%s is not a plain name (1 to 64 of A-Z, a-z, 0-9, '.', '_', '-'; not '.' or '..'): %r"
            % (what, value)
        )
    return value


def subject_slug(subject):
    slug = re.sub(r"[^a-z0-9]+", "-", subject.lower()).strip("-")
    slug = slug[:_SLUG_LIMIT].strip("-")
    return slug or "subject"


def command_part(command):
    parts = command.split(":")
    return plain_name("-".join(parts[1:]) if len(parts) > 1 else command, "the command part")


def result_name(finished_at, command, subject, run_id=None):
    match = _NAME_TIME.match(finished_at)
    if not match:
        raise ValueError("finished_at is not an ISO time: %r" % finished_at)
    stamp = "%s%s%sT%s%s%sZ" % match.groups()
    base = "%s-%s-%s" % (stamp, command_part(command), subject_slug(subject))
    if run_id is not None:
        base = "%s-%s" % (base, plain_name(run_id, "run_id"))
    return base + ".json"


def main(argv):
    if argv == ["now"]:
        print(datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"))
        return 0
    is_run_id_check = len(argv) == 2 and argv[0] == "run-id"
    if not is_run_id_check and len(argv) not in (3, 4):
        sys.stderr.write(__doc__)
        return 2
    try:
        print(plain_name(argv[1], "run_id") if is_run_id_check else result_name(*argv))
    except ValueError as err:
        sys.stderr.write("%s\n" % err)
        return 2
    return 0


if __name__ == "__main__":
    sys.dont_write_bytecode = True  # the import writes no cache file into the plugin folder
    sys.path.append(str(Path(__file__).resolve().parent))  # Python with -I does not look in this folder
    import caller_folder
    caller_folder.enter()
    sys.exit(main(sys.argv[1:]))
