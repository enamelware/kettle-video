# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Mario Carabotta

"""Check the hero above Continue watching in a real, headless Firefox (the
hero work): Home's large picture, title, length and resume line of the
focused tile. Not part of the unit tests: it needs Firefox and ffmpeg.

The server's Continue watching answer is replaced by invented items whose
pictures are plain colours, one each, so a picture behind the wrong words is
easy to see. Checks: the words for a film, a part, an episode, a missing
item, one with no picture and one with no known length; the hero following
the focus, with a direction held down too, and keeping the last item on the
tabs, the list and the Menu button; a picture that arrives late; removing
items down to none, when Home has no hero and no gap; captions under every
tile but the focused one; at every window width in tests/window_sizes.py and
in short windows, nothing moving with the focus, nothing cut off, the
focused tile and tab wholly on screen, the focused item's name readable in
the hero or under its tile, and enough contrast over a white picture for the
words in view, the focused Menu button and the letter strip. Prints the time
from a key press to the hero's change.

Run from the repo root:  python3 tests/hero_check.py [screenshot-dir]
"""

import base64
import subprocess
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
from tests.held_key_check import hold  # noqa: E402
from tests.loading_screen_check import UI_DIR  # noqa: E402
from tests.saved_library_check import DOWN, ENTER, main, wait_state  # noqa: E402
from tests.test_parsed_library import MOVIE_FILES, TV_FILES  # noqa: E402
from tests.window_sizes import SIZES, WINDOW, set_window  # noqa: E402

UP, RIGHT, LEFT, BACKSPACE = "", "", "", ""

# Short windows, wide and narrow, next to the widths every check uses.
ALL_SIZES = {**SIZES, "w640-short": (640, 360), "w1280-short": (1280, 480)}


def item(key, name, length="2 hr", resume="Resume at 30:00 · 90 min left", colour=None, missing=False):
    picture = f"/api/continue/picture/{key}?v=1" if colour else None
    return {"id": key, "kind": "movie", "title": name, "label": "", "name": name, "length": length,
            "resume": None if missing else resume, "position": 1800.0, "duration": 7200.0, "missing": missing,
            "picture": picture, "large_picture": f"{picture}&size=large" if picture else None, "colour": colour}


ITEMS = [
    item("film", "Other Movie", colour="white"),
    item("part", "Example Film · Part 2", "6 min", "Resume at 1:49 · 4 min left", "red"),
    item("long", "A Very Long Film Title That Needs More Than One Line Wherever It Is Shown", "1 hr 24 min", colour="white"),
    item("gone", "Gone Film", missing=True, colour="blue"),
    item("plain", "No Picture Film"),
    item("show", "Test Show · S2 E5", None, "Resume at 1:49", "lime"),
]
COLOURS = {"white": (255, 255, 255), "red": (255, 0, 0), "blue": (0, 0, 255), "lime": (0, 255, 0)}

