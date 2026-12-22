# NOTES (moved from reference.md; a new note goes as a comment at its test case or function, not here)
# `sofa_live.py` (slice B of the sofa Board, spec `docs/superpowers/specs/2026-12-02-sofa-board-is-a-product-dashboard-with-its-own-server-and-live-artifact-design.md`, ADR-0024): the code that the live views of the floor and of the Board share.
# It names neither dashboard, and it imports only the standard library.
# `split_parts(text, limit)` cuts a text in parts whose document `{"n", "html"}`, as `write_parts` writes it, has at most `limit` bytes (PLAN-STORY-783: it counts the JSON escape of each character, never cuts inside a character, and raises `ValueError` when `limit` has no room for the next character), and `LIVE_PART_BYTES` (180 KiB) is the size of a part document.
# `digest16(text)` is the first 16 hex digits of the SHA-256.
# `write_parts(out_dir, parts, file_name)` writes each part as `json.dumps({"n", "html"})` in the file that `file_name(n)` names.
# `sse_event(name, data)` and `stream_events(handler, step, pause, beat_every)` are the server-sent events of a local live server: the headers, the loop, a comment line after 15 seconds with no byte, and a quiet end when the client goes away.
# `host_ok(handler, port)` is the `Host` check of the 2 local live servers: exactly 1 `Host` header, with the value `127.0.0.1:<port>` or `localhost:<port>`.
# `join_parts_js(collection, id_expr, what)` gives the lines of a live artifact page that read the parts into `parts`.
# `sofa-floor` loads it by its path (as it loads `sofa-state`) and keeps its names `LIVE_PART_BYTES` and `LIVE_ARTIFACT_JS`; the move changed no output of the floor.
# Tests: `../tests/test_sofa_live.py` and `../tests/test_floor_views.py`.
# END NOTES
"""The code that the live views of the sofa dashboards share: the floor (`sofa-floor`) and the Board (`sofa-board`).

It names neither dashboard. It holds only what both need to send a page its data while the page is open:

- the split of a document into parts that fit one document of the artifact database, and the digest of a document;
- the files that a writer sends to the artifact database (`write_parts`), and the batches that it sends
  them in (`plan_batches`);
- the server-sent events of a local live server (`sse_event`, `stream_events`), and its `Host` check (`host_ok`);
- the script of a live artifact page that joins the parts again (`join_parts_js`).

A dashboard keeps its own names (its collections, its state document, its file names) and passes them in. The move of this
code out of `sofa-floor` changes no output of the floor (spec
docs/superpowers/specs/2026-12-02-sofa-board-is-a-product-dashboard-with-its-own-server-and-live-artifact-design.md,
section 5, slice B). The script has no `.py` suffix in the callers' folder, so a caller loads this module by its path, as
`sofa-floor` loads `sofa-state`. The module imports only the standard library.
"""
import hashlib
import json
import os
import time

# The bytes of 1 part document as written (`{"n", "html"}` as JSON), not of its text: under 200,000 (criterion 87 of the
# floor) and under 262,144, the limit of 1 document of the database of a page (PLAN-STORY-783).
LIVE_PART_BYTES = 180 * 1024
# The limits of 1 `db_write_files` call of the claude-artifacts server: 960 KiB of documents and 50 files
# (PLAN-STORY-1283). A batch of parts holds at most 900 KiB of part documents (5 parts of LIVE_PART_BYTES) and at most
# 49 parts, so the state document of a floor of 1 batch fits in the same call under both limits (PLAN-STORY-784).
LIVE_CALL_BYTES = 960 * 1024
LIVE_CALL_FILES = 50
LIVE_BATCH_BYTES = LIVE_CALL_BYTES - 60 * 1024  # 900 KiB
LIVE_BATCH_WRITES = LIVE_CALL_FILES - 1

# A comment line that keeps a server-sent-events connection open when no event is due, and how often it is sent.
SSE_BEAT = b": beat\n\n"
SSE_BEAT_EVERY = 15.0


def plan_batches(sizes, max_bytes=LIVE_BATCH_BYTES, max_writes=LIVE_BATCH_WRITES):
    """The numbers of the parts in batches, in order. SIZES are the bytes of each part document. A batch holds at
    most MAX_WRITES parts and at most MAX_BYTES bytes. A part of more than MAX_BYTES raises ValueError."""
    batches, batch, total = [], [], 0
    for n, size in enumerate(sizes):
        if size > max_bytes:
            raise ValueError(f"part {n} has {size} bytes, more than {max_bytes}")
        if batch and (total + size > max_bytes or len(batch) == max_writes):
            batches.append(batch)
            batch, total = [], 0
        batch.append(n)
        total += size
    if batch:
        batches.append(batch)
    return batches


