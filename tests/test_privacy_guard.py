# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Mario Carabotta

"""The privacy guard (the privacy guard work): it catches a private word in a staged file,
a commit message and a pushed commit, catches full home folder paths, Steam
IDs and stray pictures, passes invented names, never prints the word it
found, and fails when the list is missing or empty. The setup script puts
it in front of every commit and push, the quick and full checks run it, and
the storage spike's checker uses it.

Only ever uses a temporary list of invented words and temporary git repos;
the real list is never read.

Run: scripts/test.sh unit tests.test_privacy_guard
"""

import contextlib
import io
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
GUARD = ROOT / "tools" / "privacy_guard.py"
sys.path.insert(0, str(ROOT / "tools"))
import install_privacy_hooks  # noqa: E402
import privacy_guard  # noqa: E402

INVENTED = """# invented words only
[card labels]
ZEPHYRCARD

[films and shows]
Quillmoor Abbey
Brackenfold

[device names]
plover-handheld
"""


def git(repo, *args, env=None, check=True):
    return subprocess.run(["git", *args], cwd=repo, capture_output=True, text=True,
                          env=env, check=check)


class GuardTestCase(unittest.TestCase):
    """A temporary git repo and a temporary list of invented words."""

    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.tmp)
        self.list = os.path.join(self.tmp, "words.txt")
        Path(self.list).write_text(INVENTED, encoding="utf-8")
        self.repo = os.path.join(self.tmp, "repo")
        os.makedirs(self.repo)
        git(self.repo, "init", "-q", "-b", "main")
        git(self.repo, "config", "user.name", "Test")
        git(self.repo, "config", "user.email", "test@example.invalid")
        git(self.repo, "config", "commit.gpgsign", "false")

    def write(self, path, text):
        full = Path(self.repo, path)
        full.parent.mkdir(parents=True, exist_ok=True)
        full.write_text(text, encoding="utf-8")

    def guard(self, *args, list_path=None, stdin=""):
        return subprocess.run(
            [sys.executable, str(GUARD), *args, "--list", list_path or self.list],
            cwd=self.repo, capture_output=True, text=True, input=stdin, timeout=30)


class StagedAndMessage(GuardTestCase):

    def test_catches_a_planted_word_in_a_staged_file(self):
        self.write("notes.md", "line one\nWe watched quillmoor abbey last night\n")
        git(self.repo, "add", "notes.md")
        result = self.guard("staged")
        self.assertEqual(result.returncode, 1)
        self.assertIn("notes.md (staged), line 2", result.stdout)
        self.assertIn("films and shows", result.stdout)

    def test_never_prints_the_word_it_found(self):
        self.write("notes.md", "Brackenfold and ZEPHYRCARD\n")
        git(self.repo, "add", "notes.md")
        out = self.guard("staged").stdout.casefold()
        for word in ("brackenfold", "zephyrcard"):
            self.assertNotIn(word, out)

    def test_catches_a_word_in_a_file_name(self):
        self.write("Brackenfold-notes.txt", "nothing here\n")
        git(self.repo, "add", ".")
        result = self.guard("staged")
        self.assertEqual(result.returncode, 1)
        self.assertIn("in the file's name", result.stdout)

    def test_catches_a_planted_word_in_a_commit_message(self):
        message = os.path.join(self.tmp, "MSG")
        Path(message).write_text("Fix the plover-handheld layout\n", encoding="utf-8")
        result = self.guard("message", message)
        self.assertEqual(result.returncode, 1)
        self.assertIn("commit message, line 1: private word (device names)", result.stdout)

    def test_comment_lines_of_a_commit_message_are_ignored(self):
        message = os.path.join(self.tmp, "MSG")
        Path(message).write_text("Tidy the list\n# On branch Brackenfold\n", encoding="utf-8")
        self.assertEqual(self.guard("message", message).returncode, 0)

    def test_invented_names_pass(self):
        self.write("tests/sample.py", 'NAMES = ["Ostrava Nights", "Heron Lake (2001)"]\n'
                                      'PATH = "/run/media/<user>/<card-1>/Films"\n'
                                      'HOME = "~/Videos"\n')
        git(self.repo, "add", ".")
        result = self.guard("staged")
        self.assertEqual(result.returncode, 0, result.stdout)
        self.assertIn("clean", result.stdout)

    def test_whole_words_only(self):
        # "Brackenfolds" or "ZEPHYRCARDS" are other words, not the private ones.
        self.write("a.md", "Brackenfoldsome and ZEPHYRCARDS\n")
        git(self.repo, "add", ".")
        self.assertEqual(self.guard("staged").returncode, 0)


