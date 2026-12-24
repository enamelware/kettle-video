# Folder navigation: the folder browser

The issue that links here says what is built. Where the issue and these boards disagree, the issue wins: it lists each difference. The boards show the movies browser; the TV shows browser uses the same layout with its own title. The top bar and its tabs are drawn as shapes, not linked to Enamel's library; the rows, buttons, toggle, glyphs and hint bar are linked to it. Other boards on the same Penpot page (Empty folder, One drive, Counting, Already used) belong to the second part of this work and are not saved here.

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