def split_parts(text, limit):
    """TEXT in parts whose document `json.dumps({"n": n, "html": part})`, as `write_parts` writes it, has at most LIMIT
    bytes (PLAN-STORY-783, decision 6). A character goes into the part while its JSON cost (the length of `json.dumps`
    of the character less the 2 quotes: 1, 2, 6 or 12) fits in LIMIT less the bytes of the document with no text. So a
    part never ends inside a character, and the parts joined are TEXT. A LIMIT with no room for the next character
    raises ValueError."""
    costs, parts, start = {}, [], 0
    while start < len(text):
        room = limit - len(json.dumps({"n": len(parts), "html": ""}))
        end, used = start, 0
        while end < len(text):
            ch = text[end]
            cost = costs.get(ch)
            if cost is None:
                cost = costs[ch] = len(json.dumps(ch)) - 2
            if used + cost > room:
                break
            used += cost
            end += 1
        if end == start:
            raise ValueError(f"a part document of {limit} bytes has no room for the next character")
        parts.append(text[start:end])
        start = end
    return parts


def digest16(text):
    """The digest of TEXT that names a version of a document: the first 16 hexadecimal digits of its SHA-256."""
    return hashlib.sha256(text.encode("utf-8")).hexdigest()[:16]


def write_parts(out_dir, parts, file_name):
    """Write each part as `{"n": <n>, "html": <part>}` to OUT_DIR, in the file that FILE_NAME(n) names. OUT_DIR is made
    when it is not there. It returns the file names, in the order of the parts."""
    os.makedirs(out_dir, exist_ok=True)
    names = []
    for n, part in enumerate(parts):
        name = file_name(n)
        with open(os.path.join(out_dir, name), "w", encoding="utf-8") as f:
            f.write(json.dumps({"n": n, "html": part}))  # the bytes that split_parts counts (PLAN-STORY-783, decision 7)
        names.append(name)
    return names


def host_ok(handler, port):
    """True when the request of HANDLER (a `BaseHTTPRequestHandler`) names the local server at PORT: exactly 1 `Host`
    header, with the value `127.0.0.1:<port>` or `localhost:<port>`. With 2 headers, the server cannot know which one
    the sender means."""
    hosts = handler.headers.get_all("Host") or []
    return len(hosts) == 1 and hosts[0] in (f"127.0.0.1:{port}", f"localhost:{port}")


def sse_event(name, data):
    """The bytes of 1 server-sent event: its NAME and DATA as 1 line of JSON."""
    return f"event: {name}\ndata: {json.dumps(data)}\n\n".encode("utf-8")


def stream_events(handler, step, pause=0.5, beat_every=SSE_BEAT_EVERY):
    """Serve 1 server-sent-events connection on HANDLER (a `BaseHTTPRequestHandler`) until the client goes away.

    It sends the headers, then loops: it calls `STEP(send)`, where `send(name, data)` writes 1 event and flushes; when no
    byte went out for more than BEAT_EVERY seconds it writes a comment line (`SSE_BEAT`); then it sleeps PAUSE seconds.
    A closed connection (`BrokenPipeError`, `ConnectionResetError`) ends the loop with no error."""
    handler.send_response(200)
    handler.send_header("Content-Type", "text/event-stream")
    handler.send_header("Cache-Control", "no-cache")
    handler.end_headers()

    last = [time.monotonic()]  # the time of the last byte that went out

    def send(name, data):
        handler.wfile.write(sse_event(name, data))
        handler.wfile.flush()
        last[0] = time.monotonic()

    try:
        while True:
            step(send)
            if time.monotonic() - last[0] > beat_every:
                handler.wfile.write(SSE_BEAT)
                handler.wfile.flush()
                last[0] = time.monotonic()
            time.sleep(pause)
    except (BrokenPipeError, ConnectionResetError):
        return


def join_parts_js(collection, id_expr="n", what="floor"):
    """The script lines of a live artifact page that read the parts of the document `s` (its state: `s.parts` is the
    number of parts) from the database `db` into the array `parts`, one document `COLLECTION/<id>` for each part. ID_EXPR
    is the JavaScript expression of the id of part `n` (the Board and the floor name a part with the digest
    of its text). A part
    that is not there says that WHAT is missing through `say` and returns, so a reader never shows half a document. The
    lines belong inside an `async function`, where `db`, `s` and `say` are defined."""
    return ("      var parts = [];\n"
            "      for (var n = 0; n < s.parts; n++) {\n"
            f"        var d = await db.doc('{collection}/' + {id_expr}).get();\n"
            "        var v = d.exists ? d.data() : null;\n"
            "        if (!v || typeof v.html !== 'string') { "
            f"say('A part of the {what} is missing; the next write repairs it.'); return; }}\n"
            "        parts.push(v.html);\n"
            "      }")
