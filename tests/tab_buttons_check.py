# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Mario Carabotta

"""L1 and R1 switch between Movies and TV Shows (the L1 and R1 work), in a
real, headless Firefox. Not part of the unit tests: it needs Firefox and
ffmpeg.

Home's lists, tabs and shelf, with invented films, shows and Continue watching
items; playing is faked. The buttons send J and L. Checks:

  - keys    nothing on the shelf or the Menu button; from the tabs, the first
            row and far down a list, round both ends; from inside a show; an
            empty list; a held button; capital letters
  - places  nothing to continue; the page moved by hand; a short window; a
            press while the page is still on its way
  - others  nothing with the menu or the remove question open, in Settings, in
            onboarding, and while a film plays or just after it
  - hints   at every window width in tests/window_sizes.py and in a short
            window: shown only while the buttons work, never moving a tab,
            never over one, nothing cut off, not focusable, a tap does nothing

Screenshots go to the folder given as the first argument.

Run from the repo root:  python3 tests/tab_buttons_check.py [screenshot-dir]
"""

import subprocess
import sys
import time
from http import HTTPStatus
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO))

from backend import library_index  # noqa: E402
from tests import continue_row_layout_check as layout  # noqa: E402
from tests import home_scroll_check as home  # noqa: E402
from tests.home_scroll_check import DOWN, EIGHT, LEFT, RIGHT, UP, at_home, at_tabs, held, press, row_clear, state, tap, wait  # noqa: E402
from tests.home_shell_check import FILMS  # noqa: E402
from tests.saved_library_check import ENTER, main  # noqa: E402
from tests.test_parsed_library import TV_FILES  # noqa: E402
from tests.window_sizes import SIZES, WINDOW, set_window  # noqa: E402

L1, R1 = "j", "l"
ALL_SIZES = {**SIZES, "w1280-short": (1280, 300)}

HINTS_JS = """
const box = (el) => { const b = el.getBoundingClientRect(); return {left: b.left, right: b.right, top: b.top, bottom: b.bottom, width: b.width, height: b.height}; };
const strip = document.getElementById('tab-strip');
const glyphs = [...strip.querySelectorAll('.en-glyph--shoulder')];
const probe = document.createElement('div');
probe.style.cssText = 'width: var(--en-c-glyph-shoulder-width); height: var(--en-c-glyph-shoulder-height)';
document.body.appendChild(probe);
const size = box(probe);
probe.remove();
return {
  words: glyphs.map(g => g.textContent), shown: glyphs.map(g => g.getClientRects().length > 0 && getComputedStyle(g).visibility === 'visible'),
  boxes: glyphs.map(box), size: [size.width, size.height], strip: box(strip), width: document.documentElement.clientWidth,
  tabs: [...strip.querySelectorAll('.tab')].map(box),
  letters: [...document.querySelectorAll('.source:not([hidden]) .letter-strip:not([hidden])')].map(box),
  gap: parseFloat(getComputedStyle(strip.querySelector('.en-tabs')).columnGap),
  quiet: glyphs.every(g => g.getAttribute('aria-hidden') === 'true' && g.tabIndex < 0),
  overflowX: document.documentElement.scrollWidth > document.documentElement.clientWidth,
};
"""


class App(home.App):
    """A film plays for as long as `playing` is set."""

    def __init__(self, settings, logs_dir):
        super().__init__(settings, logs_dir)
        app, base = self, self.httpd.RequestHandlerClass
        self.playing = False

        class Handler(base):
            def _handle_status(self):
                if app.playing:
                    self._send_json(HTTPStatus.OK, {"state": "playing"})
                else:
                    super()._handle_status()

        self.httpd.RequestHandlerClass = Handler


def hints(m):
    return m.js(HINTS_JS)


def on_tab(s, tab):
    return s["tab"] == tab and not s["episodes"]


def on_first(s, kind):
    return s["row"] == 0 and s["kind"] == kind and not s["episodes"] and row_clear(s)


def same(a, b):
    """Nothing happened: the same focus, list and place."""
    return all(a[k] == b[k] for k in ("y", "tab", "tile", "row", "key", "kind", "rowCount", "episodes", "picker"))


def nothing(m, check, text):
    before = state(m)
    for name, key in (("L1", L1), ("R1", R1)):
        s = press(m, key)
        check(f"{text}: {name} does nothing", same(before, s), [before, s])


