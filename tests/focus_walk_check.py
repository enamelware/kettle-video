# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Mario Carabotta

"""Walk the controller focus around Home in a real, headless Firefox (the
one-focus-setting refactor). Drives Home: the Menu button, the Continue watching
tiles, the tabs and the Movies list.

It goes between the Menu button, the tiles, the tabs and the list rows and
back, checking where each key lands, and above all where Down from the Menu
button returns. It checks that keys do nothing in the wrong place: A on the tabs
plays nothing, and X (which removes a tile at once) removes nothing on the
Menu button. It also taps a tile
and a tab while "Playing..." shows, and checks the focus stays on the film
playing.
Written before the keyboard code's three on/off switches became one setting,
and run before and after that change: every move must land where it did.

40 invented films (tests/home_shell_check.py) and two invented Continue
watching tiles, saved before the page opens. Playing is faked: the film is
"playing" for a few seconds so "Playing..." shows.

Run from the repo root:  python3 tests/focus_walk_check.py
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

from backend import library_index  # noqa: E402
from backend.server import make_handler  # noqa: E402
from tests.home_actions_check import TILES  # noqa: E402
from tests.home_shell_check import FILMS  # noqa: E402
from tests.loading_screen_check import UI_DIR, Marionette, free_port  # noqa: E402
from tests.test_parsed_library import TV_FILES  # noqa: E402
from tests.window_sizes import FIREFOX_FLAG, WINDOW, set_window  # noqa: E402

UP, DOWN, LEFT, RIGHT = "", "", "", ""
SPACE, X = " ", ""
PLAYING_S = 4

# Where the focus is, in one word: bar, tile:<id>, tab:<name>, row:<n> (the
# n-th row shown), or what else has it.
WHERE_JS = """
const visible = (el) => el && !el.hidden && getComputedStyle(el).display !== 'none' && !el.closest('[hidden]');
const a = document.activeElement;
const rows = [...document.querySelectorAll('.file-row')].filter(visible);
const confirm = document.getElementById('confirm-remove');
const menu = document.getElementById('home-menu');
let where = a ? a.tagName : 'none';
if (a && a.closest('#action-bar')) where = 'bar';
else if (a && a.classList.contains('continue-tile')) where = 'tile:' + a.dataset.id;
else if (a && a.closest('#tab-strip')) where = 'tab:' + a.dataset.tab;
else if (rows.includes(a)) where = 'row:' + rows.indexOf(a);
return {
  where,
  library: visible(document.getElementById('library')),
  loading: visible(document.getElementById('loading')),
  playing: visible(document.getElementById('playing-status')),
  confirmOpen: confirm.open && !confirm.dataset.closing,
  menuOpen: menu.open && !menu.dataset.closing,
};
"""

CENTRE_JS = """
const el = document.querySelector(arguments[0]);
const r = el.getBoundingClientRect();
return [Math.round(r.left + r.width / 2), Math.round(r.top + r.height / 2)];
"""


def state(m):
    return m.js(WHERE_JS)


def wait(m, predicate, timeout):
    end = time.time() + timeout
    while time.time() < end:
        s = state(m)
        if predicate(s):
            return s
        time.sleep(0.1)
    return state(m)


def press(m, key):
    m.press(key)
    time.sleep(0.3)
    return state(m)


def tap(m, selector):
    x, y = m.send("WebDriver:ExecuteScript", {"script": CENTRE_JS, "args": [selector]})["value"]
    m.send("WebDriver:PerformActions", {"actions": [{
        "type": "pointer", "id": "touch", "parameters": {"pointerType": "touch"},
        "actions": [
            {"type": "pointerMove", "x": x, "y": y, "origin": "viewport", "duration": 0},
            {"type": "pointerDown", "button": 0},
            {"type": "pointerUp", "button": 0},
        ],
    }]})
    m.send("WebDriver:ReleaseActions", {})
    time.sleep(0.3)
    return state(m)


def walk(m, played, removed, check):
    s = wait(m, lambda s: s["library"] and not s["loading"] and s["where"].startswith("tile:"), 30)
    check("Home opens on the first tile", s["where"] == "tile:tile-one", s)

    # The Menu button and back, from a tile.
    s = press(m, RIGHT)
    check("Right: the second tile", s["where"] == "tile:tile-two", s)
    s = press(m, UP)
    check("Up from a tile: the Menu button", s["where"] == "bar", s)
    s = press(m, LEFT)
    check("Left on the Menu button: still on it", s["where"] == "bar", s)
    s = press(m, X)
    check("X on the Menu button removes nothing", s["where"] == "bar" and not removed, [s, removed])
    s = press(m, DOWN)
    check("Down from the Menu button: back on the second tile", s["where"] == "tile:tile-two", s)

    # The tabs and back.
    s = press(m, DOWN)
    check("Down from a tile: the tabs", s["where"] == "tab:movies", s)
    s = press(m, SPACE)
    check("A on the tabs plays nothing", s["where"] == "tab:movies" and not s["playing"] and not played, [s, played])
    s = press(m, UP)
    check("Up from the tabs: the tile focused last", s["where"] == "tile:tile-two", s)
    s = press(m, UP)
    check("Up again: the Menu button", s["where"] == "bar", s)
    s = press(m, DOWN)
    check("Down from the Menu button: the same tile again", s["where"] == "tile:tile-two", s)

    # Into the list and back up.
    press(m, DOWN)
    s = press(m, DOWN)
    check("Down from the tabs: the first row", s["where"] == "row:0", s)
    press(m, DOWN)
    s = press(m, DOWN)
    check("Down twice more: the third row", s["where"] == "row:2", s)
    s = press(m, UP)
    check("Up: the second row", s["where"] == "row:1", s)
    s = press(m, UP)
    s = press(m, UP)
    check("Up from the first row: the tabs", s["where"] == "tab:movies", s)
    s = press(m, DOWN)
    check("Down from the tabs: back on the first row", s["where"] == "row:0", s)
    s = press(m, UP)
    s = press(m, UP)
    s = press(m, UP)
    check("Up from the tabs, then Up: the tile, then the Menu button", s["where"] == "bar", s)
    s = press(m, DOWN)
    check("Down from the Menu button: the tile it came through", s["where"] == "tile:tile-two", s)

    # A tap on a tab follows the focus there, and Down goes into the list.
    s = tap(m, '#tab-strip .tab[data-tab="movies"]')
    check("a tap on the Movies tab focuses it", s["where"] == "tab:movies", s)
    s = press(m, DOWN)
    check("Down after the tap: the row the list was on", s["where"] == "row:0", s)

    # While "Playing..." shows, a tap moves nothing.
    s = press(m, DOWN)
    s = press(m, SPACE)
    s = wait(m, lambda s: s["playing"], 3)
    check("A on the second row: Playing... shows", s["playing"] and s["where"] == "row:1" and len(played) == 1,
          [s, played])
    # The shelf is above the window now (the moving shelf work): moved back to
    # it as a finger would.
    m.js("window.scrollTo(0, 0); return true;")
    time.sleep(0.2)
    s = tap(m, ".continue-tile")
    check("a tap on a tile while Playing...: the focus stays on the film playing",
          s["where"] == "row:1" and len(played) == 1, [s, played])
    s = tap(m, '#tab-strip .tab[data-tab="movies"]')
    check("a tap on the tabs while Playing...: the focus stays on the film playing", s["where"] == "row:1", s)
    s = press(m, UP)
    check("Up while Playing...: nothing moves", s["where"] == "row:1", s)
    s = wait(m, lambda s: not s["playing"], PLAYING_S + 5)
    check("after Playing..., the focus is still on the film played", s["where"] == "row:1", s)
    s = press(m, UP)
    check("then Up moves on as usual", s["where"] == "row:0", s)


def run(env, profile, check):
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        for base, files in ((tmp / "Movies", FILMS), (tmp / "TV Shows", TV_FILES)):
            for rel in files:
                (base / rel).parent.mkdir(parents=True, exist_ok=True)
                (base / rel).write_bytes(b"")
        settings = {"movies_path": str(tmp / "Movies"), "tv_path": str(tmp / "TV Shows"),
                    "mpv_command": "mpv", "mpv_args": [], "data_dir": str(tmp / "data")}
        roots = {"movies": settings["movies_path"], "tv": settings["tv_path"]}
        index = library_index.full_scan(roots, None, lambda done, total: None)
        library_index.save(Path(settings["data_dir"]) / library_index.FILE_NAME, index)
        played = []
        removed = []
        playing_until = [0.0]

        httpd = ThreadingHTTPServer(("127.0.0.1", 0), None)
        port = httpd.server_address[1]
        base = make_handler(UI_DIR, tmp, settings, {"server": httpd}, port)

        class Handler(base):
            def log_message(self, format, *args):
                pass

            def _handle_mpv_status(self):
                self._send_json(HTTPStatus.OK, {"available": True})

            def _handle_continue(self):
                self._send_json(HTTPStatus.OK, {"items": TILES})

            def _handle_play(self):
                played.append(self._read_json_body())
                playing_until[0] = time.time() + PLAYING_S
                self._send_json(HTTPStatus.OK, {"started": True})

            def _handle_status(self):
                busy = time.time() < playing_until[0]
                self._send_json(HTTPStatus.OK, {"state": "playing" if busy else "idle",
                                                "last_result": {"ok": True}})

            def _handle_continue_remove(self):
                removed.append(self._read_json_body())
                self._send_json(HTTPStatus.OK, {"ok": True})

            def _handle_shutdown(self):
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
            m.send("WebDriver:Navigate", {"url": f"http://127.0.0.1:{port}/"})
            set_window(m, *WINDOW)
            walk(m, played, removed, check)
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
    results = []

    def check(text, ok, detail=None):
        results.append((text if ok or detail is None else f"{text}: {json.dumps(detail, default=str)}", bool(ok)))

    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
        home = Path(tmp) / "home"
        env = dict(os.environ, HOME=str(home), MOZ_HEADLESS="1")
        profile = home / ".var/app/org.mozilla.firefox/data/check-profile-focus-walk"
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
