# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Mario Carabotta

"""The settings the app's Firefox starts with (the Desktop Mode shortcut fix).

Started by Steam in Desktop Mode, the app's Firefox closed by itself on an
ARM device: Steam adds its own settings for games (its overlay library,
its runtime's library and graphics-driver folders), which point at x86
copies there. The fix (backend/firefox_env.py, called by launch.sh) gives
Firefox the desktop session's own settings in that one case, and changes
nothing in Gaming Mode or when Steam didn't start the app. launch.sh also
writes in its log how Firefox ended.

The pure parts are tested directly, the desktop session from a stand-in
/proc folder. The launch path runs the real launch.sh on a temporary copy
of the app, with a temporary home folder, a stand-in /proc folder
(KETTLE_TEST_PROC) and a stand-in Firefox that writes down the settings it
was started with, then opens the app and quits; nothing real is read or
touched.

Run: scripts/test.sh unit tests.test_firefox_env
"""

import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from backend import firefox_env  # noqa: E402
from tests.launch_port import own_port  # noqa: E402

COPY = ["launch.sh", "backend", "ui", "vendor", "installer"]

# Writes down its settings beside itself, opens the app, then quits it.
FAKE_FIREFOX = r'''#!/usr/bin/env python3
import json, os, sys, urllib.request
from pathlib import Path
Path(__file__).with_name("firefox-env.json").write_text(json.dumps(dict(os.environ)))
url = sys.argv[-1].rstrip("/")
json.load(urllib.request.urlopen(url + "/api/mpv-status", timeout=10))
req = urllib.request.Request(url + "/api/shutdown", data=b"{}", method="POST",
                             headers={"Content-Type": "application/json"})
urllib.request.urlopen(req, timeout=10).read()
'''

# Closes by itself straight away, as on the Nova, with a status of its own.
FAILING_FIREFOX = "#!/bin/sh\nexit 3\n"

# Stopped by a signal, as a crash would be.
CRASHING_FIREFOX = "#!/bin/sh\nkill -SEGV $$\n"

# What Steam adds for games, as seen in a Desktop Mode launch.
STEAM_ADDS = {
    "SteamGameId": "12345",
    "SteamClientLaunch": "1",
    "LIBGL_DRIVERS_PATH": "/steam-runtime/x86/dri",
    "VK_ICD_FILENAMES": "/steam-runtime/x86/icd.json",
    "STEAM_ONLY_SETTING": "1",
}


def fake_proc(folder, processes):
    """A stand-in /proc: {pid: (name, settings)}."""
    folder.mkdir(parents=True, exist_ok=True)
    for pid, (name, settings) in processes.items():
        entry = folder / str(pid)
        entry.mkdir()
        (entry / "comm").write_text(name + "\n")
        (entry / "environ").write_bytes(
            b"".join(f"{k}={v}".encode() + b"\0" for k, v in settings.items()))
    return folder


class ThePlan(unittest.TestCase):

    def test_not_started_by_steam_keeps_everything(self):
        env = {"PATH": "/usr/bin", "LD_PRELOAD": "/some/lib.so"}
        chosen = firefox_env.plan(env, ("plasmashell", {"PATH": "/elsewhere", "DISPLAY": ":0"}))
        self.assertEqual(chosen.target, env)
        self.assertIn("not started by Steam", chosen.why)

    def test_gaming_mode_keeps_everything(self):
        for marks in ({"XDG_CURRENT_DESKTOP": "gamescope"}, {"GAMESCOPE_WAYLAND_DISPLAY": "gamescope-0"}):
            env = dict(STEAM_ADDS, PATH="/usr/bin", **marks)
            chosen = firefox_env.plan(env, ("plasmashell", {"PATH": "/elsewhere", "DISPLAY": ":0"}))
            self.assertEqual(chosen.target, env)
            self.assertIn("Gaming Mode", chosen.why)

    def test_steam_in_desktop_mode_takes_the_session_settings(self):
        session = {"PATH": "/usr/bin", "DISPLAY": ":0", "XDG_SESSION_TYPE": "wayland"}
        env = dict(STEAM_ADDS, PATH="/steam/bin:/usr/bin", DISPLAY=":0", XDG_CURRENT_DESKTOP="KDE")
        chosen = firefox_env.plan(env, ("plasmashell", session))
        self.assertEqual(chosen.target, session)
        self.assertIn("plasmashell", chosen.why)

    def test_the_overlay_library_alone_marks_a_steam_start(self):
        env = {"LD_PRELOAD": "/x/ubuntu12_64/gameoverlayrenderer.so", "PATH": "/usr/bin"}
        self.assertTrue(firefox_env.started_by_steam(env))
        self.assertFalse(firefox_env.started_by_steam({"LD_PRELOAD": "/x/other.so"}))

    def test_without_a_desktop_session_only_the_overlay_goes(self):
        env = dict(STEAM_ADDS, LD_PRELOAD="/x/gameoverlayrenderer.so", PATH="/usr/bin")
        chosen = firefox_env.plan(env, None)
        expected = dict(env)
        del expected["LD_PRELOAD"]
        self.assertEqual(chosen.target, expected)
        self.assertIn("no desktop session found", chosen.why)

    def test_changes_keep_the_apps_own_and_the_shells_own_settings(self):
        env = {"KETTLE_VIDEO_PORT": "8756", "PWD": "/app", "SHLVL": "2", "STEAM_ONLY_SETTING": "1",
               "PATH": "/steam:/usr/bin", "HOME": "/h", "bad-name": "x"}
        target = {"PATH": "/usr/bin", "HOME": "/h", "DISPLAY": ":0"}
        drop, put = firefox_env.changes(env, target)
        self.assertEqual(drop, ["STEAM_ONLY_SETTING"])
        self.assertEqual(put, {"DISPLAY": ":0", "PATH": "/usr/bin"})

    def test_values_are_quoted_for_the_shell(self):
        env = {"SteamGameId": "1"}
        chosen = firefox_env.Plan("why", {"ODD": "a b'$(touch x)\nc"})
        lines = firefox_env.shell_lines(env, chosen)
        script = "\n".join(lines[:-1]) + '\nprintf %s "$ODD"'
        out = subprocess.run(["bash", "-c", script], capture_output=True, text=True,
                             check=True, cwd=tempfile.gettempdir()).stdout
        self.assertEqual(out, "a b'$(touch x)\nc")

    def test_the_log_line_names_settings_but_not_their_values(self):
        env = dict(STEAM_ADDS, PATH="/steam:/usr/bin")
        chosen = firefox_env.Plan("why", {"PATH": "/usr/bin", "DISPLAY": ":0"})
        log = firefox_env.shell_lines(env, chosen)[-1]
        self.assertTrue(log.startswith("log "))
        self.assertIn("DISPLAY=:0", log)
        self.assertIn("LIBGL_DRIVERS_PATH", log)
        self.assertNotIn("/steam-runtime", log)
        self.assertNotIn("/usr/bin", log)


