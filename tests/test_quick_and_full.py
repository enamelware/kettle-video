# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Mario Carabotta

"""The quick and full checks (CLAUDE.md, "Workflow in this repo"): the timing tests run
only in full, scripts/test.sh refuses checks that don't exist, and a pass is
remembered outside the repo against the exact code. Since the quick check
work, the quick check runs the unit suite a few modules at a time
(tests/unit_workers.py): every module still runs, a failure still fails, and
the modules that read the system's lock list run alone.

Doesn't run the suite from inside the suite: it only runs scripts/test.sh
with arguments it refuses before testing anything.

Run: scripts/test.sh unit tests.test_quick_and_full
"""

import contextlib
import importlib
import io
import os
import re
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from tests import full_only, test_library_movies, test_library_rescan, test_library_tv, test_parser
from tests import unit_workers

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TEST_SH = os.path.join(ROOT, "scripts", "test.sh")

TIMING_TESTS = [
    test_library_rescan.TimingTest,
    test_library_movies.MovieGroupingTimingTest,
    test_parser.TimingTest,
    test_library_tv.TvGroupingTimingTest,
]


def run(*args):
    return subprocess.run([TEST_SH, *args], capture_output=True, text=True, timeout=30)


class TimingTestsRunInFullOnly(unittest.TestCase):
    def marker(self, quick):
        env = {"KETTLE_QUICK": "1"} if quick else {}
        with mock.patch.dict(os.environ, env, clear=False):
            if not quick:
                os.environ.pop("KETTLE_QUICK", None)
            return importlib.reload(full_only).full_only

    def tearDown(self):
        importlib.reload(full_only)

    def test_skipped_in_quick(self):
        @self.marker(quick=True)
        class Timing(unittest.TestCase):
            def test_it(self):
                pass
        result = unittest.TestResult()
        Timing("test_it").run(result)
        self.assertEqual(len(result.skipped), 1)

    def test_run_otherwise(self):
        @self.marker(quick=False)
        class Timing(unittest.TestCase):
            def test_it(self):
                pass
        result = unittest.TestResult()
        Timing("test_it").run(result)
        self.assertEqual((result.testsRun, len(result.skipped)), (1, 0))

    def test_the_timing_tests_are_marked(self):
        for cls in TIMING_TESTS:
            with self.subTest(test=cls.__qualname__):
                path = os.path.join(ROOT, cls.__module__.replace(".", os.sep) + ".py")
                with open(path, encoding="utf-8") as f:
                    self.assertIn(f"@full_only\nclass {cls.__name__}(", f.read())


class TestScript(unittest.TestCase):
    def test_refuses_a_check_that_does_not_exist(self):
        for args in (["quick", "no_such_check"], ["no_such_check"], ["quick", "../backend/server"],
                     ["full", "extra"], ["check", "test_parser"], ["nonsense"]):
            with self.subTest(args=args):
                self.assertEqual(run(*args).returncode, 2)

    def test_passes_are_remembered_in_gits_folder_not_the_repo(self):
        with open(TEST_SH, encoding="utf-8") as f:
            text = f.read()
        self.assertIn('RESULTS="$(git rev-parse --git-common-dir)/kettle-test-results"', text)
        # The code key uses its own index, so nothing is ever staged.
        self.assertIn('GIT_INDEX_FILE="$index" git add -A', text)
        # The quick check runs the unit suite side by side, without the
        # timing tests; full runs it in one process, timing tests included.
        self.assertIn("KETTLE_QUICK=1 python3 tests/unit_workers.py together", text)
        self.assertIn("KETTLE_QUICK=1 python3 tests/unit_workers.py alone", text)
        full = text.split("\nfull() {", 1)[1].split("\n}\n", 1)[0]
        self.assertIn("unit || status=1", full)
        self.assertNotIn("unit_workers", full)
        self.assertIn("python3 -m unittest discover -s tests -t .", text)


PASSES = "import unittest\nclass T(unittest.TestCase):\n    def test_a(self): pass\n    def test_b(self): pass\n"
SKIPS = "import unittest\nclass T(unittest.TestCase):\n    @unittest.skip('x')\n    def test_a(self): pass\n"
FAILS = "import unittest\nclass T(unittest.TestCase):\n    def test_a(self): self.assertEqual(1, 2)\n"
BROKEN = "import no_such_module_anywhere\n"


