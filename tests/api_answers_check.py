# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Mario Carabotta

"""Every request in ui/js/api.js against a fake backend, in a real, headless
Firefox (the shared request helper work). Drives no screen: a blank page
loads api.js and calls each of its functions. Not part of the unit tests: it
needs Firefox.

For each call it records what the page sends (method, address, the "this is
JSON" header, the body, the time limit, the cache rule) and what the
function does with each answer, then compares both with the table below,
written from api.js before its requests shared one helper. So a function
that starts throwing where it used to read the answer (or the other way
round), loses its JSON header or its time limit, shows up here. The fake
backend answers every request the same way, case by case:

  ok          200 with a JSON answer shaped for the checks api.js makes
  other json  200 with a JSON answer of another shape
  error       500 with a JSON answer, as a refused request has
  busy        409 with a JSON answer, as a busy scan or update has
  not json    200 with an answer that isn't JSON
  silent      closes the connection without answering

Every function api.js exports must be in the table, so a new request gets
its row too. Run from the repo root:  python3 tests/api_answers_check.py
(--all lists every result; --print prints the table as it is today, to
paste here after a change that is meant to change it).
"""

import json
import os
import shutil
import subprocess
import sys
import tempfile
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO))

from tests.loading_screen_check import Marionette, free_port  # noqa: E402
from tests.window_sizes import FIREFOX_FLAG  # noqa: E402

MODES = ("ok", "other json", "error", "busy", "not json", "silent")
OK_ANSWER = {"ok": True, "available": True, "state": "idle"}

# The page: api.js loaded as a module, with fetch and AbortSignal.timeout
# wrapped to note what each call sends.
PAGE = """<!doctype html>
<meta charset="utf-8">
<title>api.js check</title>
<script>
  window.sent = [];
  const timeout = AbortSignal.timeout.bind(AbortSignal);
  AbortSignal.timeout = (ms) => { const s = timeout(ms); s.limitMs = ms; return s; };
  const realFetch = window.fetch.bind(window);
  window.fetch = (url, init = {}) => {
    const headers = new Headers(init.headers || {});
    window.sent.push({
      method: init.method || "GET", url: String(url),
      json: headers.get("Content-Type") === "application/json",
      headers: [...headers.keys()],
      body: init.body === undefined ? null : init.body,
      limit: init.signal ? (init.signal.limitMs || "signal") : null,
      cache: init.cache || null,
    });
    return realFetch(url, init);
  };
</script>
<script type="module">
  import * as api from "/js/api.js";
  window.api = api;
</script>
"""

# Each call, as JavaScript on `api`. Several calls of one function where its
# arguments change the request.
CALLS = [
    "getMpvStatus()",
    "lookForMpvAgain()",
    "getLibrary()",
    "getParsedLibrary()",
    "getParsedLibrary(3)",
    "startScan()",
    "removeMissing()",
    "getScanStatus()",
    "getDevInfo()",
    "checkForUpdates()",
    'startUpdate("9.9.9")',
    "startPull()",
    "cancelUpdate()",
    "listBranches()",
    'switchBranch("issue-1")',
    "backToMain()",
    'restoreData("b1")',
    "getUpdateStatus()",
    "takeUpdateNote()",
    "postSizeReadout({window_width: 640})",
    'play("movies", "Invented Film (2001).mkv")',
    'play("movies", null, "m1")',
    'resume("c1")',
    "cancelPlay()",
    "getContinue()",
    'removeContinue("c1")',
    "getStatus()",
    'reportWakeLock("held")',
    'reportTouch({pointer: "mouse"})',
    "shutdown()",
    "getOnboarding()",
    "findFolders()",
    'browseFolder("m1")',
    'browseFolder(null, "tv")',
    "closeBrowse()",
    'chooseFolders("m1", null)',
    "getScanResult()",
    "getSettings()",
    'getLicence("a b")',
    'chooseSettingsFolder("tv", "t1")',
]