HERO_JS = """
const shown = (el) => !!el && !el.closest('[hidden]') && getComputedStyle(el).visibility === 'visible';
const box = (el) => { const b = el.getBoundingClientRect(); return {left: b.left, right: b.right, top: b.top, bottom: b.bottom, width: b.width, height: b.height}; };
const lines = (el) => { const r = document.createRange(); r.selectNodeContents(el);
  return [...r.getClientRects()].map(b => ({left: b.left, right: b.right, top: b.top, bottom: b.bottom})); };
const hero = document.getElementById('hero');
const words = [...hero.querySelectorAll('.hero-item')].filter(shown);
const pictures = [...hero.querySelectorAll('.hero-picture')].filter(shown);
const tiles = [...document.querySelectorAll('.continue-tile')];
const active = document.activeElement;
const text = (part) => { const el = words[0] && words[0].querySelector(part); return el ? el.textContent : null; };
const probe = document.createElement('div');
probe.style.width = 'calc(var(--en-focus-ring-offset) + var(--en-focus-ring-width))';
document.body.appendChild(probe);
const ring = probe.getBoundingClientRect().width;
probe.remove();
const page = (b) => Math.round((b.top + window.scrollY) * 2) / 2;
return {
  loading: !document.getElementById('loading').hidden,
  hero: shown(hero), ids: words.map(w => w.dataset.id),
  title: text('.hero-title'), length: text('.hero-length'), resume: text('.hero-resume'),
  icon: !!words[0] && !!words[0].querySelector('.hero-icon') && words[0].querySelector('.hero-icon').naturalWidth > 0,
  pictures: pictures.map(p => p.dataset.id),
  pictureReady: pictures.every(p => p.complete && p.naturalWidth > 0),
  ready: hero.querySelectorAll('.hero-picture[data-ready]').length,
  tiles: tiles.map(t => t.dataset.id),
  captions: tiles.map(t => { const c = t.querySelector('.continue-caption'); const cs = getComputedStyle(c);
    return cs.opacity === '0' || cs.display === 'none' || cs.visibility !== 'visible' ? null : c.textContent; }),
  // The focused item's name, line by line: in the hero, and under its tile.
  titleLines: words[0] ? lines(words[0].querySelector('.hero-title')) : [],
  captionLines: active.matches('.continue-tile') ? lines(active.querySelector('.continue-caption')) : [],
  captionRoom: tiles.map(t => t.querySelector('.continue-caption').offsetHeight),
  tile: tiles.indexOf(active), tab: active.dataset.tab || null, row: active.matches('.file-row'), kind: active.dataset.kind || null,
  wordsBox: words[0] ? box(words[0]) : null,
  parts: words[0] ? [...words[0].children].map(c => ({...box(c), cut: c.scrollWidth > c.clientWidth + 1 && getComputedStyle(c).display !== 'inline'})) : [],
  pictureBox: box(hero.querySelector('.hero-pictures')),
  headingBox: box(document.querySelector('.continue-heading')),
  frame: active.matches('.continue-tile') ? box(active.querySelector('.continue-frame')) : null,
  menuBox: box(document.querySelector('[data-kind="menu"]')),
  activeBox: box(active), ring,
  bar: document.getElementById('hint-bar').getBoundingClientRect().top,
  // Where everything under the hero sits on the page, for "nothing moves".
  places: [page(box(document.querySelector('.continue-heading'))), page(box(document.getElementById('tab-strip'))),
           ...tiles.map(t => t.offsetTop)],
  width: document.documentElement.clientWidth, height: window.innerHeight,
  overflowX: document.documentElement.scrollWidth > document.documentElement.clientWidth,
  strip: (() => { const s = document.querySelector('.letter-strip'); return shown(s) ? box(s) : null; })(),
};
"""

# From each key press: how long until the hero is right for the focused tile
# (the handlers have run) and until a frame with it has been drawn.
TIMING_JS = """
window.__hero = [];
window.addEventListener('keydown', () => {
  const start = performance.now();
  requestAnimationFrame(() => {
    const changed = document.activeElement.dataset.id === (document.querySelector('.hero-item[data-current]') || {dataset: {}}).dataset.id;
    const wrong = [...document.querySelectorAll('.hero-picture')].filter(p => getComputedStyle(p).visibility === 'visible' && p.dataset.id !== document.activeElement.dataset.id).length;
    const channel = new MessageChannel();
    channel.port1.onmessage = () => window.__hero.push({ms: performance.now() - start, changed, wrong});
    channel.port2.postMessage(null);
  });
}, true);
return true;
"""


