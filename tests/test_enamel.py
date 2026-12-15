# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Mario Carabotta

"""The vendored design system, Enamel (the first design system step, the Enamel rename, the pinned tag work).

Checks: vendor/enamel/ holds exactly the files the update script takes, with
the version pinned in ENAMEL_PIN, the only place it is recorded; they are
byte-for-byte those of the pinned commit, read from an Enamel clone next to
this repo (skipped with a plain reason where there is none); the update
script, with a stand-in for GitHub and temporary folders (the tests never go
online or change vendor/), takes a tag and nothing else, downloads its files
at the tag's commit, records both, and leaves the copy and the pin as they
were whenever anything is refused or fails; nothing in the app calls it;
vendor/ holds Enamel only, under its new name; the page links both stylesheets
before its own, then loads the behaviour script (the picker confirm work) before the
app; the server sends those three files, and nothing else under vendor/;
nothing in them or the page's links points online.

Run from the repo root:  python3 -m unittest tests.test_enamel -v
"""

import contextlib
import http.client
import io
import json
import re
import subprocess
import tempfile
import threading
import unittest
import urllib.error
from unittest import mock
from html.parser import HTMLParser
from http.server import ThreadingHTTPServer
from pathlib import Path

from backend.server import make_handler
from tools import update_enamel as tool

ROOT = Path(__file__).resolve().parent.parent
UI_DIR = ROOT / "ui"
VENDOR = ROOT / "vendor" / "enamel"
CLONE = ROOT.parent / "enamel"
STYLESHEETS = ["vendor/enamel/tokens/enamel.css", "vendor/enamel/components/enamel-components.css"]
SCRIPT = "vendor/enamel/components/enamel-components.js"  # the picker's behaviour (the picker confirm work)


def files_in(folder):
    return {path.relative_to(folder).as_posix(): path.read_bytes()
            for path in folder.rglob("*") if path.is_file()}


def recorded_version():
    """The Enamel version the app has adopted: the tag pinned in ENAMEL_PIN."""
    return tool.pinned_version()


