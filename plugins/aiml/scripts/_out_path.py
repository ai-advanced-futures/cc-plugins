"""The 1 output-path rule of the aiml plugin (STORY-377).

The 3 emitters, the 3 validators and feasibility_check.py call out_path_error.

A skill runs a script with a grant for the script only, so the grant cannot limit the value of the
output option. out_path_error limits it: the output file must be inside the folder `.aiml` of the current
directory. A `..`, an absolute path outside it, and a link to an outside folder are refused.
"""
from __future__ import annotations

import os


def out_path_error(flag: str, path) -> str | None:
    """Return one line of text when `path` is not inside the folder `.aiml` of the current directory, else None."""
    root = os.path.join(os.path.realpath("."), ".aiml")
    if os.path.realpath(path).startswith(root + os.sep):
        return None
    return f"error: {path}: {flag} must be a file inside the folder .aiml of the current directory"
