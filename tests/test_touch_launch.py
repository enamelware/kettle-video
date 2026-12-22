# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Mario Carabotta

"""The launcher starts Firefox reading touches as touches (the Nova touch fix).

Under X11, as in Gaming Mode, Firefox reads a finger as a finger only when
it is started with MOZ_USE_XINPUT2=1; without it a drag arrives as a mouse
click-and-drag, which scrolls nothing and shows the arrow. SteamOS sets it
for every session itself, other systems may not, so launch.sh sets it for
the app's Firefox on every device: the system Firefox and the Flatpak one.

Each test runs the real launch.sh on a temporary copy of the app, with a
temporary home folder, an environment without the switch, and a stand-in
Firefox (or Flatpak) that notes how it was started, opens the app and quits
it. The real logs, Firefox profiles and settings are never touched.

The second look at Nova touch adds one line to the launch log
saying which Firefox was started and how: where it is and its version, the
switch, the settings that decide how it draws, and the two Firefox settings
touch needs, where the app's profile sets them. The tests check it names
both kinds and leaves the way Firefox is started unchanged.

Run: scripts/test.sh unit tests.test_touch_launch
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
from tests.launch_port import own_port  # noqa: E402

COPY = ["launch.sh", "backend", "ui", "vendor", "installer"]
SWITCH = "MOZ_USE_XINPUT2"

# Notes its arguments and the switch, then opens the app the way the page
# does and quits it. As the Flatpak, it also answers `flatpak info` and
# `flatpak ps`, and gives the launcher an instance number.
FAKE = r'''#!/usr/bin/env python3
import json, os, sys, urllib.request
args = sys.argv[1:]
if args[:1] == ["info"]:
    print("Firefox\n\n          ID: org.mozilla.firefox\n        Arch: aarch64\n"
          "     Version: 999.1\n")
    sys.exit(0)
if args[:1] == ["ps"]:
    sys.exit(0)
if args[:1] == ["run"]:
    for arg in args:
        if arg.startswith("--instance-id-fd="):
            os.write(int(arg.split("=", 1)[1]), b"4242")
with open(os.environ["TOUCH_NOTE"], "w") as f:
    json.dump({"args": args, "env": os.environ.get("MOZ_USE_XINPUT2")}, f)
url = args[-1].rstrip("/")
json.load(urllib.request.urlopen(url + "/api/mpv-status", timeout=10))
req = urllib.request.Request(url + "/api/shutdown", data=b"{}", method="POST",
                             headers={"Content-Type": "application/json"})
urllib.request.urlopen(req, timeout=10).read()
'''


class TouchSwitch(unittest.TestCase):

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.tmp)
        self.app, self.bin, home = self.tmp / "app", self.tmp / "bin", self.tmp / "home"
        for folder in (self.app, self.bin, home, self.tmp / "Films", self.tmp / "Shows"):
            folder.mkdir()
        for name in COPY:
            source = ROOT / name
            if source.is_dir():
                shutil.copytree(source, self.app / name,
                                ignore=shutil.ignore_patterns("__pycache__"))
            else:
                shutil.copy2(source, self.app / name)
        (self.app / "settings.json").write_text(json.dumps({
            "movies_path": str(self.tmp / "Films"), "tv_path": str(self.tmp / "Shows"),
            "mpv_command": "auto", "mpv_args": []}))
        self.note = self.tmp / "note.json"
        self.env = dict(os.environ, HOME=str(home), TOUCH_NOTE=str(self.note))
        for name in (SWITCH, "KETTLE_VIDEO_PORT", "KETTLE_VIDEO_LAUNCH_START", "KETTLE_DEV_UPDATE",
                     "KETTLE_LAUNCH_LOG", "MOZ_HEADLESS", "XDG_DATA_HOME", "XDG_CONFIG_HOME",
                     "XDG_STATE_HOME", "WAYLAND_DISPLAY", "GDK_BACKEND", "MOZ_ENABLE_WAYLAND",
                     "SteamGameId", "SteamAppId", "SteamClientLaunch", "SteamEnv", "LD_PRELOAD"):
            self.env.pop(name, None)
        self.env["KETTLE_VIDEO_PORT"] = own_port()
        self.env["XDG_CURRENT_DESKTOP"] = "gamescope"
        self.env["DISPLAY"] = ":7"

    def stand_in(self, name):
        (self.bin / name).write_text(FAKE)
        (self.bin / name).chmod(0o755)

    def launch(self, path):
        self.env["PATH"] = path
        proc = subprocess.run(["bash", "launch.sh"], cwd=self.app, env=self.env,
                              capture_output=True, text=True, timeout=60)
        logs = "\n".join(p.read_text() for p in sorted((self.app / "logs").glob("launch-*.log")))
        self.assertEqual(proc.returncode, 0, logs)
        self.assertTrue(self.note.exists(), f"the stand-in Firefox never started\n{logs}")
        return json.loads(self.note.read_text()), logs

    def started_line(self, logs):
        lines = [line for line in logs.splitlines() if "starting firefox: " in line]
        self.assertEqual(len(lines), 1, f"one line saying how Firefox is started\n{logs}")
        line = lines[0]
        self.assertIn("; MOZ_USE_XINPUT2=1, ", line)
        for setting in ("XDG_CURRENT_DESKTOP=gamescope", "DISPLAY=:7", "WAYLAND_DISPLAY=unset",
                        "GDK_BACKEND=unset", "MOZ_ENABLE_WAYLAND=unset",
                        f"XDG_SESSION_TYPE={self.env.get('XDG_SESSION_TYPE', 'unset')}"):
            self.assertIn(setting, line)
        return line

    def test_system_firefox_gets_the_switch(self):
        self.stand_in("firefox")
        (self.bin / "application.ini").write_text("[App]\nVendor=Mozilla\nVersion=998.2\n")
        note, logs = self.launch(f"{self.bin}:{os.environ['PATH']}")
        self.assertIn("found system firefox", logs)
        self.assertEqual(note["env"], "1")
        self.assertEqual(note["args"][-2], "-kiosk")
        line = self.started_line(logs)
        self.assertIn(f"starting firefox: system, {(self.bin / 'firefox').resolve()} (a script),"
                      " version 998.2;", line)
        self.assertTrue(line.endswith("dom.w3c_touch_events.enabled=unset, layers.async-pan-zoom.enabled=unset"), line)

    def test_version_and_touch_settings_of_a_packaged_firefox(self):
        # A distribution's package starts Firefox through a script, with
        # Firefox itself in a lib folder beside it.
        self.stand_in("firefox")
        packaged = self.tmp / "lib64" / "firefox"
        packaged.mkdir(parents=True)
        (packaged / "application.ini").write_text("[App]\nVersion=997.3\n")
        profile = Path(self.env["HOME"]) / ".mozilla" / "kettle-video-dev-profile"
        profile.mkdir(parents=True)
        (profile / "prefs.js").write_text(
            '// Mozilla User Preferences\nuser_pref("app.invented", "private words");\n'
            'user_pref("dom.w3c_touch_events.enabled", 0);\nuser_pref("layers.async-pan-zoom.enabled", false);\n')
        _, logs = self.launch(f"{self.bin}:{os.environ['PATH']}")
        line = self.started_line(logs)
        self.assertIn(" (a script), version 997.3;", line)
        self.assertTrue(line.endswith("dom.w3c_touch_events.enabled=0, layers.async-pan-zoom.enabled=false"), line)
        self.assertNotIn("private words", logs)

    def test_flatpak_firefox_gets_the_switch(self):
        # The Flatpak is used only when there is no system Firefox, so the
        # folders holding a real one are left out of PATH.
        folders = [d for d in os.environ["PATH"].split(os.pathsep)
                   if d and not os.access(os.path.join(d, "firefox"), os.X_OK)]
        self.stand_in("flatpak")
        note, logs = self.launch(os.pathsep.join([str(self.bin), *folders]))
        self.assertIn("found flatpak firefox", logs)
        args = note["args"]
        self.assertEqual(args[0], "run")
        self.assertIn(f"--env={SWITCH}=1", args[:args.index("org.mozilla.firefox")],
                      "the switch is a Flatpak option, before the app's id")
        line = self.started_line(logs)
        self.assertIn("starting firefox: flatpak, flatpak org.mozilla.firefox, version 999.1,"
                      " aarch64;", line)


if __name__ == "__main__":
    unittest.main()