class UnitWorkers(unittest.TestCase):
    """The quick check's unit suite, run a few modules at a time
    (tests/unit_workers.py, the quick check work)."""

    def folder(self, files):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        tests = Path(tmp.name) / "tests"
        tests.mkdir()
        (tests / "__init__.py").write_text("")
        for name, text in files.items():
            (tests / name).write_text(text)
        return tests

    def main(self, tests, alone=(), part="all"):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = unit_workers.main(part, tests, alone)
        return code, out.getvalue()

    def test_every_module_discover_finds_runs_once(self):
        together, alone = unit_workers.modules()
        found = sorted(f"tests.{p.stem}" for p in Path(ROOT, "tests").glob("test*.py"))
        self.assertEqual(sorted(together + alone), found)
        self.assertEqual(len(set(together + alone)), len(found))
        self.assertEqual(alone, list(unit_workers.ALONE))

    def test_modules_reading_the_systems_locks_run_alone(self):
        # The list of sleep locks is shared by the whole system: a module
        # that reads it would fail at random beside one that plays a film.
        readers = [f"tests.{path.stem}" for path in sorted(Path(ROOT, "tests").glob("test*.py"))
                   if path.name != Path(__file__).name
                   and '"systemd-inhibit", "--list"' in path.read_text(encoding="utf-8")]
        self.assertEqual(sorted(readers), sorted(unit_workers.ALONE))

    def test_each_launch_in_a_unit_test_has_its_own_port(self):
        # Side by side, two launches on the app's usual port would see each
        # other's backend (tests/launch_port.py).
        launches = [path.stem for path in sorted(Path(ROOT, "tests").glob("test*.py"))
                    if re.search(r'"bash", .*launch\.sh', path.read_text(encoding="utf-8"))
                    and path.name != Path(__file__).name]
        self.assertGreaterEqual(len(launches), 5, launches)
        for name in launches:
            with self.subTest(module=name):
                self.assertIn('["KETTLE_VIDEO_PORT"] = own_port()',
                              Path(ROOT, "tests", name + ".py").read_text(encoding="utf-8"))

    def test_all_passing(self):
        tests = self.folder({"test_one.py": PASSES, "test_two.py": SKIPS, "test_three.py": PASSES})
        code, out = self.main(tests, alone=("tests.test_three",))
        self.assertEqual(code, 0, out)
        self.assertIn("Ran 5 tests in 3 modules", out)
        self.assertIn("(skipped=1)", out)
        self.assertTrue(out.rstrip().endswith("OK"), out)

    def test_the_two_parts_together_run_every_module_once(self):
        tests = self.folder({"test_one.py": PASSES, "test_two.py": PASSES, "test_three.py": SKIPS})
        alone = ("tests.test_three",)
        code, out = self.main(tests, alone, part="together")
        self.assertEqual(code, 0, out)
        self.assertIn("Ran 4 tests in 2 modules", out)
        code, out = self.main(tests, alone, part="alone")
        self.assertEqual(code, 0, out)
        self.assertIn("Ran 1 tests in 1 modules", out)
        self.assertIn("one at a time (skipped=1)", out)

    def test_a_failure_or_an_import_error_fails_and_shows_its_output(self):
        tests = self.folder({"test_one.py": PASSES, "test_bad.py": FAILS, "test_broken.py": BROKEN})
        code, out = self.main(tests)
        self.assertEqual(code, 1, out)
        self.assertIn("== tests.test_bad FAILED", out)
        self.assertIn("AssertionError: 1 != 2", out)
        self.assertIn("== tests.test_broken FAILED", out)
        self.assertIn("no_such_module_anywhere", out)
        self.assertNotIn("== tests.test_one FAILED", out)
        self.assertIn("FAILED: ", out)

    def test_a_module_that_hangs_is_stopped(self):
        tests = self.folder({"test_slow.py": "import time, unittest\nclass T(unittest.TestCase):\n"
                                             "    def test_a(self): time.sleep(30)\n"})
        with mock.patch.object(unit_workers, "TIMEOUT", 1):
            result = unit_workers.run("tests.test_slow", tests.parent)
        self.assertFalse(result[1])
        self.assertIn("still running after 1 s", result[5])


if __name__ == "__main__":
    unittest.main()
