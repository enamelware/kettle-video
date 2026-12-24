# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Mario Carabotta

"""Enamel 0.26.0 comes in, and onboarding's place headings become its section
header (the Enamel 0.26.0 upgrade).

Checks: the vendored copy is at least 0.26.0 (the pin and the copies agreeing
is tests/test_enamel.py) and has the section header, with the group band gone;
onboarding builds each place's heading from the section header's classes, the
drive or the card first and the folder count as its detail; nothing in the
app, its tests or the docs that describe today's screens names the group band;
"Theming hooks" in docs/spec.md lists the new classes; the app's own styles
never set a button's fill, so buttons follow Enamel's; the parts that wait for
later work (the Top bar, the column, the section band, a row's buttons and
message at its end) aren't used yet. How it looks is tests/onboarding_check.py.

Run from the repo root:  python3 -m unittest tests.test_enamel_section_header -v
"""

import re
import unittest
from pathlib import Path

from tools.update_enamel import pinned_version

ROOT = Path(__file__).resolve().parent.parent
UI = ROOT / "ui"
VENDOR = ROOT / "vendor" / "enamel"
# The group band's name and classes, as Enamel had them before 0.23.0.
OLD = re.compile(r"en-band|group[ -]?band", re.I)


def read(path):
    return path.read_text(encoding="utf-8")


def ui_sources():
    return [path for path in sorted(UI.rglob("*")) if path.suffix in (".html", ".css", ".js")]


def theming_hooks():
    spec = read(ROOT / "docs" / "spec.md")
    return spec[spec.index("## Theming hooks"):]


class SectionHeaderTest(unittest.TestCase):
    def test_vendored_version_is_at_least_0_26_0(self):
        self.assertGreaterEqual(tuple(int(n) for n in pinned_version().split(".")), (0, 26, 0))

    def test_enamel_has_the_section_header_and_no_group_band(self):
        css = read(VENDOR / "components" / "enamel-components.css")
        for name in ("en-sectionheader", "en-sectionheader__name", "en-sectionheader__detail"):
            with self.subTest(name=name):
                self.assertRegex(css, r"\." + re.escape(name) + r"(?![\w-])")
        self.assertNotIn(".en-band", css)
        self.assertIn("### Section header\n", read(VENDOR / "DESIGN.md"))

    def test_onboarding_heads_each_place_with_a_section_header(self):
        js = read(UI / "js" / "onboarding.js")
        self.assertIn('heading.className = "folder-heading en-sectionheader";', js)
        self.assertIn('addSpan(heading, "en-sectionheader__name", "")', js)
        self.assertIn("icon(removable ? CARD_ICON : DRIVE_ICON)", js)
        self.assertIn('addSpan(heading, "en-sectionheader__detail", folders(place.folders.length))', js)

    def test_nothing_in_the_app_names_the_group_band(self):
        for path in ui_sources():
            with self.subTest(path=path.relative_to(ROOT).as_posix()):
                self.assertIsNone(OLD.search(read(path)))

    def test_no_test_or_current_doc_names_the_group_band(self):
        # The onboarding check's own guard against a band left behind, and
        # this file, are the only tests that may say it.
        allowed = {Path(__file__).name, "onboarding_check.py"}
        for path in sorted((ROOT / "tests").glob("*.py")):
            if path.name in allowed:
                continue
            with self.subTest(path=path.name):
                self.assertIsNone(OLD.search(read(path)))
        self.assertIsNone(OLD.search(read(ROOT / "docs" / "dev-environment.md")))
        self.assertIsNone(OLD.search(theming_hooks()))

    def test_theming_hooks_list_the_heading(self):
        hooks = theming_hooks()
        for name in ("h2.folder-heading.en-sectionheader", ".en-sectionheader__name", ".en-sectionheader__detail"):
            with self.subTest(name=name):
                self.assertIn(name, hooks)

    def test_the_app_never_sets_a_buttons_fill(self):
        for path in sorted((UI / "css").glob("*.css")):
            for rule in re.finditer(r"([^{}]*)\{([^{}]*)\}", read(path)):
                selector, body = rule.groups()
                if "en-button" in selector:
                    with self.subTest(path=path.name, selector=selector.strip()):
                        self.assertNotRegex(body, r"background")

    def test_the_parts_for_later_work_are_not_used_yet(self):
        for path in ui_sources():
            source = read(path)
            # The top bar is in use since the Home top bar work (tests/test_home_top_bar.py).
            for name in ("en-column", "en-sectionband", "en-row__actions", "en-row__message--trailing"):
                with self.subTest(path=path.name, name=name):
                    self.assertNotIn(name, source)


if __name__ == "__main__":
    unittest.main()