class PatternsWithoutTheList(unittest.TestCase):
    """The checks that need no list."""

    def kinds(self, text, path="notes.md"):
        matcher = privacy_guard.Matcher({"films and shows": ["Brackenfold"]})
        return [kind for _, kind in privacy_guard.line_findings(text, matcher, path)]

    # Built from pieces so this file passes the guard itself.
    NAME = "some" + "person"

    def test_full_home_folder_paths_are_caught(self):
        for text in (f"/home/{self.NAME}/Videos", f"see /var/home/{self.NAME}/x",
                     f"`/run/media/{self.NAME}/CARD`", f"/Users/{self.NAME}/Movies"):
            self.assertEqual(self.kinds(text),
                             ["home folder written out in full (use ~/ or <user>)"], text)

    def test_placeholders_and_other_paths_pass(self):
        for text in ("/home/<user>/Videos", "/run/media/<card label>/Films",
                     'f"/home/{user}"', "/var/home/$USER", "~/Videos",
                     "/somewhere/home/Videos", "Read(//run/media/**)",
                     "under /run/media/, /media/ or /mnt/"):
            self.assertEqual(self.kinds(text), [], text)

    def test_steam_folders_and_ids_are_caught(self):
        steam_id = str(privacy_guard.STEAM_ID64_BASE + 123456)
        for text in ("userdata/" + "1234567/config", f"id {steam_id}"):
            self.assertEqual(self.kinds(text), ["Steam user folder or Steam ID"], text)

    def test_emails_other_than_noreply_are_caught(self):
        self.assertEqual(self.kinds("mail someone" + "@mailbox.example.io"), ["email address"])
        for text in ("1+name" + "@users.noreply.github.com", "git@github.com:owner/repo",
                     "a@example.invalid", "Co-Authored-By: Claude <noreply@anthropic.com>"):
            self.assertEqual(self.kinds(text), [], text)

    def test_third_party_files_are_checked_against_the_list_only(self):
        line = f"author{'@'}mailbox.example.io /home/{self.NAME}"
        self.assertEqual(self.kinds(line, "vendor/x/a.py"), [])
        self.assertEqual(self.kinds("Brackenfold", "vendor/x/a.py"), ["private word (films and shows)"])

    def test_pictures_and_logs_outside_approved_folders(self):
        matcher = privacy_guard.Matcher({})
        self.assertEqual(privacy_guard.path_findings("docs/shot.png", matcher),
                         ["picture outside the approved folders"])
        self.assertEqual(privacy_guard.path_findings("ui/icon.png", matcher), [])
        self.assertEqual(privacy_guard.path_findings("logs/run.log", matcher), ["log file"])
        # Only new files: a picture already tracked is not reported again on a change.
        self.assertEqual(privacy_guard.path_findings("docs/shot.png", matcher, added=False), [])

    def test_the_screenshots_folder_is_approved_and_nothing_beside_it(self):
        # The README's screenshots change often, so the folder is approved (the
        # v1.0.0 release work); a folder of the repo, never a device's path.
        matcher = privacy_guard.Matcher({})
        for path in ("docs/screenshots/home.png", "docs/screenshots/design-system/x-w320.png",
                     "docs/designs/home-menu/home-default.png"):
            with self.subTest(path=path):
                self.assertEqual(privacy_guard.path_findings(path, matcher), [])
        for path in ("docs/screenshots.png", "docs/screenshots-old/home.png", "docs/spikes/shot.png",
                     "screenshots/home.png", "docs/designs.png", "designs/home.png"):
            with self.subTest(path=path):
                self.assertEqual(privacy_guard.path_findings(path, matcher),
                                 ["picture outside the approved folders"])
        for folder in privacy_guard.APPROVED_PICTURE_FOLDERS:
            with self.subTest(folder=folder):
                self.assertFalse(folder.startswith(("/", "~")), "approved folders are repo folders")
                self.assertTrue(folder.endswith("/"))


