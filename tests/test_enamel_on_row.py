# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Mario Carabotta

"""Enamel 0.27.0 comes in: a resting button is solid again, and a row's
buttons take the see-through "On row" variant by themselves (issue 93, the
Enamel 0.27.0 upgrade).

Checks: the vendored copy is at least 0.27.0 (the pin and the copies agreeing
is tests/test_enamel.py); in it, a resting Default button is filled with the
solid control grey and the buttons in a row's actions with the see-through
fill; onboarding's "Use this folder" button sits in Enamel's row actions, so it
takes On row with no class of its own; and the app's own styles never use the
see-through fill or set the On row class, so every other button stays solid.
How it looks is tests/onboarding_check.py and tests/hero_check.py.

Run from the repo root:  python3 -m unittest tests.test_enamel_on_row -v
"""

import re
import unittest
from pathlib import Path

from tools.update_enamel import pinned_version

ROOT = Path(__file__).resolve().parent.parent
UI = ROOT / "ui"
VENDOR = ROOT / "vendor" / "enamel"


def read(path):
    return path.read_text(encoding="utf-8")


def rules(css):
    """Each plain rule in a stylesheet, as (selector, body)."""
    for match in re.finditer(r"([^{}]*)\{([^{}]*)\}", css):
        yield match.group(1).strip(), match.group(2)


def body_of(css, selector):
    for found, body in rules(css):
        if found.split("*/")[-1].strip() == selector:
            return body
    raise AssertionError(f"no rule for {selector}")


class OnRowTest(unittest.TestCase):
    def setUp(self):
        self.css = read(VENDOR / "components" / "enamel-components.css")

    def test_vendored_version_is_at_least_0_27_0(self):
        self.assertGreaterEqual(tuple(int(n) for n in pinned_version().split(".")), (0, 27, 0))

    def test_a_resting_button_is_solid(self):
        self.assertIn("background-color: var(--en-surface-control);", body_of(self.css, ".en-button"))

    def test_a_rows_buttons_take_on_row(self):
        fill = "background-color: var(--en-c-button-fill);"
        self.assertIn(fill, body_of(self.css, ".en-row__actions .en-button"))
        self.assertIn(fill, body_of(self.css, ".en-button--on-row"))
        self.assertIn("**On row**", read(VENDOR / "DESIGN.md"))

    def test_onboardings_folder_button_sits_in_the_row_actions(self):
        js = read(UI / "js" / "onboarding.js")
        self.assertIn('actions.className = "folder-actions en-row__actions";', js)
        self.assertIn('const button = actionButton("folder-use", "use", USE_FOLDER, false);', js)
        self.assertIn("actions.appendChild(button);", js)

    def test_the_app_never_picks_a_buttons_fill(self):
        for path in sorted(UI.rglob("*")):
            if path.suffix not in (".html", ".css", ".js"):
                continue
            text = read(path)
            with self.subTest(path=path.relative_to(ROOT).as_posix()):
                self.assertNotIn("--en-c-button-fill", text)
                self.assertNotIn("en-button--on-row", text)


if __name__ == "__main__":
    unittest.main()
