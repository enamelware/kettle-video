# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Mario Carabotta

"""How Home moves, in a real, headless Firefox (the moving shelf work): the
shelf moves under the focus, and the list gets the whole screen. Not part of
the unit tests: it needs Firefox and ffmpeg.

Invented films, shows and Continue watching items; playing is faked. Checks,
at every window width in tests/window_sizes.py and in short windows:

  - shelf   the focused tile is the only large one, the only one with no
            caption, and stands in the first place while the row moves under
            it, the tile before it showing its end at the left edge; the row
            stops at its end with no empty space; a shelf that fits stays
            still; nothing above or below it moves
  - page    Down to the tabs takes the hero and the shelf away, over a long,
            a short and an empty list; Up brings them back on the same tile
            and item; switching tabs never moves the tabs; they stay at the
            top far down the list, in Enamel's top bar's stages (at rest,
            pinned, over the list once it has scrolled; the Home top bar work);
            no focused row is ever under them or under the hint bar; the
            letters show only with the tabs at the top; the margins above the
            Menu button and under the last row
  - moving  with reduced motion nothing animates and every place is the same;
            a held direction, and one turned back halfway, end in the right
            place
  - others  nothing to continue; the menu, a show, a film, X and a rescan
            each leave the focus and the page where they belong; leaving a
            show, or a first film ending, never moves the page past the hero
            and the shelf; a page and a shelf moved by hand; a tap on a tile

Screenshots go to the folder given as the first argument.

Run from the repo root:  python3 tests/home_scroll_check.py [screenshot-dir]
"""

import base64
import subprocess
import sys
import time
from http import HTTPStatus
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO))

from backend import library_index  # noqa: E402
from tests import continue_row_layout_check as layout  # noqa: E402
from tests.home_shell_check import FILMS  # noqa: E402
from tests.saved_library_check import ENTER, main  # noqa: E402
from tests.test_parsed_library import TV_FILES  # noqa: E402
from tests.window_sizes import SIZES, WINDOW, set_window  # noqa: E402

UP, DOWN, LEFT, RIGHT, BACKSPACE = "", "", "", "", ""

ALL_SIZES = {**SIZES, "w640-short": (640, 360), "w1280-short": (1280, 480)}

NAMES = ["Other Movie", "Example Film · Part 2", "A Very Long Film Title That Needs More Than Two Lines Under Any Tile At All",
         "Gone Film", "No Picture Film", "Test Show · S2 E5", "Seventh Film", "Eighth Film"]
EIGHT = [layout.item(n, name, picture=n != 5, missing=n == 4) for n, name in enumerate(NAMES, start=1)]