class MissingOrEmptyList(GuardTestCase):

    def test_fails_when_the_list_is_missing(self):
        self.write("a.md", "fine\n")
        git(self.repo, "add", ".")
        result = self.guard("staged", list_path=os.path.join(self.tmp, "nowhere.txt"))
        self.assertEqual(result.returncode, 2)
        self.assertIn("FAILED", result.stdout)
        self.assertIn("missing", result.stdout)

    def test_fails_when_the_list_is_empty(self):
        empty = os.path.join(self.tmp, "empty.txt")
        Path(empty).write_text("# only notes\n[films and shows]\n\n", encoding="utf-8")
        result = self.guard("tracked", list_path=empty)
        self.assertEqual(result.returncode, 2)
        self.assertIn("empty", result.stdout)

    def test_a_name_in_brackets_is_a_word_not_a_category(self):
        # Never printed as the "kind" of a finding, as a category would be.
        listed = os.path.join(self.tmp, "brackets.txt")
        Path(listed).write_text("[films and shows]\n[Grebe] Halloway Pond [720p]\nQuillmoor Abbey\n",
                                encoding="utf-8")
        found = privacy_guard.read_list(listed)
        self.assertEqual(found, {"films and shows": ["[Grebe] Halloway Pond [720p]", "Quillmoor Abbey"]})
        self.write("a.md", "Quillmoor Abbey and [Grebe] Halloway Pond [720p]\n")
        git(self.repo, "add", ".")
        result = self.guard("staged", list_path=listed)
        self.assertEqual(result.returncode, 1)
        self.assertNotIn("halloway", result.stdout.casefold())
        self.assertIn("private word (films and shows)", result.stdout)

    def test_count_gives_numbers_only(self):
        result = self.guard("count")
        self.assertEqual(result.returncode, 0)
        self.assertIn("films and shows 2", result.stdout)
        self.assertNotIn("Brackenfold", result.stdout)


class Push(GuardTestCase):

    def test_catches_a_word_in_a_commit_about_to_be_pushed(self):
        self.write("a.md", "fine\n")
        git(self.repo, "add", ".")
        git(self.repo, "commit", "-q", "-m", "First")
        self.write("a.md", "fine\nQuillmoor Abbey\n")
        git(self.repo, "commit", "-q", "-am", "Second")
        head = git(self.repo, "rev-parse", "HEAD").stdout.strip()
        line = f"refs/heads/main {head} refs/heads/main {'0' * 40}\n"
        result = self.guard("push", stdin=line)
        self.assertEqual(result.returncode, 1)
        self.assertIn("changes, line 1: private word (films and shows)", result.stdout)

    def test_a_clean_push_passes(self):
        self.write("a.md", "fine\n")
        git(self.repo, "add", ".")
        git(self.repo, "commit", "-q", "-m", "First")
        head = git(self.repo, "rev-parse", "HEAD").stdout.strip()
        line = f"refs/heads/main {head} refs/heads/main {'0' * 40}\n"
        self.assertEqual(self.guard("push", stdin=line).returncode, 0)


class Hooks(GuardTestCase):
    """The setup script puts the guard in front of every commit and push."""

    def setUp(self):
        super().setUp()
        tools = Path(self.repo, "tools")
        tools.mkdir()
        shutil.copy(GUARD, tools / "privacy_guard.py")
        # The hooks read the list from its usual place under the home folder,
        # so the test points the home folder at its own temporary one.
        home = Path(self.tmp, "home")
        (home / "Development" / ".privacy-guard").mkdir(parents=True)
        shutil.copy(self.list, home / "Development" / ".privacy-guard" / "words.txt")
        self.env = dict(os.environ, HOME=str(home))
        self.env.pop("GIT_DIR", None)
        self.env.pop("GIT_INDEX_FILE", None)

    def test_installs_the_three_hooks(self):
        self.assertEqual(install_privacy_hooks.install(self.repo),
                         {"pre-commit": "written", "commit-msg": "written", "pre-push": "written"})
        self.assertEqual(install_privacy_hooks.install(self.repo),
                         {"pre-commit": "unchanged", "commit-msg": "unchanged", "pre-push": "unchanged"})
        for name in ("pre-commit", "commit-msg", "pre-push"):
            self.assertTrue(os.access(Path(self.repo, ".git", "hooks", name), os.X_OK))

    def test_keeps_a_hook_it_did_not_write(self):
        hook = Path(self.repo, ".git", "hooks", "pre-commit")
        hook.parent.mkdir(parents=True, exist_ok=True)
        hook.write_text("#!/bin/sh\nexit 0\n", encoding="utf-8")
        self.assertEqual(install_privacy_hooks.install(self.repo)["pre-commit"], "kept (not ours)")
        self.assertEqual(hook.read_text(encoding="utf-8"), "#!/bin/sh\nexit 0\n")

    def test_a_commit_with_a_private_word_is_stopped(self):
        install_privacy_hooks.install(self.repo)
        self.write("a.md", "Brackenfold\n")
        git(self.repo, "add", "a.md", env=self.env)
        result = git(self.repo, "commit", "-m", "Notes", env=self.env, check=False)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("Privacy guard", result.stdout + result.stderr)
        self.assertEqual(git(self.repo, "rev-list", "--all", env=self.env).stdout, "")

    def test_a_private_word_in_the_message_is_stopped(self):
        install_privacy_hooks.install(self.repo)
        self.write("a.md", "fine\n")
        git(self.repo, "add", "a.md", env=self.env)
        result = git(self.repo, "commit", "-m", "Notes on ZEPHYRCARD", env=self.env, check=False)
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(git(self.repo, "rev-list", "--all", env=self.env).stdout, "")

    def test_a_clean_commit_goes_through(self):
        install_privacy_hooks.install(self.repo)
        self.write("a.md", "Ostrava Nights, an invented show\n")
        git(self.repo, "add", "a.md", env=self.env)
        result = git(self.repo, "commit", "-m", "Notes", env=self.env, check=False)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)


