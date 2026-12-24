#!/usr/bin/env python3
"""Read and change the rtk setup of this machine. The skill rtk:setup runs it.

usage: rtk_setup.py status             the state of each item, and the next step. Changes nothing.
       rtk_setup.py install            puts the pinned rtk release in ~/.local/bin
       rtk_setup.py configure          installs the pipeline of the plugin with `rtk pipeline add`
       rtk_setup.py remove-old-hooks   removes the rtk hooks from the user settings, after a backup
       rtk_setup.py verify             gives rtk 2 sample calls and checks its answers

Each line of `status` is `<item>  <state>  <detail>`. The states: ok, missing, old, wrong, by-hand.
Exit 0: done. Exit 1: the step failed or `verify` found a fault. Exit 2: wrong arguments.
"""
import datetime
import hashlib
import io
import json
import os
import platform
import re
import shutil
import subprocess
import sys
import tarfile
import tempfile
from pathlib import Path

# The 1 pin of rtk (ADR-0005). A new version is a pull request that changes VERSION and each digest.
# The digests are those of the GitHub release. The edition `rtk-oss` is not used: see README.md, "License of rtk".
VERSION = "1.4.0"
DIGESTS = {
    "aarch64-apple-darwin": "fc29c0490326f1a165283f5cab5a33f41849f13f1b1aec9f163dcab4715c7044",
    "x86_64-apple-darwin": "f80213989170874ca32b41a719eeebd8060ed4ce625db27204714f1efdaccb62",
    "aarch64-unknown-linux-musl": "ecea6d948997175637c118f5a083353276cd7f5e9e83b14bf687083121473167",
    "x86_64-unknown-linux-musl": "de84bd34266d0bcf78b7a33c94e603611ad29df3eacf8cc24cec411466d141c9",
}
PIPELINE = Path(__file__).resolve().parents[1] / "pipelines" / "after-run.toml"
# Only a command that is nothing but the rtk hook. A longer command can do other work.
OLD_HOOK = re.compile(r"""["']?(?:[^\s"';|&]*/)?(?:rtk["']?\s+hook\s+claude|rtk-rewrite\.sh["']?)""")


class Stop(Exception):
    """A step cannot continue. The text goes to the person."""


def bin_dir():
    return Path.home() / ".local" / "bin"


def find_rtk():
    return shutil.which("rtk") or shutil.which("rtk", path=str(bin_dir()))


def run(args, text=None, env=None):
    try:
        return subprocess.run(args, input=text, capture_output=True, text=True, timeout=30, check=False, env=env)
    except (OSError, subprocess.TimeoutExpired) as error:
        raise Stop(f"`{' '.join(map(str, args))}` did not run: {error}") from error


def config_dir():
    if platform.system() == "Darwin":
        return Path.home() / "Library" / "Application Support" / "rtk"
    return Path(os.environ.get("XDG_CONFIG_HOME") or Path.home() / ".config") / "rtk"


def user_settings():
    return Path(os.environ.get("CLAUDE_CONFIG_DIR") or Path.home() / ".claude") / "settings.json"


def version_of(rtk):
    """The version as numbers, or None when the program is another `rtk`, such as Rust Type Kit."""
    found = re.fullmatch(r"rtk (\d+)\.(\d+)\.(\d+)\S*", run([rtk, "--version"]).stdout.strip())
    if not found or run([rtk, "hook", "claude", "--help"]).returncode != 0:
        return None
    return tuple(map(int, found.groups()))


def load(path):
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return {}
    except (OSError, ValueError) as error:
        raise Stop(f"cannot read {path}: {error}") from error
    if not isinstance(data, dict):
        raise Stop(f"{path} holds no JSON object")
    return data


def rtk_hooks(data):
    """Yield (event, group, hook, simple) for each hook of rtk. `simple` is true when the command does only that."""
    events = data.get("hooks")
    for event, groups in events.items() if isinstance(events, dict) else ():
        for group in groups if isinstance(groups, list) else ():
            hooks = group.get("hooks") if isinstance(group, dict) else None
            for hook in hooks if isinstance(hooks, list) else ():
                command = hook.get("command") if isinstance(hook, dict) else None
                if isinstance(command, str) and OLD_HOOK.search(command):
                    yield event, group, hook, bool(OLD_HOOK.fullmatch(command.strip()))


def path_item():
    if shutil.which("rtk"):
        return "ok", "the hooks and Claude find rtk"
    return "by-hand", f"{bin_dir()} is not on the PATH, so the hook compresses nothing. Add it in the shell profile."


