# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Mario Carabotta

"""Runs the unit suite for the quick check in a few processes side by side.

Most unit tests wait (on a started program, a stand-in server or a fixed
pause) rather than work, so the suite in one process spends most of its
time idle. Here each test module runs as its own `python3 -m unittest`, up
to WORKERS at once, the biggest files first so the long ones don't come
last. The quick check work brought this in; `scripts/test.sh` runs it, with
KETTLE_QUICK=1 so the timing tests stay in the full check.

The modules in ALONE read something the whole system shares (the list of
sleep locks): another test, or a browser check, playing a film at the same
moment could hold a Kettle lock and make them fail at random. They run one
at a time, with nothing beside them: `scripts/test.sh` runs "together"
beside the browser checks, then "alone" once the checks have finished.

The full check (`scripts/test.sh full`) still runs the whole suite in one
process, one test after another, so a test that only passes in a process
of its own is still caught there.

Prints every failing module's output in full, then one summary line and the
slowest modules. Exits 1 if any module failed, crashed or ran past TIMEOUT.

Run from the repo root:  python3 tests/unit_workers.py [together | alone | all]
"""

import os
import re
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
TESTS = REPO / "tests"

ALONE = ("tests.test_keep_awake", "tests.test_sleep_pause")
# Four at once keeps the suite under two minutes on the reference hardware
# while leaving room for the browser checks that run beside it.
WORKERS = 4
# Far above the slowest module's time: only a module that hangs reaches it.
TIMEOUT = 600
SLOWEST_SHOWN = 8

RAN = re.compile(r"^Ran (\d+) tests? in ", re.M)
SKIPPED = re.compile(r"skipped=(\d+)")


def modules(folder=TESTS, alone=ALONE):
    """Every unit test module (named as `discover` finds them), the biggest
    file first (a rough guide to how long it takes): those to run side by
    side, then those to run alone."""
    found = [p for p in folder.glob("test*.py") if p.is_file()]
    found.sort(key=lambda p: (-p.stat().st_size, p.name))
    names = [f"{folder.name}.{p.stem}" for p in found]
    return [n for n in names if n not in alone], [n for n in alone if n in names]


def run(module, cwd=REPO):
    """Runs one module; returns (module, passed, tests run, skipped, seconds, output)."""
    started = time.monotonic()
    try:
        done = subprocess.run([sys.executable, "-m", "unittest", module], cwd=cwd,
                              stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                              stderr=subprocess.STDOUT, text=True, timeout=TIMEOUT)
        output, code = done.stdout, done.returncode
    except subprocess.TimeoutExpired as stopped:
        output = stopped.stdout or ""
        if isinstance(output, bytes):
            output = output.decode(errors="replace")
        output += f"\nunit_workers: {module} still running after {TIMEOUT} s, stopped\n"
        code = 1
    seconds = time.monotonic() - started
    ran = RAN.search(output)
    # The last line says "OK (skipped=N)" or "FAILED (..., skipped=N)".
    skipped = SKIPPED.search("\n".join(output.strip().splitlines()[-1:]))
    # No "Ran N tests" line means it never got as far as running (an import error).
    passed = code == 0 and ran is not None
    return (module, passed, int(ran.group(1)) if ran else 0,
            int(skipped.group(1)) if skipped else 0, seconds, output)


def main(part="all", folder=TESTS, alone=ALONE):
    """part: "together" (the modules side by side), "alone" (the ALONE ones,
    one at a time) or "all" (both, in that order)."""
    started = time.monotonic()
    together, apart = modules(folder, alone)
    cwd = folder.parent
    results = []
    if part in ("together", "all"):
        with ThreadPoolExecutor(max_workers=WORKERS) as pool:
            results += pool.map(lambda module: run(module, cwd), together)
    if part in ("alone", "all"):
        results += [run(module, cwd) for module in apart]
    total = time.monotonic() - started

    failed = [r for r in results if not r[1]]
    for module, _, _, _, _, output in failed:
        print(f"== {module} FAILED")
        print(output.rstrip())
    tests = sum(r[2] for r in results)
    skipped = sum(r[3] for r in results)
    print(f"Ran {tests} tests in {len(results)} modules in {total:.0f} s, "
          f"{'one' if part == 'alone' else WORKERS} at a time (skipped={skipped})")
    print("Slowest modules: " + ", ".join(
        f"{r[0].removeprefix('tests.')} {r[4]:.0f} s"
        for r in sorted(results, key=lambda r: -r[4])[:SLOWEST_SHOWN]))
    if failed:
        print("FAILED: " + ", ".join(r[0] for r in failed))
        return 1
    print("OK")
    return 0


if __name__ == "__main__":
    PARTS = ("together", "alone", "all")
    if len(sys.argv) > 2 or (len(sys.argv) == 2 and sys.argv[1] not in PARTS):
        print("usage: python3 tests/unit_workers.py [together | alone | all]", file=sys.stderr)
        sys.exit(2)
    sys.exit(main(sys.argv[1] if len(sys.argv) == 2 else "all"))