class App:
    """One server whose Continue watching answer is `items`."""

    def __init__(self, settings, logs_dir, pictures):
        httpd_ref = {}
        self.items, self.late, self.arrive = [], set(), threading.Event()
        self.httpd = ThreadingHTTPServer(("127.0.0.1", 0), None)
        self.port = self.httpd.server_address[1]
        self.patch = mock.patch.object(server, "_log", lambda line: None)
        self.patch.start()
        base = make_handler(UI_DIR, logs_dir, settings, httpd_ref, self.port)
        app = self

        class Handler(base):
            def log_message(self, format, *args):
                pass

            def _handle_mpv_status(self):
                self._send_json(HTTPStatus.OK, {"available": True})

            def _handle_continue(self):
                self._send_json(HTTPStatus.OK, {"items": app.items})

            def _handle_continue_remove(self):
                key = self._read_json_body()["id"]
                app.items = [i for i in app.items if i["id"] != key]
                self._send_json(HTTPStatus.OK, {"ok": True})

            def _handle_picture(self):
                key = self.path.split("?")[0].rsplit("/", 1)[-1]
                if key in app.late and self.path.endswith("size=large"):
                    app.arrive.wait(60)
                body = pictures[next(i["colour"] for i in ITEMS if i["id"] == key)]
                self.send_response(HTTPStatus.OK)
                self.send_header("Content-Type", "image/jpeg")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

        self.httpd.RequestHandlerClass = Handler
        httpd_ref["server"] = self.httpd
        threading.Thread(target=self.httpd.serve_forever, daemon=True).start()

    def stop(self):
        self.httpd.shutdown()
        self.httpd.server_close()
        self.patch.stop()


def hero(m):
    return m.js(HERO_JS)


def wait(m, predicate, timeout=5):
    end = time.time() + timeout
    while time.time() < end:
        s = hero(m)
        if predicate(s):
            return s
        time.sleep(0.1)
    return hero(m)


def go_to(m, index):
    """The focus on tile `index`, its movement finished."""
    for _ in range(12):
        s = hero(m)
        if s["tile"] == index:
            break
        m.press(UP if s["tile"] < 0 and s["kind"] != "menu" else DOWN if s["tile"] < 0
                else RIGHT if s["tile"] < index else LEFT)
    m.settle()
    return hero(m)


class Pixels:
    """A screenshot's pixels, read with ffmpeg, in the page's own pixels."""

    def __init__(self, png, width):
        raw = subprocess.run(["ffmpeg", "-loglevel", "error", "-i", "-", "-f", "rawvideo", "-pix_fmt", "rgb24", "-"],
                             input=png, capture_output=True, check=True).stdout
        self.raw, self.w = raw, int.from_bytes(png[16:20], "big")
        self.h = len(raw) // (3 * self.w)
        self.scale = self.w / width

    def at(self, x, y):
        col, line = (min(max(int(v * self.scale), 0), top - 1) for v, top in ((x, self.w), (y, self.h)))
        start = 3 * (line * self.w + col)
        return tuple(self.raw[start:start + 3])

    def brightest(self, box, bottom):
        """The lightest pixel in the part of `box` above `bottom`."""
        points = [(box["left"] + box["width"] * i / 40, box["top"] + box["height"] * j / 20)
                  for i in range(41) for j in range(21)]
        return max((self.at(x, y) for x, y in points if 0 <= y < bottom), key=luminance, default=(0, 0, 0))


def luminance(colour):
    parts = [c / 255 / 12.92 if c / 255 <= 0.04045 else ((c / 255 + 0.055) / 1.055) ** 2.4 for c in colour]
    return 0.2126 * parts[0] + 0.7152 * parts[1] + 0.0722 * parts[2]


def contrast(a, b):
    high, low = sorted((luminance(a), luminance(b)), reverse=True)
    return (high + 0.05) / (low + 0.05)


def screenshot(m, path=None):
    png = base64.b64decode(m.send("WebDriver:TakeScreenshot", {"full": False})["value"])
    if path:
        path.write_bytes(png)
    return png


def behind(m, selector, width):
    """The page as drawn without `selector`, to measure what is behind it."""
    m.js(f"for (const e of document.querySelectorAll({selector!r})) e.style.opacity = '0'; return true;")
    time.sleep(0.2)
    pixels = Pixels(screenshot(m), width)
    m.js(f"for (const e of document.querySelectorAll({selector!r})) e.style.opacity = ''; return true;")
    return pixels


