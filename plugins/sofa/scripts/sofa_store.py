"""The 1 function that opens the state store for a read (PLAN-STORY-1310). The standard library only."""
import os
import pathlib
import sqlite3


# `mode=rw`, because the store uses WAL mode: after a clean close, the files `-wal` and `-shm` are gone, and the SQLite of
# the macOS /usr/bin/python3 cannot then open the store with a read-only mode ("unable to open database file").
# `query_only` refuses each write. `immutable=1` is not permitted, because it does not read the rows in `-wal`.
# The limit: the read changes no row. After a crash of a writer, the close of the read can move committed rows from `-wal`
# into `state.db`.
def open_read(path, timeout=5):
    """A connection that reads the state store PATH and refuses each write. It makes no missing file. Each error is a
    `sqlite3.Error`, because a script can load its own copy of this module, and 2 copies have 2 different classes."""
    con = sqlite3.connect(pathlib.Path(os.path.abspath(path)).as_uri() + "?mode=rw", uri=True, timeout=timeout)
    con.execute("PRAGMA query_only=ON")
    return con