class Build(unittest.TestCase):
    """build writes the list from an invented card, keeps what was added by
    hand, and makes the file readable only by its owner."""

    def test_build_from_an_invented_card(self):
        from backend import folder_finder as ff
        with tempfile.TemporaryDirectory() as tmp:
            card = os.path.join(tmp, "ZEPHYRCARD")
            for rel in ("Films/Quillmoor (1999)/Quillmoor.mkv",
                        "Films/Brackenfold/Brackenfold.mp4",
                        "Films/Brackenfold/Sample/s.mkv"):
                path = os.path.join(card, rel)
                os.makedirs(os.path.dirname(path), exist_ok=True)
                with open(path, "wb") as f:
                    f.truncate(ff.MIN_VIDEO_BYTES)
            words = os.path.join(tmp, "list", "words.txt")
            os.makedirs(os.path.dirname(words))
            Path(words).write_text("[added by hand]\nplover-handheld\n", encoding="utf-8")
            places = [ff.Place("internal", "Internal storage", tmp),
                      ff.Place("sd", "SD card", card)]
            nothing = {"device names": set(), "network names": set(),
                       "bluetooth names": set(), "steam ids": set()}
            with mock.patch.object(ff, "list_places", return_value=places), \
                    mock.patch.object(privacy_guard, "device_words", return_value=nothing):
                counts = privacy_guard.build(words)
            found = privacy_guard.read_list(words)
            self.assertEqual(os.stat(words).st_mode & 0o777, 0o600)
        self.assertEqual(found["card labels"], ["ZEPHYRCARD"])
        for word in ("Quillmoor (1999)", "Quillmoor", "Brackenfold"):
            self.assertIn(word, found["films and shows"])
        self.assertNotIn("Sample", found["films and shows"])
        self.assertEqual(found["added by hand"], ["plover-handheld"])
        self.assertEqual(counts["card labels"], 1)

    def test_a_library_in_the_home_folder_adds_nothing(self):
        # The sample library lives in the home folder (the sample library guard fix): its names
        # must never become private words, while a card's still do.
        from backend import folder_finder as ff
        with tempfile.TemporaryDirectory() as tmp:
            home = os.path.join(tmp, "home")
            card = os.path.join(tmp, "WREN")
            for rel in ("home/Videos/kettle-sample-library/Movies/Fernhollow (2004)/Fernhollow.mkv",
                        "home/Videos/kettle-sample-library/Movies/Glimmerwick (2006)/Glimmerwick.mkv",
                        "WREN/Films/Glimmerwick (2006)/Glimmerwick.mkv"):
                path = os.path.join(tmp, rel)
                os.makedirs(os.path.dirname(path), exist_ok=True)
                with open(path, "wb") as f:
                    f.truncate(ff.MIN_VIDEO_BYTES)
            places = [{"kind": "internal", "path": home, "label": "home"},
                      {"kind": "sd", "path": card, "label": "WREN"}]

            def walk(top):
                return ff._Walk(deadline=float("inf")).walk(top)

            labels, titles = privacy_guard.card_words(
                places, walk, ff.suggest, lambda w: bool(ff.SEASON_LIKE.match(w)))
        self.assertEqual(labels, {"WREN"})
        self.assertIn("Glimmerwick", titles)
        for word in ("Fernhollow", "Fernhollow (2004)", "kettle-sample-library", "home"):
            self.assertNotIn(word, titles)


