# NOTES (moved from reference.md; a new note goes as a comment at its test case or function, not here)
# `slack_web.py`: the Slack Web API calls of `sofa-slack` and `sofa-people` (a module, not a command).
# It holds the base URL rule (`SOFA_SLACK_API`), the redirect stop, `slack_call`, and `slack_pages` with its limit of 50 pages and its stop on a repeated cursor.
# `slack-listen` also sends its app token to `apps.connections.open` through `slack_call`, not through the `WebClient` of the SDK, so the app token never follows a redirect (ADR-0022).
# A call that fails gives 1 line that starts with the Slack method: `<method>: Slack answered HTTP <code>` (no reason text, no header, no reply body) or `<method>: no answer from Slack (<class>)` (a time-out or another network error).
# The time-out is 20 seconds; `SOFA_SLACK_TIMEOUT` (a number of seconds greater than 0, a test setting) sets another value, and a bad value stops the call with exit 2.
# For an address on this computer (the test mode), `slack_call` uses no proxy, so the token does not go to a proxy in clear text; for `https://slack.com/api/` the proxy settings of the person stay.
# `Fail` is the one error class of both scripts.
# END NOTES
"""slack_web: the Slack Web API calls of sofa-slack, sofa-people and slack-listen.

The base URL is SOFA_SLACK_API (default https://slack.com/api/), so a test can use a fake API.
The bot token (and the app token of slack-listen) goes to that URL, so only https://slack.com/api/
and an http address on this computer (127.0.0.1, localhost, ::1) are allowed, and a redirect stops the call. slack_pages
follows next_cursor and stops with a failure after MAX_PAGES pages or a repeated cursor.

A call waits 20 seconds for an answer; SOFA_SLACK_TIMEOUT sets another number of seconds, so a test
can use 1 second. A call that fails gives 1 line that starts with the Slack method: "<method>: Slack
answered HTTP <code>" for an HTTP status, and "<method>: no answer from Slack (<class>)" for a
time-out or another network error. The line holds no token, no reason text and no reply body. For an
address on this computer (the test mode) the call uses no proxy, so the token does not go to a proxy
in clear text. For https://slack.com/api/ the proxy settings of the person stay.

A call that gets HTTP 429 waits the seconds of the header Retry-After (30 when the header is not there or is
not a whole number) and calls again, at most 2 times. A wait that is longer than SOFA_SLACK_MAX_WAIT seconds
(default 60; a number from 0 up, a test setting) fails at once. The last failure is the line of an HTTP error.
"""

import http.client
import json
import math
import os
import time
import urllib.error
import urllib.parse
import urllib.request

SLACK_API = "https://slack.com/api/"
LOOPBACK_HOSTS = ("127.0.0.1", "localhost", "::1")


class Fail(Exception):
    def __init__(self, message, code=1):
        super().__init__(message)
        self.code = code


def api_base():
    """The base URL of the Slack API. The token goes to this URL, so only Slack or this computer is allowed."""
    base = os.environ.get("SOFA_SLACK_API", SLACK_API)
    try:
        url = urllib.parse.urlsplit(base)
        host, port = url.hostname, url.port
    except ValueError:
        raise Fail(f"SOFA_SLACK_API is not a valid URL: {base!r}", 2)
    if base.rstrip("/") == SLACK_API.rstrip("/") and port is None:
        return SLACK_API
    if url.scheme == "http" and host in LOOPBACK_HOSTS and not url.username:
        return base
    raise Fail("SOFA_SLACK_API must be https://slack.com/api/ or an http address on this computer "
               "(127.0.0.1, localhost or ::1), because a token goes to it", 2)


class NoRedirect(urllib.request.HTTPRedirectHandler):
    """urllib keeps the Authorization header on a redirect, so a redirect would send the token to another host."""

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        raise Fail(f"Slack answered with a redirect (HTTP {code}). The call stops, because the token (bot or app) must go to 1 host only")


def call_timeout():
    """The time-out of 1 call in seconds: SOFA_SLACK_TIMEOUT, else 20."""
    value = os.environ.get("SOFA_SLACK_TIMEOUT", "20")
    try:
        seconds = float(value)
    except ValueError:
        seconds = 0.0
    if not (math.isfinite(seconds) and seconds > 0):
        raise Fail("SOFA_SLACK_TIMEOUT must be a number of seconds greater than 0", 2)
    return seconds


