# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Mario Carabotta

"""A finger that arrives as a mouse, in a real headless Firefox (the second
touch look). Not part of the unit tests: it needs Firefox and takes about a
minute. Real touches are tests/touch_check.py's.

The same invented library as touch_check.py; playing is faked (the request is
recorded, mpv never starts). Checks, with a mouse that jumps to where it
presses, as such a finger does:

  - a drag scrolls the Movies list, the TV Shows list, the Continue watching
    row (sideways, and the page up and down), Settings, from a folder's path
    too, a licence text and an open menu, and never plays or opens anything
  - the arrow never shows; a real mouse still shows it, and still selects a
    folder's path
  - a tap still plays a film and opens a show, also just after a drag and with
    a little slide
  - after a drag, Down lands on a film on screen, without scrolling back
  - a tap outside an open picker (Home's menu) is Cancel, by such a finger and
    by a real touch, and the picker's layer never takes the focus (which drew
    the browser's ring); a drag outside it, or a tap on its panel, closes
    nothing
  - the touch report: one line for each press, saying whether it arrived as a
    mouse or a touch, and one for a pointer that moves with no press

Run from the repo root:  python3 tests/drag_scroll_check.py
"""

import sys
import time
from pathlib import Path
from unittest import mock

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO))

from backend import server, touch_report  # noqa: E402
from tests.parsed_view_check import STATE_JS as VIEW_JS  # noqa: E402
from tests.saved_library_check import ENTER, main, wait_state  # noqa: E402
from tests.touch_check import (  # noqa: E402
    DOWN, FILMS, POINTER_JS, SHELF_CENTRE_JS, SHOWS, TAB_CENTRE_JS, App, actions, drag, js, place, tap)
from tests.window_sizes import WINDOW, set_window  # noqa: E402

# Short enough that Settings and Home's menu scroll.
SHORT = (640, 300)

# The middle of the n-th thing showing that a selector names, brought to the
# middle of the window. Not with scrollIntoView: after one from a check, Firefox
# pulls the page back there while a script scrolls it. After the app's own, for
# the controller, it doesn't (checked in Settings below).
CENTRE_JS = """
const el = [...document.querySelectorAll(arguments[0])].filter(e => e.getClientRects().length)[arguments[1] || 0];
const before = el.getBoundingClientRect();
if (!el.closest('dialog')) window.scrollTo(0, scrollY + before.top + (before.height - innerHeight) / 2);
const r = el.getBoundingClientRect();
return [Math.round(r.left + r.width / 2), Math.round(r.top + r.height / 2)];
"""
ROWS = ".source:not([hidden]) .file-row"
SHOWN_JS = "return [...document.querySelectorAll('main')].filter(e => e.getClientRects().length).map(e => e.id).join();"
SCROLL_JS = "return scrollY;"


def hold(m, points, slow=60):
    """The mouse jumps to the first point, presses, moves to the others and
    lets go, as a finger that arrives as a mouse does."""
    (x, y), *rest = points
    actions(m, "mouse", [
        {"type": "pointerMove", "x": x, "y": y, "origin": "viewport", "duration": 0},
        {"type": "pointerDown", "button": 0},
        *[{"type": "pointerMove", "x": px, "y": py, "origin": "viewport", "duration": slow} for px, py in rest],
        {"type": "pointerUp", "button": 0},
    ])


