# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Mario Carabotta

"""Check for updates and Update and restart agree on the small things (the
shared update helpers work):

  - a development copy whose remotes aren't called "origin": the check and
    Pull the latest version use the same one (the first, as git lists them);
  - a missing or empty VERSION file: the version the check, the update and
    About use is "unknown", the same way;
  - a release whose archive has no size listed: Update and restart is offered
    with no size shown.

Nothing goes online: the remotes are local git folders, and the release is
an invented answer.

Run: scripts/test.sh unit tests.test_update_helpers
"""

import shutil
import tempfile
import unittest
from pathlib import Path

from backend import app_update, settings_screen, update_check
from tests.test_app_update import InstalledCopy, git, release_answer, wait_for


class ARemoteNotCalledOrigin(unittest.TestCase):
    """Two remotes, "mirror" (listed first) ahead of "upstream"."""

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.tmp)
        mirror, upstream, work = self.tmp / "mirror.git", self.tmp / "upstream.git", self.tmp / "work"
        for bare in (mirror, upstream):
            git(self.tmp, "init", "--quiet", "--bare", "-b", "main", str(bare))
        git(self.tmp, "init", "--quiet", "-b", "main", str(work))
        (work / "VERSION").write_text("0.2.0-dev\n")
        (work / "app.txt").write_text("invented one\n")
        git(work, "add", ".")
        git(work, "commit", "--quiet", "-m", "one")
        git(work, "push", "--quiet", str(mirror), "main")
        git(work, "push", "--quiet", str(upstream), "main")
        self.copy = self.tmp / "copy"
        git(self.tmp, "clone", "--quiet", "--origin", "upstream", str(upstream), str(self.copy))
        git(self.copy, "remote", "add", "mirror", str(mirror))
        # Only the mirror moves on.
        (work / "app.txt").write_text("invented two\n")
        git(work, "commit", "--quiet", "-am", "two")
        git(work, "push", "--quiet", str(mirror), "main")
        self.mirror_main = git(work, "rev-parse", "HEAD")
        self.restarts = []

    def test_the_check_and_pull_use_the_same_remote(self):
        self.assertEqual(git(self.copy, "remote").split(), ["mirror", "upstream"])
        checked = update_check.remote_main(self.copy)
        self.assertEqual(checked, self.mirror_main)
        updater = app_update.Updater(self.copy, lambda line: None,
                                     restart=lambda root, note: self.restarts.append(note),
                                     is_playing=lambda: False)
        self.assertIsNone(updater.start_pull())
        wait_for(lambda: updater.status()["state"] not in app_update.RUNNING or self.restarts, 30)
        self.assertEqual(git(self.copy, "rev-parse", "HEAD"), checked)


class NoVersionFile(unittest.TestCase):

    def readers(self):
        """Every way the app reads its own version: About's (and the check's,
        through the server), and Update and restart's."""
        update_reader = getattr(app_update, "_version", None) or update_check.app_version
        return [settings_screen.version, update_reader]

    def test_missing_or_empty_reads_unknown_everywhere(self):
        tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, tmp)
        for text in (None, "", "\n  \n"):
            with self.subTest(text=text):
                version = tmp / "VERSION"
                if text is None:
                    version.unlink(missing_ok=True)
                else:
                    version.write_text(text)
                self.assertEqual([read(tmp) for read in self.readers()], ["unknown", "unknown"])

    def test_a_version_reads_the_same_everywhere(self):
        tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, tmp)
        (tmp / "VERSION").write_text("1.2.3\n")
        self.assertEqual([read(tmp) for read in self.readers()], ["1.2.3", "1.2.3"])


class AnArchiveWithNoSize(InstalledCopy):

    def test_offered_with_no_size_shown(self):
        release = release_answer("0.3.0")
        del release["assets"][0]["size"]
        result = update_check.release_result(release, "0.2.0", "kettle-video")
        self.assertIsNone(result["download_size"])
        offered = self.updater().offered(result, release)
        self.assertTrue(offered["can_update"])
        self.assertNotIn("download_text", offered)


if __name__ == "__main__":
    unittest.main()
