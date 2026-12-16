# Home: a hero above Continue watching

The issue that links here says what is built. Where the issue and this drawing disagree, the issue wins: it records decisions made after the drawing.

## Continue watching update / Home / Several tiles

![Home with a large picture of the focused film behind its title, length and resume line, above the Continue watching shelf](home-several-tiles.png)

(CC) Blender Foundation | studio.blender.org

### Components

Each by its Enamel name:

- **Button** (Default): "Menu", top right.
- **Tile**: the Continue watching shelf, with a thin **Progress** bar along each frame's bottom edge and the accent focus ring on the focused tile.
- **Tabs**: Movies and TV Shows, each with its count.
- **List row**: the Movies list.
- **Hint bar**: in the board's layers, but placed below the part of the board that shows.

The hero itself is not a component: it is the app's own markup, built with Enamel's tokens.

### Layout

From top to bottom:

1. **The hero.** The paused frame fills the right part of the screen, about two thirds of its width, from the top edge down to just above the shelf, cropped to fill. It fades into the page colour towards the left, and at the bottom, so it has no visible edge on those sides. The Menu button sits on top of it.
2. **The hero's text**, on the left, aligned with the page's left edge: the title; the length directly under it; then, after a larger gap, the app icon with the resume line to its right, centred on the icon.
3. **The shelf's heading**, on the same left edge.
4. **The shelf.** Tiles stand on one bottom edge. The focused tile is larger than the others, has the focus ring and no caption; every other tile has its name underneath. The shelf scrolls sideways: the end of an earlier tile shows at the left edge of the screen.
5. **The tabs**, centred, then **the list**, which runs on below the screen.

**Focus:** the large tile, the one the hero describes.

### Text styles and colours

| Element | As drawn | Token |
|---|---|---|
| Title | a little larger than the title token, soft grey | `--en-text-title`, `--en-text-soft` |
| Length | body size, white | `--en-text-body`, `--en-text-strong` |
| Resume line | body size, white | `--en-text-body`, `--en-text-strong` |
| App icon | four times the small gap, square | `--en-space-gap`, times four |
| Shelf heading | body size, bold | `--en-text-body`, `--en-text` |
| Page and fade | the page colour | `--en-surface-page` |

### Text, exactly as written

- Menu
- Big Buck Bunny · Part 1
- 5:48 min
- Resume at 1:49 · 4 min left
- Continue watching
- Paused frame (a stand-in for a picture on the tiles that have none drawn; not text in the app)
- Sintel
- Caminandes · S1 E2
- Elephants Dream
- Movies 6
- TV Shows (beta) 1
- Big Buck Bunny 2008 2 parts

### States

One state: several items to continue, the focus on a tile that has a picture.

### Not in the design system

Nothing. The hero is put together from existing tokens.
