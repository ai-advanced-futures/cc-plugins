"""The local live server of the sofa Board (slice E of the spec
`docs/superpowers/specs/2026-12-02-sofa-board-is-a-product-dashboard-with-its-own-server-and-live-artifact-design.md`,
section 4.5). The standard library only. `sofa-board serve` is its command line.

`Live` keeps the current data of the Board and decides what to read again at each tick:

- each tick (10 seconds): the head of `origin/main`, the merge-gate rows and the optional files of the configuration;
- each `refresh.server_s` (30 seconds): the Plan roadmap. Plan has no cheap marker of a change for the whole roadmap (its
  `history` is for 1 record), so the roadmap itself is the detector;
- each 60 seconds: GitHub (the pull requests and the request issues).

It builds the data again only when something that it read changed, and it keeps the forecast by the digest of its inputs.
When nothing changed it still gives the data a new `asOf` after each read of Plan, so the page can tell a quiet Board from a
stopped server (the page marks data older than 2 minutes). A read that fails keeps the last data and records the error.

`make_handler` serves `/` (the page with the `events` adapter), `/events` (the `snapshot` event: JSON `{digest, data}`, sent
when a client connects and when the data or its stamp changes) and `/data.json`. It answers only a request whose `Host` is
the address of the server, so a web page of another site cannot read the Board through the browser of the person.
"""
import datetime as dt
import importlib.machinery
import importlib.util
import json
import os
import threading
import time
from http.server import BaseHTTPRequestHandler
from urllib.parse import urlsplit

HERE = os.path.dirname(os.path.realpath(__file__))
GITHUB_EVERY = 60.0
TICK_EVERY = 10.0


def _load(name, file):
    loader = importlib.machinery.SourceFileLoader(name, os.path.join(HERE, file))
    module = importlib.util.module_from_spec(importlib.util.spec_from_loader(name, loader))
    loader.exec_module(module)
    return module


sofa_live = _load("sofa_live", "sofa_live.py")
sofa_board = _load("sofa_board", "sofa_board.py")


def stable(data):
    """DATA with the fields that change at each stamp (`asOf`, the start of the forecast) fixed, so a digest of it changes
    only when the content changes."""
    d = dict(data, asOf="")
    if isinstance(d.get("forecast"), dict):
        d["forecast"] = dict(d["forecast"], startedAt="")
    return d


# The errors whose text is written for the reader: a BoardError, and a PlanFailure (a fixed text of sofa_plan.py). They are
# found by name, because the command loads its own copy of each module, so an `isinstance` with the class of this module
# is false for an error that the readers of the command raise.
SAYS_WHY = ("BoardError", "PlanFailure")


def says_why(error):
    return any(c.__name__ in SAYS_WHY for c in type(error).__mro__)


