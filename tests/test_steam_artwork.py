# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Mario Carabotta

"""Kettle Video's Steam library artwork (the Steam library artwork work).

The five images in ui/artwork/ are made by Enamel's app artwork kit from
artwork/artwork.json. Checked: each image has the size the kit names for it,
and the logo and the icon have a transparent ground; the kit, taken from
Enamel at the pinned tag (ENAMEL_PIN, read-only from its clone),
makes the same images again from the inputs file; the release carries the
five images and not the inputs; an install puts them in Kettle Video's own
folder and writes nothing outside it, nor into Steam's folders; the menu
entry's icon is the 256 by 256 one; uninstalling removes them, and installing
again leaves one copy of each.

The kit check needs Enamel's clone next to this repository and the kit's
tools (rsvg-convert, fc-scan); without them it is skipped and says why.

Run: scripts/test.sh unit tests.test_steam_artwork
"""

import importlib.util
import json
import os
import shutil
import struct
import subprocess
import sys
import tempfile
import unittest
import zlib
from pathlib import Path

from tests.test_installer import NAME, ROOT, InstallerTestCase, make_archive, snapshot
from tests.test_uninstaller import UNINSTALLER, UninstallTestCase

sys.path.insert(0, str(ROOT / "tools"))
import release  # noqa: E402

ARTWORK = ROOT / "ui" / "artwork"
INPUTS = ROOT / "artwork" / "artwork.json"
# Enamel's clone, next to this repository, in the folder the workflow settings name.
ENAMEL = ROOT.parent / json.loads(
    (ROOT / ".claude" / "enamelware.json").read_text(encoding="utf-8"))["otherRepo"]["folder"]
# Steam's artwork formats, as the kit names them (tools/build_artwork.py's SIZES).
SIZES = {"capsule": (600, 900), "wide-capsule": (920, 430), "hero": (3840, 1240),
         "logo": (1280, 720), "icon": (256, 256)}
TRANSPARENT = ("logo", "icon")
# The kit's files at the pinned tag: the script, the token reader it imports,
# and the tokens it takes every colour from.
KIT_FILES = ("tools/build_artwork.py", "tools/enamel_tokens.py", "tokens/enamel.css")


def pinned_tag():
    lines = (ROOT / "ENAMEL_PIN").read_text(encoding="utf-8").splitlines()
    return [line.strip() for line in lines if line.strip() and not line.startswith("#")][0]


def png_header(path):
    """(width, height, colour type) from a PNG's IHDR."""
    head = Path(path).read_bytes()[:26]
    assert head[:8] == b"\x89PNG\r\n\x1a\n" and head[12:16] == b"IHDR", path
    width, height = struct.unpack(">II", head[16:24])
    return width, height, head[25]


def first_row_alphas(path):
    """The alpha of every pixel in an RGBA PNG's top row (only the top row is
    unfiltered: it needs no row above it)."""
    data = Path(path).read_bytes()
    pos, idat, width = 8, [], 0
    while pos < len(data):
        length, kind = struct.unpack(">I4s", data[pos:pos + 8])
        body = data[pos + 8:pos + 8 + length]
        if kind == b"IHDR":
            width = struct.unpack(">I", body[:4])[0]
        elif kind == b"IDAT":
            idat.append(body)
        pos += 12 + length
    stride = width * 4
    raw = zlib.decompressobj().decompress(b"".join(idat), stride + 1)
    kind, line = raw[0], bytearray(raw[1:stride + 1])
    if kind in (1, 4):  # left (Paeth with no row above is the same)
        for i in range(4, stride):
            line[i] = (line[i] + line[i - 4]) & 255
    elif kind == 3:  # average with no row above: half the left byte
        for i in range(4, stride):
            line[i] = (line[i] + line[i - 4] // 2) & 255
    return list(line[3::4])


class TheImages(unittest.TestCase):

    def test_five_images_at_the_kits_sizes(self):
        self.assertEqual(sorted(p.name for p in ARTWORK.iterdir()),
                         sorted(f"{kind}.png" for kind in SIZES))
        for kind, size in SIZES.items():
            width, height, _ = png_header(ARTWORK / f"{kind}.png")
            self.assertEqual((width, height), size, kind)

    def test_the_logo_and_the_icon_have_a_transparent_ground(self):
        for kind in TRANSPARENT:
            path = ARTWORK / f"{kind}.png"
            self.assertEqual(png_header(path)[2], 6, f"{kind}: not RGBA")
            self.assertEqual(set(first_row_alphas(path)), {0}, kind)

    def test_the_inputs_name_the_app_and_its_wordmark_font(self):
        inputs = json.loads(INPUTS.read_text(encoding="utf-8"))
        self.assertEqual((inputs["name"], inputs["medium"]), ("KETTLE", "VIDEO"))
        self.assertEqual((INPUTS.parent / inputs["font"]).resolve(),
                         ROOT / "ui" / "fonts" / "RubikMonoOne-Regular.ttf")
        self.assertEqual((INPUTS.parent / inputs["licence"]).resolve(),
                         ROOT / "ui" / "fonts" / "RubikMonoOne-OFL.txt")
        self.assertEqual((INPUTS.parent / inputs["output"]).resolve(), ARTWORK)
        # Enamel's look exactly as it is: no colour of its own.
        self.assertNotIn("colours", inputs)

    def test_the_old_icon_name_is_a_shortcut_to_the_new_icon(self):
        old = ROOT / "ui" / "kettle-video.png"
        self.assertTrue(old.is_symlink())
        self.assertEqual(os.readlink(old), "artwork/icon.png")
        self.assertEqual(NAME["ICON_FILE"], "ui/artwork/icon.png")


class TheKitMakesThemAgain(unittest.TestCase):

    def setUp(self):
        for tool in ("rsvg-convert", "fc-scan"):
            if not shutil.which(tool):
                self.skipTest(f"{tool} isn't installed: the artwork kit needs it")
        if not (ENAMEL / ".git").is_dir():
            self.skipTest("Enamel's clone isn't next to this repository "
                          "(git clone https://github.com/enamelware/enamel.git ../enamel)")
        self.tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.tmp)
        tag = pinned_tag()
        for path in KIT_FILES:
            shown = subprocess.run(["git", "-C", str(ENAMEL), "show", f"{tag}:{path}"],
                                   capture_output=True, timeout=60)
            self.assertEqual(shown.returncode, 0, shown.stderr.decode())
            target = self.tmp / "kit" / path
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(shown.stdout)

    def test_the_same_inputs_give_the_same_images(self):
        sys.dont_write_bytecode, before = True, sys.dont_write_bytecode
        sys.path.insert(0, str(self.tmp / "kit" / "tools"))
        try:
            spec = importlib.util.spec_from_file_location(
                "pinned_build_artwork", self.tmp / "kit" / "tools" / "build_artwork.py")
            kit = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(kit)
            self.assertEqual(kit.SIZES, SIZES)
            done = kit.render(str(INPUTS), str(self.tmp / "out"))
        finally:
            sys.path.remove(str(self.tmp / "kit" / "tools"))
            sys.modules.pop("enamel_tokens", None)
            sys.dont_write_bytecode = before
        self.assertEqual(sorted(done), sorted(SIZES))
        for kind in SIZES:
            made = self.tmp / "out" / f"{kind}.png"
            kept = ARTWORK / f"{kind}.png"
            if made.read_bytes() != kept.read_bytes():
                # Another PNG writer may pack the same pixels differently.
                self.assertEqual(kit.read_png(str(made)), kit.read_png(str(kept)), kind)