STATE_JS = """
const shown = (el) => !!el && !el.closest('[hidden]') && getComputedStyle(el).visibility === 'visible' && el.getClientRects().length > 0;
const box = (el) => { const b = el.getBoundingClientRect(); return {left: b.left, right: b.right, top: b.top, bottom: b.bottom, width: b.width, height: b.height}; };
const root = document.documentElement;
const tiles = [...document.querySelectorAll('.continue-tile')];
const shelf = document.querySelector('.continue-row');
const active = document.activeElement;
const strip = document.getElementById('tab-strip');
const rows = [...document.querySelectorAll('.source:not([hidden]) .file-row, #episodes:not([hidden]) .file-row')].filter(shown);
const hint = document.getElementById('hint-bar').getBoundingClientRect().top;
const css = getComputedStyle(strip);
const probe = document.createElement('div');
probe.style.cssText = 'width: var(--en-space-gutter); margin-left: var(--en-c-shelf-gap)';
document.body.appendChild(probe);
const gutter = probe.getBoundingClientRect().width, gap = parseFloat(getComputedStyle(probe).marginLeft);
probe.remove();
const hero = document.getElementById('hero');
// A tile as laid out, where the row stands: Enamel's growth and a glide left out.
const place = (t) => ({left: t.offsetLeft - shelf.scrollLeft, width: t.offsetWidth});
return {
  loading: !document.getElementById('loading').hidden, library: shown(document.getElementById('library')),
  episodes: !document.getElementById('episodes').hidden, picker: !!document.querySelector('dialog[open]:not([data-closing])'),
  y: window.scrollY, width: root.clientWidth, height: window.innerHeight, hint, gutter, gap,
  end: root.scrollHeight - window.innerHeight, overflowX: root.scrollWidth > root.clientWidth,
  shelfShown: shown(document.getElementById('continue-watching')),
  ids: tiles.map(t => t.dataset.id), places: tiles.map(place),
  frames: tiles.map(t => box(t.querySelector('.continue-frame'))),
  large: tiles.flatMap((t, i) => t.classList.contains('en-tile--large') && t.dataset.size === 'large' ? [i] : []),
  widest: tiles.map(t => t.offsetWidth).reduce((best, w, i, all) => w > all[best] ? i : best, 0),
  captions: tiles.map(t => getComputedStyle(t.querySelector('.continue-caption')).opacity !== '0'),
  shelfX: shelf.scrollLeft, shelfEnd: shelf.scrollWidth - shelf.clientWidth,
  heading: shown(document.querySelector('.continue-heading')) ? box(document.querySelector('.continue-heading')) : null,
  tile: tiles.indexOf(active), tab: active.dataset.tab || null, row: rows.indexOf(active), rowCount: rows.length,
  kind: active.dataset.kind || null, key: active.dataset.key || null,
  focus: box(active), first: rows.length ? box(rows[0]) : null, last: rows.length ? box(rows[rows.length - 1]) : null,
  hero: shown(hero), heroId: (hero.querySelector('.hero-item[data-current]') || {dataset: {}}).dataset.id || null,
  heroBottom: hero.getBoundingClientRect().bottom, shelfBottom: Math.max(0, ...tiles.map(t => t.querySelector('.continue-caption').getBoundingClientRect().bottom)),
  strip: box(strip), tabs: [...strip.querySelectorAll('.tab')].map(t => box(t).left),
  // Enamel's top bar (the Home top bar work): its stage, and its look.
  pinned: css.position === 'sticky', stage: strip.dataset.stage || null, flat: css.backgroundColor === 'rgba(0, 0, 0, 0)',
  shadow: css.boxShadow !== 'none', listTop: box(document.getElementById('library')).top,
  letters: shown(document.querySelector('.letter-strip')), menu: box(document.querySelector('[data-kind="menu"]')),
  // Where things are on the page, for "nothing moves".
  page: [box(document.getElementById('tabs-place')).top + window.scrollY, shelf.getBoundingClientRect().top + window.scrollY,
         shelf.getBoundingClientRect().height, root.scrollHeight],
  gliding: document.getAnimations().filter(a => !(a instanceof CSSTransition) && !(a instanceof CSSAnimation)).length,
};
"""


class App(layout.App):
    """One server whose Continue watching answer is `items`; a film started
    from the list joins it, as a real stop would."""

    def __init__(self, settings, logs_dir):
        super().__init__(settings, logs_dir)
        app, base = self, self.httpd.RequestHandlerClass
        self.played = []

        class Handler(base):
            def _handle_play(self):
                body = self._read_json_body()
                app.played.append(body)
                key = body.get("continue")
                if key:
                    app.items = sorted(app.items, key=lambda i: i["id"] != key)
                else:
                    app.items = [layout.item(99, "Just Stopped"), *app.items][:8]
                self._send_json(HTTPStatus.OK, {"started": True})

            def _handle_status(self):
                self._send_json(HTTPStatus.OK, {"state": "idle", "last_result": {"ok": True}})

            def _handle_continue_remove(self):
                key = self._read_json_body()["id"]
                app.items = [i for i in app.items if i["id"] != key]
                self._send_json(HTTPStatus.OK, {"ok": True})

        self.httpd.RequestHandlerClass = Handler


def state(m):
    """Home once everything has stopped moving."""
    m.settle()
    time.sleep(0.05)
    frames(m)
    return m.js(STATE_JS)


def frames(m):
    """Two frames drawn: Enamel's script follows a top bar's stage once a
    frame (the Home top bar work)."""
    m.send("WebDriver:ExecuteAsyncScript", {
        "script": "const done = arguments[arguments.length - 1]; requestAnimationFrame(() => requestAnimationFrame(() => done(true)));",
        "args": []})