def program_item():
    rtk = find_rtk()
    if not rtk:
        return "missing", f"install rtk {VERSION}"
    version = version_of(rtk)
    if version is None:
        return "wrong", f"{rtk} is another program with the name rtk"
    text = ".".join(map(str, version))
    if version < tuple(map(int, VERSION.split("."))):
        return "old", f"{rtk} is {text}, and the plugin needs {VERSION} or later"
    return "ok", f"{rtk} is {text}"


def pipeline_item():
    path = config_dir() / "pipelines" / PIPELINE.name
    if not path.is_file():
        return "missing", str(path)
    return ("ok" if path.read_bytes() == PIPELINE.read_bytes() else "old"), str(path)


def hooks_item():
    found = list(rtk_hooks(load(user_settings())))
    if not found:
        return "ok", f"no rtk hook in {user_settings()}"
    names = ", ".join(sorted({event for event, *_ in found}))
    if any(simple for *_, simple in found):
        return "wrong", f"{user_settings()} has {len(found)} rtk hook(s): {names}"
    return "by-hand", f"a longer command in {user_settings()} starts rtk: {names}"


def project_hooks():
    for name in ("settings.json", "settings.local.json"):
        path = Path.cwd() / ".claude" / name
        if path.resolve() != user_settings().resolve() and any(rtk_hooks(load(path))):
            yield path


def status():
    items = [("program", *program_item()), ("pipeline", *pipeline_item()), ("old-hooks", *hooks_item())]
    if find_rtk():
        items.insert(1, ("path", *path_item()))
    items += [("project-hooks", "by-hand", f"{path} has an rtk hook") for path in project_hooks()]
    for name, state, detail in items:
        print(f"{name:<14} {state:<8} {detail}")
    steps = {"program": "install", "pipeline": "configure", "old-hooks": "remove-old-hooks"}
    todo = [steps[name] for name, state, _ in items if state not in ("ok", "by-hand")]
    if "install" in todo and blocker():
        todo.remove("install")
        print(f"{'install':<14} {'by-hand':<8} {blocker()}")
    print(f"next: {' '.join(todo) or 'verify'}")


def target():
    machine = {"arm64": "aarch64", "amd64": "x86_64"}.get(platform.machine().lower(), platform.machine().lower())
    name = f"{machine}-{({'Darwin': 'apple-darwin', 'Linux': 'unknown-linux-musl'}).get(platform.system())}"
    if name not in DIGESTS:
        raise Stop(f"no pinned rtk for {platform.system()} {platform.machine()}. This plugin supports macOS and Linux.")
    return name


def download(url):
    curl = shutil.which("curl")
    if not curl:
        raise Stop("curl is not on the PATH")
    with tempfile.TemporaryDirectory() as folder:
        file = Path(folder) / "rtk.tar.gz"
        done = subprocess.run([curl, "-fsSL", "--proto", "=https", "--max-time", "120", "-o", str(file), url],
                              capture_output=True, text=True, check=False)
        if done.returncode != 0:
            raise Stop(f"the download of {url} failed: {done.stderr.strip()}")
        return file.read_bytes()


def blocker():
    """Why `install` cannot run, or None. It replaces only an rtk in its own place."""
    rtk = find_rtk()
    place = bin_dir() / "rtk"
    if rtk and Path(rtk) != place:
        return (f"{rtk} is there already. Update or remove it with the tool that installed it, "
                f"for example `brew upgrade rtk`. A second rtk in {place} could stay hidden behind it.")
    if place.exists() and version_of(str(place)) is None:
        return f"{place} is another program with the name rtk. Remove or rename it first."
    return None


def install():
    if blocker():
        raise Stop(blocker())
    place = bin_dir() / "rtk"
    name = target()
    url = f"https://github.com/rtk-ai/rtk/releases/download/v{VERSION}/rtk-{name}.tar.gz"
    data = download(url)
    digest = hashlib.sha256(data).hexdigest()
    if digest != DIGESTS[name]:
        raise Stop(f"the checksum of {url} is {digest}, not {DIGESTS[name]}. Nothing was installed.")
    with tarfile.open(fileobj=io.BytesIO(data), mode="r:gz") as archive:
        member = next((m for m in archive.getmembers() if m.isfile() and Path(m.name).name == "rtk"), None)
        stream = archive.extractfile(member) if member else None
        if stream is None:
            raise Stop(f"{url} holds no file rtk")
        program = stream.read()
    place.parent.mkdir(parents=True, exist_ok=True)
    replace(place, program, 0o755)
    if version_of(str(place)) != tuple(map(int, VERSION.split("."))):
        raise Stop(f"{place} is installed, but `rtk --version` does not say {VERSION}")
    print(f"installed: {place} ({VERSION}, checksum correct)")
    if path_item()[0] != "ok":
        print(f"still open: {path_item()[1]}")