# Runs one call and says what it sent and what it did with the answer.
CALL_JS = """
const [call, okAnswer] = arguments;
return (async () => {
window.sent = [];
let outcome;
try {
  const value = await (new Function("api", "return api." + call))(window.api);
  if (value === undefined) outcome = "returns nothing";
  else if (JSON.stringify(value) === okAnswer) outcome = "returns the answer";
  else outcome = "returns " + JSON.stringify(value);
} catch (err) {
  if (err.name === "TypeError") outcome = "throws: no answer";
  else if (err.name === "SyntaxError") outcome = "throws: not JSON";
  else outcome = "throws: " + err.message;
}
return {outcome, sent: window.sent};
})();
"""


def describe(sent):
    """One line for what a call sent: the first request (the browser may try a
    request that got no answer again)."""
    if not sent:
        return "nothing sent"
    s = sent[0]
    parts = [s["method"], s["url"]]
    if s["json"]:
        parts.append("json")
    others = [h for h in s["headers"] if h != "content-type"]
    if others:
        parts.append("headers=" + ",".join(others))
    if s["body"] is not None:
        parts.append(f"body={s['body']}")
    if s["limit"] is not None:
        parts.append(f"limit={s['limit']}")
    if s["cache"]:
        parts.append(f"cache={s['cache']}")
    return " ".join(parts)


ANSWER = "returns the answer"
NOTHING = "returns nothing"
NOT_JSON = "throws: not JSON"
NO_ANSWER = "throws: no answer"
OTHER = 'returns {"other":1}'
REFUSED = 'returns {"error":"refused","hint":"invented"}'
BUSY = 'returns {"busy":true}'
SHORT = {ANSWER: "ANSWER", NOTHING: "NOTHING", NOT_JSON: "NOT_JSON", NO_ANSWER: "NO_ANSWER",
         OTHER: "OTHER", REFUSED: "REFUSED", BUSY: "BUSY"}