def wait(m, predicate, timeout=5):
    end = time.time() + timeout
    while True:
        s = state(m)
        if predicate(s) or time.time() > end:
            return s
        time.sleep(0.1)


def press(m, key, times=1):
    for _ in range(times):
        m.press(key)
    return state(m)


def keys(m, *sequence, gap=40):
    """Keys pressed one after the other, gap ms apart: far less than a movement."""
    actions = []
    for key in sequence:
        actions += [{"type": "keyDown", "value": key}, {"type": "keyUp", "value": key}, {"type": "pause", "duration": gap}]
    m.send("WebDriver:PerformActions", {"actions": [{"type": "key", "id": "kb", "actions": actions}]})


def held(m, key, presses, then=None, after=0):
    """A held key, sent again every 40 ms, then another one held at once."""
    actions = []
    for k, count in ((key, presses), (then, after)):
        if k:
            actions += [a for _ in range(count) for a in ({"type": "keyDown", "value": k}, {"type": "pause", "duration": 40})]
            actions.append({"type": "keyUp", "value": k})
    m.send("WebDriver:PerformActions", {"actions": [{"type": "key", "id": "kb", "actions": actions}]})


def watch(m):
    """From now on, notes where the tabs stand in every frame drawn with the
    shelf on the page, until watched() is asked."""
    m.js("""
    const frames = window.homeFrames = [];
    const strip = document.getElementById('tab-strip'), shelf = document.getElementById('continue-watching');
    (function look() {
      if (window.homeFrames !== frames) return;
      if (shelf.getClientRects().length) frames.push(strip.getBoundingClientRect().top);
      requestAnimationFrame(look);
    })();
    return true;""")


def watched(m):
    time.sleep(0.1)
    return m.js("const frames = window.homeFrames; window.homeFrames = null; return frames;")


def never_swept(frames):
    """The tabs at the top of the window in every frame: no hero or shelf went by."""
    return len(frames) > 0 and all(abs(top) <= 1 for top in frames)


def shot(m, shots_dir, name):
    (shots_dir / f"home-scroll-{name}.png").write_bytes(
        base64.b64decode(m.send("WebDriver:TakeScreenshot", {"full": False})["value"]))


def close(a, b, slack=1.1):
    return abs(a - b) <= slack


def shelf_right(s, i):
    """Tile i is the focused, the only large and the widest one, in its place:
    the first one, or further right once the row is at its end."""
    step = min(p["width"] for p in s["places"]) + s["gap"]
    if len(s["places"]) == 1:
        step = 0
    return (s["tile"] == i and s["large"] == [i] and s["widest"] == i
            and close(s["shelfX"], min(i * step, s["shelfEnd"]), 1.6)
            and close(s["places"][i]["left"] - s["gutter"], max(i * step - s["shelfEnd"], 0), 1.6))


def at_home(s):
    return s["y"] == 0 and s["hero"] and s["strip"]["top"] > 0


def at_tabs(s):
    """The tabs at the top of the window, the hero and the shelf gone."""
    return abs(s["strip"]["top"]) <= 1 and s["heroBottom"] <= 0.5 and s["shelfBottom"] <= 0.5


def at_rest(s):
    """Enamel's top bar at rest (the Home top bar work): no stage, plain."""
    return s["stage"] is None and s["flat"] and not s["shadow"]


def pinned_bar(s):
    """Pinned at the top with nothing under it yet: Enamel's see-through bar."""
    return s["stage"] == "pinned" and not s["flat"] and s["shadow"]


def list_under(s):
    """The list scrolled under it: Enamel's bar over content, with its shadow."""
    return s["stage"] == "under" and not s["flat"] and s["shadow"]


def bar_follows(s):
    """Pinned, the bar is over content exactly while the list is under it."""
    if not s["pinned"] or s["strip"]["top"] > 1:
        return at_rest(s)
    return list_under(s) if s["listTop"] < s["strip"]["bottom"] - 1 else pinned_bar(s)