RETRY_AFTER_DEFAULT = 30
MAX_RETRIES = 2


def max_wait():
    """The longest wait for 1 Retry-After in seconds: SOFA_SLACK_MAX_WAIT, else 60."""
    value = os.environ.get("SOFA_SLACK_MAX_WAIT", "60")
    try:
        seconds = float(value)
    except ValueError:
        seconds = -1.0
    if not (math.isfinite(seconds) and seconds >= 0):
        raise Fail("SOFA_SLACK_MAX_WAIT must be a number of seconds from 0 up", 2)
    return seconds


def retry_after(headers):
    """The seconds of the Retry-After header of an HTTP 429, or RETRY_AFTER_DEFAULT."""
    value = (headers.get("Retry-After") or "").strip()
    return int(value) if value.isascii() and value.isdigit() else RETRY_AFTER_DEFAULT


SETUP_FIX = "Fix: type /sofa:setup, and do step 5a, item 6 (it installs the app again with the new scopes)"


class SlackError(Fail):
    """Slack answered with ok false. error is the error code of Slack."""

    def __init__(self, method, error, needed=""):
        if error == "missing_scope":
            needed_text = f" (needed: {needed})" if needed else ""
            super().__init__(f"{method}: {error}{needed_text}. {SETUP_FIX}")
        else:
            super().__init__(f"{method}: {error}")
        self.error = error


def slack_call(token, method, params=None, headers=None):
    """Call a Slack method with the bot token and return the JSON of the reply. When headers is a dict, the
    headers of the reply go into it, with lower case names."""
    base = api_base()
    seconds, longest_wait = call_timeout(), max_wait()
    req = urllib.request.Request(base.rstrip("/") + "/" + method, data=urllib.parse.urlencode(params or {}).encode(),
                                 method="POST", headers={"Authorization": f"Bearer {token}"})
    # An address on this computer is the test mode: no proxy, so the token does not go to a proxy in clear text.
    no_proxy = [urllib.request.ProxyHandler({})] if urllib.parse.urlsplit(base).hostname in LOOPBACK_HOSTS else []
    for attempt in range(MAX_RETRIES + 1):
        try:
            with urllib.request.build_opener(*no_proxy, NoRedirect).open(req, timeout=seconds) as resp:
                data = json.load(resp)
                if headers is not None:
                    headers.update({k.lower(): v for k, v in resp.headers.items()})
            break
        except urllib.error.HTTPError as e:  # first, because an HTTPError is also an OSError
            e.close()
            wait = retry_after(e.headers) if e.code == 429 else None
            if wait is None or attempt == MAX_RETRIES or wait > longest_wait:
                raise Fail(f"{method}: Slack answered HTTP {e.code}")
            time.sleep(wait)
        except (OSError, http.client.HTTPException, ValueError) as e:
            raise Fail(f"{method}: no answer from Slack ({type(e).__name__})")
    if not data.get("ok"):
        raise SlackError(method, data.get("error", "unknown error"), str(data.get("needed", "")))
    return data


MAX_PAGES = 50


def slack_pages(token, method, params, key):
    """Yield the items of the list KEY of each page of METHOD, and follow next_cursor. Stop with a failure after
    MAX_PAGES pages, and when Slack gives a cursor that was sent already."""
    cursor, sent = "", set()
    for _ in range(MAX_PAGES):
        page = slack_call(token, method, dict(params, cursor=cursor) if cursor else params)
        yield from page.get(key, [])
        cursor = (page.get("response_metadata") or {}).get("next_cursor", "")
        if not cursor:
            return
        if cursor in sent:
            raise Fail(f"{method}: Slack gave the same cursor 2 times; the search stops")
        sent.add(cursor)
    raise Fail(f"{method}: more than {MAX_PAGES} pages; the search stops")


def find_channel_id(token, name):
    """The ID of the channel NAME among the channels that the bot can see, or None."""
    params = {"types": "public_channel,private_channel", "limit": 1000, "exclude_archived": "true"}
    for channel in slack_pages(token, "conversations.list", params, "channels"):
        if channel.get("name") == name:
            return channel["id"]
    return None