def finger_drag(m, at, dx, dy):
    x, y = at
    hold(m, [(x, y), (x + dx // 6, y + dy // 6), (x + dx // 2, y + dy // 2), (x + dx, y + dy)])
    time.sleep(0.3)


def finger_tap(m, at, slide=0):
    x, y = at
    hold(m, [(x, y), (x, y + slide)] if slide else [(x, y)])
    time.sleep(0.3)


def scrolled(m, check, name, at, dx, dy, script=SCROLL_JS):
    """Drags, and checks what script measures moved about as far as the finger."""
    before = js(m, script)
    finger_drag(m, at, dx, dy)
    after = js(m, script)
    far = abs(dx or dy)
    check(f"a drag scrolls {name}", far / 2 < after - before <= far,
          [before, after, at, js(m, "return document.documentElement.scrollHeight - innerHeight;")])
    check(f"no arrow after a drag on {name}", js(m, POINTER_JS) == "hidden")


def check_home(m, played, check):
    count = len(played)
    m.press(DOWN)  # from the first tile, onto the tabs, then the first film
    m.press(DOWN)
    m.settle()
    scrolled(m, check, "the Movies list", js(m, CENTRE_JS, ROWS, 6), 0, -180)
    before = place(m)
    check("a drag leaves the focus where it was", before["row"] == 0, before)
    m.press(DOWN)
    p = place(m)
    check("after a drag, Down lands on a film on screen, without scrolling back",
          p["row"] >= 0 and p["onScreen"] and p["scrollY"] >= before["scrollY"] - 1, [before, p])
    js(m, "window.scrollTo(0, 0);")
    scrolled(m, check, "the Continue watching row", js(m, SHELF_CENTRE_JS), -180, 0,
             "return document.querySelector('#continue-watching .continue-row').scrollLeft;")
    js(m, "window.scrollTo(0, 0);")
    scrolled(m, check, "the page from the Continue watching row", js(m, SHELF_CENTRE_JS), 0, -180)
    before = place(m)
    finger_drag(m, js(m, CENTRE_JS, ROWS, 6), -120, 0)
    check("a sideways drag on the Movies list scrolls and plays nothing",
          place(m)["shelfX"] == before["shelfX"] and len(played) == count, played[count:])
    check("a drag on Home never plays anything", len(played) == count, played[count:])

    finger_tap(m, js(m, CENTRE_JS, ROWS, 3))
    check("a tap just after a drag plays the film", len(played) == count + 1, played[count:])
    finger_tap(m, js(m, CENTRE_JS, ROWS, 5), slide=4)
    check("a tap that slides a little still plays the film", len(played) == count + 2, played[count:])
    check("no arrow after the taps", js(m, POINTER_JS) == "hidden")

    finger_tap(m, js(m, TAB_CENTRE_JS, "tv"))
    m.settle()  # the page moves to the tabs
    count = len(played)
    scrolled(m, check, "the TV Shows list", js(m, CENTRE_JS, ROWS, 6), 0, -180)
    s = m.js(VIEW_JS)
    check("a drag on the TV Shows list opens no show", not s["episodes"] and len(played) == count, s)
    finger_tap(m, js(m, CENTRE_JS, ROWS, 3))
    check("a tap on a show opens its episodes", m.js(VIEW_JS)["episodes"])
    m.press("q")
    time.sleep(0.4)
    finger_tap(m, js(m, TAB_CENTRE_JS, "movies"))


MENU_OPEN_JS = "return document.querySelector('#home-menu').open && window.EnamelUI.picker.isOpen();"
# A place on Home's menu's layer, outside its panel.
OUTSIDE_JS = """
const dialog = document.querySelector('#home-menu');
const r = dialog.getBoundingClientRect();
const x = Math.round(r.left + 4), y = Math.round(r.top + r.height / 2);
return document.elementFromPoint(x, y) === dialog ? [x, y] : null;
"""
# A place on the panel's own edge, around its rows.
PANEL_EDGE_JS = """
const panel = document.querySelector('#home-menu .en-picker');
const r = panel.getBoundingClientRect();
const x = Math.round(r.left + r.width / 2);
for (let y = Math.ceil(r.top); y < r.bottom; y++) {
  if (document.elementFromPoint(x, y) === panel) return [x, y];
}
return null;
"""
# Enamel itself moves the focus through the layer as it opens and closes a
# picker; only the layer taking it while the picker is open counts.
WATCH_FOCUS_JS = """
if (!window.watchingDialogFocus) {
  window.watchingDialogFocus = true;
  document.addEventListener('focusin', e => {
    if (e.target.matches('dialog') && window.EnamelUI.picker.isOpen()) window.dialogFocused += 1;
  }, true);
}
window.focusBefore = document.activeElement;
"""
ZERO_JS = "window.dialogFocused = 0;"
FOCUS_BACK_JS = "return [document.activeElement === window.focusBefore, window.dialogFocused];"


def open_menu(m):
    js(m, WATCH_FOCUS_JS)
    m.press("m")
    time.sleep(0.4)
    js(m, ZERO_JS)


def check_picker_outside(m, played, check):
    """A tap outside an open picker is Cancel, and the picker's layer never
    takes the focus, which drew the browser's ring along its bottom edge."""
    count = len(played)
    open_menu(m)
    check("the menu opens", js(m, MENU_OPEN_JS))
    outside = js(m, OUTSIDE_JS)
    check("there is a place outside the menu's panel", outside is not None)
    finger_drag(m, outside, 0, -80)
    check("a drag outside the menu closes nothing", js(m, MENU_OPEN_JS))
    edge = js(m, PANEL_EDGE_JS)
    check("there is a place on the menu's panel between its rows", edge is not None)
    finger_tap(m, edge)
    check("a tap on the menu's panel closes nothing", js(m, MENU_OPEN_JS))
    check("and gives the menu's layer no focus", js(m, "return window.dialogFocused;") == 0)
    finger_tap(m, outside)
    time.sleep(0.4)
    check("a tap outside the menu closes it, as Cancel does", not js(m, MENU_OPEN_JS))
    check("the focus goes back where the menu was opened from, and the menu's layer never took it",
          js(m, FOCUS_BACK_JS) == [True, 0], js(m, "return [window.dialogFocused, document.activeElement.outerHTML.slice(0, 120)];"))
    check("no arrow after a tap outside the menu", js(m, POINTER_JS) == "hidden")

    open_menu(m)
    tap(m, *js(m, OUTSIDE_JS))
    time.sleep(0.6)
    check("a real touch's tap outside the menu closes it too", not js(m, MENU_OPEN_JS))
    check("and the focus goes back where it was", js(m, FOCUS_BACK_JS)[0],
          js(m, "return document.activeElement.outerHTML.slice(0, 120);"))
    check("a tap outside the menu plays nothing", len(played) == count, played[count:])


def check_settings(m, check):
    set_window(m, *SHORT)
    js(m, "window.scrollTo(0, 0);")
    m.press("m")
    time.sleep(0.4)
    menu = "return document.querySelector('#home-menu').open;"
    page = js(m, SCROLL_JS)
    finger_drag(m, js(m, CENTRE_JS, "#home-menu .en-picker__row"), 0, -60)
    check("a drag on the open menu chooses nothing and leaves the page behind it",
          js(m, menu) and js(m, SCROLL_JS) == page)
    js(m, "[...document.querySelectorAll('#home-menu .en-picker__row')]"
          ".find(r => r.textContent.trim().startsWith('Settings')).click();")
    end = time.time() + 5
    while js(m, SHOWN_JS) != "settings" and time.time() < end:
        time.sleep(0.1)
    check("Settings opens", js(m, SHOWN_JS) == "settings", js(m, SHOWN_JS))
    time.sleep(0.3)
    # The controller moves the focus down first, which brings rows into view.
    for _ in range(5):
        m.press(DOWN)
    time.sleep(0.5)
    scrolled(m, check, "Settings after the controller moved the focus", (300, 200), 0, -100)
    path = "#settings [data-en-selectable]"
    js(m, "window.scrollTo(0, 0);")
    scrolled(m, check, "Settings, from a folder's path", js(m, CENTRE_JS, path), 0, -100)
    selected = "return String(getSelection()).length;"
    check("and selects nothing", js(m, selected) == 0)
    scrolled(m, check, "Settings, from a credit", js(m, CENTRE_JS, "#settings [data-role='credits'] .en-row"), 0, -80)
    check("a drag in Settings opens nothing", js(m, SHOWN_JS) == "settings", js(m, SHOWN_JS))

    # A real mouse passes other places on its way, and shows the arrow.
    js(m, CENTRE_JS, path)
    x, y = js(m, "const r = document.createRange(); r.selectNodeContents(document.querySelector(arguments[0]));"
                 "const b = r.getBoundingClientRect(); return [Math.round(b.left + 2), Math.round(b.top + b.height / 2)];", path)
    for step in (60, 40, 20):
        actions(m, "mouse", [{"type": "pointerMove", "x": x + step, "y": y, "origin": "viewport", "duration": 0}])
    check("a real mouse shows the arrow", js(m, POINTER_JS) is None)
    # Let go over the next row, or the release would be a click on this one.
    hold(m, [(x, y), (x + 20, y), (x + 60, y), (x + 60, y + 70)])
    check("a real mouse still selects a folder's path", js(m, selected) > 0,
          js(m, "return [String(getSelection()), scrollY, document.elementFromPoint(...arguments).className];", x, y))
    js(m, "getSelection().removeAllRanges();")

    finger_tap(m, js(m, CENTRE_JS, "#settings [data-role='credits'] .en-row"))
    time.sleep(0.5)
    check("a tap on a credit opens its licence", js(m, SHOWN_JS) == "licence", js(m, SHOWN_JS))
    js(m, "window.scrollTo(0, 0);")
    scrolled(m, check, "a licence text", (300, 200), 0, -120)


def check_reports(m, lines, check):
    """The page was opened again just before, and lines emptied."""
    settle = 0.9  # a report waits for the click and the last scrolling
    at = js(m, CENTRE_JS, ROWS, 6)
    time.sleep(settle)
    finger_drag(m, at, 0, -180)
    time.sleep(settle)
    check("report: a drag that arrived as a mouse", len(lines) == 1 and all(w in lines[0] for w in (
        "press, arrived as a mouse;", "moved 0 across and -180 down", "released;", "touch events: 0 start, 0 move",
        "scrolled by the app's own drag", "counted as a tap: no", "arrow shown: no", "Firefox sees ")), lines)
    lines.clear()
    drag(m, *js(m, CENTRE_JS, ROWS, 6), 0, -120)
    time.sleep(settle)
    check("report: a drag that arrived as a touch", len(lines) == 1 and "press, arrived as a touch;" in lines[0]
          and "touch events: 1 start, " in lines[0] and " 0 move" not in lines[0]
          and "scrolled by the app's own drag" not in lines[0], lines)
    lines.clear()
    finger_tap(m, js(m, CENTRE_JS, ROWS, 6))
    time.sleep(settle)
    check("report: a tap", len(lines) == 1 and "counted as a tap: yes" in lines[0], lines)
    lines.clear()
    actions(m, "mouse", [{"type": "pointerMove", "x": 100 + 20 * n, "y": 300, "origin": "viewport", "duration": 0}
                         for n in range(8)])
    time.sleep(settle)
    check("report: a pointer that moves with no press",
          len(lines) == 1 and "movement with no press" in lines[0] and "arrow shown: yes" in lines[0], lines)
    lines.clear()
    for _ in range(12):
        finger_drag(m, (30, 300), 0, -20)
    time.sleep(settle)
    check("report: only the first presses of a launch", len(lines) == 5, lines)
    check("report: nothing refused, and no titles", not any("refused" in l or "Invented" in l for l in lines), lines)


def run(m, tmp, shots_dir, check):
    movies, tv, data = tmp / "Movies", tmp / "TV Shows", tmp / "data"
    for base, files in ((movies, FILMS), (tv, SHOWS)):
        for rel in files:
            (base / rel).parent.mkdir(parents=True, exist_ok=True)
            (base / rel).write_bytes(b"")
    settings = {"movies_path": str(movies), "tv_path": str(tv), "mpv_command": "mpv", "mpv_args": [],
                "resume": True, "keep_awake": False, "data_dir": str(data)}
    played, lines = [], []

    def note(line):
        if line.startswith("touch report"):
            lines.append(line)

    def open_app(app):
        m.send("WebDriver:Navigate", {"url": f"http://127.0.0.1:{app.port}/"})
        wait_state(m, lambda s: not s["loading"] and (s["library"] or s["firstScan"]), 30)

    app = App(settings, tmp, played)
    try:
        # The most lines is for a launch; here one server serves several pages.
        with mock.patch.object(server, "_log", note), mock.patch.object(touch_report, "MOST_LINES", 1000):
            set_window(m, *WINDOW)
            open_app(app)
            m.press(ENTER)  # Open my library
            wait_state(m, lambda s: s["library"] and not s["loading"], 30)
            open_app(app)
            check_home(m, played, check)
            check_picker_outside(m, played, check)
            check_settings(m, check)
            set_window(m, *WINDOW)
            open_app(app)
            lines.clear()
            check_reports(m, lines, check)
    finally:
        app.stop()


if __name__ == "__main__":
    sys.exit(main(run, prefix="drag-"))