def row_clear(s):
    under = max(s["strip"]["bottom"], 0)
    tall = s["focus"]["height"] > s["hint"] - under
    return s["row"] >= 0 and s["focus"]["top"] >= under - 0.5 and (tall or s["focus"]["bottom"] <= s["hint"] + 0.5)


def check_shelf(m, check, shots_dir, size):
    s = press(m, LEFT, 8)
    pages = []
    for i in range(8):
        if i:
            s = press(m, RIGHT)
        pages.append(s["page"])
        where = f"{size}, tile {i + 1}"
        check(f"{where}: the only large one, in its place", shelf_right(s, i), s)
        only = [j != i for j in range(8)]
        name_under = s["captions"][i] and s["hero"]  # a short window, with the hero's title out of view
        check(f"{where}: the others have their names, it has none" + (" but for the short window" if name_under else ""),
              s["captions"] == only or (s["captions"] == [True] * 8 and size in ("w320", "w640-short", "w1280-short")), s)
        check(f"{where}: its picture is wholly on screen, above the hint bar",
              s["frames"][i]["left"] >= 0 and s["frames"][i]["right"] <= s["width"] and s["frames"][i]["top"] >= 0
              and s["frames"][i]["bottom"] <= s["hint"], s)
        if 0 < i and s["shelfX"] < s["shelfEnd"] - 1:
            check(f"{where}: the one before shows its end at the left edge", 4 < s["frames"][i - 1]["right"] < s["gutter"], s)
        if i in (0, 3, 7):
            shot(m, shots_dir, f"shelf-{i + 1}-{size}")
    check(f"{size}: at its end the row stops, with the page's margin and no empty space",
          s["shelfEnd"] == 0 and s["places"][0]["left"] >= s["gutter"] - 1.6 or close(s["shelfX"], s["shelfEnd"]) and close(s["places"][7]["left"] + s["places"][7]["width"], s["width"] - s["gutter"], 1.6), s)
    check(f"{size}: nothing above or below the shelf moves", all(p == pages[0] for p in pages) and not s["overflowX"], pages)
    s = press(m, RIGHT)
    check(f"{size}: Right on the last tile stays there", shelf_right(s, 7), s)
    back = []
    for i in range(6, -1, -1):
        m.press(LEFT)
        back.append(shelf_right(m.js(STATE_JS), i))
    check(f"{size}: and back, each in the same place", all(back), back)


def check_page(m, check, shots_dir, size):
    press(m, RIGHT, 2)
    home = state(m)
    check(f"{size}: on the shelf: no letters, no bar (Enamel's top bar at rest)", not home["letters"] and at_rest(home), home)
    s = press(m, DOWN)
    check(f"{size}: Down: the tabs at the top, the hero and the shelf gone", s["tab"] == "movies" and at_tabs(s), s)
    check(f"{size}: the list is at its top: the letters, and nothing under the bar yet (Enamel's pinned stage, or at rest where it scrolls with the page)",
          s["letters"] and bar_follows(s) and not list_under(s), s)
    shot(m, shots_dir, f"tabs-{size}")
    tv = press(m, RIGHT)
    check(f"{size}: TV Shows, a short list: the tabs haven't moved, no letters",
          tv["tab"] == "tv" and at_tabs(tv) and tv["y"] == s["y"] and tv["tabs"] == s["tabs"] and not tv["letters"], [s, tv])
    again = press(m, LEFT)
    check(f"{size}: and back to the long one", again["tab"] == "movies" and again["y"] == s["y"] and again["tabs"] == s["tabs"], again)
    up = press(m, UP)
    check(f"{size}: Up: the hero and the shelf are back, on the same tile and item",
          up["y"] == home["y"] and shelf_right(up, 2) and up["heroId"] == up["ids"][2], up)

    s = press(m, DOWN, 2)
    check(f"{size}: into the list: the first row, the tabs still at the top",
          s["row"] == 0 and row_clear(s) and (at_tabs(s) or not s["pinned"]), s)
    bad = []
    for i in range(1, s["rowCount"]):
        s = press(m, DOWN) if i in (1, 2, 3, s["rowCount"] - 1) else (m.press(DOWN), m.js(STATE_JS))[1]
        if not bar_follows(s):
            # Enamel's script follows the scrolling once a frame: give it one.
            frames(m)
            s = m.js(STATE_JS)
        top = 0 <= s["strip"]["top"] < 1 if s["pinned"] else True
        if not (s["row"] == i and row_clear(s) and top and bar_follows(s) and s["letters"]):
            bad.append([i, s])
        if i == 10:
            shot(m, shots_dir, f"list-{size}")
    check(f"{size}: every row down the list is clear of the tabs and the hint bar, the tabs a bar over the list once it scrolls",
          not bad and (list_under(s) or not s["pinned"]), bad[:1])
    check(f"{size}: the last row keeps the page's margin above the hint bar ({s['hint'] - s['last']['bottom']:.1f} px)",
          close(s["hint"] - s["last"]["bottom"], s["gutter"]), s)
    shot(m, shots_dir, f"list-end-{size}")
    bad = []
    for i in range(s["rowCount"] - 2, -1, -1):
        m.press(UP)
        s = m.js(STATE_JS)
        if not (s["row"] == i and row_clear(s)):
            bad.append([i, s])
    check(f"{size}: and every row back up", not bad, bad[:1])
    s = press(m, UP)
    check(f"{size}: the tabs again, the list at its top", s["tab"] == "movies" and at_tabs(s) and bar_follows(s) and not list_under(s), s)
    s = press(m, UP, 2)
    check(f"{size}: the Menu button: the page's top, the page's side margin above it ({s['menu']['top']:.1f} px)",
          s["kind"] == "menu" and s["y"] == 0 and close(s["menu"]["top"], s["gutter"], 4.5), s)
    press(m, DOWN)