def token(m, name):
    value = m.js("const p = document.createElement('div'); p.style.color = 'var(" + name + ")'; document.body.appendChild(p);"
                 "const c = getComputedStyle(p).color; p.remove(); return c;")
    return tuple(int(v) for v in value[value.index("(") + 1:-1].split(",")[:3])


def check_words(m, check):
    expected = {
        "film": ("Other Movie", "2 hr", "Resume at 30:00 · 90 min left", True, ["film"]),
        "part": ("Example Film · Part 2", "6 min", "Resume at 1:49 · 4 min left", True, ["part"]),
        "gone": ("Gone Film", "2 hr", "Missing", False, ["gone"]),
        "plain": ("No Picture Film", "2 hr", "Resume at 30:00 · 90 min left", True, []),
        "show": ("Test Show · S2 E5", None, "Resume at 1:49", True, ["show"]),
    }
    for index, key in enumerate(i["id"] for i in ITEMS):
        s = go_to(m, index)
        if key in expected:
            check(f"{key}: the hero says {s['title']!r}, {s['length']!r}, {s['resume']!r}",
                  (s["title"], s["length"], s["resume"], s["icon"], s["pictures"]) == expected[key]
                  and s["ids"] == [key], s)
        names = [None if i == index else it["name"] for i, it in enumerate(ITEMS)]
        check(f"{key}: no caption on the focused tile, its room kept, the others have their names",
              s["captions"] == names and all(s["captionRoom"]), s)


def check_following(m, check):
    go_to(m, 0)
    m.js(TIMING_JS)
    for _ in range(5):
        m.press(RIGHT)
        time.sleep(0.15)
    hold(m, LEFT, 4)
    s = wait(m, lambda s: s["tile"] == 1)
    times = wait_times(m, 9)
    check("a held direction: the hero ends on the tile the focus is on", s["ids"] == ["part"] == s["pictures"], s)
    check("every press: the hero changed in the same frame, never another item's picture",
          len(times) == 9 and all(t["changed"] and not t["wrong"] for t in times), times)
    ms = sorted(t["ms"] for t in times)
    print(f"key press to the hero drawn: {ms[len(ms) // 2]:.0f} ms typical, {ms[-1]:.0f} ms at most ({len(ms)} presses)")
    check("the hero is drawn within 100 ms of the press", ms[-1] < 100, ms)

    for key, where in ((UP, "the Menu button"), (DOWN, "the tile again"), (DOWN, "the tabs"), (DOWN, "the list"),
                       (UP, "the tabs again"), (UP, "the shelf again")):
        m.press(key)
        m.settle()  # the page moves there (the moving shelf work)
        s = hero(m)
        check(f"on {where}: the hero keeps the last item", s["ids"] == ["part"] == s["pictures"], s)
        if where in ("the tabs", "the list"):
            check(f"on {where}: every tile has its name", s["captions"] == [i["name"] for i in ITEMS], s)
    check("and the focus is back on its tile", s["tile"] == 1, s)


def wait_times(m, count):
    end = time.time() + 3
    while time.time() < end and len(m.js("return window.__hero;")) < count:
        time.sleep(0.1)
    return m.js("return window.__hero;")


