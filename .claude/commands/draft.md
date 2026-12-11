---
description: Turn an idea or spec into one or more GitHub issues on the Kettle board as Drafted. Does not build anything.
argument-hint: <idea, sentence or spec; several items separated by a line with only ===; or design #N: <page> / <board name>>
---

Draft work items for the owner to review, or add a design to an issue (`design #N: <page> / <board name>`: only the "Designs" section below applies). The text is:

$ARGUMENTS

Follow CLAUDE.md, especially "How we work", "Public writing" and "How to talk to me", and the handbook's `enamelware:operations` skill ("Handing work to Claude Code", "Sizes"). **Do not build anything, create branches or edit project files.** This command only writes issues, and saves design snapshots (see "Designs" below).

1. **Board.** Board changes only through `scripts/board.sh` (it reads the IDs in `.claude/board.json` itself). Run one simple command at a time: no `&&`, `;` or pipes.
   **This repo only.** The Kettle board also holds issues from other repositories (Enamel). Create, link and move only issues that belong to this repository. `scripts/board.sh list` already leaves the others out, and `gh issue` commands without `--repo` stay in this repository; never pass `--repo` or follow a link to act on another repository's issue.

2. **Items.** If the text contains a line with only `===` on it, it holds several items: split the text at those lines, ignore empty items, and handle each item through steps 3 to 5 in the order given. Otherwise the whole text is one item, exactly as before.

3. **Size and split.** Sizes are defined in the handbook's `enamelware:operations` skill ("Sizes"), with Kettle Video's files behind its limits listed in CLAUDE.md ("How we work"); use exactly those definitions, so labels are consistent and /next picks the right path. For each item, decide how many issues the text needs. An item that holds more than one feature or screen becomes several issues, each useful on its own and in a sensible build order; a change across the whole app or the design system that can't usefully be split stays one `size:L` issue. If a chunk depends on another, say so in its body ("Needs #N first").
   - **Series.** When one item is split into several issues, they form a series: create a label `series: <short name>` (a few plain words, for example `series: onboarding`) with `gh label create`, add it to every issue of the item, and link them to each other with one line at the top of each body: `Series: #A, #B, #C (this is 2 of 3).` Create the issues first, then add the lines with `gh issue edit --body-file`. Each is built on top of the one before; when the last one is built, /next reviews the series' combined change once, and its cards wait in Building until that review passes, then go to Ready for testing together, to be tested and merged in order. An item that stays one issue has no series label.
   - **Dependencies between items** in the same paste ("depends on the item above", "needs the colours item first"): link the issues by mentioning each in the other. The dependent issue says "Needs #N first" and the other says "Needed by #M". If an item depends on one that comes later in the paste, or the wording is unclear, create everything first, then add the lines with `gh issue edit --body-file`. If it is unclear which item is meant, say so in the reply instead of guessing.