def set_reduced(m, on):
    m.send("Marionette:SetContext", {"value": "chrome"})
    try:
        m.js(f"Services.prefs.setIntPref('ui.prefersReducedMotion', {int(on)}); return true;")
    finally:
        m.send("Marionette:SetContext", {"value": "content"})
    time.sleep(0.3)


def check_moving(m, check):
    walk = [RIGHT, RIGHT, RIGHT, DOWN, DOWN, UP, UP, LEFT, UP, DOWN]
    press(m, LEFT, 8)
    full = []
    for key in walk:
        m.press(key)
        full.append(state(m))
    m.press(DOWN)
    moving = m.js(STATE_JS)
    check("the page moves there, it doesn't jump", moving["gliding"] > 0 and moving["y"] < moving["page"][0] - 1, moving)
    state(m)
    m.press(UP)
    state(m)
    press(m, LEFT, 8)
    set_reduced(m, True)
    check("the page sees reduced motion", m.js("return matchMedia('(prefers-reduced-motion: reduce)').matches;"))
    bad = []
    for key, want in zip(walk, full):
        m.press(key)
        s = m.js(STATE_JS)
        same = all(s[k] == want[k] for k in ("y", "shelfX", "tile", "tab", "row", "large", "places"))
        if s["gliding"] or not same:
            bad.append([key, s, want])
    check("reduced motion: nothing animates, every place is the same", not bad, bad[:1])
    set_reduced(m, False)

    press(m, LEFT, 8)
    home = state(m)
    held(m, RIGHT, 7)
    check("Right held: the last tile, in its place", shelf_right(state(m), 7), state(m))
    held(m, LEFT, 12)
    check("Left held, past the end: the first tile, in its place", shelf_right(state(m), 0), state(m))
    held(m, RIGHT, 5, LEFT, 2)
    check("turned back halfway: the fourth tile, in its place", shelf_right(state(m), 3), state(m))
    keys(m, DOWN, UP)
    s = state(m)
    check("Down and Up at once: the shelf, the page's top", shelf_right(s, 3) and s["y"] == home["y"], s)
    keys(m, DOWN, UP, DOWN)
    s = state(m)
    check("and Down again: the tabs at the top", s["tab"] == "movies" and at_tabs(s), s)
    press(m, UP)
    held(m, DOWN, 12)
    s = state(m)
    check("Down held, from the shelf into the list: the row in focus is on screen", s["row"] == 10 and row_clear(s) and at_tabs(s), s)
    held(m, UP, 13)
    s = state(m)
    check("Up held, back to the Menu button: the page's top", s["kind"] == "menu" and s["y"] == 0, s)
    press(m, DOWN)