def check_layout(m, check, shots_dir):
    soft, muted = token(m, "--en-text-soft"), token(m, "--en-text-muted")
    cream = token(m, "--en-focus-fill")
    for size, (w, h) in ALL_SIZES.items():
        set_window(m, w, h)
        time.sleep(0.5)
        places = []
        for index, entry in enumerate(ITEMS):
            s = go_to(m, index)
            places.append(s["places"])
            reach = s["ring"]
            check(f"{size}, {entry['id']}: the focused tile and its ring are wholly above the hint bar",
                  s["frame"]["top"] - reach >= -0.5 and s["frame"]["bottom"] + reach <= s["bar"] + 0.5
                  and s["frame"]["left"] >= 0 and s["frame"]["right"] <= s["width"], s)
            check(f"{size}, {entry['id']}: no word cut off or over the Menu button, no sideways scroll",
                  not s["overflowX"] and all(not p["cut"] and p["left"] >= 0 and p["right"] <= s["width"] for p in s["parts"])
                  and s["wordsBox"]["bottom"] <= s["headingBox"]["top"] + 0.5
                  and not any(overlap(p, s["menuBox"]) for p in s["parts"]), s)
            # In one place: the whole title in the hero, or else under the
            # tile, where the smallest window has room for its first line.
            in_hero = bool(s["titleLines"]) and all(readable(line, s) for line in s["titleLines"])
            under = [readable(line, s) for line in s["captionLines"]]
            check(f"{size}, {entry['id']}: its name can be read "
                  + ("in the hero" if in_hero else f"under its tile, {sum(under)} of {len(under)} lines"),
                  s["captions"][index] is None if in_hero else s["captions"][index] == entry["name"] and under[:1] == [True], s)
            screenshot(m, shots_dir / f"hero-{entry['id']}-{size}.png")
            if entry["colour"] != "white":
                continue
            pixels = behind(m, ".hero-item, .continue-heading", s["width"])
            for part, box in zip(("title", "length", "resume line"), s["parts"]):
                if not readable(box, s):
                    continue  # out of view: nothing to measure
                colour = pixels.brightest(box, s["bar"])
                check(f"{size}, {entry['id']}: the {part} over a white picture, {contrast(soft, colour):.1f}:1",
                      contrast(soft, colour) >= 4.5, [box, colour])
            if s["strip"]:
                colour = behind(m, ".letter-strip", s["width"]).brightest(s["strip"], s["bar"])
                check(f"{size}: the letter strip over a white picture, {contrast(muted, colour):.1f}:1",
                      contrast(muted, colour) >= 4.5, colour)
        check(f"{size}: nothing on the page moves with the focus", all(p == places[0] for p in places), places)

        go_to(m, 0)
        m.press(UP)
        m.settle()
        s = hero(m)
        colour = behind(m, '[data-kind="menu"]', s["width"]).brightest(s["menuBox"], s["bar"])
        check(f"{size}: the focused Menu button over a white picture, {contrast(cream, colour):.1f}:1",
              s["kind"] == "menu" and contrast(cream, colour) >= 3, [s["kind"], colour])
        screenshot(m, shots_dir / f"hero-menu-{size}.png")
        m.press(DOWN)
        m.press(DOWN)
        m.settle()
        s = hero(m)
        check(f"{size}: the focused tab is wholly above the hint bar",
              s["tab"] == "movies" and s["activeBox"]["top"] >= 0 and s["activeBox"]["bottom"] + s["ring"] <= s["bar"] + 0.5, s)
    set_window(m, *WINDOW)
    time.sleep(0.5)

    # The picture's place and fades, on the window the checks use.
    s = go_to(m, 0)
    pixels = Pixels(screenshot(m), s["width"])
    page = token(m, "--en-surface-page")
    box = s["pictureBox"]
    check("the picture fills the right two thirds, from the top to the shelf",
          abs(box["width"] / s["width"] - 2 / 3) < 0.01 and abs(box["right"] - s["width"]) < 1 and box["top"] == 0
          and s["headingBox"]["top"] < box["bottom"] <= s["frame"]["top"], [box, s["frame"]])
    edges = [pixels.at(box["left"] + 1, box["height"] / 2), pixels.at(s["width"] * 0.7, box["bottom"] - 2)]
    check("it has no edge on the left or at the bottom",
          all(abs(a - b) <= 14 for edge in edges for a, b in zip(edge, page)), [edges, page])
    bright = pixels.at(s["width"] * 0.88, box["height"] * 0.45)
    check("and is drawn as it is on its bright part", min(bright) > 240, bright)


def readable(box, s):
    """Wholly in the window, above the hint bar."""
    return box["top"] >= -1 and box["bottom"] <= s["bar"] + 1 and box["left"] >= 0 and box["right"] <= s["width"]