INVENTED_DOC = """# Sample library

## What's in it (1 GB)

```
any-folder/
├── CREDITS.md
├── Movies/
│   ├── Fernhollow (2004)/
│   │   ├── Fernhollow.2004.1080p-KETTLE.mkv
│   │   ├── Fernhollow.2004.1080p-KETTLE.<language>.srt   (12 files)
│   │   └── poster.jpg
│   └── Glimmerwick (2006)/
│       ├── Sample/Glimmerwick.2006-sample.mkv
│       └── Glimmerwick (2006).webm        (a note after two spaces)
└── TV Shows/
    └── Thornbury/
        └── Season 01/Thornbury - S01E02 - Lantern Hill.mp4
```

## Films and licences
"""

CREDITS = "Films by an invented studio.\n\n> " + privacy_guard.CREDIT_LINE + "\n"


class SampleLibrary(unittest.TestCase):
    """The sample library's titles are public wherever the films are (the
    sample-titles work): only names listed in docs/sample-library.md, only
    inside a folder whose CREDITS.md carries the credit line. Every other
    name on a card stays private, in the spike's check and in build."""

    SAMPLE = ("Movies/Fernhollow (2004)/Fernhollow.2004.1080p-KETTLE.mkv",
              "Movies/Fernhollow (2004)/Fernhollow.2004.1080p-KETTLE.xx-YY.srt",
              "Movies/Fernhollow (2004)/poster.jpg",
              "Movies/Glimmerwick (2006)/Sample/Glimmerwick.2006-sample.mkv",
              "Movies/Glimmerwick (2006)/Glimmerwick (2006).webm",
              "TV Shows/Thornbury/Season 01/Thornbury - S01E02 - Lantern Hill.mp4")

    def setUp(self):
        from backend import folder_finder as ff
        self.ff = ff
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.tmp = tmp.name
        self.listing = privacy_guard.sample_listing(INVENTED_DOC)

    def card(self, label, files, credits=CREDITS):
        card = os.path.join(self.tmp, label)
        for rel in files:
            path = os.path.join(card, rel)
            os.makedirs(os.path.dirname(path), exist_ok=True)
            with open(path, "wb") as f:
                f.truncate(self.ff.MIN_VIDEO_BYTES)
        if credits is not None:
            Path(card, "CREDITS.md").write_text(credits, encoding="utf-8")
        return {"kind": "sd", "path": card, "label": label}

    def words(self, *places, sample=None):
        def walk(top):
            return self.ff._Walk(deadline=float("inf")).walk(top)
        return privacy_guard.card_words(
            list(places), walk, self.ff.suggest, lambda w: bool(self.ff.SEASON_LIKE.match(w)),
            sample=self.listing if sample is None else sample)

    def test_the_listed_names_are_public(self):
        labels, titles = self.words(self.card("WREN", self.SAMPLE))
        self.assertEqual(titles, set())
        self.assertEqual(labels, {"WREN"})  # the card's label stays private

    def test_without_the_listing_they_would_all_be_private(self):
        _, titles = self.words(self.card("WREN", self.SAMPLE), sample=set())
        for word in ("Fernhollow (2004)", "Fernhollow.2004.1080p-KETTLE", "Thornbury", "Glimmerwick (2006)"):
            self.assertIn(word, titles)

    def test_a_film_added_inside_the_sample_library_stays_private(self):
        extra = ("Movies/Quillmoor (1999)/Quillmoor.mkv",
                 "Movies/Fernhollow (2004) Extended/Fernhollow (2004) Extended.mkv",
                 "Movies/Fernhollow (2004)/Fernhollow.2004.1080p-KETTLE.secret cut.srt")
        _, titles = self.words(self.card("WREN", self.SAMPLE + extra))
        self.assertEqual(titles, {"Quillmoor (1999)", "Quillmoor.mkv", "Quillmoor",
                                  "Fernhollow (2004) Extended", "Fernhollow (2004) Extended.mkv",
                                  "Fernhollow.2004.1080p-KETTLE.secret cut.srt",
                                  "Fernhollow.2004.1080p-KETTLE.secret cut"})

    def test_a_sample_title_outside_a_sample_library_stays_private(self):
        _, titles = self.words(self.card("PLOVER", self.SAMPLE, credits=None))
        self.assertIn("Fernhollow (2004)", titles)
        _, titles = self.words(self.card("TERN", self.SAMPLE, credits="Someone else's films.\n"))
        self.assertIn("Fernhollow (2004)", titles)

    def test_one_card_with_the_library_and_one_without(self):
        _, titles = self.words(self.card("WREN", self.SAMPLE),
                               self.card("PLOVER", ("Films/Glimmerwick (2006)/Glimmerwick (2006).webm",),
                                         credits=None))
        self.assertEqual(titles, {"Glimmerwick (2006)", "Glimmerwick (2006).webm"})

    def test_build_leaves_the_sample_titles_out_and_keeps_the_rest(self):
        ff = self.ff
        card = self.card("WREN", self.SAMPLE + ("Movies/Quillmoor (1999)/Quillmoor.mkv",))
        doc = Path(self.tmp, "sample-library.md")
        doc.write_text(INVENTED_DOC, encoding="utf-8")
        words = os.path.join(self.tmp, "list", "words.txt")
        places = [ff.Place("sd", "SD card", card["path"])]
        nothing = {"device names": set(), "network names": set(),
                   "bluetooth names": set(), "steam ids": set()}
        with mock.patch.object(ff, "list_places", return_value=places), \
                mock.patch.object(privacy_guard, "device_words", return_value=nothing), \
                mock.patch.object(privacy_guard, "SAMPLE_DOC", doc):
            privacy_guard.build(words)
        found = privacy_guard.read_list(words)
        self.assertEqual(found["films and shows"], ["Quillmoor", "Quillmoor (1999)", "Quillmoor.mkv"])
        self.assertEqual(found["card labels"], ["WREN"])

    def test_a_placeholder_stands_for_one_word_only(self):
        def public(rel):
            return any(p.fullmatch(rel) for p in self.listing)
        self.assertTrue(public("Movies/Fernhollow (2004)/Fernhollow.2004.1080p-KETTLE.pt_BR.srt"))
        self.assertFalse(public("Movies/Fernhollow (2004)/Fernhollow.2004.1080p-KETTLE.a/b.srt"))
        self.assertFalse(public("Movies/Fernhollow (2004)/Fernhollow.2004.1080p-KETTLE..srt"))
        self.assertTrue(public("Movies/Glimmerwick (2006)/Sample"))
        self.assertFalse(public("Movies/Glimmerwick (2006)/Glimmerwick (2006).webm (a note)"))

    def test_the_real_page_is_the_one_list(self):
        text = (ROOT / "docs" / "sample-library.md").read_text(encoding="utf-8")
        listing = privacy_guard.sample_listing(text)
        self.assertGreaterEqual(len(listing), 20)
        self.assertTrue(any("A-Za-z0-9" in p.pattern for p in listing), "the subtitle placeholder")
        self.assertTrue(all(p.pattern.startswith(("Movies", "TV\\ Shows", "CREDITS")) for p in listing))
        self.assertIn(privacy_guard.CREDIT_LINE, text)
        self.assertNotIn("Keep the library in the home folder", text)

    def test_the_library_folder_itself_at_the_top_of_a_card(self):
        # docs/sample-library.md: the library lives "at the top of a memory
        # card", so the whole library folder may be copied there as it is,
        # with one show only (as today). Its names are still public.
        card = os.path.join(self.tmp, "WREN")
        library = os.path.join(card, "kettle-sample-library")
        for rel in self.SAMPLE:
            path = os.path.join(library, rel)
            os.makedirs(os.path.dirname(path), exist_ok=True)
            with open(path, "wb") as f:
                f.truncate(self.ff.MIN_VIDEO_BYTES)
        Path(library, "CREDITS.md").write_text(CREDITS, encoding="utf-8")
        labels, titles = self.words({"kind": "sd", "path": card, "label": "WREN"})
        self.assertEqual(titles, set())
        self.assertEqual(labels, {"WREN"})


