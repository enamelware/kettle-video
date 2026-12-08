# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Mario Carabotta

"""A port of its own for each test that runs launch.sh.

launch.sh starts the backend on KETTLE_VIDEO_PORT, or on the app's usual
port when that is unset, and then waits until something answers on it.
The quick check runs unit test modules side by side (tests/unit_workers.py,
the quick check work), so two tests launching on the usual port at once
could see each other's backend: a test whose backend never answers would
find the other one and carry on as if it had started. Giving each launch a
free port of its own keeps them apart. launch.sh takes the same path either
way (the port it prefers, unless that one is in use); only the number
differs. The browser checks that launch the app (tests/launch_cycles.py)
still use the usual port, so that default keeps being run.
"""

import socket


def own_port():
    """A port nothing on this device is listening on right now, as text."""
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        return str(probe.getsockname()[1])
