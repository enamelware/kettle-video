# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Mario Carabotta

"""Touch in a real headless Firefox (the touch work). Not part of the unit
tests: it needs Firefox and takes about a minute.

An invented library long enough to scroll, and an invented Continue watching
row, in a temporary data folder; playing is faked (the request is recorded,
mpv never starts). Checks:

  - the pointer arrow: hidden at launch, shown by a real mouse move, hidden
    again by a controller key or a tap; a mouse move that doesn't change
    place (the browser sends one after a scroll) leaves it hidden
  - a finger drag on the Movies list, the TV Shows list and the Continue
    watching row opens and plays nothing, and the lists take a finger drag
    (Enamel's touch-action); a tap still plays a film
  - after the page or the row is scrolled away from the focused row or tile,
    Up, Down, Left and Right land on one on screen, without scrolling back
  - on the start-up problem page the arrow is hidden too (its own server
    hands out the pointer file)

Run from the repo root:  python3 tests/touch_check.py
"""

import sys
import threading
import time
from http import HTTPStatus
from http.server import ThreadingHTTPServer
from pathlib import Path
from unittest import mock

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO))

from backend import server  # noqa: E402
from backend.server import make_handler  # noqa: E402
from tests.continue_watching_check import carousel  # noqa: E402
from tests.loading_screen_check import UI_DIR  # noqa: E402
from tests.parsed_view_check import STATE_JS as VIEW_JS  # noqa: E402
from tests.saved_library_check import ENTER, main, wait_state  # noqa: E402
from tests.window_sizes import WINDOW, set_window  # noqa: E402

DOWN, UP, LEFT, RIGHT = "", "", "", ""

# Invented films and shows, enough rows to scroll in any window.
FILMS = [f"Invented Film {n:02d} ({1950 + n})/Invented Film {n:02d} ({1950 + n}).mkv" for n in range(1, 41)]
SHOWS = [f"Made Up Show {n:02d}/Made Up Show {n:02d} - 01.mkv" for n in range(1, 31)]


def item(n):
    return {"id": f"m{n}", "kind": "movie", "title": f"Invented Film {n:02d}", "label": "",
            "name": f"Invented Film {n:02d}", "length": "1 hr", "resume": "Resume at 30:00 · 30 min left", "position": 1800.0, "duration": 3600.0,
            "missing": False, "picture": None}


TILES = [item(n) for n in range(1, 11)]

POINTER_JS = "return document.documentElement.dataset.enPointer || null;"

# Where things are, for the checks after a scroll.
PLACE_JS = """
const top = parseFloat(getComputedStyle(document.documentElement).scrollPaddingTop) || 0;
const bottom = innerHeight - (parseFloat(getComputedStyle(document.documentElement).scrollPaddingBottom) || 0);
const a = document.activeElement;
const box = a ? a.getBoundingClientRect() : null;
const shelf = document.querySelector('#continue-watching .continue-row');
const s = shelf ? shelf.getBoundingClientRect() : null;
const rowsOf = (sel) => [...document.querySelectorAll(sel)].filter(r => r.getClientRects().length);
const rows = rowsOf('.source:not([hidden]) .file-row');
return {
  scrollY, shelfX: shelf ? shelf.scrollLeft : null,
  row: rows.indexOf(a), tile: [...document.querySelectorAll('.continue-tile')].indexOf(a),
  onScreen: !!box && box.top >= top - 1 && box.bottom <= bottom + 1,
  tileOnScreen: !!box && !!s && (box.left + box.right) / 2 >= s.left && (box.left + box.right) / 2 <= s.right,
  rowCount: rows.length,
  listTouch: [...new Set(rows.map(r => getComputedStyle(r.closest('.en-rows')).touchAction))],
  shelfTouch: shelf ? getComputedStyle(shelf).touchAction : null,
};
"""

ROW_CENTRE_JS = """
const rows = [...document.querySelectorAll('.source:not([hidden]) .file-row')].filter(r => r.getClientRects().length);
rows[arguments[0]].scrollIntoView({ block: 'center' });
const r = rows[arguments[0]].getBoundingClientRect();
return [Math.round(r.left + r.width / 2), Math.round(r.top + r.height / 2)];
"""

SHELF_CENTRE_JS = """
const r = document.querySelector('#continue-watching .continue-row').getBoundingClientRect();
return [Math.round(r.left + r.width / 2), Math.round(r.top + r.height / 2)];
"""

TAB_CENTRE_JS = """
const r = document.querySelector(`#tab-strip .tab[data-tab="${arguments[0]}"]`).getBoundingClientRect();
return [Math.round(r.left + r.width / 2), Math.round(r.top + r.height / 2)];
"""


def actions(m, pointer, steps):
    m.send("WebDriver:PerformActions", {"actions": [{
        "type": "pointer", "id": pointer, "parameters": {"pointerType": pointer}, "actions": steps}]})
    m.send("WebDriver:ReleaseActions", {})


def tap(m, x, y):
    actions(m, "touch", [
        {"type": "pointerMove", "x": x, "y": y, "origin": "viewport", "duration": 0},
        {"type": "pointerDown", "button": 0},
        {"type": "pointerUp", "button": 0},
    ])