# What each call sent and what it did with each answer (in MODES order),
# written from api.js before the shared request helper.
EXPECTED = {
    'getMpvStatus()': (
        'GET /api/mpv-status limit=30000',
        [ANSWER, 'throws: unexpected mpv status answer', 'throws: mpv status request failed: 500', 'throws: mpv status request failed: 409', NOT_JSON, NO_ANSWER],
    ),
    'lookForMpvAgain()': (
        'POST /api/mpv-status/look-again json limit=30000',
        [ANSWER, 'throws: unexpected mpv status answer', 'throws: mpv status request failed: 500', 'throws: mpv status request failed: 409', NOT_JSON, NO_ANSWER],
    ),
    'getLibrary()': (
        'GET /api/library',
        [ANSWER, OTHER, 'throws: library request failed: 500', 'throws: library request failed: 409', NOT_JSON, NO_ANSWER],
    ),
    'getParsedLibrary()': (
        'GET /api/library/parsed',
        [ANSWER, OTHER, 'throws: parsed library request failed: 500', 'throws: parsed library request failed: 409', NOT_JSON, NO_ANSWER],
    ),
    'getParsedLibrary(3)': (
        'GET /api/library/parsed?fixture=3',
        [ANSWER, OTHER, 'throws: parsed library request failed: 500', 'throws: parsed library request failed: 409', NOT_JSON, NO_ANSWER],
    ),
    'startScan()': (
        'POST /api/library/scan json',
        [ANSWER, OTHER, 'throws: scan request failed: 500', BUSY, NOT_JSON, NO_ANSWER],
    ),
    'removeMissing()': (
        'POST /api/library/remove-missing json',
        [ANSWER, OTHER, REFUSED, BUSY, NOT_JSON, NO_ANSWER],
    ),
    'getScanStatus()': (
        'GET /api/library/scan/status',
        [ANSWER, OTHER, 'throws: scan status request failed: 500', 'throws: scan status request failed: 409', NOT_JSON, NO_ANSWER],
    ),
    'getDevInfo()': (
        'GET /api/dev',
        [ANSWER, OTHER, 'throws: dev info request failed: 500', 'throws: dev info request failed: 409', NOT_JSON, NO_ANSWER],
    ),
    'checkForUpdates()': (
        'POST /api/updates/check json body={}',
        [ANSWER, OTHER, 'throws: update check failed: 500', 'throws: update check failed: 409', NOT_JSON, NO_ANSWER],
    ),
    'startUpdate("9.9.9")': (
        'POST /api/updates/install json body={"version":"9.9.9"}',
        [ANSWER, OTHER, 'throws: /api/updates/install failed: 500', BUSY, NOT_JSON, NO_ANSWER],
    ),
    'startPull()': (
        'POST /api/updates/pull json body={}',
        [ANSWER, OTHER, 'throws: /api/updates/pull failed: 500', BUSY, NOT_JSON, NO_ANSWER],
    ),
    'cancelUpdate()': (
        'POST /api/updates/cancel json body={}',
        [ANSWER, OTHER, 'throws: /api/updates/cancel failed: 500', BUSY, NOT_JSON, NO_ANSWER],
    ),
    'listBranches()': (
        'POST /api/branches/list json body={}',
        [ANSWER, OTHER, 'throws: /api/branches/list failed: 500', BUSY, NOT_JSON, NO_ANSWER],
    ),
    'switchBranch("issue-1")': (
        'POST /api/branches/switch json body={"branch":"issue-1"}',
        [ANSWER, OTHER, 'throws: /api/branches/switch failed: 500', BUSY, NOT_JSON, NO_ANSWER],
    ),
    'backToMain()': (
        'POST /api/branches/main json body={}',
        [ANSWER, OTHER, 'throws: /api/branches/main failed: 500', BUSY, NOT_JSON, NO_ANSWER],
    ),
    'restoreData("b1")': (
        'POST /api/branches/restore json body={"id":"b1"}',
        [ANSWER, OTHER, 'throws: /api/branches/restore failed: 500', BUSY, NOT_JSON, NO_ANSWER],
    ),
    'getUpdateStatus()': (
        'GET /api/updates/status cache=no-store',
        [ANSWER, OTHER, 'throws: update status failed: 500', 'throws: update status failed: 409', NOT_JSON, NO_ANSWER],
    ),
    'takeUpdateNote()': (
        'POST /api/updates/note json body={}',
        [ANSWER, OTHER, 'throws: /api/updates/note failed: 500', BUSY, NOT_JSON, NO_ANSWER],
    ),
    'postSizeReadout({window_width: 640})': (
        'POST /api/size-readout json body={"window_width":640}',
        [ANSWER, OTHER, 'throws: size readout request failed: 500', 'throws: size readout request failed: 409', NOT_JSON, NO_ANSWER],
    ),
    'play("movies", "Invented Film (2001).mkv")': (
        'POST /api/play json body={"source":"movies","path":"Invented Film (2001).mkv"} limit=10000',
        [ANSWER, OTHER, REFUSED, BUSY, NOT_JSON, NO_ANSWER],
    ),
    'play("movies", null, "m1")': (
        'POST /api/play json body={"source":"movies","id":"m1"} limit=10000',
        [ANSWER, OTHER, REFUSED, BUSY, NOT_JSON, NO_ANSWER],
    ),
    'resume("c1")': (
        'POST /api/play json body={"continue":"c1"} limit=10000',
        [ANSWER, OTHER, REFUSED, BUSY, NOT_JSON, NO_ANSWER],
    ),
    'cancelPlay()': (
        'POST /api/play/cancel json body={} limit=10000',
        [ANSWER, OTHER, 'throws: cancel request failed: 500', 'throws: cancel request failed: 409', NOT_JSON, NO_ANSWER],
    ),
    'getContinue()': (
        'GET /api/continue',
        [ANSWER, OTHER, 'throws: continue watching request failed: 500', 'throws: continue watching request failed: 409', NOT_JSON, NO_ANSWER],
    ),
    'removeContinue("c1")': (
        'POST /api/continue/remove json body={"id":"c1"}',
        [ANSWER, OTHER, 'throws: continue watching remove failed: 500', 'throws: continue watching remove failed: 409', NOT_JSON, NO_ANSWER],
    ),
    'getStatus()': (
        'GET /api/status limit=10000',
        [ANSWER, 'throws: unexpected status answer', 'throws: status request failed: 500', 'throws: status request failed: 409', NOT_JSON, NO_ANSWER],
    ),
    'reportWakeLock("held")': (
        'POST /api/wake-lock json body={"state":"held"}',
        [NOTHING, NOTHING, NOTHING, NOTHING, NOTHING, NOTHING],
    ),
    'reportTouch({pointer: "mouse"})': (
        'POST /api/touch-report json body={"pointer":"mouse"}',
        [NOTHING, NOTHING, NOTHING, NOTHING, NOTHING, NOTHING],
    ),
    'shutdown()': (
        'POST /api/shutdown json',
        [ANSWER, OTHER, REFUSED, BUSY, NOT_JSON, NO_ANSWER],
    ),
    'getOnboarding()': (
        'GET /api/onboarding limit=10000',
        [ANSWER, OTHER, 'throws: onboarding request failed: 500', 'throws: onboarding request failed: 409', NOT_JSON, NO_ANSWER],
    ),
    'findFolders()': (
        'GET /api/onboarding/folders',
        [ANSWER, OTHER, 'throws: folder search failed: 500', 'throws: folder search failed: 409', NOT_JSON, NO_ANSWER],
    ),
    'browseFolder("m1")': (
        'POST /api/onboarding/browse json body={"movies":"m1"}',
        [ANSWER, OTHER, 'throws: folder dialog failed: 500', 'throws: folder dialog failed: 409', NOT_JSON, NO_ANSWER],
    ),
    'browseFolder(null, "tv")': (
        'POST /api/onboarding/browse json body={"movies":null,"settings":"tv"}',
        [ANSWER, OTHER, 'throws: folder dialog failed: 500', 'throws: folder dialog failed: 409', NOT_JSON, NO_ANSWER],
    ),
    'closeBrowse()': (
        'POST /api/onboarding/browse/close json',
        [NOTHING, NOTHING, NOTHING, NOTHING, NOTHING, NO_ANSWER],
    ),
    'chooseFolders("m1", null)': (
        'POST /api/onboarding/choose json body={"movies":"m1","tv":null}',
        [ANSWER, OTHER, 'throws: folder choice failed: 500', 'throws: folder choice failed: 409', NOT_JSON, NO_ANSWER],
    ),
    'getScanResult()': (
        'GET /api/onboarding/result',
        [ANSWER, OTHER, 'throws: scan result failed: 500', 'throws: scan result failed: 409', NOT_JSON, NO_ANSWER],
    ),
    'getSettings()': (
        'GET /api/settings',
        [ANSWER, OTHER, 'throws: settings request failed: 500', 'throws: settings request failed: 409', NOT_JSON, NO_ANSWER],
    ),
    'getLicence("a b")': (
        'GET /api/settings/licence?id=a%20b',
        [ANSWER, OTHER, 'throws: licence request failed: 500', 'throws: licence request failed: 409', NOT_JSON, NO_ANSWER],
    ),
    'chooseSettingsFolder("tv", "t1")': (
        'POST /api/settings/folder json body={"kind":"tv","id":"t1"}',
        [ANSWER, OTHER, 'throws: folder change failed: 500', 'throws: folder change failed: 409', NOT_JSON, NO_ANSWER],
    ),
}


