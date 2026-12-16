# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Mario Carabotta

"""The hero above Continue watching (the hero work): the quick checks on its
styles. The browser check (hero_check.py) drives and measures it.

Run from the repo root:  python3 -m unittest tests.test_hero -v
"""

import re
import unittest
from pathlib import Path

from tests.test_design_system_frame import rules

UI = Path(__file__).resolve().parent.parent / "ui"


def hero_rules():
    return [(names, dict(decls)) for names, decls in rules() if any(".hero" in name for name in names)]


class HeroStylesTest(unittest.TestCase):
    def test_the_fades_are_plain_gradients(self):
        self.assertGreater(len(hero_rules()), 8)
        for names, decls in hero_rules():
            for prop in ("filter", "backdrop-filter", "mask", "mask-image", "mix-blend-mode", "transition", "animation"):
                self.assertNotIn(prop, decls, names)

    def test_colours_and_text_sizes_are_enamels(self):
        for names, decls in hero_rules():
            for prop in ("color", "background", "background-color", "font-size"):
                with self.subTest(rule=names, prop=prop):
                    value = decls.get(prop, "")
                    self.assertNotRegex(value, r"#[0-9a-fA-F]{3}|rgb|\d(rem|px|em)\b")
                    if prop == "font-size" and value:
                        self.assertRegex(value, r"^var\(--en-text-")

    def test_the_icon_is_the_one_in_the_repo(self):
        source = re.search(r'icon\.src = "([^"]+)"', (UI / "js" / "app.js").read_text(encoding="utf-8")).group(1)
        self.assertEqual(source, "artwork/icon.png")
        self.assertTrue((UI / source).is_file())


if __name__ == "__main__":
    unittest.main()
