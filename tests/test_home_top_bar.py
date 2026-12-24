# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Mario Carabotta

"""Home's tabs are Enamel's top bar (the Home top bar work), without a browser.

Checks: the tabs sit in Enamel's top bar with no title strip, L1 first and R1
last in its tab row; the app keeps no bar of its own (no pinning, surface,
shadow, padding or height of its own, no glyph placing, no code that fits the
glyphs, no data-over-list); L1 and R1 select through Enamel's tabs functions;
in a short window the bar scrolls with the page in Enamel's way.
tests/tab_buttons_check.py and tests/home_scroll_check.py drive it in a real
Firefox.

Run from the repo root:  python3 -m unittest tests.test_home_top_bar -v
"""

import re
import unittest
from html.parser import HTMLParser
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
UI = ROOT / "ui"
PAGE = (UI / "index.html").read_text(encoding="utf-8")
CSS = re.sub(r"/\*.*?\*/", "", (UI / "css" / "defaults.css").read_text(encoding="utf-8"), flags=re.S)
APP_JS = (UI / "js" / "app.js").read_text(encoding="utf-8")
SCROLL_JS = (UI / "js" / "home_scroll.js").read_text(encoding="utf-8")


class _Tree(HTMLParser):
    """Each element's tag, attributes and the index of its parent."""

    VOID = {"meta", "link", "input", "img", "br", "hr"}

    def __init__(self):
        super().__init__()
        self.elements, self.stack = [], []

    def handle_starttag(self, tag, attrs):
        parent = self.stack[-1] if self.stack else None
        self.elements.append((tag, dict(attrs), parent))
        if tag not in self.VOID:
            self.stack.append(len(self.elements) - 1)

    def handle_endtag(self, tag):
        if tag not in self.VOID and self.stack:
            self.stack.pop()


def tree():
    parser = _Tree()
    parser.feed(PAGE)
    return parser.elements


def classes(attrs):
    return set((attrs.get("class") or "").split())


def children(elements, index):
    return [(i, e) for i, e in enumerate(elements) if e[2] == index]


def declarations(selector, css=CSS):
    """Every declaration of the rules whose selector list holds `selector`."""
    found = []
    for selectors, body in re.findall(r"([^{}]+)\{([^{}]*)\}", css):
        if selector in [s.strip() for s in selectors.split(",")]:
            found += re.findall(r"([\w-]+)\s*:\s*([^;]+);", body)
    return found


class InEnamelsTopBarTest(unittest.TestCase):
    def setUp(self):
        self.elements = tree()
        self.bars = [i for i, (_, attrs, _) in enumerate(self.elements) if "en-topbar" in classes(attrs)]

    def test_one_top_bar_the_tab_strip_with_no_title_strip(self):
        self.assertEqual(len(self.bars), 1)
        tag, attrs, _ = self.elements[self.bars[0]]
        self.assertEqual((tag, attrs.get("id")), ("header", "tab-strip"))
        self.assertIn("hidden", attrs)
        kids = children(self.elements, self.bars[0])
        self.assertEqual([classes(a) for _, (_, a, _) in kids], [{"en-topbar__tabs"}], "only the tab row, no title strip")

    def test_l1_the_tabs_and_r1_in_its_tab_row(self):
        row = children(self.elements, self.bars[0])[0][0]
        kids = children(self.elements, row)
        self.assertEqual(len(kids), 3)
        (l1, (_, l1_attrs, _)), (tabs, (tabs_tag, tabs_attrs, _)), (r1, (_, r1_attrs, _)) = kids
        for attrs in (l1_attrs, r1_attrs):
            self.assertLessEqual({"en-glyph", "en-glyph--shoulder"}, classes(attrs))
            self.assertEqual(attrs.get("aria-hidden"), "true")
        self.assertEqual((tabs_tag, classes(tabs_attrs), tabs_attrs.get("role")), ("nav", {"en-tabs"}, "tablist"))
        names = [a.get("data-tab") for _, (_, a, _) in children(self.elements, tabs)]
        self.assertEqual(names, ["movies", "tv"])

    def test_l1_is_the_first_and_r1_the_last(self):
        start = PAGE.index('<header id="tab-strip"')
        row = PAGE[start:PAGE.index("</header>", start)]
        glyphs = re.findall(r'en-glyph--shoulder" aria-hidden="true">(\w+)<', row)
        self.assertEqual(glyphs, ["L1", "R1"])


class NoBarOfItsOwnTest(unittest.TestCase):
    def test_the_strip_is_only_placed_on_the_page(self):
        # Full width out of the page's side margin, the page's space under it.
        props = [prop for prop, _ in declarations(".tab-strip")]
        self.assertEqual(sorted(set(props)), ["margin", "position"])
        # position only in the short window, Enamel's own way to let it scroll.
        short = CSS[CSS.index("@media (max-height: 20rem)"):]
        self.assertEqual([v.strip() for p, v in declarations(".tab-strip", short) if p == "position"], ["relative"])
        self.assertEqual([p for p, _ in declarations(".tab-strip", CSS[:CSS.index("@media (max-height: 20rem)")])], ["margin"])

    def test_no_look_or_placing_of_its_own(self):
        own = re.compile(r"^(position|top|left|right|inset(-.*)?|margin(-.*)?|z-index|background(-.*)?|box-shadow|backdrop-filter|"
                         r"padding(-.*)?|min-height|gap|align-items|justify-content)$")
        for selectors, body in re.findall(r"([^{}]+)\{([^{}]*)\}", CSS):
            if "tab-glyph" not in selectors and "data-stage" not in selectors:
                continue
            for prop, value in re.findall(r"([\w-]+)\s*:\s*([^;]+);", body):
                with self.subTest(selectors=selectors.strip(), prop=prop):
                    self.assertNotRegex(prop, own)

    def test_the_app_only_decides_when_the_glyphs_show(self):
        # The visibility rules key on Enamel's data-glyphs-fit="false", never
        # the app's old presence-only attribute.
        glyph_rules = [s for s, _ in re.findall(r"([^{}]+)\{([^{}]*)\}", CSS) if "tab-glyph" in s]
        self.assertTrue(glyph_rules)
        for selectors in glyph_rules:
            self.assertNotRegex(selectors, r"\[data-glyphs-fit\]")
            self.assertNotIn("data-side", selectors)

    def test_old_hooks_and_fitting_code_are_gone(self):
        for text, name in ((CSS, "defaults.css"), (APP_JS, "app.js"), (SCROLL_JS, "home_scroll.js"), (PAGE, "index.html")):
            with self.subTest(file=name):
                self.assertNotIn("data-over-list", text)
                self.assertNotIn("data-side", text)
        self.assertNotIn("fitTabGlyphs", APP_JS)
        self.assertNotRegex(APP_JS, r"toggleAttribute\(\"data-glyphs-fit\"")

    def test_l1_and_r1_select_through_enamel(self):
        body = APP_JS[APP_JS.index("function turnTab("):]
        body = body[:body.index("\n}\n")]
        self.assertIn("window.EnamelUI.tabs.previous", body)
        self.assertIn("window.EnamelUI.tabs.next", body)
        self.assertIn("tabsTurn(keyboard)", body)
        self.assertNotIn("TAB_ORDER", body)


if __name__ == "__main__":
    unittest.main()