class VendoredFilesTest(unittest.TestCase):
    def test_only_the_files_the_script_takes_are_vendored(self):
        # Enamel's own VERSION is not among them: ENAMEL_PIN records the version.
        self.assertEqual(set(files_in(VENDOR)), set(tool.FILES))
        self.assertNotIn("VERSION", tool.FILES)

    def test_the_pin_records_the_tag_and_its_commit(self):
        tag, commit = tool.read_pin()
        self.assertRegex(tag, r"^v\d+\.\d+\.\d+$")
        self.assertRegex(commit or "no commit", r"^[0-9a-f]{40}$")

    def test_copies_match_the_pinned_commit(self):
        # Catches a copy edited by hand. Reads the pinned commit, never the
        # clone's branches or its folder as it is.
        commit = tool.read_pin()[1]
        self.assertIsNotNone(commit, "ENAMEL_PIN records no commit")
        if not (CLONE / ".git").exists():
            self.skipTest("Enamel's clone isn't next to this repository "
                          "(git clone https://github.com/enamelware/enamel.git ../enamel)")
        for name in tool.FILES:
            with self.subTest(name=name):
                shown = subprocess.run(["git", "-C", str(CLONE), "show", f"{commit}:{name}"],
                                       capture_output=True, timeout=30)
                if shown.returncode:
                    self.skipTest(f"Enamel's clone doesn't have the pinned commit: "
                                  f"{shown.stderr.decode().strip()}")
                self.assertEqual((VENDOR / name).read_bytes(), shown.stdout)

    def test_stylesheets_carry_the_vendored_version_and_licence(self):
        version = recorded_version()
        for name in ("tokens/enamel.css", "components/enamel-components.css"):
            with self.subTest(name=name):
                head = (VENDOR / name).read_text()[:400]
                self.assertIn(f"version {version}.", head)
                self.assertIn("SPDX-License-Identifier: MIT", head)
        self.assertIn("MIT License", (VENDOR / "LICENSE").read_text())

    def test_listed_in_third_party_licenses(self):
        text = (ROOT / "THIRD_PARTY_LICENSES.md").read_text()
        version = recorded_version()
        row = next((line for line in text.splitlines() if line.startswith("| Enamel")), "")
        self.assertIn(version, row)
        self.assertIn("MIT", row)

    def test_licences_list_describes_the_notice(self):
        # The Enamel 0.11.1 upgrade: the licences list follows Enamel's own NOTICE.md, which
        # 0.11.1 reworded; the limit on the names and wordmark must be in both.
        notice = re.sub(r"\s+", " ", (VENDOR / "NOTICE.md").read_text())
        text = re.sub(r"\s+", " ", (ROOT / "THIRD_PARTY_LICENSES.md").read_text())
        for claim in ("grants no rights to the Enamel or Kettle names or the Kettle wordmark",
                      "Steam's Gaming Mode", "no Valve code, class names, icons, logos or fonts"):
            with self.subTest(claim=claim):
                self.assertIn(claim, notice)
                self.assertIn(claim, text)

    def test_claude_md_names_the_pinned_version(self):
        self.assertIn(f"vendored at {recorded_version()}", (ROOT / "CLAUDE.md").read_text())

    def test_the_spec_names_the_pinned_version(self):
        # The Enamel 0.12.0 upgrade: the spec's brand section and its own section for the
        # update name the adopted release, as CLAUDE.md does.
        spec = (ROOT / "docs" / "spec.md").read_text()
        self.assertIn(f"(vendored at {recorded_version()} since the Enamel {recorded_version()} upgrade", spec)
        self.assertRegex(spec, rf"(?m)^## Design system: Enamel {re.escape(recorded_version())}\b")
        self.assertIn(f"tools/update_enamel.py v{recorded_version()}`", spec)

    def test_the_decisions_record_the_pinned_version(self):
        # The Enamel 0.13.1 upgrade: every update is a real decision, so docs/decisions.md
        # has an entry for the adopted release, as the spec has a section.
        decisions = (ROOT / "docs" / "decisions.md").read_text()
        self.assertRegex(
            decisions,
            rf"(?m)^## \d{{4}}-\d{{2}}-\d{{2}} — (Bring in Enamel|Update Enamel to) {re.escape(recorded_version())}\b",
        )

    def test_upgrades_are_their_own_issue(self):
        # /enamelware:next all drafts "Update Enamel to <version>" for a newer
        # release, and no builder may change the copy or the pin in another
        # issue: both are the workflow settings'.
        settings = json.loads((ROOT / ".claude" / "enamelware.json").read_text(encoding="utf-8"))
        enamel = settings["otherRepo"]
        self.assertEqual((enamel["repo"], enamel["role"]), ("enamelware/enamel", "upstream"))
        self.assertIs(enamel["draftBringIn"], True)
        self.assertEqual(ROOT / enamel["pinFile"], tool.PIN_FILE)
        self.assertEqual(settings["agents"]["builder"]["neverWrites"], ["vendor", enamel["pinFile"]])
        self.assertIn('in its own "Update Enamel to <version>" issue', (ROOT / "CLAUDE.md").read_text(encoding="utf-8"))

    def test_only_enamel_is_vendored_under_its_new_name(self):
        # The Enamel rename: vendor/enamel/ replaces the folder under the old name.
        self.assertTrue(VENDOR.is_dir())
        self.assertEqual([p.name for p in (ROOT / "vendor").iterdir() if p.name.startswith("kettle")], [])
        self.assertIn("MIGRATION.md", tool.FILES)

    def test_nothing_points_online(self):
        for name in ("tokens/enamel.css", "components/enamel-components.css"):
            with self.subTest(name=name):
                css = re.sub(r"/\*.*?\*/", "", (VENDOR / name).read_text(), flags=re.S)
                # Since 0.11.0 (the Enamel 0.11.0 upgrade) the speckle is drawn by images written
                # into the file itself (data: URLs), which load nothing. Their
                # SVG names its namespace with an address that is never fetched.
                inline = re.findall(r'url\("data:[^"]*"\)', css)
                for image in inline:
                    self.assertNotRegex(image.replace("http://www.w3.org/2000/svg", ""), r"https?:|//[a-z]")
                css = re.sub(r'url\("data:[^"]*"\)', "", css)
                self.assertNotIn("@import", css)
                self.assertNotIn("url(", css)
                self.assertNotRegex(css, r"https?:|//[a-z]")