class Live:
    """The current data of the Board. SRC gives the readers:

    - `plan()` gives `(items, describe)`; `github()` gives `(prs, requests, repo_url)`;
    - `head()` gives `(short head, time of the head)`; `gate()` gives the merge gate or None;
    - `files()` gives `(gates_doc, waiting_rows)`; `title()` gives the default title.

    GUARD(data) gives the kinds of the private values that the data holds; the data is not published when it gives any.
    CLOCK gives the time in seconds (a test passes its own)."""

    def __init__(self, cfg, src, guard=lambda data: [], clock=time.monotonic, github_every=GITHUB_EVERY):
        self.cfg, self.src, self.guard, self.clock, self.github_every = cfg, src, guard, clock, github_every
        self.lock = threading.Lock()
        self.data = None
        self.digest = None
        self.version = 0
        self.error = None
        self.builds = 0
        self.memo = {}
        self._plan = self._github = self._key = None
        self._plan_at = self._github_at = None

    def snapshot(self):
        """`(version, digest, data)` of the data now. The data is None before the first read."""
        with self.lock:
            return self.version, self.digest, self.data

    def tick(self):
        """One pass of the detectors. It returns True when it published new data or a new stamp. A failed read keeps the
        last data, sets `error` and returns False; a good pass clears `error`."""
        try:
            return self._tick()
        except Exception as e:  # a reader can fail in any way; the server must keep serving the last data
            with self.lock:
                self.error = str(e) if says_why(e) else "the read failed (%s)" % type(e).__name__
            return False

    def _tick(self):
        now = self.clock()
        plan_due = self._plan is None or now - self._plan_at >= self.cfg["refresh"]["server_s"]
        if plan_due:
            plan = self.src.plan()
        else:
            plan = self._plan
        github_due = self._github is None or now - self._github_at >= self.github_every
        github = self.src.github() if github_due else self._github
        head, gate, files, ctx = self.src.head(), self.src.gate(), self.src.files(), self.src.context()
        if plan_due:
            self._plan, self._plan_at = plan, now
        if github_due:
            self._github, self._github_at = github, now
        key = sofa_live.digest16(json.dumps([plan, github, head, gate, files, ctx], sort_keys=True, default=str))
        stamp = dt.datetime.now(dt.timezone.utc)
        if key == self._key and self.data is not None:
            if not plan_due:
                return False
            return self._publish(dict(self.data, asOf=stamp.isoformat()), self.digest)
        items, desc = plan
        prs, reqs, repo_url = github
        data = sofa_board.build_data(self.cfg, items, prs, desc, reqs, now=stamp, head=head[0], head_time=head[1],
                                     repo_url=repo_url, gate=gate, gates_doc=files[0], waiting_rows=files[1],
                                     title_default=self.src.title(), forecast_memo=self.memo,
                                     store_rows=ctx["store"], repo_files=ctx["tree"], release=ctx["release"])
        self.builds += 1
        data = json.loads(sofa_board.serialize(data))  # the scrub: no Slack form, no claim token
        kinds = self.guard(data)
        if kinds:
            raise sofa_board.BoardError("the data holds %s; it is not served" % ", ".join(kinds))
        self._key = key
        return self._publish(data, sofa_live.digest16(json.dumps(stable(data), sort_keys=True)))

    def _publish(self, data, digest):
        with self.lock:
            self.data, self.digest, self.error = data, digest, None
            self.version += 1
        return True


def make_handler(live, port_of):
    """The handler class. PORT_OF() gives the port of the server (it is known after the bind)."""

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *args):
            return

        def host_ok(self):
            return (self.headers.get("Host") or "") in ("127.0.0.1:%d" % port_of(), "localhost:%d" % port_of())

        def reply(self, code, body, kind):
            self.send_response(code)
            self.send_header("Content-Type", kind)
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(body)

        def do_GET(self):
            if not self.host_ok():
                self.send_error(403)
                return
            path = urlsplit(self.path).path
            version, digest, data = live.snapshot()
            if path in ("/", "/index.html", "/board.html"):
                if data is None:
                    self.send_error(503)
                    return
                self.reply(200, sofa_board.build_page(data, adapter="events").encode("utf-8"), "text/html; charset=utf-8")
            elif path == "/data.json":
                if data is None:
                    self.send_error(503)
                    return
                self.reply(200, sofa_board.data_lines(data).encode("utf-8"), "application/json")
            elif path == "/events":
                seen = {"version": -1}

                def step(send):
                    v, d, current = live.snapshot()
                    if current is not None and v != seen["version"]:
                        send("snapshot", {"digest": d, "data": current})
                        seen["version"] = v

                sofa_live.stream_events(self, step, pause=1.0)
            else:
                self.send_error(404)

        def do_POST(self):
            self.send_error(405)

    return Handler


def run_loop(live, every, stop, report=lambda message: None):
    """Tick until STOP (a `threading.Event`) is set. REPORT(message) is called when the error changes."""
    last = None
    while not stop.is_set():
        live.tick()
        if live.error != last:
            last = live.error
            if last:
                report(last)
        stop.wait(every)
