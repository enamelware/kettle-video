# Folder navigation: the folder browser

The issues that link here say what is built. Where an issue and these boards disagree, the issue wins: it lists each difference. The first four boards (Drive top, Inside a folder, Videos only, All folders) are the first part of this work, browsing and choosing; the last four (Already used, Counting, One drive, Empty folder) are the second part, the browser's other states. Most boards show the movies browser; the TV shows browser uses the same layout with its own title. The top bar and its tabs are drawn as shapes, not linked to Enamel's library; the rows, buttons, toggle, glyphs and hint bar are linked to it.

Where a board shows the account's home folder, it is written below as `/home/<user>`.

## Folder navigation update / Folder navigation / Drive top

![The folder browser at the SD card's top level: the title and the drive tabs at the top, "SD card" in the accent colour, and folder rows with Open and Use folder on the focused one](drive-top.png)

(CC) Blender Foundation | studio.blender.org

### Components

- **Top bar** with its **title strip** and **Tabs**, each tab with an icon and a second line; **Glyph** L1 and R1 at its ends. Drawn, not linked.
- **Content column**: the breadcrumbs, the meta line and the rows.
- **List row**: each folder, with the name as the title and the counts as the meta; › at the right end of unfocused rows.
- **List row's buttons at its end**, two **Button** (Default): "Open" (focused) and "Use folder".
- **Hint bar**: Y, B and A.

### Layout

From top to bottom:

1. **The top bar**, full width: the title at the top left; under it the tab row, the tabs centred, L1 at the left end and R1 at the right.
2. **The breadcrumbs**, in the content column: at a drive's top level, only the drive name, large, in the accent colour.
3. **The meta line** under them.
4. **The folder rows**, one under another. The list scrolls.
5. **The hint bar**, full width at the bottom, hints on the right.

**Selected tab:** SD card. **Focus:** the first row, "Movies", on its "Open" button; "Use folder" sits to its right.

### Text, exactly as written

- Title: "Choose the folder with your movies"
- Tab: "Internal storage" (drawn in capitals, with two drive icons), second line "/home/<user> · 6 videos"
- Tab: "SD card" (drawn in capitals, selected), second line "SD512 · 24 videos"
- Glyphs: "L1", "R1"
- Breadcrumbs: "SD card"
- Meta line: "5 folders · 9 videos"
- Row: "Movies", meta "9 videos in 4 folders · Elephants Dream, Sintel", buttons "Open" and "Use folder"
- Row: "Music", meta "No videos", ›
- Row: "Emulation", meta "No videos", ›
- Row: "Downloads", meta "No videos", ›
- Hint bar (drawn in capitals): Y "Use "SD card" folder", B "Back", A "Open"

### States

A drive's top level, with folders without videos listed. The first folder has folders inside, so it has both buttons.

### Not in the design system

Nothing. The breadcrumbs and the meta line are text set with Enamel's tokens (the heading size, the soft and accent text colours), as the issue says.

## Folder navigation update / Folder navigation / Inside a folder

![The folder browser inside SD card › Movies: four folder rows, Sintel focused with Open and Use folder, and the hint "Up a folder"](inside-a-folder.png)

(CC) Blender Foundation | studio.blender.org

### Components

As on Drive top: Top bar with title strip and Tabs, Glyph, content column, List row, the row's buttons with two Button (Default), Hint bar.

### Layout

As on Drive top. The breadcrumbs show the parent folder in the soft text colour, then ›, then the current folder in the accent colour. Rows of folders with no folders inside have no ›.

**Selected tab:** SD card. **Focus:** the second row, "Sintel", on its "Open" button.

### Text, exactly as written

- Title: "Choose the folder with your movies"
- Tab: "Internal storage", second line "/home · 6 videos"
- Tab: "SD card" (selected), second line "SD512 · 24 videos"
- Glyphs: "L1", "R1"
- Breadcrumbs: "SD card", "›", "Movies"
- Meta line: "4 folders · 9 videos"
- Row: "Elephants Dream", meta "1 video · 10:53"
- Row: "Sintel", meta "2 videos in 2 folders", buttons "Open" and "Use folder"
- Row: "Tears of Steel", meta "1 video · 12:14"
- Row: "Shorts", meta "5 videos in 3 folders · Caminandes, Spring", ›
- Hint bar (drawn in capitals): Y "Use "Movies" folder", B "Up a folder", A "Open"

### States

Inside a folder, one level down, with B going up a folder.

### Not in the design system

Nothing.

## Folder navigation update / Folder navigation / Videos only

![Internal storage's top level with only folders that hold videos: Downloads focused with only Use folder, Videos with ›, and the Show all folders row with its toggle off](videos-only.png)

(CC) Blender Foundation | studio.blender.org

### Components

As on Drive top, plus **Toggle** (off) on the last row. The focused row has one **Button** (Default), "Use folder".

### Layout

As on Drive top. The last row is "Show all folders", with the toggle at its right end.

**Selected tab:** Internal storage. **Focus:** the first row, "Downloads", on its only button, "Use folder" (it has no folders inside).

### Text, exactly as written

- Title: "Choose the folder with your movies"
- Tab: "Internal storage" (selected), second line "/home/<user> · 6 videos"
- Tab: "SD card", second line "SD512 · 24 videos"
- Glyphs: "L1", "R1"
- Breadcrumbs: "Internal storage"
- Meta line: "2 folders with videos · 6 videos"
- Row: "Downloads", meta "2 videos", button "Use folder"
- Row: "Videos", meta "4 videos in 2 folders", ›
- Row: "Show all folders", meta "12 folders without videos are hidden", toggle off
- Hint bar (drawn in capitals): Y "Use "Internal storage" folder", B "Back", A "Use folder"

### States

The default: only folders with videos, the toggle off, and a focused folder with no folders inside.

### Not in the design system

Nothing.

## Folder navigation update / Folder navigation / All folders

![Internal storage's top level with every folder shown: Pictures and Templates muted with "No videos", Videos, and the focused Show all folders row with its toggle on](all-folders.png)

(CC) Blender Foundation | studio.blender.org

### Components

As on Videos only, with the **Toggle** on and focused. No row buttons show, since the focused row is the toggle's.

### Layout

As on Videos only. Folders without videos have their names in the muted text colour.

**Selected tab:** Internal storage. **Focus:** the last row, "Show all folders"; the toggle has the focus ring.

### Text, exactly as written

- Title: "Choose the folder with your movies"
- Tab: "Internal storage" (selected), second line "/home/<user> · 6 videos"
- Tab: "SD card", second line "SD512 · 24 videos"
- Glyphs: "L1", "R1"
- Breadcrumbs: "Internal storage"
- Meta line: "14 folders · 6 videos"
- Row: "Pictures" (muted), meta "No videos"
- Row: "Templates" (muted), meta "No videos"
- Row: "Videos", meta "4 videos in 2 folders", ›
- Row: "Show all folders", meta "Showing folders without videos", toggle on
- Hint bar (drawn in capitals): Y "Use "Internal storage" folder", B "Back", A "Select"

### States

The toggle on: every folder shows, scrolled to the end of the list.

### Not in the design system

Nothing.

## Folder navigation update / Folder navigation / Already used

![The TV shows browser at the SD card's top level: the Movies folder with the "Used for movies" badge and, on its focused row, the error mark and "Folders can only be used once"; only the B hint shows](already-used.png)

(CC) Blender Foundation | studio.blender.org

### Components

- **Top bar** with its **title strip** and **Tabs**, **Glyph** L1 and R1 (drawn, not linked), as on Drive top.
- **Content column**, **List row**, **Hint bar**.
- **Badge**: "Used for movies", in the focused row's title line.
- **Message in a row**, at the row's end: the error mark and its text, in place of the buttons.

### Layout

As on Drive top. The focused row has no buttons: the message sits at its right end, in the middle of the row's height. The hint bar has only B.

**Selected tab:** SD card. **Focus:** the first row, "Movies", the folder already used for movies.

### Text, exactly as written

- Title: "Choose the folder with your TV shows"
- Tab: "Internal storage", second line "/home/<user> · 6 videos"
- Tab: "SD card" (selected), second line "SD512 · 24 videos"
- Glyphs: "L1", "R1"
- Breadcrumbs: "SD card"
- Meta line: "2 folders · 24 videos"
- Row: "Movies", badge "Used for movies" (drawn in capitals), meta "9 videos in 4 folders", message "Folders can only be used once"
- Row: "Shows", meta "15 videos in 6 folders", ›
- Hint bar (drawn in capitals): B "Back"

### States

A focused folder that can't be chosen, at a drive's top level that holds it: no buttons, no A hint and no Y hint.

### Not in the design system

Nothing.

## Folder navigation update / Folder navigation / Counting

![The SD card's top level while counting: the meta line reads "Counting videos…", Movies has its count, and Shows, Downloads and Music videos read "Counting…"; Shows is focused with Open and Use folder](counting.png)

(CC) Blender Foundation | studio.blender.org

### Components

As on Drive top: Top bar with title strip and Tabs, Glyph, content column, List row, the row's buttons with two Button (Default), Hint bar.

### Layout

As on Drive top. Rows still being counted have "Counting…" as their meta and no ›.

**Selected tab:** SD card. **Focus:** the second row, "Shows", on its "Open" button.

### Text, exactly as written

- Title: "Choose the folder with your movies"
- Tab: "Internal storage", second line "/home/<user> · 6 videos"
- Tab: "SD card" (selected), second line "SD512 · 24 videos"
- Glyphs: "L1", "R1"
- Breadcrumbs: "SD card"
- Meta line: "Counting videos…"
- Row: "Movies", meta "9 videos in 4 folders", ›
- Row: "Shows", meta "Counting…", buttons "Open" and "Use folder"
- Row: "Downloads", meta "Counting…"
- Row: "Music videos", meta "Counting…"
- Hint bar (drawn in capitals): Y "Use "SD card" folder", B "Back", A "Open"

### States

Counting in progress: one row counted, three still counting, and the buttons usable meanwhile.

### Not in the design system

Nothing.

## Folder navigation update / Folder navigation / One drive

![The browser with only internal storage: the title alone at the top, no tabs, breadcrumbs "Internal storage › Videos", and two folder rows](one-drive.png)

(CC) Blender Foundation | studio.blender.org

### Components

- **Top bar** with its **title strip** only: no tabs, no L1 or R1 (drawn, not linked).
- **Content column**, **List row**, the row's buttons with one **Button** (Default), **Hint bar**.

### Layout

The title strip alone at the top, full width; then, in the content column, the breadcrumbs starting with the drive's name, the meta line and the rows; the hint bar at the bottom.

**Focus:** the first row, "Big Buck Bunny", on its only button, "Use folder" (it has no folders inside).

### Text, exactly as written

- Title: "Choose the folder with your movies"
- Breadcrumbs: "Internal storage", "›", "Videos"
- Meta line: "2 folders · 4 videos"
- Row: "Big Buck Bunny", meta "1 video · 9:56", button "Use folder"
- Row: "Cosmos Laundromat", meta "3 videos in 3 folders", ›
- Hint bar (drawn in capitals): Y "Use "Videos" folder", B "Up a folder", A "Use folder"

### States

Only one drive, inside a folder.

### Not in the design system

Nothing.

## Folder navigation update / Folder navigation / Empty folder

![A folder with no videos, "… › Shorts › Spring": the meta line "No videos here" and a muted line saying there are no videos in this folder or the folders inside it](empty-folder.png)

(CC) Blender Foundation | studio.blender.org

### Components

- **Top bar** with its **title strip** and **Tabs**, **Glyph** L1 and R1 (drawn, not linked).
- **Content column** and **Hint bar**. No rows.

### Layout

As on Drive top, with no rows: under the meta line, one line of muted text. The breadcrumbs are shortened to "…" and the last two folders. Nothing in the list has the focus.

**Selected tab:** SD card.

### Text, exactly as written

- Title: "Choose the folder with your movies"
- Tab: "Internal storage", second line "/home/<user> · 6 videos"
- Tab: "SD card" (selected), second line "SD512 · 24 videos"
- Glyphs: "L1", "R1"
- Breadcrumbs: "…", "›", "Shorts", "›", "Spring"
- Meta line: "No videos here"
- Muted line: "There are no videos in this folder or the folders inside it."
- Hint bar (drawn in capitals): Y "Use "Spring" folder", B "Up a folder"

### States

An empty folder, deep enough for the breadcrumbs to shorten; Y still chooses it and there is no A hint.

### Not in the design system

Nothing.