class _Links(HTMLParser):
    def __init__(self):
        super().__init__()
        self.stylesheets = []
        self.order = []  # every stylesheet and script, in page order

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag == "link" and attrs.get("rel") == "stylesheet":
            self.stylesheets.append(attrs["href"])
            self.order.append(attrs["href"])
        if tag == "script":
            self.order.append((attrs.get("src"), attrs.get("type")))


class PageLinksTest(unittest.TestCase):
    def test_both_stylesheets_load_first(self):
        parser = _Links()
        parser.feed((UI_DIR / "index.html").read_text())
        self.assertEqual(parser.stylesheets[:2], STYLESHEETS)
        self.assertEqual(parser.stylesheets[2:], ["css/tokens.css", "css/defaults.css"])
        for href in parser.stylesheets:
            self.assertNotRegex(href, r"^(https?:)?//")

    def test_script_loads_after_the_stylesheets_and_before_the_app(self):
        # The picker confirm work: a plain (not module) script, so it has run before the
        # app's module starts, and the page asks for it locally.
        parser = _Links()
        parser.feed((UI_DIR / "index.html").read_text())
        self.assertEqual(parser.order, [*STYLESHEETS, "css/tokens.css", "css/defaults.css",
                                        (SCRIPT, None), ("js/app.js", "module")])


COMMIT_1, COMMIT_2, MOVED = "1" * 40, "2" * 40, "3" * 40


class StandInGitHub:
    """Answers the update script's requests as GitHub does, with no network."""

    def __init__(self):
        self.tags = {}  # tag name: what it points to, {"type", "sha"}
        self.tag_objects = {}  # an annotated tag's own address: what it points to
        self.commits = {}  # commit: its files
        self.broken = {}  # file name: the error its download ends in
        self.requests = []

    def release(self, tag, commit, files):
        self.tags[tag] = {"type": "commit", "sha": commit}
        self.commits[commit] = files

    def urlopen(self, request, timeout=None):
        self.requests.append(request)
        path, _, query = request.full_url.removeprefix(tool.API + "/").partition("?")
        if path.startswith("git/ref/tags/"):
            found = self.tags.get(path.removeprefix("git/ref/tags/"))
        elif path.startswith("git/tags/"):
            found = self.tag_objects.get(path.removeprefix("git/tags/"))
        else:
            name = path.removeprefix("contents/")
            if name in self.broken:
                raise self.broken[name]
            data = self.commits.get(query.removeprefix("ref="), {}).get(name)
            if data is not None:
                return io.BytesIO(data)
            found = None
        if found is None:
            raise urllib.error.HTTPError(request.full_url, 404, "Not Found", {}, None)
        return io.BytesIO(json.dumps({"object": found}).encode())


def release_files(version):
    return {name: f"{name} {version}\n".encode() for name in tool.FILES}