def check_others(m, app, check, tmp):
    press(m, LEFT, 8)
    home = press(m, RIGHT, 4)

    def same_home(text, s):
        check(text, shelf_right(s, 4) and s["y"] == home["y"] and s["heroId"] == s["ids"][4], s)

    press(m, "m")
    press(m, "q")
    same_home("the menu opened and closed on a tile: nothing moved", wait(m, lambda s: not s["picker"] and s["tile"] == 4))
    m.press("m")
    time.sleep(0.2)
    m.press(ENTER)  # Rescan library
    time.sleep(1.5)
    same_home("a rescan: the same tile, the same place", wait(m, lambda s: s["tile"] == 4))
    press(m, DOWN, 12)
    deep = press(m, DOWN)
    press(m, "m")
    s = press(m, "q")
    s = wait(m, lambda s: not s["picker"] and s["row"] == deep["row"])
    check("the menu opened and closed on a row: nothing moved", s["row"] == deep["row"] and s["y"] == deep["y"], [deep, s])
    press(m, "r")
    time.sleep(1.5)
    s = wait(m, lambda s: s["row"] == deep["row"])
    check("a rescan from a row: the same row, on screen, the tabs at the top",
          s["key"] == deep["key"] and row_clear(s) and at_tabs(s), [deep, s])

    # The menu open on the Menu button while a rescan ends.
    press(m, UP, 20)
    m.press("r")
    m.press(ENTER)
    time.sleep(2)
    s = state(m)
    check("a rescan that ends behind the menu leaves the page at its top", s["picker"] and s["y"] == 0, s)
    s = press(m, "q")
    check("and closing it goes back to the Menu button", s["kind"] == "menu" and s["y"] == 0, s)

    # A show and back.
    press(m, DOWN, 2)
    press(m, RIGHT)
    press(m, DOWN, 2)
    s = press(m, ENTER)
    check("a show opens: its first episode, with no shelf", s["episodes"] and s["row"] == 0 and not s["shelfShown"] and row_clear(s), s)
    watch(m)
    m.press("q")
    now = m.js(STATE_JS)
    s = state(m)
    frames = watched(m)
    check("and back: on the show, the tabs at the top", s["kind"] == "show" and s["row"] == 1 and at_tabs(s) and row_clear(s), s)
    check("there at once: the page doesn't move past the hero and the shelf",
          now["gliding"] == 0 and now["y"] == s["y"] and never_swept(frames), [frames, now, s])
    press(m, UP, 2)
    s = press(m, LEFT)
    s = press(m, UP)
    same_home("and up to the same tile, which the page kept", s)

    # Left on the tabs, from inside a show.
    press(m, DOWN)
    press(m, RIGHT)
    press(m, DOWN, 2)
    press(m, ENTER)
    s = press(m, UP)
    check("Up from a show's first episode: the tabs", s["episodes"] and s["tab"] == "tv", s)
    watch(m)
    m.press(LEFT)
    now = m.js(STATE_JS)
    s = state(m)
    frames = watched(m)
    check("Left on the tabs, from a show: Movies, the tabs at the top", s["tab"] == "movies" and not s["episodes"] and at_tabs(s), s)
    check("there at once too", now["gliding"] == 0 and now["y"] == s["y"] and never_swept(frames), [frames, now, s])
    same_home("and up to the same tile again", press(m, UP))

    # A film from the list: the shelf gains an item in front, and the hero and
    # the large tile keep the one they had.
    kept = s["ids"][4]
    s = press(m, DOWN, 8)
    m.press(ENTER)
    s = wait(m, lambda s: s["ids"][0] == "m99")
    check("back from a film of the list: the same row, the tabs at the top", s["row"] == 6 and row_clear(s) and at_tabs(s), s)
    s = press(m, UP, 8)
    check("Up to the shelf: the hero's item, now one place along", s["ids"][5] == kept == s["heroId"] and shelf_right(s, 5), s)

    # A film from the shelf: its tile comes first.
    m.press(ENTER)
    s = wait(m, lambda s: s["ids"][0] == kept)
    check("back from a film of the shelf: its tile, first", shelf_right(s, 0) and s["heroId"] == kept and s["y"] == home["y"], s)

    # X, in the middle and on the last one.
    press(m, RIGHT, 3)
    s = press(m, BACKSPACE)
    s = wait(m, lambda s: len(s["ids"]) == 7)
    check("X: the next tile, in its place", shelf_right(s, 3) and s["heroId"] == s["ids"][3], s)
    press(m, RIGHT, 6)
    press(m, BACKSPACE)
    s = wait(m, lambda s: len(s["ids"]) == 6)
    check("X on the last one: the one before, in its place", shelf_right(s, 5) and s["heroId"] == s["ids"][5], s)


