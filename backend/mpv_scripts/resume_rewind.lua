-- SPDX-License-Identifier: GPL-3.0-or-later
-- Copyright (C) 2026 Mario Carabotta

-- Kettle: when mpv resumes a file from its saved position, start a few
-- seconds earlier so the viewer can pick up the thread. Passed to mpv with
-- --script by backend/mpv.py when resume is on (docs/decisions.md, "Resume").
-- The same goes for the first play after the device wakes from sleep: the
-- sleep pause (backend/sleep_pause.py) sends WAKE_MESSAGE once the film is
-- paused at its spot, and that play starts REWIND_SECONDS earlier too.

-- The one place the rewind is set: a resume and a wake both use it.
local REWIND_SECONDS = 5
local WAKE_MESSAGE = "kettle-wake-rewind"

-- A start position given on the command line (or in mpv.conf) is the user's
-- choice, not a resume, so it is left alone.
local configured_start = mp.get_property("options/start")

local function rewound(seconds)
    return math.max(seconds - REWIND_SECONDS, 0)
end

-- mpv has already applied the saved position as this file's start when
-- on_load runs, so moving it here avoids a visible jump.
mp.add_hook("on_load", 50, function()
    local start = mp.get_property("file-local-options/start")
    if start == configured_start then
        return
    end
    -- Saved positions are plain seconds; leave anything else (percent,
    -- chapter, relative) untouched.
    local seconds = tonumber(start)
    if not seconds then
        return
    end
    local back = rewound(seconds)
    mp.set_property("file-local-options/start", string.format("%.3f", back))
    mp.msg.info(string.format("resume: %.1f s -> %.1f s", seconds, back))
end)

-- After a wake, only the next play rewinds: a later pause and play is a
-- normal one, and a second wake before playing doesn't add a second rewind.
-- The rewind happens as play starts, so the screen keeps showing the exact
-- spot until then. If the viewer stops instead, mpv saves the spot itself and
-- the resume above applies next time, once.
local after_wake = false

mp.register_script_message(WAKE_MESSAGE, function()
    after_wake = true
    mp.msg.info(string.format("after sleep: the next play starts %d s earlier", REWIND_SECONDS))
end)

mp.observe_property("pause", "bool", function(_, paused)
    if paused ~= false or not after_wake then
        return
    end
    after_wake = false
    local position = mp.get_property_number("time-pos")
    if not position then
        return
    end
    local back = rewound(position)
    mp.commandv("seek", string.format("%.3f", back), "absolute+exact")
    mp.msg.info(string.format("after sleep: %.1f s -> %.1f s", position, back))
end)
