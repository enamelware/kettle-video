# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Mario Carabotta

"""B while a video is starting, in a real headless Firefox (the cancelled start fix). Drives
Home (the Movies list and Continue watching) and a show's episodes. Not part
of the unit tests: it needs Firefox and takes about half a minute.

The backend is the real one, with a stand-in for an mpv that is slow to open
(tests/test_cancel_start.py). Until mpv's window opens the page still gets
the keys, so B there must cancel the start. From a film, an episode and a
Continue watching tile, checks that:

  - B never asks the app to quit, held or pressed twice
  - the slow mpv is gone
  - the screen is the one the video was chosen from, with the focus on it
  - no error shows, and the hint bar says Cancel, then what it said before
  - B before the backend has even answered cancels too
  - afterwards B does what it did before: back from the episodes, the menu
    on Home

Run from the repo root:  python3 tests/cancel_start_check.py
"""

import json
import os
import shutil
import subprocess
import sys
import tempfile
import threading
import time
from http import HTTPStatus
from http.server import ThreadingHTTPServer
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO))

from backend import continue_watching, library_index  # noqa: E402
from backend.server import make_handler  # noqa: E402
from tests.click_focus_check import DOWN, ENTER, PLAYING_JS, UP  # noqa: E402
from tests.held_key_check import RIGHT, hold  # noqa: E402
from tests.loading_screen_check import UI_DIR, Marionette, free_port  # noqa: E402
from tests.test_cancel_start import SLOW_MPV, running  # noqa: E402
from tests.test_parsed_library import MOVIE_FILES, TV_FILES  # noqa: E402
from tests.window_sizes import FIREFOX_FLAG, WINDOW, set_window  # noqa: E402

# How long the backend takes to answer in the "not answered yet" case.
SLOW_ANSWER_S = 1.5

STATE_JS = PLAYING_JS.replace("return {", """return {
  onTile: !!active && active.classList.contains('continue-tile'),
  menuOpen: document.getElementById('home-menu').open && !document.getElementById('home-menu').dataset.closing,""", 1)


def state(m):
    return m.js(STATE_JS)


def wait(m, predicate, timeout):
    end = time.time() + timeout
    while time.time() < end:
        s = state(m)
        if predicate(s):
            return s
        time.sleep(0.1)
    return state(m)


def start_slow(m, pids_file):
    """A on the focused item; the slow mpv's process numbers once it runs."""
    pids_file.unlink(missing_ok=True)
    m.press(ENTER)
    end = time.time() + 10
    while not pids_file.exists() and time.time() < end:
        time.sleep(0.05)
    return [int(pid) for pid in pids_file.read_text().split()]


def check_cancel(m, what, pids_file, quits, check, press_b):
    """Starts the focused item, presses B, and compares with the screen before."""
    before = state(m)
    pids = start_slow(m, pids_file)
    s = wait(m, lambda s: s["playing"], 5)
    check(f"{what}: it is starting, and the hint bar says B Cancel",
          s["playing"] and all(map(running, pids)) and s["backHint"] == "Cancel", s)
    press_b()
    s = wait(m, lambda s: not s["playing"], 10)
    time.sleep(0.5)  # Continue watching is read again
    s = state(m)
    check(f"{what}: B leaves the app open", quits == [], quits)
    check(f"{what}: the slow mpv is gone", not any(map(running, pids)), pids)
    check(f"{what}: the same screen, the focus on the same item, no error, the same hint", s == before,
          {"before": before, "after": s})


def check_all(m, pids_file, quits, answer_slowly, check):
    s = wait(m, lambda s: s["library"] and not s["loading"] and s["onTile"], 30)
    check("Home opens on the Continue watching tile", s["onTile"], s)

    def press():
        m.press("q")

    def press_twice():
        m.press("q")
        m.press("q")

    check_cancel(m, "a Continue watching tile", pids_file, quits, check, press)

    m.press(DOWN)
    m.press(DOWN)
    m.press(DOWN)
    check("on the second film", state(m)["focusedIndex"] == 1)
    check_cancel(m, "a film", pids_file, quits, check, press)
    check_cancel(m, "a film, B held", pids_file, quits, check, lambda: hold(m, "q"))
    check_cancel(m, "a film, B twice", pids_file, quits, check, press_twice)

    # B while the backend is still answering the play request.
    before = state(m)
    pids_file.unlink(missing_ok=True)
    answer_slowly.set()
    m.press(ENTER)
    time.sleep(0.3)
    m.press("q")
    time.sleep(SLOW_ANSWER_S + 0.5)
    answer_slowly.clear()
    s = wait(m, lambda s: not s["playing"], 10)
    time.sleep(0.5)
    s = state(m)
    left = [pid for pid in (pids_file.read_text().split() if pids_file.exists() else []) if running(pid)]
    check("B before the backend answered: cancelled, back on the film",
          s == before and quits == [] and not left, {"after": s, "quits": quits, "left": left})
    m.press(UP)
    check("then the arrows work again", state(m)["focusedIndex"] == 0)
    m.press("q")
    s = wait(m, lambda s: s["menuOpen"], 3)
    check("then B on Home opens the menu, as before", s["menuOpen"] and quits == [], s)
    m.press("q")
    wait(m, lambda s: not s["menuOpen"], 3)

    m.press(UP)
    m.press(RIGHT)
    wait(m, lambda s: s["selectedTab"] == "tv", 3)
    m.press(DOWN)
    m.press(ENTER)
    s = wait(m, lambda s: s["episodes"], 3)
    m.press(DOWN)
    s = state(m)
    check("in a show, on its second episode", s["episodes"] and s["focusedIndex"] == 1, s)
    check_cancel(m, "an episode", pids_file, quits, check, press)
    m.press("q")
    s = wait(m, lambda s: s["library"], 3)
    check("then B goes back from the episodes to the show, as before",
          s["library"] and not s["episodes"] and s["focusedIndex"] == 0 and quits == [], s)


