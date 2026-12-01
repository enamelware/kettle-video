# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Mario Carabotta

"""One "can this folder be used" check (the folder-check refactor).

The plain list (`scan_source` in backend/scanner.py) and the rest of the app
(`folder_problem` in backend/parsed_library.py) must always give the same
reason for a Movies or TV Shows folder that can't be used: "does not exist",
"is not a folder" or "permission denied". These tests ask both for each case,
including a path that runs through a file and a folder behind one that can't
be opened, and check that the plain list no longer keeps its own copy.

Run: python3 -m unittest tests.test_folder_reasons
"""

import os
import tempfile
import unittest
from pathlib import Path

from backend import scanner
from backend.parsed_library import folder_problem
from backend.scanner import scan_source

AS_ROOT = hasattr(os, "geteuid") and os.geteuid() == 0


class SameReasonTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.base = Path(tmp.name)

    def both(self, path):
        scan = scan_source("Movies", str(path))
        return scan.get("reason") if scan["status"] != "ok" else None, folder_problem(str(path))

    def assertSame(self, path, reason):
        listed, checked = self.both(path)
        self.assertEqual(listed, reason)
        self.assertEqual(checked, reason)

    def test_a_usable_folder_has_no_reason(self):
        (self.base / "Movies").mkdir()
        self.assertSame(self.base / "Movies", None)

    def test_a_missing_folder(self):
        self.assertSame(self.base / "Missing", "does not exist")

    def test_a_file_in_place_of_a_folder(self):
        (self.base / "Movies").write_text("not a folder")
        self.assertSame(self.base / "Movies", "is not a folder")

    def test_a_path_through_a_file(self):
        (self.base / "card").write_text("not a folder")
        self.assertSame(self.base / "card" / "Movies", "is not a folder")

    @unittest.skipIf(AS_ROOT, "root can read any folder")
    def test_a_folder_that_cant_be_read(self):
        folder = self.base / "Movies"
        folder.mkdir()
        folder.chmod(0o000)
        self.addCleanup(folder.chmod, 0o700)
        self.assertSame(folder, "permission denied")

    @unittest.skipIf(AS_ROOT, "root can open any folder")
    def test_a_folder_behind_one_that_cant_be_opened(self):
        outer = self.base / "card"
        (outer / "Movies").mkdir(parents=True)
        outer.chmod(0o000)
        self.addCleanup(outer.chmod, 0o700)
        self.assertSame(outer / "Movies", "permission denied")


class WrittenOnceTest(unittest.TestCase):
    def test_the_plain_list_uses_the_shared_check(self):
        with open(scanner.__file__, encoding="utf-8") as f:
            source = f.read()
        self.assertIn("folder_problem", source)
        self.assertNotIn("except NotADirectoryError", source)
        self.assertNotIn("S_ISDIR", source)


if __name__ == "__main__":
    unittest.main()
