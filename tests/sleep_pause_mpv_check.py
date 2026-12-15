# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Mario Carabotta

"""A film stays paused where it was after sleep, with the real mpv (the
sleep pause fix). Not part of the unit tests: it needs mpv (system or
Flatpak) and ffmpeg, and takes about 15 seconds. No window opens (mpv runs
with --vo=null) and no real media is used: a short test clip is made with
ffmpeg in a temporary folder. No browser screen is driven: it covers
playback only.

A terminal can't put the device to sleep, so the system's sleep messages
come from a stand-in for gdbus, and the jump the launch rehearsal saw on
waking (the film back near the start) is made by seeking. Plays the clip
through backend.mpv.play() exactly as the app does, with its control
socket:

  - about to sleep: mpv is paused, and the mpv log says where
  - on waking after the jump: the film is back at that spot, still paused,
    and "Paused" with the times is on screen
  - on waking with no jump: nothing moves
  - A (Space) then plays on from 5 seconds before the spot (resume after
    sleep goes back 5 seconds), and a later normal pause and play doesn't
    rewind
  - a spot under 5 seconds plays from the beginning, and two sleeps before
    playing rewind once
  - quitting still saves mpv's resume position, and the log holds no errors

Run from the repo root:  python3 tests/sleep_pause_mpv_check.py
"""

import re
import shutil
import subprocess
import sys
import tempfile
import threading
import time
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO))

from backend import mpv, sleep_pause  # noqa: E402
from backend.settings import load_settings  # noqa: E402
from tests.mpv_quit_check import HEADLESS, Mpv  # noqa: E402
from tests.playback_controls_mpv_check import errors as mpv_errors  # noqa: E402
from tests.test_sleep_pause import SLEEP, WAKE  # noqa: E402

CLIP_SECONDS = 120
# Kettle's rewind (backend/mpv_scripts/resume_rewind.lua, REWIND_SECONDS).
REWIND = 5

failures = []


def check(ok, what):
    print(("ok    " if ok else "FAIL  ") + what)
    if not ok:
        failures.append(what)


# While the sleep pause keeps a woken film at its spot, it asks mpv one
# thing per connection and closes it. mpv sends events to every connection
# (the rewind message the wake sends is one), so one may arrive just after
# the answer, unread, and mpv then logs the closed connection as a reset.
# Nothing is lost: that connection had finished. Only this line, and only
# from a woken film's watch until play goes on (its rewind line), the next
# sleep or the end of the film, is let through; anywhere else it fails.
WAKE_RESET = re.compile(r"^\s*ipc_\d+: Read error \(Connection reset by peer\)$")
WATCH_STARTS = "pause on sleep: woken up; keeping the film at"
WATCH_ENDS = re.compile(r"after sleep: [\d.]+ s -> |pause on sleep: going to sleep|cplayer: Exiting")


def errors(log):
    """mpv's error lines (tests/playback_controls_mpv_check.py), less the
    reset of the sleep pause's own finished connections while it watches a
    woken film."""
    kept, watching = [], False
    for line in log.splitlines():
        if WATCH_STARTS in line:
            watching = True
        elif WATCH_ENDS.search(line):
            watching = False
        elif watching and WAKE_RESET.match(line):
            continue
        kept.append(line)
    return mpv_errors("\n".join(kept))


def make_clip(work):
    clip = work / "clip.mkv"
    subprocess.run(
        ["ffmpeg", "-v", "error", "-y",
         "-f", "lavfi", "-i", f"testsrc=size=160x90:rate=10:duration={CLIP_SECONDS}",
         "-f", "lavfi", "-i", f"sine=frequency=440:duration={CLIP_SECONDS}",
         "-c:v", "libx264", "-preset", "ultrafast", "-g", "10", "-c:a", "aac", str(clip)],
        check=True)
    return clip