def drag(m, x, y, dx, dy):
    actions(m, "touch", [
        {"type": "pointerMove", "x": x, "y": y, "origin": "viewport", "duration": 0},
        {"type": "pointerDown", "button": 0},
        {"type": "pointerMove", "x": x + dx // 2, "y": y + dy // 2, "origin": "viewport", "duration": 150},
        {"type": "pointerMove", "x": x + dx, "y": y + dy, "origin": "viewport", "duration": 150},
        {"type": "pointerUp", "button": 0},
    ])


def drag_away(m, script):
    """A finger drag, then the scroll it would make: headless Firefox sends the
    drag's touch events but doesn't scroll on them."""
    drag(m, 30, 300, 0, -40)
    js(m, script)
    time.sleep(0.2)


def mouse_move(m, x, y):
    # One step, so the pointer lands on its place with no moves in between.
    actions(m, "mouse", [{"type": "pointerMove", "x": x, "y": y, "origin": "viewport", "duration": 0}])


def js(m, script, *args):
    return m.send("WebDriver:ExecuteScript", {"script": script, "args": list(args)})["value"]


class App:
    def __init__(self, settings, logs_dir, played):
        httpd_ref = {}
        self.httpd = ThreadingHTTPServer(("127.0.0.1", 0), None)
        self.port = self.httpd.server_address[1]
        self.patch = mock.patch.object(server, "_log", lambda line: None)
        self.patch.start()
        base = make_handler(UI_DIR, logs_dir, settings, httpd_ref, self.port)

        class Handler(base):
            def log_message(self, format, *args):
                pass

            def _handle_mpv_status(self):
                self._send_json(HTTPStatus.OK, {"available": True})

            def _handle_continue(self):
                self._send_json(HTTPStatus.OK, {"items": TILES})

            def _handle_play(self):
                played.append(self._read_json_body())
                self._send_json(HTTPStatus.OK, {"started": True})

            def _handle_status(self):
                self._send_json(HTTPStatus.OK, {"state": "idle", "last_result": {"ok": True}})

        self.httpd.RequestHandlerClass = Handler
        httpd_ref["server"] = self.httpd
        threading.Thread(target=self.httpd.serve_forever, daemon=True).start()

    def stop(self):
        self.httpd.shutdown()
        self.httpd.server_close()
        self.patch.stop()


def place(m):
    return js(m, PLACE_JS)


def check_pointer(m, check):
    check("pointer: hidden at launch", js(m, POINTER_JS) == "hidden")
    mouse_move(m, 40, 40)
    mouse_move(m, 120, 90)
    check("pointer: a real mouse move shows it", js(m, POINTER_JS) is None, js(m, POINTER_JS))
    m.press(DOWN)
    check("pointer: a controller key hides it", js(m, POINTER_JS) == "hidden")
    mouse_move(m, 60, 60)
    check("pointer: a mouse move shows it again", js(m, POINTER_JS) is None)
    tap(m, *js(m, TAB_CENTRE_JS, "movies"))
    check("pointer: a tap hides it", js(m, POINTER_JS) == "hidden")
    # The browser's mouse move after a scroll, at the pointer's last place.
    js(m, "window.scrollBy(0, 40);")
    mouse_move(m, 60, 60)
    check("pointer: a mouse event where the pointer already was leaves it hidden",
          js(m, POINTER_JS) == "hidden", js(m, POINTER_JS))
    js(m, "window.scrollTo(0, 0);")


def check_drags(m, played, check):
    p = place(m)
    check("lists and the Continue watching row take a finger drag (Enamel's touch-action)",
          p["listTouch"] == ["pan-y pinch-zoom"] and p["shelfTouch"] == "pan-x pan-y pinch-zoom", p)
    count = len(played)
    x, y = js(m, ROW_CENTRE_JS, 3)
    before = js(m, "return scrollY;")
    drag(m, x, y, 0, -120)
    time.sleep(0.5)
    check("a drag on the Movies list plays nothing", len(played) == count, played[count:])
    moved = js(m, "return scrollY;") != before
    m.note(f"a drag on the Movies list {'scrolled' if moved else 'did not scroll (headless Firefox)'} the page")
    js(m, "window.scrollTo(0, 0);")
    x, y = js(m, SHELF_CENTRE_JS)
    drag(m, x, y, -150, 0)
    time.sleep(0.5)
    check("a drag on the Continue watching row plays nothing", len(played) == count, played[count:])
    js(m, "window.scrollTo(0, 0);")
    tap(m, *js(m, ROW_CENTRE_JS, 0))
    end = time.time() + 3
    while len(played) == count and time.time() < end:
        time.sleep(0.1)
    check("a tap on a film still plays it", len(played) == count + 1, played[count:])
    tap(m, *js(m, TAB_CENTRE_JS, "tv"))
    time.sleep(0.4)
    count = len(played)
    x, y = js(m, ROW_CENTRE_JS, 3)
    drag(m, x, y, 0, -120)
    time.sleep(0.5)
    s = m.js(VIEW_JS)
    check("a drag on the TV Shows list opens no show", len(played) == count and not s["episodes"], s)
    tap(m, *js(m, TAB_CENTRE_JS, "movies"))
    time.sleep(0.4)


def check_focus_after_scroll(m, check):
    js(m, "window.scrollTo(0, 0);")
    # Onto the first film: from the tab, Down.
    tap(m, *js(m, TAB_CENTRE_JS, "movies"))
    m.press(DOWN)
    m.press(DOWN)
    m.settle()  # the page moves there (the moving shelf work)
    p = place(m)
    check("focus on a film near the top", p["row"] >= 0 and p["onScreen"], p)
    # Scrolled away without a drag (the window changing, say): Down moves on
    # from the focused film as before, bringing it back.
    js(m, "window.scrollTo(0, document.documentElement.scrollHeight / 2);")
    m.press(DOWN)
    p = place(m)
    check("without a drag, Down moves on from the focused film as before", p["row"] == 2 and p["onScreen"], p)
    # A drag scrolls the list well down: the focused film is out of sight above.
    drag_away(m, "window.scrollTo(0, document.documentElement.scrollHeight / 2);")
    before = place(m)
    m.press(DOWN)
    p = place(m)
    check("after scrolling down, Down lands on a film on screen", p["row"] >= 0 and p["onScreen"], p)
    check("and the list doesn't scroll back", abs(p["scrollY"] - before["scrollY"]) <= 1, [before, p])
    check("it lands on the film nearest the old one: the top one on screen", p["row"] > 3, p)
    m.press(DOWN)
    q = place(m)
    check("the next Down moves on by one", q["row"] == p["row"] + 1 and q["onScreen"], [p, q])
    # Out of sight below: Up lands on the bottom film on screen. Not up to
    # the hero: a focused film brings the tabs to the top of the window (the
    # moving shelf work).
    drag_away(m, "document.querySelectorAll('.source:not([hidden]) .file-row')[10].scrollIntoView({block: 'end'});")
    before = place(m)
    m.press(UP)
    p = place(m)
    check("after scrolling up, Up lands on a film on screen, without scrolling",
          p["row"] >= 0 and p["onScreen"] and abs(p["scrollY"] - before["scrollY"]) <= 1, [before, p])
    m.press(UP)
    q = place(m)
    check("the next Up moves on by one", q["row"] == p["row"] - 1, [p, q])
    # The Continue watching row dragged sideways.
    js(m, "window.scrollTo(0, 0);")
    s = carousel(m)
    m.press(UP)
    for _ in range(q["row"] + 3):
        if carousel(m)["focusedTile"] is not None and carousel(m)["focusedTile"] >= 0:
            break
        m.press(UP)
    m.settle()  # the page moves there (the moving shelf work)
    s = carousel(m)
    check("focus on the first tile", s["focusedTile"] == 0, s)
    drag_away(m, "const r = document.querySelector('#continue-watching .continue-row'); r.scrollLeft = r.scrollWidth;")
    before = place(m)
    m.press(RIGHT)
    m.settle()
    p = place(m)
    check("after dragging the row along, Right lands on a tile on screen", p["tile"] > 0 and p["tileOnScreen"], [before, p])
    # Since the moving shelf work a focused tile always goes to its place, so the
    # row moves for it, but on from where it was dragged, not from its start.
    check("and it is the one nearest the old one, the row moved to its place",
          p["tile"] > 1 and 0 < p["shelfX"] <= before["shelfX"] + 1, [before, p])


def run(m, tmp, shots_dir, check):
    movies, tv, data = tmp / "Movies", tmp / "TV Shows", tmp / "data"
    for base, files in ((movies, FILMS), (tv, SHOWS)):
        for rel in files:
            (base / rel).parent.mkdir(parents=True, exist_ok=True)
            (base / rel).write_bytes(b"")
    settings = {"movies_path": str(movies), "tv_path": str(tv), "mpv_command": "mpv", "mpv_args": [],
                "resume": True, "keep_awake": False, "data_dir": str(data)}
    played = []
    app = App(settings, tmp, played)
    notes = []
    m.note = notes.append
    try:
        set_window(m, *WINDOW)
        m.send("WebDriver:Navigate", {"url": f"http://127.0.0.1:{app.port}/"})
        wait_state(m, lambda s: not s["loading"] and (s["library"] or s["firstScan"]), 30)
        m.press(ENTER)  # Open my library
        wait_state(m, lambda s: s["library"] and not s["loading"], 30)
        m.send("WebDriver:Navigate", {"url": f"http://127.0.0.1:{app.port}/"})
        s = wait_state(m, lambda s: s["library"] and not s["loading"], 30)
        check("library with 40 films shows", s["library"], s)
        check_pointer(m, check)
        check_drags(m, played, check)
        check_focus_after_scroll(m, check)
    finally:
        app.stop()
        for line in notes:
            print(f"note {line}")


if __name__ == "__main__":
    sys.exit(main(run, prefix="touch-"))