4. **Write each issue** in plain language for a designer, no code or jargon, with three headings:
   - **What**: what changes for a viewer, and why.
   - **Watch for**: risks, edge cases, and anything that touches a hard stop (the handbook's `enamelware:decisions` skill, "Hard stops", and Kettle Video's own in `.claude/commands/next.md`, "Decide or block": new dependency or licence, files outside the repo, something a git revert can't undo, a product change that doesn't come from the issue or the design system, security or privacy).
   - **Done when**, in two parts:
     - **Checked automatically by Claude Code**: unit tests, scripts and their output, runs against the real library on the SD card (read-only), timings, anything doable from a terminal on this device.
     - **Checked by eye on the devices**: only what needs a person: how the UI looks, controller use, playback, Gaming Mode. Never commands. Write "nothing visible yet" when the change has no visible effect.
   - **Design**: only when the item has a design (see "Designs"): `Design: [<page> / <board name>](https://github.com/enamelware/kettle-video/blob/main/docs/designs/<short-name>/design.md). The design is the spec for layout and wording.`
   Add exactly one size label (`size:S`, `size:M` or `size:L`, by the handbook's definitions; when unsure between two, take the bigger one) and a topic label if one fits (for example `parser`). Create a missing label with `gh label create`.

5. **Create and place** each issue:
   - `gh issue create --title ... --body ... --label ...` and note its URL and number.
   - Add it to the board: `scripts/board.sh add N`
   - Set Status to Drafted: `scripts/board.sh status N Drafted`

6. **Reply.**
   - One item: one line per issue: `#N (size) — what it does, in one plain sentence.`
   - Several items: one line per issue, in the order given: `#N — title (size)`, adding "needs #M" where a dependency was linked.
   - For each series, one more line: `Series "<name>": #A, #B, #C — reviewed together once the last one is built.`
   - For each snapshot: `Design snapshot: docs/designs/<short-name>/ (<page> / <board name>)`, and any Enamel gap, in one line, so the designer can add it to Enamel's gap issue.
   Then stop. The owner reviews on the board, leaves notes as issue comments, and moves the ones to build into Ready for dev.

## Designs

The designer's mockups live in the designer's private Penpot file "Kettle Video - App": one page per feature or flow (Onboarding, Home, Player…), plus the Brand and Steam artwork pages for Kettle's marks; boards are named `Screen / State`. A design reaches an issue only as a **snapshot** saved in this repo under `docs/designs/<short-name>/`, so /next never needs Penpot.

**When.** An item with a line `Design: <page> / <board name>` (in step 4, before writing the issue), or a request `design #N: <page> / <board name>` for an issue already on the board (several boards may be named, separated by commas).

1. **Find the board** with the read-only Penpot tools: in the file "Kettle Video - App", on that page, the board named `<board name> [Ready]`. The item names it without the marker. If the Penpot tools aren't connected or the file isn't open, say so and stop: the designer opens it. If the board exists but its name doesn't end in `[Ready]`, or there is no such board, **stop and ask** the designer (in the reply); create nothing for that item. Never change anything in Penpot.
2. **Privacy first.** The repo is public. Read every text on the board: titles, paths and names must be invented or from the sample library (CLAUDE.md, "Hard rules"). If the board shows anything that may be real (a title from a personal library, a personal path, a name, an account), stop and ask before saving anything.
3. **Save the snapshot** in `docs/designs/<short-name>/` (a few plain words, lowercase with dashes, for example `home-continue-watching`; reuse the folder when a later board belongs to the same design):
   - `<board-name>.png`: the board exported as an image, when the Penpot tools can export one. If they can't, ask the designer to export the board from Penpot as PNG into that folder, and wait for it. Look at the image before committing it: the privacy guard approves pictures in `docs/designs/` but never looks inside them.
   - `design.md`, one section per board, headed `## <page> / <board name>`, with: the image; the **components** used, each by its Enamel name, mapped with Enamel's Penpot guide (`docs/penpot.md` in Enamel's repo, read with `scripts/peek.sh show origin/main:docs/penpot.md`; if it isn't on `main` yet, from the newest branch that has it: `scripts/peek.sh log --all --format="%h %D" -1 -- docs/penpot.md`); the **layout** in words (order, grouping, alignment, what scrolls, which element has the focus; never the board's pixel size, which is no layout target, CLAUDE.md "Hard rules"); **every piece of text exactly as written**; the **states** shown; and **Not in Enamel**: anything the board uses that Enamel doesn't have (or "nothing").
4. **Commit it to `main`** (it is a document, not code, and /next builds from `main`): `git add docs/designs/<short-name>` and a commit `Refs #N: design snapshot, <page> / <board name>` (made once the issue exists). The privacy guard must pass; never bypass it. Then ask the designer before pushing (CLAUDE.md, "Do not push without asking"), and push with `git push origin main` once they say yes. Until it is pushed, say in the reply that the issue shouldn't go to Ready for dev yet.
5. **Link it.**
   - New issue: the **Design** heading in its body (step 4).
   - `design #N`: a comment on the issue, headed **Design**, with the same link line plus a one-line summary of the board, posted with `gh issue comment N --body-file ...`. Don't change the issue's status.
   - Anything under "Not in Enamel": one more comment on the issue, `Enamel gap: <what the design uses that Enamel doesn't have>.`, the `needs enamel` label (`scripts/board.sh label N add "needs enamel"`), and a line in the reply. Nothing is written to Enamel's repo.