def write_cycling_monitor(folder):
    """A stand-in gdbus like tests/test_sleep_pause.py's, for any number of
    sleeps: prints the sleep message when the file 'sleep' appears and the
    wake message when 'wake' appears, removing each file as it goes."""
    tool = folder / "gdbus"
    tool.write_text(
        f"#!{sys.executable}\n"
        "import pathlib, sys, time\n"
        "here = pathlib.Path(__file__).parent\n"
        "print('Monitoring signals on object /org/freedesktop/login1', flush=True)\n"
        "while True:\n"
        f"    for name, line in (('sleep', {SLEEP!r}), ('wake', {WAKE!r})):\n"
        "        while not (here / name).exists():\n"
        "            time.sleep(0.02)\n"
        "        (here / name).unlink()\n"
        "        sys.stdout.write(line)\n"
        "        sys.stdout.flush()\n",
        encoding="utf-8",
    )
    tool.chmod(0o755)
    return tool


def wait_for(test, timeout=5.0):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if test():
            return True
        time.sleep(0.05)
    return False


def run(command, clip, work, name, drive):
    """Play clip as the app does, with a stand-in gdbus in its own folder."""
    folder = work / name
    folder.mkdir()
    monitor = write_cycling_monitor(folder)
    control = folder / "mpv.sock"
    log = folder / "mpv.log"
    extra = [f"--watch-later-dir={work / 'watch_later'}", *HEADLESS]
    done = {}
    original = sleep_pause.MONITOR_TOOL
    sleep_pause.MONITOR_TOOL = str(monitor)
    try:
        thread = threading.Thread(target=lambda: done.update(
            result=mpv.play(command, clip, log, extra, True, False, control_socket=control)))
        thread.start()
        m = Mpv(str(control))
        m.wait_for("time-pos", lambda v: v >= 0.5)
        try:
            drive(m, folder)
        finally:
            try:
                m.send_only("quit")
            except OSError:
                pass  # mpv already closed (B)
            thread.join(timeout=60)
    finally:
        sleep_pause.MONITOR_TOOL = original
    if thread.is_alive():
        raise RuntimeError(f"{name}: mpv did not close")
    return done["result"], log.read_text(errors="replace")


def drive_jump(m, folder):
    m.command("seek", 50, "absolute", "exact")
    time.sleep(1)
    (folder / "sleep").touch()
    check(wait_for(lambda: m.get("pause") is True), "about to sleep: mpv is paused")
    spot = m.get("time-pos")
    # What the launch rehearsal saw on waking: the film back near the start.
    m.command("seek", 0, "absolute", "exact")
    time.sleep(0.3)
    (folder / "wake").touch()
    check(wait_for(lambda: abs((m.get("time-pos") or 0) - spot) < 0.5),
          f"on waking: the film is back at its spot ({m.get('time-pos')} s, spot {spot:.1f} s)")
    check(m.get("pause") is True, "on waking: still paused")
    m.command("keypress", "SPACE")
    time.sleep(1.5)
    position = m.get("time-pos") or 0
    check(m.get("pause") is False and spot - REWIND + 0.5 < position < spot - REWIND + 3,
          f"A plays on from {REWIND} s before the spot ({position:.1f} s, spot {spot:.1f} s)")
    # A normal pause and play afterwards: no rewind.
    m.command("keypress", "SPACE")
    wait_for(lambda: m.get("pause") is True)
    paused_at = m.get("time-pos") or 0
    time.sleep(0.5)
    m.command("keypress", "SPACE")
    time.sleep(1)
    position = m.get("time-pos") or 0
    check(m.get("pause") is False and paused_at + 0.5 < position < paused_at + 2,
          f"a normal pause and play later: no rewind ({position:.1f} s, paused at {paused_at:.1f} s)")
    drive_jump.spot = spot  # run() then quits, as B does


def sleep_and_wake(m, folder):
    (folder / "sleep").touch()
    check(wait_for(lambda: m.get("pause") is True), "about to sleep: mpv is paused")
    wait_for(lambda: not (folder / "sleep").exists())
    (folder / "wake").touch()
    wait_for(lambda: not (folder / "wake").exists())
    # The wake's watch is over: the film kept, the rewind told, and the next
    # sleep message is read at once.
    time.sleep(sleep_pause.WAKE_GUARD_SECONDS + 0.5)