@unittest.skipUnless((ROOT / "spikes" / "storage").is_dir(), "storage spike folder removed")
class SampleLibraryInTheSpikeCheck(unittest.TestCase):
    """The storage spike's own check (spikes/storage/privacy_check.py, with
    its own folder finder) on an invented card holding the sample library
    and one invented private film: a page naming the sample titles passes,
    a page naming the private film, or a name that only contains a sample
    title, fails (the sample-titles work)."""

    LIBRARY = ""  # the library's contents at the top of the card

    def setUp(self):
        spike = str(ROOT / "spikes" / "storage")
        sys.path.insert(0, spike)
        self.addCleanup(sys.path.remove, spike)
        import privacy_check
        self.check = privacy_check
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.tmp = tmp.name
        card = os.path.join(self.tmp, "WREN")
        library = os.path.join(card, self.LIBRARY) if self.LIBRARY else card
        for rel in SampleLibrary.SAMPLE + (
                "Movies/Quillmoor (1999)/Quillmoor.mkv",
                "Movies/Fernhollow (2004) Extended/Fernhollow (2004) Extended.mkv"):
            path = os.path.join(library, rel)
            os.makedirs(os.path.dirname(path), exist_ok=True)
            with open(path, "wb") as f:
                f.truncate(privacy_check.finder.MIN_VIDEO_BYTES)
        Path(library, "CREDITS.md").write_text(CREDITS, encoding="utf-8")
        doc = Path(self.tmp, "sample-library.md")
        doc.write_text(INVENTED_DOC, encoding="utf-8")
        home = os.path.join(self.tmp, "home")
        os.makedirs(home)
        places = [{"kind": "internal", "path": home, "label": None},
                  {"kind": "sd", "path": card, "label": "WREN"}]
        for patch in (mock.patch.object(privacy_check.drives, "places", return_value=places),
                      mock.patch.object(privacy_check.privacy_guard, "SAMPLE_DOC", doc)):
            patch.start()
            self.addCleanup(patch.stop)

    def run_check(self, text):
        page = Path(self.tmp, "page.md")
        page.write_text(text, encoding="utf-8")
        out = io.StringIO()
        with mock.patch.object(sys, "argv", ["privacy_check.py", str(page)]), \
                contextlib.redirect_stdout(out), self.assertRaises(SystemExit) as ended:
            self.check.main()
        return ended.exception.code, out.getvalue()

    def test_a_page_crediting_the_sample_titles_passes(self):
        code, out = self.run_check("Fernhollow (2004) and Glimmerwick (2006), and Thornbury's "
                                   "Lantern Hill, (CC) Blender Foundation | studio.blender.org\n")
        self.assertEqual(code, 0, out)

    def test_an_invented_private_film_fails(self):
        code, out = self.run_check("Notes on Quillmoor (1999)\n")
        self.assertEqual(code, 1, out)
        self.assertNotIn("Quillmoor", out)

    def test_a_name_that_only_contains_a_sample_title_fails(self):
        code, out = self.run_check("Notes on Fernhollow (2004) Extended\n")
        self.assertEqual(code, 1, out)