def check_keys(m, check):
    nothing(m, check, "on the shelf")
    press(m, UP)
    nothing(m, check, "on the Menu button")
    press(m, DOWN)

    s = press(m, DOWN)
    place, seen = s["y"], []
    for key, tab in [(R1, "tv"), (R1, "movies"), (R1, "tv"), (R1, "movies"), (L1, "tv"), (L1, "movies"), (L1, "tv"), (L1, "movies")]:
        s = press(m, key)
        seen.append(on_tab(s, tab) and at_tabs(s) and s["y"] == place)
    check("from the tabs, round both ends: each press the other tab, the focus on the tabs, the page still", all(seen), seen)
    s = press(m, "L")
    check("a capital L counts too", on_tab(s, "tv"), s)
    s = press(m, "J")
    check("and a capital J", on_tab(s, "movies"), s)

    press(m, DOWN)
    seen = []
    for key, kind in [(R1, "show"), (R1, "movie"), (L1, "show"), (L1, "movie")]:
        s = press(m, key)
        seen.append(on_first(s, kind) and at_tabs(s) and s["y"] == place)
    check("from the first row: the other list's first row, at its top", all(seen), seen)
    for name, key in (("R1", R1), ("L1", L1)):
        deep = press(m, DOWN, 14)
        check("far down Movies", deep["row"] == 14 and deep["y"] > place + 100, deep)
        s = press(m, key)
        check(f"{name} from far down Movies: TV Shows, at its top, on its first row", on_first(s, "show") and s["y"] == place, s)
        press(m, DOWN)
        s = press(m, key)
        check(f"{name} again from its second row: Movies, at its top, on its first row", on_first(s, "movie") and s["y"] == place, s)

    for name, key in (("R1", R1), ("L1", L1)):
        press(m, UP)
        held(m, key, 6)
        s = state(m)
        check(f"{name} held on the tabs: one switch", on_tab(s, "tv"), s)
        press(m, DOWN)
        held(m, key, 5)
        s = state(m)
        check(f"{name} held in the list: one switch", on_first(s, "movie"), s)

    for name, key in (("R1", R1), ("L1", L1)):
        press(m, R1)
        s = press(m, ENTER)
        check("a show opens", s["episodes"], s)
        press(m, DOWN)
        s = press(m, key)
        check(f"{name} from a show's episodes: Movies, on its first row, the tabs at the top", on_first(s, "movie") and at_tabs(s), s)
        press(m, R1)
        press(m, ENTER)
        s = press(m, UP)
        check("Up from its first episode: the tabs", s["episodes"] and s["tab"] == "tv", s)
        s = press(m, key)
        check(f"{name} from a show's tabs: Movies, on the tabs, at the top", on_tab(s, "movies") and at_tabs(s), s)
        press(m, DOWN)

    press(m, UP, 2)
    check("back on the shelf", at_home(state(m)), state(m))
    home.keys(m, DOWN, R1)
    s = state(m)
    check("Down and R1 at once: TV Shows, the tabs at the top", on_tab(s, "tv") and at_tabs(s), s)
    home.keys(m, L1, UP, R1)
    s = state(m)
    check("Up and R1 at once: the shelf, and no switch", s["tile"] == 0 and s["y"] == 0 and s["rowCount"] > 14, s)


def check_by_hand(m, check):
    """The page moved as a finger would: what is on screen decides."""
    def drag(y):
        m.js(f"window.scrollTo(0, {y}); return true;")
        time.sleep(0.2)

    s = state(m)
    top = s["page"][0]
    for start in ("tile", "menu"):
        if start == "menu":
            press(m, UP, 2)
        drag(top + 150)
        check(f"dragged into the list, the focus on the {start}: the hints show", all(hints(m)["shown"]), hints(m))
        s = press(m, R1)
        check("and R1 switches, the focus on the tabs", on_tab(s, "tv") and at_tabs(s), s)
        press(m, L1)
    press(m, DOWN, 2)
    drag(top - 100)
    check("the shelf dragged back into view, the focus in the list: no hints", not any(hints(m)["shown"]), hints(m))
    nothing(m, check, "the shelf dragged back into view")


def check_others(m, app, check):
    """Screens and moments where the two buttons do nothing."""
    press(m, DOWN, 3)
    press(m, "m")
    s = state(m)
    check("the menu is open", s["picker"], s)
    nothing(m, check, "the menu open")
    press(m, "q")
    wait(m, lambda s: not s["picker"])

    # A film playing, and the moment it ends.
    before = state(m)
    app.playing = True
    m.press(ENTER)
    time.sleep(0.7)
    nothing(m, check, "a film playing")
    press(m, R1)
    app.playing = False
    s = wait(m, lambda s: s["ids"][:1] == ["m99"])
    check("back from the film: the same tab and row", s["key"] == before["key"] and at_tabs(s), [before, s])
    s = press(m, R1)
    check("and R1 works again", on_first(s, "show"), s)
    press(m, L1)

    # The remove question, once a film has gone.
    Path(app.gone).unlink()
    press(m, "r")
    time.sleep(1.5)
    press(m, "m")
    press(m, DOWN)
    press(m, ENTER)
    asked = "return document.getElementById('confirm-remove').open;"
    time.sleep(0.4)
    check("the remove question is open", m.js(asked))
    nothing(m, check, "the remove question open")
    check("the question is still open", m.js(asked))
    press(m, "q")
    wait(m, lambda s: not s["picker"])

    press(m, "m")
    m.js("document.querySelector('#home-menu [value=\"settings\"]').click(); return true;")
    time.sleep(0.5)
    where = "const a = document.activeElement; return [!document.getElementById('settings').hidden, document.getElementById('library').hidden, a.dataset.kind || a.className, a.textContent];"
    before = m.js(where)
    check("Settings is open", before[0] and before[1], before)
    for key in (L1, R1):
        m.press(key)
        check(f"Settings: {key} does nothing", m.js(where) == before, m.js(where))


