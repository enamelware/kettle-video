# Onboarding: the folder step

The issue that links here says what is built. These boards are a quick sketch: some parts are plain drawings, some are copies not linked to Enamel's library, and the heading uses the wrong component. Take only the layout, wording and spacing from them. Where the issue and the drawings disagree, the issue wins: it records decisions made after them. Both boards show step 2 (TV shows); step 1 (movies) uses the same layout with its own wording.

## Onboarding update / Step 2 / Folder list

![Step 2 of onboarding: the TV shows question on a darker band, then folders grouped under Internal storage and SD card, with "Use this folder" on the focused row](step-2-folder-list.png)

(CC) Blender Foundation | studio.blender.org

### Components

Each by the Enamel name it is built with (the issue's mapping), and how the board draws it:

- **Step label**: "Step 2 of 3". Linked to Enamel's Step label.
- **The heading**: one line of heading text, the kind of folder in the accent colour, same size and weight. The board draws the kind as a Tab-like pill; that is not used.
- **The intro**: plain text.
- **Section header**, with its icon and its detail: "Internal storage" (the drive) and "SD card" (the card). The board uses copies of the old outlined Group band, which Enamel has removed.
- **List row**: each folder, with the path as the title and the count and example titles as the meta line. Linked to Enamel's List row.
- **Badge**: "Used for movies", in the title line of the movies folder.
- **List row's buttons at its end**, with one **Button** (Default): "Use this folder", on the focused row only.
- **List row**, one line: "Browse somewhere else" and "I don't have TV shows".
- **Hint bar**: A, B and Y.
- **Section band** and **content column** (Enamel's layout parts): the darker top part and the centred column.

### Layout

From top to bottom:

1. **The darker band**, across the full width: the step label, the heading and the intro, in the centred column.
2. **The folder list**, on the page colour, in the same centred column: the Internal storage header with its detail at the right, its folder rows; then the SD card header and its row; then, after a gap, "Browse somewhere else" and "I don't have TV shows" (the last is below what the board shows). The list scrolls.
3. **The hint bar**, across the full width at the bottom.

The column is about two thirds of the screen's width and centred; text in the band and in the list starts on the same left edge.

**Focus:** the first folder row, "Internal storage › Videos › TV Shows", with "Use this folder" at its right end, in the middle of its height.

### Text, exactly as written

- Step label: "Step 2 of 3"
- Heading: "Which folder has your", then "TV Shows" (the highlighted kind), then "?" (drawn with a space before it)
- Intro: "It can be in a different place from your movies. Inside it, each show should have its own folder."
- Header: "Internal storage", detail "2 suggested folders"
- Row: "Internal storage › Videos › TV Shows", meta "1 video in 1 folder · Caminandes", button "Use this folder"
- Row: "Internal storage › Videos › Movies", badge "Used for movies" (drawn in capitals), meta "7 videos in 5 folders · Big Buck Bunny, Sintel"
- Header: "SD card", detail "1 suggested folder"
- Row: "SD card › Open movies", meta "2 videos in 2 folders · Elephants Dream, Tears of Steel"
- Row: "Browse somewhere else"
- Row: "I don't have TV shows" (in the board's layers, below what shows)
- Hint bar: A "This is my tv shows folder", B "Back", Y "Look again" (cut to "Look" on the board)

### States

The normal state: the focused folder can be chosen, so it shows its button.

### Not in the design system

Nothing: every part is in Enamel 0.26.0.

## Onboarding update / Step 2 / Folder list, used for movies

![The same step with the movies folder focused: its "Used for movies" badge and, at the row's right end, the error mark and "Folders can only be used once", with no button](step-2-folder-list-used-for-movies.png)

(CC) Blender Foundation | studio.blender.org

### Components

As the board above, except:

- **List row's message at its end**: Enamel's error mark and "Folders can only be used once", at the focused row's right end, in place of the button.
- **Badge** in its focused-row variant, on the focused movies folder.
- No **Button**: a folder that can't be chosen has no button.

### Layout

As the board above. **Focus:** the second folder row, "Internal storage › Videos › Movies", already used for movies.

### Text, exactly as written

As the board above, without "Use this folder", and with the message "Folders can only be used once".

### States

The error state: the focused folder is already used for movies, so it can't be chosen.

### Not in the design system

Nothing: every part is in Enamel 0.26.0.
