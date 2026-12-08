# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Mario Carabotta

"""The settings the app's Firefox starts with (the Desktop Mode shortcut fix).

When Steam starts a program, it adds its own settings for games to the
environment: its overlay library (LD_PRELOAD), its runtime's library and
graphics-driver folders (LD_LIBRARY_PATH, LIBGL_DRIVERS_PATH,
VK_ICD_FILENAMES and others), its sound and bus addresses. In Gaming Mode,
and on an x86 device, Firefox copes with them. In Desktop Mode on an ARM
device (the Retroid Pocket Nova on Armada) they point at Steam's x86 copies,
and the app's Firefox closed a few seconds after starting, without showing
the app. Launched from the desktop app menu, it worked.

So, only when Steam starts the app outside Gaming Mode, the app's Firefox
gets the desktop session's own settings: those of the desktop shell process
(plasmashell on KDE Plasma), which is what the app menu gives the programs
it starts. If no desktop shell can be read, the settings are kept but for
Steam's overlay library. In Gaming Mode, or when Steam didn't start the app,
nothing changes. Settings named KETTLE_... are always kept as they are.

launch.sh runs `python3 -m backend.firefox_env` just before it starts
Firefox (after the app's own server has started, which keeps Steam's
settings) and evaluates the lines it prints: `unset NAME`, `export
NAME=value` (quoted for the shell), and one `log` line saying which
settings Firefox gets. The log names the settings changed or left out, but
never their values, apart from the display ones.

KETTLE_TEST_PROC: for tests only, a folder read instead of /proc.
"""

import os
import re
import shlex
import sys
from pathlib import Path
from typing import Dict, List, Mapping, NamedTuple, Optional, Tuple

# The desktop shells whose settings the app menu passes on, by process name.
DESKTOP_SHELLS = ("plasmashell", "gnome-shell", "xfce4-session", "lxqt-session",
                  "cinnamon", "mate-session")
# Present in what Steam gives the programs it starts.
STEAM_MARKS = ("SteamGameId", "SteamAppId", "SteamClientLaunch", "SteamEnv")
# The settings that say where Firefox's window goes, written in the log.
DISPLAY_NAMES = ("XDG_SESSION_TYPE", "WAYLAND_DISPLAY", "DISPLAY")
# Kept as they are whatever happens: bash looks after these itself.
SHELL_OWN = ("PWD", "OLDPWD", "SHLVL", "_")
NAME_RE = re.compile(r"[A-Za-z_][A-Za-z0-9_]*\Z")


class Plan(NamedTuple):
    why: str                        # one line for the log
    target: Dict[str, str]          # the settings Firefox should get


def started_by_steam(env: Mapping[str, str]) -> bool:
    return (any(name in env for name in STEAM_MARKS)
            or "gameoverlayrenderer" in env.get("LD_PRELOAD", ""))


def gaming_mode(env: Mapping[str, str]) -> bool:
    return ("GAMESCOPE_WAYLAND_DISPLAY" in env
            or "gamescope" in env.get("XDG_CURRENT_DESKTOP", "").lower())


def read_environ(path: Path) -> Optional[Dict[str, str]]:
    try:
        raw = path.read_bytes()
    except OSError:
        return None
    found = {}
    for item in raw.split(b"\0"):
        name, sep, value = item.partition(b"=")
        if not sep:
            continue
        try:
            found[name.decode()] = value.decode()
        except UnicodeDecodeError:
            continue
    return found


def desktop_session(proc: Path, uid: int) -> Optional[Tuple[str, Dict[str, str]]]:
    """The newest desktop shell of this user with a display, and its settings."""
    best = None
    try:
        entries = list(proc.iterdir())
    except OSError:
        return None
    for entry in entries:
        if not entry.name.isdigit():
            continue
        try:
            if entry.stat().st_uid != uid:
                continue
            name = (entry / "comm").read_text().strip()
        except OSError:
            continue
        if name not in DESKTOP_SHELLS:
            continue
        env = read_environ(entry / "environ")
        if not env or not ("DISPLAY" in env or "WAYLAND_DISPLAY" in env):
            continue
        if best is None or int(entry.name) > best[0]:
            best = (int(entry.name), name, env)
    return None if best is None else (best[1], best[2])


def plan(env: Mapping[str, str], session: Optional[Tuple[str, Dict[str, str]]]) -> Plan:
    if not started_by_steam(env):
        return Plan("as given (not started by Steam)", dict(env))
    if gaming_mode(env):
        return Plan("as given (Gaming Mode)", dict(env))
    if session is not None:
        name, settings = session
        return Plan(f"the desktop session's, from {name} (started by Steam in Desktop Mode)",
                    dict(settings))
    target = {k: v for k, v in env.items() if k != "LD_PRELOAD"}
    return Plan("as given but for Steam's overlay library (started by Steam in Desktop Mode;"
                " no desktop session found)", target)


def changes(env: Mapping[str, str], target: Mapping[str, str]) -> Tuple[List[str], Dict[str, str]]:
    """The names to unset and the settings to export to turn env into target."""
    def ours(name):
        return NAME_RE.match(name) and name not in SHELL_OWN and not name.startswith("KETTLE_")
    drop = sorted(n for n in env if ours(n) and n not in target)
    put = {n: v for n, v in sorted(target.items()) if ours(n) and env.get(n) != v}
    return drop, put


def shell_lines(env: Mapping[str, str], chosen: Plan) -> List[str]:
    drop, put = changes(env, chosen.target)
    lines = [f"unset {n} 2>/dev/null" for n in drop]
    lines += [f"export {n}={shlex.quote(v)}" for n, v in put.items()]
    shown = ", ".join(f"{n}={chosen.target[n]}" for n in DISPLAY_NAMES if n in chosen.target)
    message = f"firefox settings: {chosen.why}; {shown or 'no display setting'}"
    if drop:
        message += "; left out: " + " ".join(drop)
    if put:
        message += "; changed: " + " ".join(put)
    lines.append("log " + shlex.quote(message))
    return lines


def main() -> int:
    env = dict(os.environ)
    proc = Path(env.get("KETTLE_TEST_PROC") or "/proc")
    session = None
    if started_by_steam(env) and not gaming_mode(env):
        session = desktop_session(proc, os.getuid())
    print("\n".join(shell_lines(env, plan(env, session))))
    return 0


if __name__ == "__main__":
    sys.exit(main())
