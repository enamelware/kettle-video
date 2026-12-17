# Changelog

What changes in each release of Kettle Video, newest first. The release
script (`tools/release.py`) takes a release's notes from its entry here: a
line `## <version>`, matching `VERSION` and the release tag `v<version>`,
and everything under it up to the next `## ` line.

This file starts at 0.1.0-dev (the release script work). Earlier history is in
`docs/decisions.md` and git's log.

## 1.3.0

A new Home: what you're watching takes the top of the screen, and the lists get all of it.

- The Continue watching item you're on is shown large at the top of Home, with the frame where you stopped, its title, its length and where it resumes. Films you stopped before this version look a little soft there until you next stop them.
- The Continue watching row holds up to 8 films and shows instead of 6, and moves along under the tile you're on.
- Press Down and the Movies and TV Shows tabs move to the top of the screen and stay there while the list scrolls, so the list gets the whole screen. Press Up to come back to the same tile.
- L1 and R1 switch between Movies and TV Shows, from the tabs or from anywhere in a list. If you bound the buttons by hand without them, add L1 = J and R1 = L to your controller layout.
- On the Retroid Pocket Nova, dragging a finger now scrolls, as it already did on the Steam Deck.
- Opening Kettle Video from its Steam shortcut in Desktop Mode now works on Armada.
- Kettle Video now uses Enamel 0.20.0, the design system it is built with.

## 1.2.0

Easier to use with a finger, and a finished look in Steam's library.

- Tap a TV show to open its episodes, and tap an episode to play it, as a tap on a film already plays it.
- Drag a finger to scroll the lists, the Continue watching row, Settings and the licence texts; a drag never opens or plays anything. A long press or a drag no longer selects text, no scrollbars show, and the mouse pointer stays hidden until you move a real mouse or trackpad.
- Kettle Video has its own Steam library artwork: a cover, a wide banner, a background, a logo and an icon, installed with the app. The README shows how to set them on your Kettle Video shortcut in Steam, and the app menu uses the new icon.
- Controller set-up is quicker: the README starts with the community "Kettle Video" controller layouts in Steam. Binding each button by hand still works.
- Kettle Video now uses Enamel 0.15.0, the design system it is built with.

## 1.1.0

An easier way to install, and a gentler resume after sleep.

- Install with one file: download `install-kettle-video.desktop` from the release page and double-click it in Desktop Mode. It asks first, then downloads the latest release from GitHub, checks it and installs it. The three-file way still works, under "Other ways to install" in the README.
- After the device wakes from sleep during a film, pressing play starts 5 seconds before where you were, so you don't miss what was on screen.
- For developers: a development copy can try each open pull request from Settings › About › "Try a branch", go back with "Back to main", and undo a switch's data changes with "Restore data from before the last switch".
- For developers: the release script asks before uploading anything, and a new release reaches the app only once it is marked as the latest on GitHub; `docs/RELEASING.md` holds the release checklist.

## 1.0.1

Two fixes found while testing the whole path a new viewer takes.

- The power button during a film: on waking, the film is paused where it was, instead of jumping back near the start.
- Uninstalling with "delete your data" now removes everything Kettle Video keeps, so installing again starts fresh. Kettle Video keeps its own resume positions instead of sharing mpv's; positions you already have carry over the first time you play a film after the update.

## 1.0.0

The first public release.

- Browse the movies and TV shows on your device with the controller, in Gaming Mode, and play them in mpv.
- Films continue where you stopped them, and a Continue watching row shows what you're partway through, with the frame where you stopped.
- The first launch checks for mpv, asks for your Movies and TV Shows folders, and reads them.
- TV shows are in beta: each show opens one list of its episodes.
- Settings: change either folder, see the version and every third-party credit, and check for updates.
- Install, update and uninstall: `install.sh` installs in your home folder with no password, Check for updates then Update and restart updates from inside the app, and `installer/uninstall.sh` removes it and keeps your data unless you ask.
- Never online by itself: only Check for updates and Update and restart go online, when you choose them.
- A README for people using the app, a user guide, and screenshots.

## 0.1.0-dev

The first version built for installing, still in development.

- Browse local movies and TV shows with a controller, in Steam's Gaming Mode.
- First launch: checks for mpv, asks for the Movies and TV Shows folders, then scans them.
- Titles come from file names only; TV shows are grouped by show, season and episode.
- Films play in mpv and resume where they stopped; a Continue watching row lists what is in progress.
- Settings screen to change either folder.
- Release archive, checksum and release notes built by `tools/release.py` (for developers).
- A release check (`tools/release_check.py`, for developers) that fails if anything personal or private is in the repo or a release.
- Install with one command in Desktop Mode (`install.sh`, no password): app files, settings, data and logs in the home folder's standard places, an app menu entry with its icon, and an offer to install mpv from Flathub.
- Update by running the installer again with a newer archive: the previous version is kept until the new one starts cleanly, and comes back if it doesn't.
- Uninstall with `installer/uninstall.sh`: removes the app files, its menu entry and the app window's Firefox profile, and keeps your library, settings and logs unless you ask and confirm.
- Kettle Video never goes online by itself. Settings › About › Check for updates asks GitHub only when you choose it.
- Update and restart from Settings: downloads the newer version, installs it with the installer's own checks and rollback, and restarts in place without leaving Gaming Mode. A development copy gets Pull the latest version instead.
- A Privacy section in the README says exactly what goes online and when, and a bug report form on GitHub asks for what's needed to look into a problem.
- The repo is written for strangers: no old issue numbers or private links, a public-text check in the release check (for developers), and a "How this repo is built" page.
- A development copy (`install-shortcut.sh`) has its own app menu entry, "Kettle Video (dev)", so it and an installed copy never take over each other's.
