"""The session folder of a hook. python-runner.bash starts Python in the plugin folder and gives
the folder of the session in MC_SESSION_DIR. A command-line call with no MC_SESSION_DIR keeps "."."""
import os
from pathlib import Path


def session_path(*parts) -> Path:
    """The parts joined to the session folder. An absolute part replaces the parts before it."""
    return Path(os.environ.get("MC_SESSION_DIR") or ".").joinpath(*(p or "" for p in parts))