def run(env, profile, check):
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        for base, files in ((tmp / "Movies", MOVIE_FILES), (tmp / "TV Shows", TV_FILES)):
            for rel in files:
                (base / rel).parent.mkdir(parents=True, exist_ok=True)
                (base / rel).write_bytes(b"")
        slow = tmp / "slow-mpv"
        slow.write_text(SLOW_MPV.format(python=sys.executable))
        slow.chmod(0o755)
        settings = {"movies_path": str(tmp / "Movies"), "tv_path": str(tmp / "TV Shows"),
                    "mpv_command": str(slow), "mpv_args": [], "resume": True, "keep_awake": False,
                    "data_dir": str(tmp / "data")}
        roots = {"movies": settings["movies_path"], "tv": settings["tv_path"]}
        index = library_index.full_scan(roots, None, lambda done, total: None)
        library_index.save(tmp / "data" / library_index.FILE_NAME, index)
        watching = continue_watching.ContinueWatching(tmp / "data", list(roots.values()), lambda line: None)
        watching.record_stop(continue_watching.locate(index, roots, "movies", MOVIE_FILES[2]), MOVIE_FILES[2],
                             {"position": 1800, "duration": 7200, "finished": False}, None, time.time())
        quits = []
        answer_slowly = threading.Event()

        httpd = ThreadingHTTPServer(("127.0.0.1", 0), None)
        port = httpd.server_address[1]
        httpd_ref = {"server": httpd}
        base = make_handler(UI_DIR, tmp, settings, httpd_ref, port)

        class Handler(base):
            def log_message(self, format, *args):
                pass

            def _handle_play(self):
                if answer_slowly.is_set():
                    time.sleep(SLOW_ANSWER_S)
                super()._handle_play()

            def _handle_shutdown(self):
                # Recorded only: the server keeps running.
                quits.append(True)
                self._send_json(HTTPStatus.OK, {"ok": True})

        httpd.RequestHandlerClass = Handler
        threading.Thread(target=httpd.serve_forever, daemon=True).start()
        mport = free_port()
        (profile / "user.js").write_text(
            f'user_pref("marionette.port", {mport});\n'
            'user_pref("browser.shell.checkDefaultBrowser", false);\n'
            'user_pref("browser.aboutwelcome.enabled", false);\n'
        )
        cmd = ["--headless", "--marionette", FIREFOX_FLAG, "--no-remote", "-profile", str(profile), "about:blank"]
        ff = subprocess.Popen(
            ["firefox", *cmd] if shutil.which("firefox") else ["flatpak", "run", "org.mozilla.firefox", *cmd],
            env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
        )
        m = None
        try:
            m = Marionette(mport)
            set_window(m, *WINDOW)
            m.send("WebDriver:Navigate", {"url": f"http://127.0.0.1:{port}/"})
            check_all(m, tmp / "pids", quits, answer_slowly, check)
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
            httpd_ref["finish_playback"]()
            httpd.shutdown()
            httpd.server_close()


def main():
    results = []

    def check(text, ok, detail=None):
        results.append((text if ok or detail is None else f"{text}: {json.dumps(detail, default=str)}", bool(ok)))

    # Firefox can still be writing its profile as it quits.
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
        home = Path(tmp) / "home"
        env = dict(os.environ, HOME=str(home), MOZ_HEADLESS="1")
        profile = home / ".var/app/org.mozilla.firefox/data/check-profile-cancel-start"
        profile.mkdir(parents=True)
        try:
            run(env, profile, check)
        except Exception as exc:  # report it as a failure
            results.append((f"could not run ({exc!r})", False))
    for text, ok in results:
        print(f"{'ok  ' if ok else 'FAIL'} {text}")
    failures = sum(not ok for _, ok in results)
    print("all good" if not failures else f"{failures} problem(s)")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