class FakeBackend(BaseHTTPRequestHandler):
    mode = "ok"
    page = PAGE.encode()
    api_js = (REPO / "ui" / "js" / "api.js").read_bytes()

    def log_message(self, *args):
        pass

    def _send(self, status, kind, body):
        self.send_response(status)
        self.send_header("Content-Type", kind)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def _answer(self):
        length = int(self.headers.get("Content-Length") or 0)
        if length:
            self.rfile.read(length)
        path = self.path.split("?")[0]
        if path == "/":
            return self._send(200, "text/html; charset=utf-8", self.page)
        if path == "/js/api.js":
            return self._send(200, "text/javascript; charset=utf-8", self.api_js)
        if not path.startswith("/api/"):
            return self._send(404, "text/plain", b"not here")
        mode = FakeBackend.mode
        if mode == "silent":
            self.close_connection = True
            return None
        if mode == "not json":
            return self._send(200, "text/html", b"<html>not json</html>")
        status, answer = {"ok": (200, OK_ANSWER),
                          "other json": (200, {"other": 1}),
                          "error": (500, {"error": "refused", "hint": "invented"}),
                          "busy": (409, {"busy": True})}[mode]
        return self._send(status, "application/json", json.dumps(answer).encode())

    do_GET = _answer
    do_POST = _answer


