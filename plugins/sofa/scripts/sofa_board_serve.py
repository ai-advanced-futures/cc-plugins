"""The local live server of the sofa Board (slice E of the spec
`docs/superpowers/specs/2026-12-02-sofa-board-is-a-product-dashboard-with-its-own-server-and-live-artifact-design.md`,
section 4.5). The standard library only. `sofa-board serve` is its command line.

`Live` keeps the current data of the Board and decides what to read again at each tick:

- each tick (10 seconds): the head of `origin/main`, the running merge gates and the optional files of the configuration;
- each `refresh.server_s` (10 seconds by default): the Plan roadmap. Plan has no cheap marker of a change for the whole roadmap (its
  `history` is for 1 record), so the roadmap itself is the detector;
- each 60 seconds: GitHub (the pull requests and the request issues), in its own thread (`read_github`), so a slow read
  does not hold the tick.

It builds the data again only when something that it read changed, and it keeps the forecast by the digest of its inputs.
With `forecast_in_background`, a new forecast runs in 1 worker thread: the new data is published at once with the last
forecast, and the new forecast follows in a second update (PLAN-STORY-900).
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
    - `head()` gives `(short head, time of the head)`; `gate()` gives the running merge gates or None;
    - `files()` gives `(gates_doc, waiting_rows)`; `title()` gives the default title.

    GUARD(data) gives the kinds of the private values that the data holds; the data is not published when it gives any.
    CLOCK gives the time in seconds (a test passes its own)."""

    def __init__(self, cfg, src, guard=lambda data: [], clock=time.monotonic, github_every=GITHUB_EVERY,
                 forecast_in_background=False, forecast_later=None):
        self.cfg, self.src, self.guard, self.clock, self.github_every = cfg, src, guard, clock, github_every
        self.forecast_in_background = forecast_in_background
        self.forecast_later = forecast_later  # a callable (key, args) that runs the forecast out of the tick
        self.lock = threading.Lock()
        self.wake = threading.Event()  # set when the worker has a forecast, so run_loop ticks at once
        self.data = None
        self.digest = None
        self.version = 0
        self.error = None
        self.builds = 0
        self.memo = {}  # only the tick thread reads or changes it
        self._plan = self._github = self._key = None
        self._plan_at = self._github_at = None
        self._want = None  # the memo key of the forecast that the current data waits for
        self._job = None  # the newest projection that waits for the worker: (key, args)
        self._running = None  # the key of the projection that the worker runs now
        self._result = None  # a finished forecast that the tick did not take yet: (key, forecast)
        self._worker = None
        # the errors of the 2 other threads; a good tick keeps them in `error` until their own thread clears them
        self.github_error = None
        self.forecast_error = None

    def snapshot(self):
        """`(version, digest, data)` of the data now. The data is None before the first read."""
        with self.lock:
            return self.version, self.digest, self.data

    def plan_items(self):
        """The Plan items of the data now (`live-data` counts each story from them, PLAN-STORY-794)."""
        return self._plan[0]

    def tick(self):
        """One pass of the detectors. It returns True when it published new data or a new stamp. A failed read keeps the
        last data, sets `error` and returns False; a good pass clears `error`."""
        try:
            return self._tick()
        except Exception as e:  # a reader can fail in any way; the server must keep serving the last data
            with self.lock:
                self.error = str(e) if says_why(e) else "the read failed (%s)" % type(e).__name__
            return False

    def read_github(self):
        """Read GitHub when 60 seconds passed since the last read (serve runs it in its own thread, so a slow read does
        not hold the tick). A failed read keeps the last answer and sets `error`. It returns True when it read."""
        now = self.clock()
        with self.lock:
            due = self._github is None or now - self._github_at >= self.github_every
        if not due:
            return False
        try:
            github = self.src.github()
        except Exception as e:  # the same rule as a failed read of the tick
            with self.lock:
                self.github_error = str(e) if says_why(e) else "the read failed (%s)" % type(e).__name__
                self.error = self.github_error
            return False
        with self.lock:
            self._github, self._github_at = github, now
            self.github_error = None
        return True

    def _forecast_later(self, key, args):
        """Give the projection to the worker. The worker keeps 1 slot: a newer projection replaces a waiting one."""
        self._want = key
        with self.lock:
            if key == self._running:  # the worker runs it now: the waiting job is older, so drop it
                self._job = None
                return
            self._job = (key, args)
            if self._worker is None or not self._worker.is_alive():
                self._worker = threading.Thread(target=self._work, daemon=True)
                self._worker.start()

    def _work(self):
        while True:
            with self.lock:
                job, self._job = self._job, None
                if job is None:
                    self._worker = self._running = None
                    return
                self._running = job[0]
            key, args = job
            try:
                forecast = sofa_board.run_forecast(args)
            except Exception as e:  # the page keeps the last forecast; `error` says why until a forecast passes
                with self.lock:
                    self.forecast_error = "the forecast failed (%s)" % type(e).__name__
                    self.error = self.forecast_error
                self.wake.set()
                continue
            with self.lock:
                self._result = (key, forecast)
                self.forecast_error = None
            self.wake.set()

    def _take_result(self):
        """Put a finished forecast of the worker in the memo. True when it is the forecast that the current data waits for."""
        with self.lock:
            result, self._result = self._result, None
        if result is None:
            return False
        key, forecast = result
        self.memo.clear()
        self.memo[key] = forecast
        return key == self._want

    def _tick(self):
        now = self.clock()
        plan_due = self._plan is None or now - self._plan_at >= self.cfg["refresh"]["server_s"]
        if plan_due:
            plan = self.src.plan()
        else:
            plan = self._plan
        with self.lock:
            github = self._github
        if github is None:  # the first answer is read in the tick; after that, read_github reads it
            github = self.src.github()
        head, gate, files, ctx = self.src.head(), self.src.gate(), self.src.files(), self.src.context()
        if plan_due:
            self._plan, self._plan_at = plan, now
        with self.lock:
            if self._github is None:
                self._github, self._github_at = github, now
        forecast_ready = self._take_result()
        key = sofa_live.digest16(json.dumps([plan, github, head, gate, files, ctx], sort_keys=True, default=str))
        stamp = dt.datetime.now(dt.timezone.utc)
        if key == self._key and self.data is not None and not forecast_ready:
            if not plan_due:
                return False
            return self._publish(dict(self.data, asOf=stamp.isoformat()), self.digest)
        items, desc = plan
        prs, reqs, repo_url = github
        self._want = None
        later = self.forecast_later or (self._forecast_later if self.forecast_in_background else None)
        data = sofa_board.build_data(self.cfg, items, prs, desc, reqs, now=stamp, head=head[0], head_time=head[1],
                                     repo_url=repo_url, gate=gate, gates_doc=files[0], waiting_rows=files[1],
                                     title_default=self.src.title(), forecast_memo=self.memo,
                                     store_rows=ctx["store"], repo_files=ctx["tree"], release=ctx["release"],
                                     forecast_later=later)
        self.builds += 1
        data = json.loads(sofa_board.serialize(data))  # the scrub: no Slack form, no claim token
        kinds = self.guard(data)
        if kinds:
            raise sofa_board.BoardError("the data holds %s; it is not served" % ", ".join(kinds))
        self._key = key
        return self._publish(data, sofa_live.digest16(json.dumps(stable(data), sort_keys=True)))

    def _publish(self, data, digest):
        with self.lock:
            self.data, self.digest = data, digest
            self.error = self.github_error or self.forecast_error
            self.version += 1
        return True


def make_handler(live, port_of):
    """The handler class. PORT_OF() gives the port of the server (it is known after the bind)."""

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *args):
            return

        def reply(self, code, body, kind):
            self.send_response(code)
            self.send_header("Content-Type", kind)
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(body)

        def do_GET(self):
            if not sofa_live.host_ok(self, port_of()):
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
            elif path == "/favicon.ico":
                # No icon: 204 with no body. RFC 9110 section 8.6: a 204 has no Content-Length.
                self.send_response(204)
                self.send_header("Cache-Control", "no-store")
                self.end_headers()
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
        end = time.monotonic() + every
        while not stop.is_set() and time.monotonic() < end:  # STOP ends the wait within 0.2 s
            if live.wake.wait(min(0.2, max(0.0, end - time.monotonic()))):  # the worker sets it when a forecast is ready
                break
        live.wake.clear()


def run_github_loop(live, every, stop):
    """Read GitHub in its own thread until STOP is set (PLAN-STORY-900, decision 4)."""
    while not stop.is_set():
        live.read_github()
        stop.wait(every)