def check_onboarding(m, app, check):
    m.send("WebDriver:Navigate", {"url": f"http://127.0.0.1:{app.port}/?again#onboarding"})
    where = "const a = document.activeElement, o = document.getElementById('onboarding'); return [!o.hidden, document.getElementById('library').hidden, a.textContent, o.textContent];"
    end = time.time() + 20
    while time.time() < end and not (m.js(where)[0] and m.js("return document.getElementById('loading').hidden && document.activeElement !== document.body;")):
        time.sleep(0.2)
    time.sleep(0.5)
    before = m.js(where)
    check("onboarding is open", before[0] and before[1], before)
    for key in (L1, R1):
        m.press(key)
        check(f"onboarding: {key} does nothing", m.js(where) == before, [before, m.js(where)])


def check_nothing_to_continue(m, check, size):
    s = state(m)
    h = hints(m)
    check(f"{size}, nothing to continue: the hints show on the tabs, where they fit", s["tab"] == "movies" and len(set(h["shown"])) == 1, h)
    fit = h["shown"][0]
    s = press(m, R1)
    check(f"{size}, nothing to continue: R1 on the tabs", on_tab(s, "tv"), s)
    s = press(m, R1)
    check(f"{size}, nothing to continue: and round", on_tab(s, "movies"), s)
    press(m, DOWN, 12)
    check(f"{size}, nothing to continue: the hints in the list", hints(m)["shown"] == [fit, fit], hints(m))
    s = press(m, L1)
    check(f"{size}, nothing to continue: L1 from far down: TV Shows on its first row", on_first(s, "show"), s)
    s = press(m, L1)
    check(f"{size}, nothing to continue: and Movies on its first row", on_first(s, "movie"), s)
    on = hints(m)["tabs"]
    s = press(m, UP, 2)
    check(f"{size}, nothing to continue: on the Menu button, no hints", s["kind"] == "menu" and not any(hints(m)["shown"]), hints(m))
    press(m, DOWN)
    with_hints = hints(m)["tabs"]
    press(m, UP)
    check(f"{size}, nothing to continue: the tabs don't move sideways with the hints",
          [t["left"] for t in hints(m)["tabs"]] == [t["left"] for t in with_hints] == [t["left"] for t in on], [with_hints, on])
    nothing(m, check, f"{size}, nothing to continue, on the Menu button")


def overlap(a, b):
    return a["left"] < b["right"] and b["left"] < a["right"] and a["top"] < b["bottom"] and b["top"] < a["bottom"]