class TheRelease(unittest.TestCase):

    def test_the_release_carries_the_five_images_and_not_the_inputs(self):
        for kind in SIZES:
            self.assertTrue(release.included(f"ui/artwork/{kind}.png"), kind)
        for path in ("artwork/artwork.json", "artwork/play.svg"):
            self.assertFalse(release.included(path), path)


def artwork_files():
    files = {f"ui/artwork/{kind}.png": ((ARTWORK / f"{kind}.png").read_bytes(), 0o644)
             for kind in SIZES}
    files["installer/uninstall.sh"] = (UNINSTALLER.read_bytes(), 0o755)
    return files


def steam_folders(home):
    """Invented Steam folders, as a device has them."""
    grid = home / ".local/share/Steam/userdata/0/config/grid"
    grid.mkdir(parents=True)
    (grid / "invented.png").write_bytes(b"invented")
    (home / ".steam").mkdir()
    os.symlink(home / ".local/share/Steam", home / ".steam/steam")
    return [home / ".local/share/Steam", home / ".steam"]


class Install(InstallerTestCase):

    def setUp(self):
        super().setUp()
        self.archive = make_archive(self.downloads, extra=artwork_files())
        self.steam = steam_folders(self.home)
        self.steam_before = [snapshot(folder) for folder in self.steam]
        self.install()

    def test_the_images_are_in_the_apps_own_folder(self):
        app = self.places["APP_DIR"]
        for kind in SIZES:
            self.assertEqual((app / "ui/artwork" / f"{kind}.png").read_bytes(),
                             (ARTWORK / f"{kind}.png").read_bytes(), kind)

    def test_nothing_is_written_into_steams_folders(self):
        self.assertEqual([snapshot(folder) for folder in self.steam], self.steam_before)

    def test_the_menu_entry_shows_the_256_by_256_icon(self):
        entry = self.home / ".local/share/applications" / NAME["DESKTOP_ENTRY"]
        text = entry.read_text(encoding="utf-8")
        icon = Path(text.split("Icon=", 1)[1].splitlines()[0])
        self.assertEqual(icon, self.places["APP_DIR"] / "ui/artwork/icon.png")
        self.assertEqual(png_header(icon)[:2], (256, 256))
        self.assertEqual(icon.read_bytes(), (ARTWORK / "icon.png").read_bytes())

    def test_installing_again_leaves_one_copy(self):
        self.install()
        newer = make_archive(self.downloads, "0.3.0", extra=artwork_files())
        result = self.run_install(str(newer), answer="n\n")
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        share = self.places["APP_DIR"].parent
        for kind in SIZES:
            copies = [p for p in share.rglob(f"{kind}.png")]
            self.assertEqual(len(copies), 1, (kind, copies))
        self.assertEqual([snapshot(folder) for folder in self.steam], self.steam_before)


class Uninstall(UninstallTestCase):

    def setUp(self):
        super().setUp()
        self.archive = make_archive(self.downloads, extra=artwork_files())
        self.steam = steam_folders(self.home)
        self.steam_before = [snapshot(folder) for folder in self.steam]
        self.install()

    def test_uninstalling_removes_the_images(self):
        result = self.uninstall("y\nn\n")
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        share = self.places["APP_DIR"].parent
        self.assertEqual(list(share.rglob("*.png")), [])
        self.assertEqual([snapshot(folder) for folder in self.steam], self.steam_before)


if __name__ == "__main__":
    unittest.main()