class UpdateScriptTest(unittest.TestCase):
    """The script on a stand-in GitHub, a temporary copy and a temporary pin."""

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.folder = Path(tmp.name)
        self.vendor = self.folder / "vendor" / "enamel"
        self.pin = self.folder / "ENAMEL_PIN"
        self.github = StandInGitHub()
        self.github.release("v1.0.0", COMMIT_1, release_files("1.0.0"))
        self.github.release("v1.1.0", COMMIT_2, release_files("1.1.0"))
        for patch in (mock.patch.object(tool.urllib.request, "urlopen", self.github.urlopen),
                      mock.patch.object(tool, "VENDOR_DIR", self.vendor),
                      mock.patch.object(tool, "PIN_FILE", self.pin)):
            patch.start()
            self.addCleanup(patch.stop)

    def run_main(self, *args, code=0):
        out = io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(out):
            self.assertEqual(tool.main(["update_enamel.py", *args]), code, out.getvalue())
        return out.getvalue()

    def assert_refused(self, tag, reason):
        """The run fails with this reason and changes no file at all."""
        before = files_in(self.folder)
        out = self.run_main(tag, code=1)
        self.assertIn("Couldn't update Enamel", out)
        self.assertIn(reason, out)
        self.assertIn("Nothing was changed", out)
        self.assertEqual(files_in(self.folder), before)

    def test_the_first_run_takes_every_file_and_records_the_commit(self):
        out = self.run_main("v1.0.0")
        self.assertEqual(files_in(self.vendor), release_files("1.0.0"))
        self.assertEqual(tool.read_pin(self.pin), ("v1.0.0", COMMIT_1))
        self.assertIn(f"v1.0.0, commit {COMMIT_1}", out)

    def test_an_update_replaces_the_folder_and_the_pin(self):
        self.run_main("v1.0.0")
        (self.vendor / "VERSION").write_text("1.0.0\n")
        out = self.run_main("v1.1.0")
        self.assertEqual(files_in(self.vendor), release_files("1.1.0"))
        self.assertEqual(tool.read_pin(self.pin), ("v1.1.0", COMMIT_2))
        self.assertEqual(tool.pinned_version(self.pin), "1.1.0")
        self.assertIn("Removed: VERSION", out)
        self.assertIn("Changed: DESIGN.md", out)
        self.assertEqual([path.name for path in self.vendor.parent.iterdir()], ["enamel"])

    def test_the_files_are_read_at_the_commit_and_nothing_signs_in(self):
        self.run_main("v1.0.0")
        downloads = [r.full_url for r in self.github.requests if "/contents/" in r.full_url]
        self.assertEqual(downloads, [f"{tool.API}/contents/{name}?ref={COMMIT_1}" for name in tool.FILES])
        for request in self.github.requests:
            self.assertTrue(request.full_url.startswith("https://api.github.com/repos/enamelware/enamel/"))
            self.assertFalse(request.has_header("Authorization"))

    def test_an_annotated_tag_gives_the_commit_it_names(self):
        self.github.tags["v1.0.0"] = {"type": "tag", "sha": "a" * 40}
        self.github.tag_objects["a" * 40] = {"type": "commit", "sha": COMMIT_1}
        self.run_main("v1.0.0")
        self.assertEqual(tool.read_pin(self.pin), ("v1.0.0", COMMIT_1))

    def test_anything_but_a_tag_is_refused(self):
        self.run_main("v1.0.0")
        for name in ("main", "issue-1", COMMIT_2, COMMIT_2[:7], "1.1.0", "../heads/main", "v1.1.0?x"):
            with self.subTest(name=name):
                self.assert_refused(name, "isn't a release tag")
        # Also a branch called like a tag: only tags are looked up.
        self.assert_refused("v9.9.9", "Enamel has no tag v9.9.9")
        self.github.tags["v2.0.0"] = {"type": "tree", "sha": "b" * 40}
        self.assert_refused("v2.0.0", "doesn't point to a commit")

    def test_a_pinned_tag_that_moved_changes_nothing(self):
        self.run_main("v1.0.0")
        self.github.release("v1.0.0", MOVED, release_files("moved"))
        self.assert_refused("v1.0.0", "has moved")

    def test_the_pinned_tag_again_changes_nothing(self):
        self.run_main("v1.0.0")
        before = files_in(self.folder)
        self.assertIn("The files are the same as before.", self.run_main("v1.0.0"))
        self.assertEqual(files_in(self.folder), before)

    def test_a_pin_without_a_commit_gets_one(self):
        self.pin.write_text("# an older pin\nv1.0.0\n")
        self.run_main("v1.0.0")
        self.assertEqual(tool.read_pin(self.pin), ("v1.0.0", COMMIT_1))

    def test_a_file_missing_from_the_tag_changes_nothing(self):
        self.run_main("v1.0.0")
        for name in ("LICENSE", "NOTICE.md", "DESIGN.md"):
            with self.subTest(name=name):
                files = release_files("1.1.0")
                del files[name]
                self.github.release("v1.1.0", COMMIT_2, files)
                self.assert_refused("v1.1.0", f"{name} isn't in Enamel's v1.1.0")

    def test_a_failed_download_changes_nothing(self):
        self.run_main("v1.0.0")
        last = tool.FILES[-1]  # every other file has arrived by then
        url = f"{tool.API}/contents/{last}"
        for error, reason in (
            (urllib.error.URLError("no network"), "no network"),
            (TimeoutError("timed out"), "timed out"),
            (http.client.IncompleteRead(b"half"), "IncompleteRead"),
            (urllib.error.HTTPError(url, 500, "Server Error", {}, None), "error 500"),
            (urllib.error.HTTPError(url, 403, "rate limit", {}, None), "try again later"),
        ):
            with self.subTest(reason=reason):
                self.github.broken = {last: error}
                self.assert_refused("v1.1.0", reason)

    def test_a_failed_swap_puts_the_old_copy_back(self):
        self.run_main("v1.0.0")
        with mock.patch.object(tool.os, "replace", side_effect=OSError("disk full")):
            self.assert_refused("v1.1.0", "disk full")

    def test_a_broken_pin_is_refused(self):
        for text in ("# only a comment\n", "v1.0.0\nv1.1.0\n", "1.0.0\n", f"v1.0.0\n{COMMIT_1}\n{COMMIT_2}\n"):
            with self.subTest(text=text):
                self.pin.write_text(text)
                self.assert_refused("v1.0.0", "must hold one release tag")

    def test_it_takes_one_tag_and_nothing_else(self):
        for args in ((), ("v1.0.0", "a-folder")):
            with self.subTest(args=args):
                self.assertIn("Usage:", self.run_main(*args, code=2))
        self.assertEqual(self.github.requests, [])
        self.assertEqual(files_in(self.folder), {})

    def test_nothing_in_the_app_calls_it(self):
        app = [*(ROOT / "backend").rglob("*.py"), *(ROOT / "installer").rglob("*"),
               *(ROOT / "ui" / "js").glob("*.js"), ROOT / "launch.sh"]
        self.assertGreater(len(app), 10)
        for path in app:
            if path.is_file():
                self.assertNotIn(b"update_enamel", path.read_bytes(), path.name)


class ServerTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        logs = Path(tmp.name)
        settings = {"movies_path": tmp.name, "tv_path": tmp.name, "mpv_command": "mpv", "mpv_args": []}
        self.httpd = ThreadingHTTPServer(("127.0.0.1", 0), None)
        self.port = self.httpd.server_address[1]
        with contextlib.redirect_stdout(io.StringIO()):
            base = make_handler(UI_DIR, logs, settings, {}, self.port)

        class Quiet(base):
            def log_message(self, format, *args):
                pass

        self.httpd.RequestHandlerClass = Quiet
        threading.Thread(target=self.httpd.serve_forever, daemon=True).start()
        self.addCleanup(self.httpd.server_close)
        self.addCleanup(self.httpd.shutdown)

    def get(self, path):
        conn = http.client.HTTPConnection("127.0.0.1", self.port, timeout=10)
        conn.request("GET", path)
        response = conn.getresponse()
        body = response.read()
        conn.close()
        return response, body

    def test_serves_both_stylesheets(self):
        for href in STYLESHEETS:
            with self.subTest(href=href):
                response, body = self.get("/" + href)
                self.assertEqual(response.status, 200)
                self.assertTrue(response.getheader("Content-Type").startswith("text/css"))
                self.assertEqual(body, (ROOT / href).read_bytes())

    def test_serves_the_behaviour_script(self):
        response, body = self.get("/" + SCRIPT)
        self.assertEqual(response.status, 200)
        self.assertTrue(response.getheader("Content-Type").startswith("text/javascript"))
        self.assertEqual(body, (ROOT / SCRIPT).read_bytes())

    def test_nothing_else_under_vendor(self):
        for path in (
            "/vendor/enamel/DESIGN.md",
            "/vendor/enamel/VERSION",
            "/vendor/enamel/components/enamel-components.min.js",
            "/vendor/enamel/components/",
            "/vendor/enamel/../../settings.json",
            "/vendor/enamel/%2e%2e/%2e%2e/settings.json",
            "/vendor/six.py",
        ):
            with self.subTest(path=path):
                response, _ = self.get(path)
                self.assertEqual(response.status, 404)


if __name__ == "__main__":
    unittest.main()