class SampleLibraryFolderInTheSpikeCheck(SampleLibraryInTheSpikeCheck):
    """The same three cases with the whole library folder copied to the top
    of the card as it is (docs/sample-library.md allows both), read by the
    spike's own folder finder: the credits sit in the suggested folder
    itself, not above it."""

    LIBRARY = "kettle-sample-library"


class WhereItRuns(unittest.TestCase):

    def test_quick_and_full_checks_run_the_guard(self):
        text = (ROOT / "scripts" / "test.sh").read_text(encoding="utf-8")
        self.assertIn("python3 tools/privacy_guard.py tracked", text)
        quick = text[text.index("\nquick() {"):text.index("\nfull() {")]
        full = text[text.index("\nfull() {"):text.index("\ncase ")]
        self.assertIn("privacy ||", quick)
        self.assertIn("privacy ||", full)

    def test_the_spike_checker_uses_the_guard(self):
        text = (ROOT / "spikes" / "storage" / "privacy_check.py").read_text(encoding="utf-8")
        self.assertIn("privacy_guard.card_words", text)

    def test_claude_md_has_the_rule(self):
        text = (ROOT / "CLAUDE.md").read_text(encoding="utf-8")
        rule = next((line for line in text.splitlines()
                     if line.startswith("- **Never commit anything from my devices")), "")
        self.assertIn("must pass before any commit or push", rule)
        self.assertIn("--no-verify", rule)
        self.assertIn("invented names only", rule)


if __name__ == "__main__":
    unittest.main(verbosity=2)