def check_hints(m, check, shots_dir, size):
    h = hints(m)
    check(f"{size}: on the shelf, no hints", h["words"] == ["L1", "R1"] and not any(h["shown"]), h)
    home.shot(m, shots_dir, f"l1-r1-shelf-{size}")
    press(m, DOWN)
    h = hints(m)
    left, right = h["boxes"]
    room = min(min(t["left"] for t in h["tabs"]) - left["right"], right["left"] - max(t["right"] for t in h["tabs"]))
    fit = room >= h["gap"]
    check(f"{size}: on the tabs, {'both hints' if fit else 'no hints, as they do not fit'} ({room:.0f} px beside the tabs)",
          h["shown"] == [fit, fit] and (fit or size in ("w320", "w640")), h)
    check(f"{size}: Enamel's glyph at Enamel's size, level with the bar's middle", all(
        abs(b["width"] - h["size"][0]) < 0.1 and abs(b["height"] - h["size"][1]) < 0.1
        and abs(b["top"] + b["bottom"] - h["strip"]["top"] - h["strip"]["bottom"]) < 1.1 for b in h["boxes"]), h)
    check(f"{size}: at the bar's two ends, as far in on both sides",
          left["left"] >= 0 and abs(left["left"] - (h["width"] - right["right"])) < 0.6 and left["left"] < h["width"] / 8, h)
    check(f"{size}: signs only, no sideways scroll", h["quiet"] and not h["overflowX"], h)
    if fit:
        check(f"{size}: over no tab and no letters", not any(overlap(b, o) for b in h["boxes"] for o in h["tabs"] + h["letters"]), h)
    home.shot(m, shots_dir, f"l1-r1-tabs-{size}")
    m.js("const s = document.createElement('style'); s.id = 'no-glyphs'; s.textContent = '.tab-glyph { display: none !important; }'; document.head.appendChild(s); return true;")
    without = hints(m)["tabs"]
    m.js("document.getElementById('no-glyphs').remove(); return true;")
    check(f"{size}: the tabs are exactly where they are without them", without == h["tabs"], [without, h["tabs"]])
    s = press(m, R1)
    check(f"{size}: R1 works, hints or not", on_tab(s, "tv") and at_tabs(s), s)
    check(f"{size}: the same hints on TV Shows", hints(m)["shown"] == [fit, fit], hints(m))
    press(m, L1)
    s = press(m, DOWN, 10)
    h = hints(m)
    check(f"{size}: far down the list", s["row"] == 9 and h["shown"] == [fit, fit], h)
    if s["pinned"]:
        check(f"{size}: the hints stay with the tabs at the top", abs(h["strip"]["top"]) <= 1 and all(b["top"] >= 0 for b in h["boxes"]), h)
    else:
        check(f"{size}: the hints scroll away with the tabs", all(b["bottom"] <= 0 for b in h["boxes"]), h)
    home.shot(m, shots_dir, f"l1-r1-list-{size}")
    s = press(m, R1)
    check(f"{size}: R1 from there: TV Shows on its first row", on_first(s, "show"), s)
    press(m, L1)
    press(m, UP, 2)
    check(f"{size}: back on the shelf, no hints", not any(hints(m)["shown"]), hints(m))


def check_tap(m, check):
    before = press(m, DOWN)
    for b in hints(m)["boxes"]:
        tap(m, (b["left"] + b["right"]) / 2, (b["top"] + b["bottom"]) / 2)
        s = state(m)
        check("a tap on a hint does nothing", same(before, s), [before, s])
    press(m, UP)


def run(m, tmp, shots_dir, check):
    frame = tmp / "frame.jpg"
    subprocess.run(["ffmpeg", "-loglevel", "error", "-f", "lavfi", "-i", "testsrc=size=960x540",
                    "-frames:v", "1", str(frame)], check=True)
    layout.FRAME_JPG = frame.read_bytes()

    def library(name, films, shows):
        folder = tmp / name
        for base, files in ((folder / "Movies", films), (folder / "TV Shows", shows)):
            base.mkdir(parents=True)
            for rel in files:
                (base / rel).parent.mkdir(parents=True, exist_ok=True)
                (base / rel).write_bytes(b"")
        settings = {"movies_path": str(folder / "Movies"), "tv_path": str(folder / "TV Shows"), "mpv_command": "mpv",
                    "mpv_args": [], "resume": True, "keep_awake": False, "data_dir": str(folder / "data")}
        roots = {"movies": settings["movies_path"], "tv": settings["tv_path"]}
        library_index.save(folder / "data" / library_index.FILE_NAME, library_index.full_scan(roots, None, lambda a, b: None))
        app = App(settings, tmp)
        app.gone = folder / "Movies" / films[-1]
        return app

    def launch(app, items, size="w1280"):
        app.items = list(items)
        m.send("WebDriver:Navigate", {"url": f"http://127.0.0.1:{app.port}/"})
        set_window(m, *ALL_SIZES[size])
        wait(m, lambda s: not s["loading"] and s["library"] and len(s["ids"]) == len(items), 30)
        time.sleep(0.3)

    app = library("long", FILMS[:18], TV_FILES)
    try:
        for size in ALL_SIZES:
            launch(app, EIGHT, size)
            check_hints(m, check, shots_dir, size)
        for size in ("w320", "w1280"):
            launch(app, [], size)
            check_nothing_to_continue(m, check, size)
            home.shot(m, shots_dir, f"l1-r1-nothing-{size}")
        launch(app, EIGHT)
        check_keys(m, check)
        launch(app, EIGHT)
        check_tap(m, check)
        check_by_hand(m, check)
        launch(app, EIGHT)
        check_others(m, app, check)
        check_onboarding(m, app, check)
    finally:
        app.stop()

    app = library("no-shows", FILMS[:12], [])
    try:
        for items, text in ((EIGHT, "with a shelf"), ([], "nothing to continue")):
            launch(app, items)
            press(m, DOWN, 6)
            s = press(m, R1)
            check(f"an empty list, {text}: the focus on the tabs", on_tab(s, "tv") and s["rowCount"] == 0, s)
            s = press(m, R1)
            check(f"an empty list, {text}: and back to Movies, on the tabs", on_tab(s, "movies"), s)
    finally:
        app.stop()
    set_window(m, *WINDOW)


if __name__ == "__main__":
    sys.exit(main(run, prefix="tab-buttons-"))
