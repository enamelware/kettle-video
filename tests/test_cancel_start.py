# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Mario Carabotta

"""Cancelling a video while it is starting (the cancelled start
fix: B before mpv's window opens): the mpv the app started stops, with everything that was starting it,
no process is left running, other programs are left alone, and it isn't an
error. Uses stand-ins for a slow mpv; the real one is in
tests/continue_watching_mpv_check.py, the page in tests/cancel_start_check.py.

Run from the repo root:  python3 -m unittest discover -s tests -t . -v
"""

import contextlib
import json
import os
import signal
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock

from backend import mpv
from tests.test_close_while_playing import ServerMixin

# Slow to open: it never makes its control socket, and is started through a
# launcher in a process group of its own, as the lock tool (systemd-inhibit)
# starts Flatpak and mpv. Both note their process numbers. With
# STUBBORN in its arguments the inner one ignores the stop signal, as a
# sandbox that is still starting can.
SLOW_MPV = """#!{python}
import os, pathlib, signal, subprocess, sys, time
here = pathlib.Path(__file__).parent
if "INNER" not in sys.argv:
    inner = subprocess.Popen([sys.executable, __file__, "INNER", *sys.argv[1:]])
    inner.wait()
    sys.exit(inner.returncode)
if os.getpgrp() != os.getpid():
    os.setpgid(0, 0)
if "STUBBORN" in sys.argv:
    signal.signal(signal.SIGTERM, signal.SIG_IGN)
(here / "pids.part").write_text(f"{{os.getppid()}} {{os.getpid()}}")
(here / "pids.part").rename(here / "pids")
time.sleep(60)
"""

# Up, with the film loaded: it answers on its control socket and quits when
# asked. Nothing has shown yet, so it notes a position but no frame.
UP_MPV = """#!{python}
import json, pathlib, socket, sys
path = next(a.split("=", 1)[1] for a in sys.argv if a.startswith("--input-ipc-server="))
out = [a.split("kettle_quit-out_dir=", 1)[1] for a in sys.argv
       if a.startswith("--script-opts-append=kettle_quit-out_dir=")]
srv = socket.socket(socket.AF_UNIX)
srv.bind(path)
srv.listen(5)
srv.settimeout(20)
while True:
    conn, _ = srv.accept()
    with conn:
        request = json.loads(conn.makefile().readline())
        if request["command"] == ["quit"]:
            break
        conn.sendall(json.dumps(
            {{"request_id": request["request_id"], "error": "success", "data": 1800}}).encode() + b"\\n")
print("asked to quit", flush=True)
for folder in out:
    (pathlib.Path(folder) / "record.json").write_text(json.dumps(
        {{"position": 1800, "duration": 7200, "finished": False, "frame_saved": False}}))
"""

# Takes requests on its control socket but never quits when asked. Without
# BUSY the film isn't loaded yet, and it ignores the stop signal too. With
# BUSY it is a playing film too busy to answer, which needs a moment to
# close after the stop signal.
NOT_QUITTING_MPV = """#!{python}
import json, os, pathlib, signal, socket, sys, time
here = pathlib.Path(__file__).parent
busy = "BUSY" in sys.argv
def close(*_):
    if busy:
        time.sleep(0.7)
        print("closed normally", flush=True)
        os._exit(0)
signal.signal(signal.SIGTERM, close)
path = next(a.split("=", 1)[1] for a in sys.argv if a.startswith("--input-ipc-server="))
srv = socket.socket(socket.AF_UNIX)
srv.bind(path)
srv.listen(5)
srv.settimeout(20)
(here / "pids.part").write_text(str(os.getpid()))
(here / "pids.part").rename(here / "pids")
held = []
while True:
    conn, _ = srv.accept()
    held.append(conn)
    request = json.loads(conn.makefile().readline())
    if request["command"] != ["quit"] and not busy:
        conn.sendall(json.dumps(
            {{"request_id": request["request_id"], "error": "property unavailable"}}).encode() + b"\\n")
"""


def running(pid):
    """Whether the process is there and hasn't ended."""
    try:
        return Path(f"/proc/{pid}/stat").read_text().rsplit(")", 1)[1].split()[0] != "Z"
    except OSError:
        return False


