# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Mario Carabotta

"""The touch report in the launch log (the second Nova touch look).

The page sends what each of the first few presses arrived as; the backend
checks it, writes one line in its own words, and in Gaming Mode adds
gamescope's touch mode, which it only reads. Nothing the page made up reaches
the log. What the page sends is checked in a real Firefox by
tests/drag_scroll_check.py.

Run: scripts/test.sh unit tests.test_touch_report
"""

import contextlib
import http.client
import io
import json
import os
import tempfile
import threading
import unittest
from http.server import ThreadingHTTPServer
from pathlib import Path
from unittest import mock

from backend import touch_report
from backend.server import make_handler

UI_DIR = Path(__file__).resolve().parent.parent / "ui"

# A finger drag that arrived as a mouse and that the app scrolled for.
REPORT = {"pointer": "mouse", "moves_before": 1, "moves": 23, "across": 4, "down": -212, "ms": 480,
          "touch_starts": 0, "touch_moves": 0, "end": "up", "tap": False, "scrolls": 12, "app_drag": True,
          "arrow": False, "touch_points": 0, "touch_events": False}

# Answers as gamescope's X server would, noting how it was asked.
XPROP = """#!/bin/sh
echo "$*|${LD_PRELOAD-none}|${LD_LIBRARY_PATH-none}" > "$XPROP_NOTE"
printf '%s\\n' "$XPROP_ANSWER"
exit "${XPROP_STATUS-0}"
"""


class Line(unittest.TestCase):
    def test_a_drag_that_arrived_as_a_mouse(self):
        self.assertEqual(
            touch_report.line(REPORT),
            "touch report: press, arrived as a mouse; moved 4 across and -212 down in 480 ms, in 23 moves "
            "(1 before the press); released; touch events: 0 start, 0 move; scrolled by the app's own drag; "
            "counted as a tap: no; arrow shown: no; Firefox sees 0 touch points, touch events off")

    def test_a_drag_that_arrived_as_a_touch(self):
        text = touch_report.line({**REPORT, "pointer": "touch", "end": "cancel", "touch_starts": 1, "touch_moves": 9,
                                  "app_drag": False, "touch_points": 10, "touch_events": True})
        for words in ("arrived as a touch", "taken over by Firefox", "1 start, 9 move", "scrolled, not by the app's own drag",
                      "sees 10 touch points, touch events on"):
            self.assertIn(words, text)
        self.assertIn("nothing scrolled", touch_report.line({**REPORT, "scrolls": 0}))
        self.assertIn("movement with no press", touch_report.line({**REPORT, "pointer": "none", "end": "none"}))

    def test_refuses_anything_the_page_does_not_send(self):
        for key, value in REPORT.items():
            for bad in (None, "Invented Film", ["x"], 1.5, 10**9, -10**9):
                with self.subTest(key=key, bad=bad), self.assertRaises(ValueError) as caught:
                    touch_report.line({**REPORT, key: bad})
                self.assertIn(key, str(caught.exception))
                self.assertNotIn("Invented", str(caught.exception))
            with self.subTest(missing=key), self.assertRaises(ValueError):
                touch_report.line({k: v for k, v in REPORT.items() if k != key})
        with self.assertRaises(ValueError):
            touch_report.line(None)


