# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Mario Carabotta

"""A test report names the commit it is about (the exact-commit report work).

The hand-over itself is the handbook plugin's workflow. Checked here:
scripts/test.sh keys a remembered pass to the exact code: a changed file or
a new file that isn't committed changes the key, an ignored file doesn't.

Run: python3 -m unittest tests.test_exact_commit_report
"""

import os
import re
import subprocess
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TEST_SH = os.path.join(ROOT, "scripts", "test.sh")
DECISIONS = os.path.join(ROOT, "docs", "decisions.md")


def read(path):
    with open(path, encoding="utf-8") as f:
        return f.read()


class DecisionTest(unittest.TestCase):
    def test_decision_recorded(self):
        self.assertRegex(read(DECISIONS),
                         r"## \d{4}-\d\d-\d\d — A test report names the commit it is about")


class CodeKeyTest(unittest.TestCase):
    """Runs test.sh's own code_key function in a throwaway git repo."""

    def setUp(self):
        text = read(TEST_SH)
        match = re.search(r"^code_key\(\) \{\n.*?^\}\n", text, re.S | re.M)
        self.assertIsNotNone(match, "code_key() not found in scripts/test.sh")
        self.function = match.group(0)
        self.tmp = tempfile.TemporaryDirectory()
        self.repo = self.tmp.name
        self.env = dict(os.environ, HOME=self.repo, GIT_CONFIG_NOSYSTEM="1",
                        GIT_AUTHOR_NAME="Test", GIT_AUTHOR_EMAIL="test@example.invalid",
                        GIT_COMMITTER_NAME="Test", GIT_COMMITTER_EMAIL="test@example.invalid")
        self.git("init", "-q")
        self.write(".gitignore", "ignored.txt\n")
        self.write("film.txt", "An Invented Film\n")
        self.git("add", "-A")
        self.git("commit", "-q", "-m", "start")

    def tearDown(self):
        self.tmp.cleanup()

    def git(self, *args):
        subprocess.run(["git", "-c", "core.hooksPath=/dev/null", *args], cwd=self.repo,
                       env=self.env, check=True, capture_output=True, timeout=30)

    def write(self, name, text):
        with open(os.path.join(self.repo, name), "w", encoding="utf-8") as f:
            f.write(text)

    def key(self):
        script = self.function + 'RESULTS="$(git rev-parse --git-common-dir)/kettle-test-results"\ncode_key\n'
        out = subprocess.run(["bash", "-c", script], cwd=self.repo, env=self.env,
                             capture_output=True, text=True, timeout=30)
        self.assertEqual(out.returncode, 0, out.stderr)
        key = out.stdout.strip()
        self.assertRegex(key, r"^[0-9a-f]{40,64}$")
        return key

    def test_same_code_same_key(self):
        self.assertEqual(self.key(), self.key())

    def test_uncommitted_change_changes_the_key(self):
        before = self.key()
        self.write("film.txt", "An Invented Film, changed\n")
        self.assertNotEqual(self.key(), before)
        self.write("film.txt", "An Invented Film\n")
        self.assertEqual(self.key(), before)

    def test_new_uncommitted_file_changes_the_key(self):
        before = self.key()
        self.write("new.txt", "A new file\n")
        self.assertNotEqual(self.key(), before)

    def test_ignored_file_leaves_the_key(self):
        before = self.key()
        self.write("ignored.txt", "Ignored\n")
        self.assertEqual(self.key(), before)

    def test_nothing_is_staged(self):
        self.write("film.txt", "An Invented Film, changed\n")
        self.key()
        staged = subprocess.run(["git", "diff", "--cached", "--name-only"], cwd=self.repo,
                                env=self.env, capture_output=True, text=True, timeout=30)
        self.assertEqual(staged.stdout, "")


if __name__ == "__main__":
    unittest.main()