class CancelStartTest(ServerMixin, unittest.TestCase):
    def use(self, script):
        Path(self.fake).write_text(script.format(python=sys.executable))

    def play(self, path="Film.mkv"):
        answer = self.request("POST", "/api/play", {"source": "movies", "path": path})
        self.assertTrue(answer.get("started"), answer)

    def cancel(self):
        with contextlib.redirect_stdout(self.out):
            return self.request("POST", "/api/play/cancel", {})

    def slow_pids(self):
        """The launcher's and the slow mpv's process numbers, once both run."""
        file = self.root / "pids"
        self.wait_for(file.exists, "the stand-in mpv never started")
        return [int(pid) for pid in file.read_text().split()]

    def wait_for(self, ready, message, timeout=10):
        deadline = time.monotonic() + timeout
        while not ready():
            if time.monotonic() > deadline:
                self.fail(message)
            time.sleep(0.05)

    def wait_idle(self):
        self.wait_for(lambda: self.request("GET", "/api/status")["state"] == "idle", "still playing")
        return self.request("GET", "/api/status")["last_result"]

    def test_a_slow_start_is_stopped_and_leaves_no_process(self):
        self.use(SLOW_MPV)
        self.start()
        self.play()
        pids = self.slow_pids()
        self.assertEqual([running(pid) for pid in pids], [True, True])
        self.assertEqual(self.cancel(), {"ok": True})
        self.assertEqual(self.wait_idle(), {"ok": True}, "a cancelled start is not an error")
        self.assertEqual([running(pid) for pid in pids], [False, False])
        self.close()

    def test_a_start_that_ignores_the_stop_signal_is_stopped_too(self):
        self.use(SLOW_MPV)
        self.start(["STUBBORN"])
        self.play()
        pids = self.slow_pids()
        self.cancel()
        self.assertEqual(self.wait_idle(), {"ok": True})
        self.assertEqual([running(pid) for pid in pids], [False, False])
        self.close()

    def test_another_copy_of_the_same_program_is_left_alone(self):
        self.use(SLOW_MPV)
        own = subprocess.Popen([self.fake, "INNER"], stdout=subprocess.DEVNULL)
        try:
            self.slow_pids()
            (self.root / "pids").unlink()
            self.start()
            self.play()
            self.slow_pids()
            self.cancel()
            self.wait_idle()
            self.assertTrue(running(own.pid))
        finally:
            own.kill()
            own.wait()
        self.close()

    def test_an_mpv_that_is_already_up_is_asked_to_quit(self):
        self.use(UP_MPV)
        self.start()
        self.play_and_wait_for_socket()
        self.cancel()
        self.assertEqual(self.wait_idle(), {"ok": True})
        self.assertIn("asked to quit", next(self.logs.glob("mpv-*.log")).read_text())
        self.close()

    def test_the_next_video_plays_after_a_cancel(self):
        self.use(SLOW_MPV)
        self.start()
        self.play()
        self.slow_pids()
        self.cancel()
        self.wait_idle()
        self.use("#!{python}\n")
        self.play()
        self.assertTrue(self.wait_idle()["ok"])
        self.close()

    def test_nothing_starting_means_nothing_to_cancel(self):
        self.start()
        self.assertEqual(self.cancel(), {"ok": False})
        self.close()

    def test_closing_the_app_while_a_video_starts_leaves_no_process(self):
        self.use(SLOW_MPV)
        self.start()
        self.play()
        pids = self.slow_pids()
        self.close()
        self.assertEqual([running(pid) for pid in pids], [False, False])

    def test_closing_the_app_stops_a_start_that_takes_the_request_to_quit(self):
        self.use(NOT_QUITTING_MPV)
        self.start()
        self.play()
        pids = self.slow_pids()
        try:
            self.close()
            self.assertEqual([running(pid) for pid in pids], [False])
        finally:
            for pid in filter(running, pids):
                os.kill(pid, signal.SIGKILL)

    def test_closing_the_app_lets_a_film_too_busy_to_answer_close_normally(self):
        self.use(NOT_QUITTING_MPV)
        self.start(["BUSY"])
        self.play()
        self.slow_pids()
        self.close()
        self.assertIn("closed normally", next(self.logs.glob("mpv-*.log")).read_text())

    def test_cancelled_before_the_film_showed_keeps_continue_watching_as_it_was(self):
        from tests.test_parsed_library import MOVIE_FILES
        film = self.movies / MOVIE_FILES[2]
        film.parent.mkdir(parents=True, exist_ok=True)
        film.write_bytes(b"")
        self.use(UP_MPV)
        with contextlib.redirect_stdout(self.out):
            self.start()
            self.request("POST", "/api/library/scan", {})
            self.wait_for(lambda: self.request("GET", "/api/library/scan/status")["state"] == "idle",
                          "scan didn't finish", 60)
            before = set(Path("/tmp").glob("kettle-mpv-*"))
            self.play(MOVIE_FILES[2])
            self.wait_for(lambda: any((f / "mpv.sock").exists()
                                      for f in set(Path("/tmp").glob("kettle-mpv-*")) - before),
                          "mpv's control socket never appeared")
            self.cancel()
            self.wait_idle()
            self.assertEqual(self.request("GET", "/api/continue")["items"], [])
        self.close()


class CancelBeforeStartTest(unittest.TestCase):
    def test_a_cancel_just_before_mpv_would_start_starts_nothing(self):
        start_cancel = mpv.StartCancel()
        self.assertTrue(start_cancel.cancel())
        with tempfile.TemporaryDirectory() as tmp, mock.patch.object(mpv.subprocess, "Popen") as popen:
            result = mpv.play(["mpv"], Path(tmp) / "Film.mkv", Path(tmp) / "mpv.log", start_cancel=start_cancel)
        popen.assert_not_called()
        self.assertTrue(result["ok"])

    def test_after_the_film_has_closed_there_is_nothing_to_cancel(self):
        start_cancel = mpv.StartCancel()
        with tempfile.TemporaryDirectory() as tmp:
            mpv.play(["true"], Path(tmp) / "Film.mkv", Path(tmp) / "mpv.log", start_cancel=start_cancel)
        with mock.patch.object(os, "kill") as kill:
            self.assertFalse(start_cancel.cancel())
        kill.assert_not_called()


if __name__ == "__main__":
    unittest.main()