class GamescopeMode(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.note = Path(tmp.name) / "note"
        self.bin = Path(tmp.name) / "bin"
        self.bin.mkdir()
        (self.bin / "xprop").write_text(XPROP)
        (self.bin / "xprop").chmod(0o755)
        self.environ = {"XDG_CURRENT_DESKTOP": "gamescope", "PATH": f"{self.bin}:{os.environ['PATH']}",
                        "XPROP_NOTE": str(self.note), "LD_PRELOAD": "", "LD_LIBRARY_PATH": "/invented"}

    def mode(self, answer, **more):
        environ = {**self.environ, "XPROP_ANSWER": answer, **more}
        with mock.patch.dict(os.environ, {"PATH": environ["PATH"]}):
            return touch_report.gamescope_mode(environ)

    def test_the_mode_is_read_and_named(self):
        self.assertEqual(self.mode("STEAM_TOUCH_CLICK_MODE(CARDINAL) = 4"), "gamescope touch mode: 4 (native touch)")
        self.assertEqual(self.mode("STEAM_TOUCH_CLICK_MODE(CARDINAL) = 1"), "gamescope touch mode: 1 (left click)")
        self.assertIn("9 (not a known one)", self.mode("STEAM_TOUCH_CLICK_MODE(CARDINAL) = 9"))
        # Only ever read (never xprop's -set), without Steam's own libraries.
        self.assertEqual(self.note.read_text().strip(), "-display :0 -root STEAM_TOUCH_CLICK_MODE|none|none")

    def test_no_mode_to_read(self):
        self.assertIn("not set by Steam", self.mode("STEAM_TOUCH_CLICK_MODE:  not found."))
        self.assertIn("couldn't read it", self.mode("", XPROP_STATUS="1"))
        with mock.patch("backend.touch_report.subprocess.run", side_effect=FileNotFoundError):
            self.assertIn("no xprop here", self.mode(""))

    def test_nothing_is_asked_outside_gaming_mode(self):
        self.assertEqual(self.mode("", XDG_CURRENT_DESKTOP="KDE"), "")
        self.assertFalse(self.note.exists())


class Endpoint(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = Path(tmp.name)
        settings = {"movies_path": str(root), "tv_path": str(root), "mpv_command": "mpv", "mpv_args": [],
                    "data_dir": str(root / "data")}
        self.httpd = ThreadingHTTPServer(("127.0.0.1", 0), None)
        self.addCleanup(self.httpd.server_close)
        self.addCleanup(self.httpd.shutdown)
        self.port = self.httpd.server_address[1]
        with contextlib.redirect_stdout(io.StringIO()):
            base = make_handler(UI_DIR, root, settings, {"server": self.httpd}, self.port)

        class Quiet(base):
            def log_message(self, format, *args):
                pass

        self.httpd.RequestHandlerClass = Quiet
        threading.Thread(target=self.httpd.serve_forever, daemon=True).start()

    def post(self, body, desktop="KDE"):
        """(status, answer, what the backend wrote to the launch log)."""
        out = io.StringIO()
        with contextlib.redirect_stdout(out), mock.patch.dict(os.environ, {"XDG_CURRENT_DESKTOP": desktop}), \
                mock.patch.object(touch_report, "gamescope_mode",
                                  lambda environ: "the mode" if environ["XDG_CURRENT_DESKTOP"] == "gamescope" else ""):
            conn = http.client.HTTPConnection("127.0.0.1", self.port, timeout=5)
            conn.request("POST", "/api/touch-report", body=body, headers={"Content-Type": "application/json"})
            resp = conn.getresponse()
            answer = json.loads(resp.read())
            conn.close()
        return resp.status, answer, out.getvalue()

    def test_one_line_for_each_report(self):
        body = json.dumps(REPORT)
        self.assertEqual(self.post(body), (200, {"ok": True, "logged": True}, touch_report.line(REPORT) + "\n"))
        self.assertEqual(self.post(body, "gamescope")[2], touch_report.line(REPORT) + "; the mode\n")

    def test_a_refusal_names_the_field_only(self):
        for body, reason in ((json.dumps({**REPORT, "pointer": "Invented Film"}), "pointer is not a known word"),
                             ("not json", "the report must be an object")):
            with self.subTest(reason=reason):
                status, _, log = self.post(body)
                self.assertEqual((status, log), (400, f"touch report refused: {reason}\n"))

    def test_only_the_first_few_of_a_launch(self):
        logs = [self.post(json.dumps(REPORT)) for _ in range(touch_report.MOST_LINES + 1)]
        self.assertTrue(all(log for _, _, log in logs[:-1]))
        self.assertEqual(logs[-1], (200, {"ok": True, "logged": False}, ""))


if __name__ == "__main__":
    unittest.main()