def check_first_stop(m, check):
    """A film from the list with nothing to continue: the shelf appears when it ends."""
    before = press(m, DOWN, 3)
    watch(m)
    m.press(ENTER)
    s = wait(m, lambda s: s["ids"] == ["m99"])
    frames = watched(m)
    check("back from the first film ever stopped: the same row, the tabs at the top",
          s["key"] == before["key"] and s["shelfShown"] and row_clear(s) and at_tabs(s), [before, s])
    check("there at once: the page doesn't move past the new shelf", never_swept(frames), frames)


def tap(m, x, y):
    m.send("WebDriver:PerformActions", {"actions": [{
        "type": "pointer", "id": "finger", "parameters": {"pointerType": "touch"}, "actions": [
            {"type": "pointerMove", "x": int(x), "y": int(y), "origin": "viewport", "duration": 0},
            {"type": "pointerDown", "button": 0}, {"type": "pause", "duration": 80}, {"type": "pointerUp", "button": 0}]}]})
    m.send("WebDriver:ReleaseActions", {})


def check_by_hand(m, app, check):
    s = press(m, LEFT, 8)
    # Headless Firefox doesn't scroll on a finger drag, so the page is moved as one would.
    m.js(f"window.scrollTo(0, {s['page'][0]} + 200); return true;")
    time.sleep(0.2)
    s = m.js(STATE_JS)
    check("the page dragged into the list: the bar and the letters, as with the controller",
          s["strip"]["top"] == 0 and list_under(s) and s["letters"], s)
    m.js(f"window.scrollTo(0, {s['page'][0]} - 60); return true;")
    time.sleep(0.2)
    s = m.js(STATE_JS)
    check("dragged back a little: neither", at_rest(s) and not s["letters"], s)
    s = press(m, RIGHT)
    check("the next key: the next tile, the page's top", shelf_right(s, 1) and s["y"] == 0, s)
    m.js("window.scrollTo(0, 0); return true;")
    for reduced in (False, True):
        set_reduced(m, reduced)
        s = press(m, LEFT, 8)
        count, box = len(app.played), s["frames"][2]
        tap(m, (box["left"] + box["right"]) / 2, (box["top"] + box["bottom"]) / 2)
        tapped = s["ids"][2]
        s = wait(m, lambda s: s["ids"][0] == tapped)
        check(f"a tap on the third tile resumes it{', with reduced motion' if reduced else ''}",
              app.played[count:] == [{"continue": tapped}] and shelf_right(s, 0), [app.played[count:], s])
    set_reduced(m, False)


def check_nothing(m, check, size):
    def at_top(s):  # or as near as keeps the tabs above the hint bar, in the smallest box
        return s["y"] == 0 or close(s["strip"]["bottom"], s["hint"])

    s = state(m)
    check(f"{size}, nothing to continue: no hero, no shelf, the page's top with the tabs under the Menu button",
          not s["hero"] and not s["shelfShown"] and s["tab"] == "movies" and at_top(s)
          and s["strip"]["top"] > s["menu"]["bottom"] and s["letters"] and at_rest(s), s)
    press(m, RIGHT)
    s = press(m, DOWN, 3)
    check(f"{size}, nothing to continue: the list", s["row"] >= 0 and row_clear(s), s)
    press(m, UP, 2)
    s = press(m, LEFT)
    check(f"{size}, nothing to continue: and back to the tabs, at the page's top", s["tab"] == "movies" and at_top(s), s)