class TheDesktopSession(unittest.TestCase):

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.tmp)

    def test_the_newest_desktop_shell_with_a_display(self):
        proc = fake_proc(self.tmp / "proc", {
            100: ("plasmashell", {"DISPLAY": ":0", "OLD": "1"}),
            200: ("plasmashell", {"WAYLAND_DISPLAY": "wayland-0", "NEW": "1"}),
            300: ("plasmashell", {"NO_DISPLAY": "1"}),
            400: ("steam", {"DISPLAY": ":0"}),
        })
        (proc / "self").mkdir()
        name, settings = firefox_env.desktop_session(proc, os.getuid())
        self.assertEqual(name, "plasmashell")
        self.assertEqual(settings, {"WAYLAND_DISPLAY": "wayland-0", "NEW": "1"})

    def test_another_users_shell_is_never_read(self):
        proc = fake_proc(self.tmp / "proc", {100: ("plasmashell", {"DISPLAY": ":0"})})
        self.assertIsNone(firefox_env.desktop_session(proc, os.getuid() + 1))

    def test_no_shell_and_no_folder(self):
        proc = fake_proc(self.tmp / "proc", {100: ("steam", {"DISPLAY": ":0"})})
        self.assertIsNone(firefox_env.desktop_session(proc, os.getuid()))
        self.assertIsNone(firefox_env.desktop_session(self.tmp / "missing", os.getuid()))