def replace(path, data, mode):
    """Write next to the file and rename, so a stop leaves the old file complete."""
    handle, name = tempfile.mkstemp(dir=path.parent, prefix=f".{path.name}.")
    try:
        with os.fdopen(handle, "wb") as file:
            file.write(data)
        os.chmod(name, mode)
        os.replace(name, path)
    except BaseException:
        os.unlink(name)
        raise


def configure():
    state, detail = program_item()
    if state != "ok":
        raise Stop(f"rtk is not ready: {detail}")
    # --force accepts the notice of rtk about pipelines of other people, and replaces an old copy of this file.
    done = run([find_rtk(), "pipeline", "add", str(PIPELINE), "--force"])
    if done.returncode != 0 or pipeline_item()[0] != "ok":
        raise Stop(f"`rtk pipeline add` did not install the pipeline: {(done.stderr or done.stdout).strip()}")
    print(f"installed: {pipeline_item()[1]}")


def remove_old_hooks():
    path = user_settings().resolve()  # a link stays a link
    data = load(path)
    found = [entry for entry in rtk_hooks(data) if entry[3]]
    if not found:
        print("nothing to remove")
        return
    raw = path.read_bytes()
    for event, group, hook, _ in found:
        group["hooks"] = [other for other in group["hooks"] if other is not hook]
        if not group["hooks"]:
            data["hooks"][event] = [other for other in data["hooks"][event] if other is not group]
        if not data["hooks"][event]:
            del data["hooks"][event]
    if not data["hooks"]:
        del data["hooks"]
    backup = path.with_name(f"{path.name}.before-rtk-{datetime.datetime.now():%Y%m%d-%H%M%S-%f}")
    mode = path.stat().st_mode & 0o777
    replace(backup, raw, mode)
    indent = re.search(rb"\n([ \t]+)\S", raw)
    text = json.dumps(data, indent=indent.group(1).decode() if indent else None, ensure_ascii=False)
    replace(path, (text + ("\n" if raw.endswith(b"\n") else "")).encode("utf-8"), mode)
    for event, _, hook, _ in found:
        print(f"removed: {event}: {hook['command']}")
    print(f"backup: {backup}")


def ask_rtk(event, command, **more):
    """The answer of `rtk hook claude` to 1 sample call. The sample stays out of the history of the person."""
    call = {"session_id": "rtk-setup", "cwd": str(Path.home()), "permission_mode": "default", "hook_event_name": event,
            "tool_name": "Bash", "tool_use_id": "rtk-setup", "tool_input": {"command": command}, **more}
    with tempfile.TemporaryDirectory() as folder:
        env = {**os.environ, "RTK_DB_PATH": f"{folder}/h.db", "RTK_RECALL_DB": f"{folder}/r.db"}
        done = run([find_rtk(), "hook", "claude"], json.dumps(call), env)
    try:
        return json.loads(done.stdout).get("hookSpecificOutput", {}) if done.stdout.strip() else {}
    except ValueError as error:
        raise Stop(f"rtk gave an answer that is not JSON: {done.stdout[:200]}") from error


def verify():
    state, detail = program_item()
    if state != "ok":
        raise Stop(f"rtk is not ready: {detail}")
    answer = ask_rtk("PreToolUse", "git status")
    if answer:
        raise Stop(f"rtk still changes or decides a command: {json.dumps(answer)}. Run `rtk pipeline validate`.")
    print("ok: rtk changes no command")
    raw = "".join(f"src/file{n % 5}.py:{n}:def function_number_{n}(first, second):\n" for n in range(400))
    answer = ask_rtk("PostToolUse", "grep -rn def src",
                     tool_response={"stdout": raw, "stderr": "", "interrupted": False, "isImage": False})
    output = answer.get("updatedToolOutput")
    short = output.get("stdout") if isinstance(output, dict) else None
    if not short or len(short) >= len(raw):
        raise Stop("rtk did not compress the sample output. Run `rtk pipeline validate`.")
    print(f"ok: rtk compresses the output after the run ({len(raw)} to {len(short)} characters in the sample)")
    if path_item()[0] != "ok":
        raise Stop(path_item()[1])


COMMANDS = {"status": status, "install": install, "configure": configure,
            "remove-old-hooks": remove_old_hooks, "verify": verify}


def main(argv):
    if len(argv) != 1 or argv[0] not in COMMANDS:
        print(__doc__, file=sys.stderr)
        return 2
    try:
        COMMANDS[argv[0]]()
    except (Stop, OSError, tarfile.TarError) as error:
        print(f"stopped: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