def observe():
    """{call: [request, outcome per mode]} and api.js's exported names."""
    httpd = ThreadingHTTPServer(("127.0.0.1", 0), FakeBackend)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    port = httpd.server_address[1]
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
        home = Path(tmp) / "home"
        profile = home / ".var/app/org.mozilla.firefox/data/check-profile-api"
        profile.mkdir(parents=True)
        mport = free_port()
        (profile / "user.js").write_text(
            f'user_pref("marionette.port", {mport});\n'
            'user_pref("browser.shell.checkDefaultBrowser", false);\n'
            'user_pref("browser.aboutwelcome.enabled", false);\n'
        )
        env = dict(os.environ, HOME=str(home), MOZ_HEADLESS="1")
        cmd = ["--headless", "--marionette", FIREFOX_FLAG, "--no-remote", "-profile", str(profile), "about:blank"]
        ff = subprocess.Popen(
            ["firefox", *cmd] if shutil.which("firefox") else ["flatpak", "run", "org.mozilla.firefox", *cmd],
            env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
        )
        m = None
        try:
            m = Marionette(mport)
            m.send("WebDriver:Navigate", {"url": f"http://127.0.0.1:{port}/"})
            end = time.time() + 15
            while not m.js("return !!window.api;") and time.time() < end:
                time.sleep(0.1)
            names = m.js("return Object.keys(window.api).sort();")
            seen = {call: [None, []] for call in CALLS}
            for mode in MODES:
                FakeBackend.mode = mode
                for call in CALLS:
                    got = m.send("WebDriver:ExecuteScript", {
                        "script": CALL_JS, "args": [call, json.dumps(OK_ANSWER, separators=(",", ":"))]})["value"]
                    if seen[call][0] is None:
                        seen[call][0] = describe(got["sent"])
                    elif seen[call][0] != describe(got["sent"]):
                        seen[call][0] += f" | {mode}: {describe(got['sent'])}"
                    seen[call][1].append(got["outcome"])
            return seen, names
        finally:
            if m is not None:
                try:
                    m.send("Marionette:Quit", {"flags": ["eForceQuit"]})
                except (OSError, RuntimeError, ValueError):
                    pass
            ff.terminate()
            try:
                ff.wait(timeout=15)
            except subprocess.TimeoutExpired:
                ff.kill()
            httpd.shutdown()
            httpd.server_close()


def main():
    try:
        seen, names = observe()
    except Exception as exc:
        print(f"FAIL could not run ({exc!r})")
        return 1
    if "--print" in sys.argv:
        print("EXPECTED = {")
        for call, (request, outcomes) in seen.items():
            shown = ", ".join(SHORT.get(o) or repr(o) for o in outcomes)
            print(f"    {call!r}: (\n        {request!r},\n        [{shown}],\n    ),")
        print("}")
        return 0
    results = []
    called = {call.split("(")[0] for call in CALLS}
    results.append((f"every function api.js exports is called: missing {sorted(set(names) - called)}",
                    set(names) <= called))
    for call, (request, outcomes) in seen.items():
        want = EXPECTED.get(call)
        if want is None:
            results.append((f"{call}: has a row in the table", False))
            continue
        results.append((f"{call} sends {want[0]}" if request == want[0]
                        else f"{call} sends {request}, not {want[0]}", request == want[0]))
        for mode, got, expected in zip(MODES, outcomes, want[1]):
            results.append((f"{call}, {mode}: {expected}" if got == expected
                            else f"{call}, {mode}: {got}, not {expected}", got == expected))
    for text, ok in results:
        if not ok or "--all" in sys.argv:
            print(f"{'ok  ' if ok else 'FAIL'} {text}")
    failures = sum(not ok for _, ok in results)
    print(f"{len(results) - failures} of {len(results)} as expected ({len(CALLS)} calls, {len(MODES)} answers each;"
          " --all lists them)")
    print("all good" if not failures else f"{failures} problem(s)")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