class TheLaunchPath(unittest.TestCase):

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.tmp)
        self.app, self.bin, self.home = self.tmp / "app", self.tmp / "bin", self.tmp / "home"
        for folder in (self.app, self.bin, self.home, self.tmp / "Films", self.tmp / "Shows"):
            folder.mkdir()
        for name in COPY:
            source = ROOT / name
            if source.is_dir():
                shutil.copytree(source, self.app / name,
                                ignore=shutil.ignore_patterns("__pycache__"))
            else:
                shutil.copy2(source, self.app / name)
        self.write_bin("firefox", FAKE_FIREFOX)
        self.write_bin("flatpak", "#!/bin/sh\nexit 1\n")
        (self.app / "settings.json").write_text(json.dumps({
            "movies_path": str(self.tmp / "Films"), "tv_path": str(self.tmp / "Shows"),
            "mpv_command": "auto", "mpv_args": []}))
        self.path = f"{self.bin}:{os.environ['PATH']}"
        base = {k: v for k, v in os.environ.items()
                if not k.startswith(("KETTLE_", "Steam", "GAMESCOPE", "XDG_", "MOZ_"))
                and k != "LD_PRELOAD"}
        self.env = dict(base, HOME=str(self.home), PATH=self.path, XDG_CURRENT_DESKTOP="KDE",
                        KETTLE_TEST_PROC=str(self.tmp / "proc"))
        self.env["KETTLE_VIDEO_PORT"] = own_port()
        fake_proc(self.tmp / "proc", {})

    def write_bin(self, name, text):
        (self.bin / name).write_text(text)
        (self.bin / name).chmod(0o755)

    def launch(self):
        proc = subprocess.run(["bash", "launch.sh"], cwd=self.app, env=self.env,
                              capture_output=True, text=True, timeout=60)
        logs = sorted((self.app / "logs").glob("launch-*.log"))
        self.assertEqual(len(logs), 1)
        text = logs[0].read_text()
        self.assertEqual(proc.returncode, 0, text)
        return text

    def firefox_env(self):
        return json.loads((self.bin / "firefox-env.json").read_text())

    def add_session(self, settings):
        fake_proc(self.tmp / "proc", {4242: ("plasmashell", settings)})

    def test_steam_in_desktop_mode_gives_firefox_the_session_settings(self):
        self.add_session({"PATH": self.path, "HOME": str(self.home), "DISPLAY": ":7",
                          "XDG_SESSION_TYPE": "x11", "SESSION_ONLY": "yes"})
        self.env.update(STEAM_ADDS, DISPLAY=":1")
        text = self.launch()
        self.assertIn("page loaded", text)
        self.assertIn("firefox settings: the desktop session's, from plasmashell", text)
        self.assertIn("XDG_SESSION_TYPE=x11", text)
        got = self.firefox_env()
        for name in STEAM_ADDS:
            self.assertNotIn(name, got)
        self.assertEqual(got["DISPLAY"], ":7")
        self.assertEqual(got["SESSION_ONLY"], "yes")
        self.assertIn("KETTLE_VIDEO_PORT", got, "the app's own settings stay")

    def test_steam_in_desktop_mode_without_a_session_drops_the_overlay(self):
        self.env.update(STEAM_ADDS, LD_PRELOAD="/nowhere/gameoverlayrenderer.so")
        text = self.launch()
        self.assertIn("page loaded", text)
        self.assertIn("no desktop session found", text)
        got = self.firefox_env()
        self.assertNotIn("LD_PRELOAD", got)
        self.assertEqual(got["STEAM_ONLY_SETTING"], "1")

    def test_gaming_mode_changes_nothing(self):
        self.add_session({"PATH": self.path, "DISPLAY": ":7"})
        self.env.update(STEAM_ADDS, XDG_CURRENT_DESKTOP="gamescope", DISPLAY=":1")
        text = self.launch()
        self.assertIn("firefox settings: as given (Gaming Mode)", text)
        got = self.firefox_env()
        self.assertEqual(got["STEAM_ONLY_SETTING"], "1")
        self.assertEqual(got["DISPLAY"], ":1")

    def test_a_launch_not_from_steam_changes_nothing(self):
        self.add_session({"PATH": self.path, "DISPLAY": ":7"})
        self.env.update(DISPLAY=":1", OWN_SETTING="kept")
        text = self.launch()
        self.assertIn("firefox settings: as given (not started by Steam)", text)
        got = self.firefox_env()
        self.assertEqual(got["DISPLAY"], ":1")
        self.assertEqual(got["OWN_SETTING"], "kept")

    def test_the_log_says_how_firefox_ended(self):
        self.write_bin("firefox", FAILING_FIREFOX)
        text = self.launch()
        self.assertIn("firefox ended with exit status 3", text)
        self.assertIn("firefox closed without ever opening the app", text)

    def test_the_log_names_the_signal_that_stopped_firefox(self):
        self.write_bin("firefox", CRASHING_FIREFOX)
        text = self.launch()
        self.assertIn("firefox ended on signal 11 (SEGV)", text)
        self.assertNotIn("firefox ended with exit status", text)

    def test_the_session_settings_leave_out_the_overlay_library(self):
        self.add_session({"PATH": self.path, "HOME": str(self.home), "DISPLAY": ":7"})
        self.env.update(STEAM_ADDS, LD_PRELOAD="/nowhere/gameoverlayrenderer.so")
        text = self.launch()
        self.assertIn("page loaded", text)
        got = self.firefox_env()
        self.assertNotIn("LD_PRELOAD", got)
        self.assertNotIn("SteamGameId", got)
        self.assertIn("left out:", text)
        self.assertIn("LD_PRELOAD", text.split("left out:", 1)[1].splitlines()[0])

    def test_a_failing_settings_helper_still_opens_the_app_unchanged(self):
        # Only the temporary copy's helper is broken, never the real one.
        (self.app / "backend" / "firefox_env.py").write_text("raise SystemExit(1)\n")
        self.add_session({"PATH": self.path, "DISPLAY": ":7"})
        self.env.update(STEAM_ADDS, DISPLAY=":1")
        text = self.launch()
        self.assertIn("could not work out firefox's settings", text)
        self.assertIn("page loaded", text)
        got = self.firefox_env()
        self.assertEqual(got["DISPLAY"], ":1")
        self.assertEqual(got["STEAM_ONLY_SETTING"], "1")


if __name__ == "__main__":
    unittest.main()
