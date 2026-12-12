# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Mario Carabotta
"""The size limits (the size-rules work): the limits are the handbook's, and
Kettle Video's own files behind them are listed once, in CLAUDE.md.
Run: scripts/test.sh unit tests.test_handbook_sizes
"""

import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def read(rel):
    return (ROOT / rel).read_text(encoding="utf-8")


class TheSLimits(unittest.TestCase):
    def test_kettle_videos_files_are_listed_in_claude_md(self):
        lines = [line for line in read("CLAUDE.md").splitlines()
                 if line.startswith("- **Files behind the size limits**")]
        self.assertEqual(len(lines), 1)
        self.assertIn("the handbook's \"Sizes\"", lines[0])
        for trigger in ("the data folder", "how it finds it", "`settings.json`", "`ui/css/tokens.css`",
                        "`launch.sh`", "`backend/server.py`", "privacy", "`LICENSE`",
                        "`THIRD_PARTY_LICENSES.md`", "`vendor/`"):
            with self.subTest(trigger=trigger):
                self.assertIn(trigger, lines[0])


class Recorded(unittest.TestCase):
    def test_decision_is_recorded(self):
        self.assertRegex(read("docs/decisions.md"),
                         r"## \d{4}-\d\d-\d\d — The commands and agents follow the handbook's sizes")

    def test_handbook_1_1_0_decision_is_recorded(self):
        self.assertRegex(read("docs/decisions.md"),
                         r"## \d{4}-\d\d-\d\d — The size rules point to handbook 1\.1\.0")


if __name__ == "__main__":
    unittest.main()
