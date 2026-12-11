# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Mario Carabotta
"""Decisions follow the handbook's three levels (the decision levels work).

The steps are the handbook plugin's: CLAUDE.md doesn't repeat them, the
workflow settings name the decision log, and the public page describes them.
Run: scripts/test.sh unit tests.test_decision_levels
"""

import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def read(rel):
    return (ROOT / rel).read_text(encoding="utf-8")


class ThreeLevels(unittest.TestCase):
    def test_claude_md_does_not_repeat_the_handbook(self):
        text = read("CLAUDE.md")
        for old in ("**Decide yourself**", "If two options seem equal", "review all of these together",
                    "Decided: <what>"):
            with self.subTest(old=old):
                self.assertNotIn(old, text)

    def test_the_settings_name_the_decision_log(self):
        log = json.loads(read(".claude/enamelware.json"))["decisionLog"]
        self.assertEqual(log, "docs/decisions.md")
        self.assertTrue((ROOT / log).is_file())

    def test_the_public_page_says_the_same(self):
        page = read("docs/how-this-repo-is-built.md")
        self.assertIn("three levels of the Enamelware handbook", page)
        self.assertNotIn("so the designer can review all of them together", page)


class Recorded(unittest.TestCase):
    def test_decision_is_recorded(self):
        self.assertRegex(read("docs/decisions.md"),
                         r"## \d{4}-\d\d-\d\d — Decisions follow the handbook's three levels")


if __name__ == "__main__":
    unittest.main()