def drive_early(m, folder):
    """Asleep within the film's first seconds: play starts from the beginning."""
    m.command("seek", 2, "absolute", "exact")
    time.sleep(0.3)
    sleep_and_wake(m, folder)
    spot = m.get("time-pos") or 0
    m.command("keypress", "SPACE")
    time.sleep(1)
    position = m.get("time-pos") or 0
    check(spot < REWIND and m.get("pause") is False and position < 1.6,
          f"a spot under {REWIND} s plays from the beginning ({position:.1f} s, spot {spot:.1f} s)")


def drive_twice(m, folder):
    """Two sleeps before playing: one rewind, not two."""
    m.command("seek", 40, "absolute", "exact")
    time.sleep(0.3)
    sleep_and_wake(m, folder)
    spot = m.get("time-pos") or 0
    sleep_and_wake(m, folder)
    m.command("keypress", "SPACE")
    time.sleep(1)
    position = m.get("time-pos") or 0
    check(m.get("pause") is False and spot - REWIND < position < spot - REWIND + 2,
          f"two sleeps, then play: rewinds {REWIND} s once ({position:.1f} s, spot {spot:.1f} s)")


def drive_still(m, folder):
    m.command("seek", 30, "absolute", "exact")
    time.sleep(0.5)
    (folder / "sleep").touch()
    wait_for(lambda: m.get("pause") is True)
    spot = m.get("time-pos")
    (folder / "wake").touch()
    time.sleep(1)
    check(abs((m.get("time-pos") or 0) - spot) < 0.2 and m.get("pause") is True,
          f"waking with no jump: nothing moves ({m.get('time-pos')} s, spot {spot:.1f} s)")


def main():
    settings = load_settings(REPO)
    status = mpv.detect(settings["mpv_command"])
    if not status["available"] or not shutil.which("ffmpeg"):
        print("skipped: needs mpv and ffmpeg")
        return 0
    command = status["command"]
    version = subprocess.run([*command, "--version"], capture_output=True, text=True).stdout.splitlines()
    print(f"mpv: {version[0] if version else 'unknown'} ({status['via']})")

    with tempfile.TemporaryDirectory(dir=mpv.SHARED_TMP, prefix="kettle-sleep-") as tmp:
        work = Path(tmp)
        clip = make_clip(work)

        result, log = run(command, clip, work, "jump", drive_jump)
        check(result["ok"], "mpv closed normally")
        check("pause on sleep: going to sleep; film paused at" in log, "the mpv log says where it paused")
        check("pause on sleep: the film had moved to" in log, "the mpv log says the film was put back")
        check(log.count(f"after sleep: the next play starts {REWIND} s earlier") == 1
              and re.search(r"after sleep: [\d.]+ s -> [\d.]+ s", log) is not None,
              "the mpv log says the first play after waking was rewound")
        spot = f"{int(drive_jump.spot) // 60:02d}:{int(drive_jump.spot) % 60:02d}"
        check(f"pause on sleep: shown: Paused | 00:{spot} / 00:02:00" in log,
              "on waking: Paused with the times of the spot is on screen")
        check(len(list((work / "watch_later").glob("*"))) >= 1, "quitting still keeps mpv's resume position")
        check(not errors(log), f"no errors in the mpv log ({errors(log)})")
        if errors(log):
            print(log)

        result, log = run(command, clip, work, "still", drive_still)
        check(result["ok"], "mpv closed normally (no jump)")
        check("had moved" not in log, "no jump: the log says nothing was moved")

        result, log = run(command, clip, work, "early", drive_early)
        check(result["ok"], "mpv closed normally (early spot)")
        check("after sleep:" in log and " -> 0.0 s" in log, "early spot: the log says it went back to the start")

        result, log = run(command, clip, work, "twice", drive_twice)
        check(result["ok"], "mpv closed normally (two sleeps)")
        rewinds = len(re.findall(r"after sleep: [\d.]+ s -> ", log))
        check(rewinds == 1, f"two sleeps: the log shows one rewind ({rewinds})")
        check(not errors(log), f"no errors in the mpv log ({errors(log)})")

    print("FAILED: " + "; ".join(failures) if failures else "all sleep pause checks passed")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