def run(m, tmp, shots_dir, check):
    frame = tmp / "frame.jpg"
    subprocess.run(["ffmpeg", "-loglevel", "error", "-f", "lavfi", "-i", "testsrc=size=960x540",
                    "-frames:v", "1", str(frame)], check=True)
    layout.FRAME_JPG = frame.read_bytes()

    def library(name, films, shows):
        home = tmp / name
        for base, files in ((home / "Movies", films), (home / "TV Shows", shows)):
            base.mkdir(parents=True)
            for rel in files:
                (base / rel).parent.mkdir(parents=True, exist_ok=True)
                (base / rel).write_bytes(b"")
        settings = {"movies_path": str(home / "Movies"), "tv_path": str(home / "TV Shows"), "mpv_command": "mpv",
                    "mpv_args": [], "resume": True, "keep_awake": False, "data_dir": str(home / "data")}
        roots = {"movies": settings["movies_path"], "tv": settings["tv_path"]}
        library_index.save(home / "data" / library_index.FILE_NAME, library_index.full_scan(roots, None, lambda a, b: None))
        return App(settings, tmp)

    def launch(app, items, size="w1280"):
        app.items = list(items)
        m.send("WebDriver:Navigate", {"url": f"http://127.0.0.1:{app.port}/"})
        set_window(m, *ALL_SIZES[size])
        s = wait(m, lambda s: not s["loading"] and s["library"] and len(s["ids"]) == len(items), 30)
        time.sleep(0.3)
        return s

    app = library("long", FILMS[:18], TV_FILES)
    try:
        for size in ALL_SIZES:
            s = launch(app, EIGHT, size)
            check(f"{size}: at launch: eight tiles, the first focused, the page's top", shelf_right(s, 0) and len(s["ids"]) == 8, s)
            check_shelf(m, check, shots_dir, size)
            check_page(m, check, shots_dir, size)
            launch(app, [], size)
            check_nothing(m, check, size)
        launch(app, EIGHT[:2], "w1920")
        s = state(m)
        t = press(m, RIGHT)
        check("a shelf that fits doesn't move", s["shelfX"] == t["shelfX"] == 0 and shelf_right(s, 0) and shelf_right(t, 1), [s, t])
        launch(app, EIGHT)
        check_moving(m, check)
        launch(app, EIGHT)
        check_by_hand(m, app, check)
        launch(app, EIGHT)
        check_others(m, app, check, tmp)
        launch(app, [])
        check_first_stop(m, check)
    finally:
        app.stop()

    app = library("few", FILMS[:2], [])
    try:
        for size in ALL_SIZES:
            s = launch(app, [i for i in EIGHT if i["id"] != "m3"], size)
            if size in ("w1024", "w1280", "w1920", "w2560"):
                check(f"{size}: on the shelf: the page's top, the tabs under it and the top of the list peeking in",
                      at_home(s) and s["strip"]["bottom"] <= s["hint"] and s["first"]["top"] + 16 <= s["hint"], s)
            s = press(m, DOWN)
            check(f"{size}, two films: the tabs still reach the top", s["tab"] == "movies" and at_tabs(s) and bar_follows(s) and not list_under(s), s)
            empty = press(m, RIGHT)
            check(f"{size}, no shows at all: the tabs stay there",
                  empty["tab"] == "tv" and at_tabs(empty) and empty["rowCount"] == 0 and empty["y"] == s["y"], empty)
            shot(m, shots_dir, f"empty-{size}")
            press(m, LEFT)
            s = press(m, DOWN, 2)
            check(f"{size}, two films: the last row is on screen", s["row"] == 1 and row_clear(s), s)
            s = press(m, UP, 3)
            check(f"{size}, two films: and back up to the shelf", shelf_right(s, 0), s)
    finally:
        app.stop()
    set_window(m, *WINDOW)


if __name__ == "__main__":
    sys.exit(main(run, prefix="home-scroll-"))