def overlap(a, b):
    return a["left"] < b["right"] and b["left"] < a["right"] and a["top"] < b["bottom"] and b["top"] < a["bottom"]


def run(m, tmp, shots_dir, check):
    movies, tv, data = tmp / "Movies", tmp / "TV Shows", tmp / "data"
    for base, files in ((movies, MOVIE_FILES), (tv, TV_FILES)):
        for rel in files:
            (base / rel).parent.mkdir(parents=True, exist_ok=True)
            (base / rel).write_bytes(b"")
    pictures = {}
    for colour in COLOURS:
        made = tmp / f"{colour}.jpg"
        subprocess.run(["ffmpeg", "-loglevel", "error", "-f", "lavfi", "-i", f"color={colour}:size=1280x720",
                        "-frames:v", "1", str(made)], check=True)
        pictures[colour] = made.read_bytes()
    settings = {"movies_path": str(movies), "tv_path": str(tv), "mpv_command": "mpv", "mpv_args": [],
                "resume": True, "keep_awake": False, "data_dir": str(data)}
    app = App(settings, tmp, pictures)

    def launch(items, late=()):
        app.items, app.late = items, set(late)
        m.send("WebDriver:Navigate", {"url": f"http://127.0.0.1:{app.port}/"})
        return wait(m, lambda s: not s["loading"] and len(s["tiles"]) == len(items)
                    and (late or s["ready"] == sum(1 for i in items if i["picture"])), 30)

    try:
        m.send("WebDriver:Navigate", {"url": f"http://127.0.0.1:{app.port}/"})
        wait_state(m, lambda s: not s["loading"] and (s["library"] or s["firstScan"]), 30)
        m.press(ENTER)  # Open my library
        wait_state(m, lambda s: s["library"], 30)

        s = launch([])
        check("nothing to continue: no hero, the tabs right under the Menu button, as without it",
              not s["hero"] and s["ids"] == [] and s["tab"] == "movies", s)
        empty = s["places"][1]

        s = launch(ITEMS)
        check("at launch: the first tile has the focus and the hero shows it, every picture loaded ahead",
              s["hero"] and s["tile"] == 0 and s["ids"] == ["film"] == s["pictures"] and s["ready"] == 5, s)
        check_words(m, check)
        check_following(m, check)
        check_layout(m, check, shots_dir)

        # A picture that comes late: never another item's behind these words.
        s = launch(ITEMS, late=["part"])
        m.press(RIGHT)
        s = wait(m, lambda s: s["tile"] == 1, 1)
        check("a late picture: its words show at once, on the plain page", s["ids"] == ["part"] and s["pictures"] == [], s)
        m.press(LEFT)
        wait(m, lambda s: s["tile"] == 0)
        app.arrive.set()
        wait(m, lambda s: s["ready"] == 5)
        s = hero(m)
        check("arriving once the focus has moved on, it stays out of sight", s["ids"] == ["film"] == s["pictures"], s)
        s = go_to(m, 1)
        check("and it is there when its item is shown", s["pictures"] == ["part"], s)

        # X: the hero shows the item the focus moves to, down to none.
        app.items = list(ITEMS)
        for left, focused in ((5, "long"), (4, "gone")):
            m.press(BACKSPACE)
            s = wait(m, lambda s: len(s["tiles"]) == left and s["tile"] >= 0)
            check(f"X: the hero shows the item the focus moved to ({focused})", s["ids"] == [focused] == s["pictures"], s)
        for left in (3, 2, 1, 0):
            m.press(BACKSPACE)
            s = wait(m, lambda s: len(s["tiles"]) == left)
            time.sleep(0.2)
        s = hero(m)
        check("X on the last one: no hero, and Home is laid out as with nothing to continue",
              not s["hero"] and s["ids"] == [] and s["tab"] == "movies" and s["places"][1] == empty, [s, empty])
    finally:
        app.stop()


if __name__ == "__main__":
    sys.exit(main(run, prefix="hero-"))
