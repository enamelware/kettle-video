# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Mario Carabotta

"""The touch report (the second Nova touch look): one line in the launch log
for each of the first few presses, saying what the press arrived as. No HTTP
awareness.

The page sends counts and fixed words (ui/js/touch_report.js); this module
checks them and writes its own words, so nothing the page made up reaches the
log: no titles, folders or paths. In Gaming Mode the line ends with
gamescope's touch mode at that moment, which decides whether a finger reaches
Firefox as a finger. It is only read, never changed.
"""

import re
import subprocess
from typing import Mapping

# Lines for each launch, however often the page loads.
MOST_LINES = 12

POINTERS = {
    "mouse": "press, arrived as a mouse",
    "touch": "press, arrived as a touch",
    "pen": "press, arrived as a pen",
    "none": "movement with no press, as a mouse",
}
ENDS = {"up": "released", "cancel": "taken over by Firefox", "none": "no release seen"}
# Far beyond any real press, so a broken number is refused, not written.
MOST = 10_000_000

# gamescope's names for its touch modes (its src/backend.h, TouchClickModes).
GAMESCOPE_MODES = {0: "hover", 1: "left click", 2: "right click", 3: "middle click",
                   4: "native touch", 5: "off", 6: "trackpad"}
GAMESCOPE_PROPERTY = "STEAM_TOUCH_CLICK_MODE"
# Steam sets it on the first X display of the session, where it runs itself;
# games and this app are often on the second.
STEAM_DISPLAY = ":0"
XPROP_WAIT = 2


def _whole(values: Mapping, key: str, least: int = 0) -> int:
    value = values.get(key)
    if isinstance(value, bool) or not isinstance(value, int):
        raise ValueError(f"{key} must be a whole number")
    if not least <= value <= MOST:
        raise ValueError(f"{key} is out of range")
    return value


def _yes(values: Mapping, key: str) -> bool:
    value = values.get(key)
    if not isinstance(value, bool):
        raise ValueError(f"{key} must be true or false")
    return value


def _word(values: Mapping, key: str, words: Mapping) -> str:
    value = values.get(key)
    if not isinstance(value, str) or value not in words:
        raise ValueError(f"{key} is not a known word")
    return words[value]


def line(values: Mapping) -> str:
    """The line for one report. ValueError, naming the field but never its
    value, if anything in it is missing or not what the page sends."""
    if not isinstance(values, Mapping):
        raise ValueError("the report must be an object")
    scrolls = _whole(values, "scrolls")
    app_drag = _yes(values, "app_drag")
    scrolled = "nothing scrolled"
    if scrolls:
        scrolled = "scrolled by the app's own drag" if app_drag else "scrolled, not by the app's own drag"
    return (
        f"touch report: {_word(values, 'pointer', POINTERS)}; "
        f"moved {_whole(values, 'across', -MOST)} across and {_whole(values, 'down', -MOST)} down "
        f"in {_whole(values, 'ms')} ms, in {_whole(values, 'moves')} moves "
        f"({_whole(values, 'moves_before')} before the press); "
        f"{_word(values, 'end', ENDS)}; "
        f"touch events: {_whole(values, 'touch_starts')} start, {_whole(values, 'touch_moves')} move; "
        f"{scrolled}; counted as a tap: {'yes' if _yes(values, 'tap') else 'no'}; "
        f"arrow shown: {'yes' if _yes(values, 'arrow') else 'no'}; "
        f"Firefox sees {_whole(values, 'touch_points')} touch points, "
        f"touch events {'on' if _yes(values, 'touch_events') else 'off'}"
    )


def gamescope_mode(environ: Mapping) -> str:
    """gamescope's touch mode now, in words, or "" outside Gaming Mode."""
    if "gamescope" not in environ.get("XDG_CURRENT_DESKTOP", "").lower().split(":"):
        return ""
    # Steam's own libraries, set for games, are not for the system's xprop.
    env = {k: v for k, v in environ.items() if k not in ("LD_PRELOAD", "LD_LIBRARY_PATH")}
    try:
        answer = subprocess.run(
            ["xprop", "-display", STEAM_DISPLAY, "-root", GAMESCOPE_PROPERTY], env=env,
            stdin=subprocess.DEVNULL, capture_output=True, text=True, errors="replace", timeout=XPROP_WAIT)
    except FileNotFoundError:
        return "gamescope touch mode: unknown (no xprop here)"
    except (OSError, subprocess.SubprocessError):
        return "gamescope touch mode: unknown (xprop didn't answer)"
    found = re.search(rf"^{GAMESCOPE_PROPERTY}\(CARDINAL\) = (\d{{1,3}})\s*$", answer.stdout, re.MULTILINE)
    if found:
        mode = int(found.group(1))
        return f"gamescope touch mode: {mode} ({GAMESCOPE_MODES.get(mode, 'not a known one')})"
    if answer.returncode == 0:
        return "gamescope touch mode: not set by Steam (gamescope's own default)"
    return "gamescope touch mode: unknown (xprop couldn't read it)"
