---
description: First merge the pull requests of cards moved to Done (and close old Done cards), resume any interrupted issue, then rework the top More to do issue on the Kettle board, or else build the top Ready for dev one (or a named one, or a bundle of small ones), on its own issue-N branch. Runs the checks its size calls for (reviewer for S and M; test-checker, reviewer and the full check for L) with the quick check, opens a pull request and moves it to Ready for testing, unmerged (a series waits for its series review). "all" or a number works through several issues in a row and stops when nothing is left to build (idle work runs only through /tidy).
argument-hint: "[#N | all | N]"
---

Build or rework issues end to end. Argument: $ARGUMENTS

Follow CLAUDE.md throughout, especially "Hard rules", "How we work" and "How to talk to me", and the handbook plugin's skills (`enamelware:decisions` for deciding and hard stops, `enamelware:operations` for sizes, the board and the commands, `enamelware:development` for testing and git). This file holds the mechanics of /next that CLAUDE.md leaves out.

**Modes**, from the argument:
- *(empty)*: **single mode**, one issue picked from the board.
- `#N`: **single mode**, issue N.
- `all`: **batch mode**, no limit.
- `N` (a plain number without `#`): **batch mode**, at most N issues built or reworked. Blocked and skipped issues do not count towards N; resumed issues do.

Single mode runs step 0, then steps 1 to 13 once (a bundle of small issues counts as one). Batch mode is described after step 13.

**Testing before main** (the handbook's `enamelware:operations` skill, "Testing before main"): a build ends with the issue's pull request open and its card in Ready for testing; nothing is merged. The designer tries the branch on a development install (CLAUDE.md, "How we work"), then moves the card to Done or back to More to do. Moving it to Done is the approval: the merge step at the start of the next /next merges it into `main` and closes the issue.

**Pull requests only through `scripts/board.sh`** (`pr-open`, `merge`, `pr-close`): a direct `gh pr` command that changes anything, or a `gh api` write to a pull request, is refused by `.claude/settings.json`.

**Never stop to ask the owner, in either mode, and never use the interactive question prompt.** Questions go in the issue. Every choice is either decided at its level, or a hard stop that becomes one plain-language question in the issue's comments and the `blocked` label (see "Decide or block" and "Blocked"); the branch is kept. In batch mode the run then goes on with the next issue; single mode builds one issue, so it ends with its report.

## Decide or block

"The design system" means Enamel, vendored in `vendor/enamel/` (CLAUDE.md, "Hard rules"). Every choice takes one of the handbook's three levels (`enamelware:decisions`, "Three levels"): decide, decide and flag, or escalate. The handbook's skill lists the hard stops every Enamelware repo shares, and the list below adds Kettle Video's own. A spec that conflicts with the code, a theming hook that has to change (its docs change in the same commit), or a choice between ways to build it is decided. A spec that can be read two ways is decided only when the readings look the same to the user; when they would look different, it is a scope question for the owner: escalate it (see the hard stops below).

- **Decide:** just decide. Add a `docs/decisions.md` entry only if a future reader would ask "why?". No comment, no label.
- **Decide and flag** (someone may disagree, or a rule had to be read one way): decide, then
  - comment on the issue, written to a file and posted with `gh issue comment N --body-file ...`: `Decided: <what>. Why: <one line>. To change it, reply on this issue.` One comment per decision; on a resume, don't post one that is already there;
  - add the label if it isn't there: `scripts/board.sh label N add decided`, so the owner can review these together on the board;
  - record it in `docs/decisions.md` too if it is a real decision, and list it under "Decided" in the testing comment (step 11).

**Hard stops**, the only reasons to stop:
- a spec that can be read two ways when the readings would look different to the user;
- a new dependency or licence question;
- anything that could change, move or delete the owner's media or other files outside the repo;
- anything a git revert can't undo;
- a product change nobody asked for that doesn't come from the issue or the design system (this includes visible changes beyond the spec that don't come from the issue or the design system);
- security or privacy;
- the issue and CLAUDE.md contradicting each other (for example, an issue that can't be built without styling something Enamel doesn't have: also add `needs enamel`, CLAUDE.md "Hard rules").

For a hard stop: handle it as **Blocked** (one plain-language question in the issue with numbered options and a recommendation, `blocked` label) and move on.

**Design system changes are expected.** When a new design system version changes sizes, spacing, colours or components, the app follows it, and that is in scope. Never hardcode a size the design system provides: read its token or measure the element. Only treat it as a problem if something stops working (can't be reached, read or used), not because it looks different, and even then fix it in the app if you can.

**Enamel is pinned.** The app is only ever checked against the Enamel release it has adopted, pinned in `ENAMEL_PIN`. Never upgrade Enamel, or change `ENAMEL_PIN` or `vendor/enamel/`, inside another issue: that happens only in a "Bring in Enamel <version>" issue. If an issue can't be built well without something from a newer Enamel, say so in a comment, link it to that upgrade issue ("Needs #M first", creating the upgrade issue as in "Batch mode" if it doesn't exist yet) and handle it as **Blocked**.

**Time limit.** If one problem takes more than about 30 minutes without progress, write what you found in the issue and handle it as **Blocked**.

## Size and path

Sizes are defined in the handbook's `enamelware:operations` skill ("Sizes"): what each size is, when it becomes the next one, its checks, fix rounds, merging, bundles, series and idle work. This file follows that table and only adds how /next carries it out; Kettle Video's own files behind the limits are listed in CLAUDE.md ("How we work"). /draft labels every issue with one, taking the bigger one when unsure. Read the issue's size label at step 3; an issue with no size label gets one there by those definitions (one line on the issue, as for an upgrade). The size decides the path:

| Size | Builder | Checks (step 8) | Test runs |
|---|---|---|---|
| S, M | builds it and writes the tests it needs | `reviewer` only (it also checks the tests) | quick |
| L | builds it and writes the tests it needs | `test-checker`, then `reviewer` | quick, and `scripts/test.sh full` once, run by the builder in step 9 just before the pull request opens (never by test-checker); the merge step runs it again only if `main` moved since |

Every size keeps its own branch, a pull request only when the checks pass, the progress comment, the testing comment and the board moves. Each agent answers PASS, or FAIL with a numbered list; `.claude/hooks/agent_guard.py` enforces the checking agents' limits (and those of test-writer and refactor-scout, see `docs/decisions.md`).

**Upgrades, automatic.** While building (steps 5 to 7, and again before step 8), compare the change with the size, by the handbook's limits (`enamelware:operations`, "Sizes"), with Kettle Video's files behind them listed in CLAUDE.md ("How we work"). An M becomes L if it grows past one feature or screen. Then: `scripts/board.sh label N remove size:S` and `scripts/board.sh label N add size:M` (or M to L), one comment on the issue `Size: S → M. Why: <one line>.` (once; not again on a resume), update the progress comment's `Size:` line, and follow the new size's path from here. Note every upgrade for the report.

**Tidy-ups.** The reviewer fixes tidy-ups itself in one commit, `WIP issue-N: reviewer tidy-ups`, and lists them; they never fail a review. Tidy-ups it couldn't make (outside the folders it may edit) come back under "Tidy-ups left": make them before the pull request opens (step 9) and run the quick check, with no new review round. If one of them would change anything a viewer sees or does, it isn't a tidy-up: skip it and note it in the testing comment.

### Bundles of small issues

The rules for bundles are the handbook's (`enamelware:operations`, "Sizes", "Bundles"); this is how /next carries them out. At step 2, when the issue taken from **Ready for dev** is `size:S`, look at the cards right below it in Ready for dev, in board order. Each one that is also `size:S`, not `blocked`, not waiting on an unbuilt dependency outside the bundle, the same kind (`refactor` with `refactor` only), and **touches the same area** (the same screen, the same backend part such as the parser, the scanner or the mpv launcher, or the same tools, judged from the bodies and topic labels) joins the bundle; stop at the first card that doesn't. A bundle of one is just a normal issue. Issues from More to do are never bundled.

- **Branch:** one branch, named after the first issue: `issue-N`. Every bundled issue's card moves to Building, and each gets its own progress comment with `Branch: issue-N (bundle: #N, #M, …)`; the plan for all of them lives in the first issue's progress comment.
- **One issue at a time on the branch**, in board order. Each ends with a commit `WIP issue-N: #M done` (`--allow-empty` if nothing is left to commit), which marks where its work ends; WIP commits in between are named `WIP issue-N: #M <checkpoint>`.
- **Upgrades:** if a bundled issue becomes M, it stays in the bundle (S and M take the same path); if one becomes L, the whole bundle takes the L path.
- **One review** (step 8) over the whole branch, prompted with every issue: `Issues #N, #M. Check the change on branch issue-N against main. Round R. Quick check: scripts/test.sh <names>. Handed over: commit <short commit>, quick check exit code <code>.`
- **One pull request** for the whole bundle, from `issue-N`, its body with a `Refs #M` line for every bundled issue (step 9).
- **One commit per issue on `main`**, made by the merge step once every card in the bundle is in Done ("The merge step", "Bundles"). A card sent back to More to do keeps the whole bundle on its branch. Fixes made after the review go into the last issue's commit; its message says which issue each fix is for.
- **Each issue** still gets its own card move, its own testing comment, and its own line in the report.

### Series

The rules for series are the handbook's (`enamelware:operations`, "Sizes", "Series"); this is how /next carries them out. Issues that /draft split from one feature share a label `series: <name>` and link to each other. Each one is built on its own size's path as usual, **on top of the one before**: its branch starts from the previous issue's branch, and its pull request targets that branch (see "Dependencies"). What changes is the end:

- **Not the last one:** after its pull request opens (step 9), the card **stays in Building**. Post the testing comment as usual (step 11) with the line `Series: waits in Building for the "<name>" series review, after #X and #Y are built.` and set the progress comment's `Next: series review, after #X and #Y`. It counts as built for dependencies.
- **The last one** (every other issue in the series has its pull request open, or is merged or closed): after its own pull request opens, run the **series review** before step 10.
  - It covers the whole series at once: the last issue's branch, which holds every issue of the series, against `main`.
  - Run the `reviewer` agent with: `Series review: "<name>", issues #A, #B, #C. Check the combined change on branch issue-<last> against main.`
  - **A series that contains a `size:L` issue** also gets the full check in this review: run `scripts/test.sh full` on the last issue's branch yourself (in the foreground, with the longest command timeout). It says so if it already passed on this exact code, for example when the L was the last issue and its own step 9 ran it; that counts. A failing full check counts as a FAIL of the review: its failures go into the follow-up issue below.
  - **PASS** (and the full check passed, when it ran): move every card in the series to Ready for testing together, post on each issue one comment `Series review passed: <the verdict word for word>. Test them in order: #A first, then #B, then #C; each branch holds the ones before it.`, and update each progress comment (`Next: owner testing`). They are merged in order too: the merge step only merges a pull request that targets `main`.
  - **FAIL:** file one small follow-up issue in the same series: title `<name>: fixes from the series review`, body with What / Watch for / Done when (the numbered problems, plus any "Tidy-ups left"), labels `size:S` (or bigger, by the handbook's sizes) and the series label, a line linking the series, then `scripts/board.sh add F` and `scripts/board.sh status F "Ready for dev"` (it goes straight there: it only fixes what the owner already asked for). Comment on every series issue `Series review found problems; fixes in #F. The cards move to Ready for testing once it passes.` Building #F is the next issue to take, on top of the last issue's branch; when its pull request opens it is the last of the series, so the series review runs again over everything.
  - **Still FAIL after two follow-ups:** handle the last follow-up as **Blocked** with the verdict word for word; the series' cards stay in Building.
  - Tidy-ups left from a passing series review go in the report, not into a new issue.
- Note each series review and its result for the report.

## Safe to interrupt

A run can stop at any moment: usage limit, the session closed, the Deck turned off. Everything below is built so that the next /next can pick up where it stopped:

- **One branch per issue** (or per bundle of small issues), named `issue-N`, started from the latest `main` (or from the unmerged branch it is built on, see "Dependencies"). Work in progress is committed and pushed to that branch at each checkpoint. `main` only ever receives finished work: merged by the merge step once the designer has tested the branch and moved its card to Done, and the quick check passes on the final code. The test devices are updated by hand from `main`, so nothing untested may reach them.
- **One progress comment per issue**, edited in place at each checkpoint (see "Progress comment").
- **Every step is safe to repeat.** Before moving a card, pushing, merging, commenting or labelling, check whether it already happened. A resume never duplicates a comment, a commit or a board move.
- **Never start a new issue while there are uncommitted changes from another one.**

Work-in-progress commits are named `WIP issue-N: <checkpoint>` (no `#`, so they don't clutter the issue's timeline). The single commit that lands on `main` is named `Refs #N: <summary>`, as before, made by the merge step. WIP commits may hold unfinished code and failing tests; the pull request may not.

## Progress comment

Each issue has exactly one progress comment from /next, recognised by its first line `<!-- kettle-progress -->`. It is reused for every round on the issue (a new build, a rework, a resume), and edited in place, never posted twice.

- **Read it:** `scripts/board.sh progress N` (says so if there is none yet).
- **Create or update it:** write the whole body to a file in the scratchpad, then `scripts/board.sh progress N <file>`. It edits the existing comment in place, or creates it if there is none.

Body, in plain language:

```
<!-- kettle-progress -->
**Progress** (kept up to date by /next)
Branch: issue-N <(bundle: #N, #M) | > · From: <More to do | Ready for dev> · Round started: <YYYY-MM-DD HH:MM>
Size: <S | M | L> · Path: <reviewer | test-checker, reviewer, full> <· Series: <name> | >
Checks passed on: <short commit, and which agents; or "not yet">
Done: <checkpoints so far, e.g. plan, code, checks round 1>
Next: <what comes next, e.g. fixes from round 1, then checks round 2>
Plan:
- <the 3–5 bullet plan for this round>
Last update: <YYYY-MM-DD HH:MM>
```

When the build is finished, `Done:` ends with `pull request #P open, moved to Ready for testing, testing comment posted` and `Next:` says `owner testing (move the card to Done to merge it)`. After the merge step, `Done:` ends with `merged into main as <short commit>, issue closed` and `Next:` says `nothing`. When it is blocked, `Next:` says `blocked: <one line>`.

`Checks passed on:` is written as soon as every agent of the path has said PASS, with the commit the branch was on after the reviewer's tidy-ups. A resume uses it to decide whether the agents need to run again.

**Checkpoints** (commit to `issue-N` if anything changed, push, then update the progress comment):
1. **plan**: branch created and pushed, card in Building, plan written in the progress comment. Commit `WIP issue-N: plan` with `--allow-empty` (the plan itself lives in the comment).
2. **code**: the main code change is written and the suite has run.
3. **fixes round R**: after fixing what the checking agents reported in round R, including tests test-checker added and the reviewer's tidy-up commit.
4. **pull request open**, **card moved**, **testing comment posted**: after each of those in steps 9 to 11.
5. **merged**: after the merge step (step 0) merges it.

## 0. The merge step, housekeeping, then resume

**The merge step**, first, every run, before resuming or building anything (the handbook's "Testing before main" and "Merging"). Read step 1 first. `git status --porcelain` must be empty; if it isn't, skip the merge step and go on to the resume checks below (case 1 or 2 there), then come back to it. Then `git fetch origin --prune` and list what waits: `scripts/board.sh to-merge` (issue, pull request, base, the issues it covers; only pull requests whose every card is in Done). Take them in issue-number order; a pull request whose base is another `issue-M` waits until M merges, which points it at `main` (list again after each merge, so it can follow in the same run). For each pull request of issue N:

1. `git switch issue-N` (it follows `origin/issue-N` if there is no local copy), then `git merge origin/main`.
   - **A conflict** that only joins two independent additions (for example two new entries at the end of `docs/decisions.md`): fix it, commit the merge, and go on.
   - **A conflict that changes code the designer tested**: fix it on the branch, run the quick check (step 6) and push, but merge nothing. Move the card back to **Ready for testing**, and comment in plain language what changed on `main` that touches this issue and what to try again. Note it for the report.
2. Run the quick check with the issue's check names (in its progress comment). **Size L:** also run `scripts/test.sh full` if `main` moved since it passed (it says "already passed" on the same code). **If either fails**, merge nothing: move the card to **More to do**, comment what fails (plain language, "the branch no longer passes once brought up to date with main"), and note it for the report; the rework fixes it on the same branch.
3. `git push origin issue-N`.
4. **One issue:** write the commit message to a file in the scratchpad (first line `Refs #N: <summary>`, then a short body and the attribution lines), and `scripts/board.sh merge N <file>`. It squash-merges the pull request on GitHub, so GitHub shows it merged, points any pull request built on `issue-N` at `main`, and closes the issue.
   **A bundle** (it covers several issues): merge one commit per issue as "Bundles" says below, push `main`, then `scripts/board.sh pr-close N <file>` with a one-line comment naming the commits; it closes the pull request and each bundled issue. GitHub shows that pull request as closed rather than merged, because `main` holds one commit per issue instead of one per pull request.
5. `git switch main`, `git pull --ff-only`, then `scripts/branch-done.sh N`, and update the progress comment (checkpoint "merged"). Note the issue for the report.

The merge step never merges a card that isn't in Done, and a card in Done is only ever merged this way. **Bundles**, in the merge step: on `main`, check `git rev-list --count issue-N..origin/main` is 0 (the branch holds all of `main`). Then for each bundled issue M in order, skipping any whose `Refs #M:` commit is already on `main`: find where its work ends (`git log issue-N --format=%H --grep="^WIP issue-N: #M done"`; for the last issue, the branch itself), `git restore --source=<that commit> --staged --worktree .`, and commit `Refs #M: <summary>`. If a `main` merge into the branch came after the first issue's `done` commit, the per-issue split can't be made cleanly: use one squash commit instead, `git merge --squash issue-N`, committed as `Refs #N, #M: <summary>`, and say so in the pull request's closing comment. Then `git diff --quiet issue-N` must show `main` holds exactly the branch's files; run the quick check (it says "already passed" on this code) and `git push origin main`. If anything here fails, leave `main` unpushed and handle the bundle as **Blocked** (the resume checks below pick it up).

**Board housekeeping**, after the merge step: `scripts/board.sh close-done`. It closes every open issue of this repo whose card is in Done and that no open pull request covers (cards merged under the old workflow, or a merge step cut short after merging), with the one-line comment "Closed by /next: its card is in Done but the issue was still open." Note the issues it closed for the report.

Then, before taking anything new, look for unfinished work:

- `git fetch origin --prune`
- `git status --porcelain` and `git branch --show-current`: uncommitted changes, and which branch they are on.
- `git branch --list "issue-*"` and `git branch -r --list "origin/issue-*"`: issue branches, local or on GitHub.
- For the current branch, `main` and every local `issue-*` branch: `git rev-list --count origin/<branch>..<branch>` (unpushed commits; a local branch with no copy on GitHub counts as unpushed).
- The board (step 2's list): cards in **Building**.

Each finding belongs to an issue N: `issue-N` branches by name, Building cards by number. A Building card whose progress comment names a bundle branch (`Branch: issue-N (bundle: …)`) belongs to that bundle, which is resumed as one. A Building card whose progress comment says `Next: series review` is **waiting**, not unfinished: leave it, unless every issue in its series has its pull request open or is merged or closed, in which case the series review was interrupted: run it now (see "Series"). An issue with the `blocked` label is **parked**, not unfinished: leave its branch alone; it is picked up as normal once the owner removes the label (step 4 then continues from its branch). An issue labelled `tests` is idle work: /next leaves it to `.claude/commands/tidy.md` ("Resume"), which runs when the owner starts /tidy; just mention it in the report. An `issue-N` branch with an open pull request and its card in **Ready for testing** (or in Done, waiting for the merge step) is **waiting** for the designer, not unfinished. An `issue-N` branch whose issue the merge step already closed was left over by an interrupted clean-up: run `scripts/branch-done.sh N`, and if it refuses (`main` has moved on since), leave the branch and mention it in the report.

Handle what you find in this order:

1. **Uncommitted changes on `issue-N`**: commit them as `WIP issue-N: saved after interruption` and push. Then treat N as unfinished.
2. **Uncommitted changes on `main` or any other branch**, or **unpushed commits on `main`** that are not explained below: the state is unclear, and no issue can be built safely on top of it. Touch nothing, start nothing new, and end the whole run with a plain-language report of what you found (which files or commits, on which branch) and one question for the owner. This is the one case where batch mode ends early: it isn't waiting on an issue, and nothing else can run until the folder is clean.
3. **Unpushed commits on `main` that are the `Refs #` commits of some or all the issues of one bundle**, whose cards are all in Done, where `git diff --quiet main issue-N` shows it holds the same files as `issue-N` (for a bundle cut short, the same files as the last merged issue's `#M done` commit): the merge step stopped part way. Finish that bundle's merge step now (the remaining commits, the quick check, `git push origin main`, `scripts/board.sh pr-close`, the clean-up).
4. **Every other unfinished issue** (a Building card, or an `issue-N` branch that is not blocked): treat N as unfinished.

For each unfinished issue N, in issue-number order:
- Read the issue, its comments and its progress comment (step 3). The progress comment says where it stopped, which column it came from, and the plan.
- **Unclear or broken state**: no progress comment and no branch but a Building card is fine (it stopped right at the start: begin it again from step 4). Anything that doesn't add up, such as a branch that won't switch, history that doesn't match the progress comment, or a merge conflict with `main`, counts as unclear. Then: keep the branch exactly as it is (never reset, delete or rewrite it), comment once in plain language what you found, headed "Blocked", add the `blocked` label, move the card back to the column it came from (if known), switch back to `main`, and move on.
- **Otherwise continue from the last checkpoint**, going through the remaining steps as normal. Whatever the checkpoint, **run the quick check again before the pull request opens** (`scripts/test.sh` with the issue's check names; on the exact code it already passed, it says so, and that counts). **Re-run the reviewer or test-checker only if the code changed since they last passed**: when the progress comment's `Checks passed on:` names a commit and `git diff --quiet <that commit>` shows nothing changed since (no new commits other than merging `main`, nothing uncommitted), their PASS stands and step 8 is skipped. Note each resumed issue for the report.

**Single mode:** if anything was resumed, finish it, report (step 12, saying it was resumed from an earlier interruption) and stop: the next /next takes the next issue. With `#N`, resume first, then go on with #N. If nothing was unfinished, go on to step 1.

## Steps

1. **Board and tests.** Board changes only through `scripts/board.sh` (it reads the IDs in `.claude/board.json` itself); tests only through `scripts/test.sh`. Run one simple command at a time: no `&&`, `;` or pipes, no `cd`, no `export`. Run git from this repo's folder without `git -C`; read the other Kettle repo (Enamel) only with `scripts/peek.sh`. Every helper agent follows the same rules, and any general-purpose helper you start (the builder, or any other) gets them in its prompt.
   **This repo only.** The Kettle board also holds issues from other repositories (Enamel). Read, build, move, label, comment on and create only issues that belong to this repository. `scripts/board.sh list` already leaves the others out, and `gh issue` commands without `--repo` stay in this repository; never pass `--repo` or follow a link to act on another repository's issue.

2. **Pick the issue.**
   - List the board: `scripts/board.sh list` (number, status, labels, title).
   - If an issue number was given, use it. **Its Status must be More to do or Ready for dev** (or Building, when step 0 is resuming it). If it is anything else, say which status it has and stop. If it has the `blocked` label, say so, point to the open question in its comments, and stop: the owner unblocks it by removing the label.
   - Otherwise, **first** take the first item (board order) whose Status is More to do. **Only if** none is in More to do, take the first item whose Status is Ready for dev **and that is not labelled `refactor`**. **Only if** none of those is left, take the first Ready for dev item labelled `refactor`: refactors always come after every other Ready for dev issue (see "Refactor issues"). In every case skip items with the `blocked` label, and items that depend on a blocked or unbuilt issue (see "Dependencies" below).
   - If nothing is left to take, say "Nothing in More to do or Ready for dev" (mentioning any blocked or skipped issues) and stop.
   - Note its issue number N, and whether it came from **More to do** (a rework) or **Ready for dev** (a new build).
   - **Bundle:** if it came from Ready for dev and is `size:S`, check the cards right below it for a bundle (see "Bundles of small issues"). Steps 3 to 11 then run once for the bundle, each issue read, built, committed and reported in turn.

3. **Read it fully**: `gh issue view N --json body,comments,labels` (`--comments` alone prints nothing here), the body, labels and ALL comments. Note its size and any `series:` label (see "Size and path"). The owner's review notes and failure reports are in the comments; they override the original body where they differ.
   - **For a rework (More to do):** these are issues the owner tested and sent back. Find when it last left Building (your last "Ready for testing" comment) and focus on the owner's feedback since then. List each point of feedback separately; every one must be addressed.
   - **A design** (a **Design** heading in the body, or a **Design** comment from `design #N`): read each linked `docs/designs/<short-name>/design.md` and look at its images, from the repo. Never open Penpot: builds use only the snapshot, so /next runs without it. The design is the spec: build it with Enamel's components as drawn. Where the design and the issue's text disagree, the design wins for layout and wording; where it is unclear which is meant and the readings would look different, handle it as **Blocked** with the question in the issue. Anything the design uses that Enamel doesn't have: comment `Enamel gap: <what>.` on the issue (once), add `needs enamel`, and note it for the report; if the issue can't be built without it, that is the hard stop for something Enamel doesn't have (Blocked). Never change Enamel's repo.
   - **For a previously blocked issue** (it has a "Blocked" comment from you, and the owner has since removed the label): the owner's answer is in the comments after it. Follow that answer.

4. **Branch and plan** (checkpoint "plan"). Check `git status --porcelain` is empty first; if not, go back to step 0.
   - `git switch main` and `git pull --ff-only`.
   - If `issue-N` exists locally, `git switch issue-N`; if it only exists on GitHub, `git switch issue-N` (it follows `origin/issue-N`). If it exists, bring it up to date with `git merge main`, or, when its pull request is built on an unmerged `issue-M` (`scripts/board.sh pr N` shows the base), with `git merge issue-M` (a conflict counts as unclear state, see step 0). If it doesn't exist, `git switch -c issue-N` from the fresh `main`, or from `issue-M` when it is built on an unmerged branch (see "Dependencies").
   - `git push -u origin issue-N`.
   - Move the card to **Building** if it isn't there already: `scripts/board.sh status N Building`
   - Write the plan (3–5 bullets) and create or update the progress comment. A new round (a fresh build, a rework, or a blocked issue picked up again) gets a new "Round started" time; a resume keeps the old one.
   - Commit `WIP issue-N: plan` (`--allow-empty`) unless the branch already has it for this round, and push.

5. **Build.** Build without asking for plan approval, and never ask during the build. **Write the tests the change needs as part of building it**, whatever the size: for each acceptance point that can be checked from the terminal, a test that would fail if the feature broke (`tests/test_*.py`, or a `tests/*_check.py` script for what needs Firefox; standard library only, the SPDX GPL header, a docstring naming the issue). On S and M no one else writes tests: the reviewer only checks them. Keep an eye on the size as the change grows (see "Upgrades"). Each choice is decided at its level (the comment and `decided` label only for "decide and flag") or a hard stop (Blocked), as "Decide or block" says. A visible change counts as a stop only when it goes beyond the spec and doesn't come from the issue or the design system. Record real decisions in `docs/decisions.md`, as usual.

6. **Test everything you can yourself.** Never ask the owner to run commands or test cases.
   - Run the **quick check**: `scripts/test.sh <name>...`, naming the browser checks (`tests/*_check.py`) for the screens the change touches; the opening comment of each says which screen it drives, and checks the change adds or edits are picked up without naming them. It runs the unit suite without the timing tests alongside those checks, and aims to finish in under 2 minutes. If anything fails, fix it and run again. While building, run one module (`scripts/test.sh unit tests.<module>`) or one check (`scripts/test.sh check <name>`) at a time. Note the check names in the progress comment; every later run on this issue uses the same ones.
   - **Never run the same check twice on the same code:** `scripts/test.sh` remembers each pass against the exact code, so the checking agents, step 9 and the merge step find it already passed unless something changed. Don't pass `--again` to get round that.
   - **Size L:** don't run the full check here. It runs once, in step 9, on the final code after the checking agents passed: test-checker often adds tests, so a run here would only have to be repeated.
   - Work through every item under "Checked automatically" in "Done when": run the scripts and read their output, run against the real library on the SD card (paths in `settings.json`; read-only, never write there), measure timings.
   - If you cannot make it pass, or one problem takes more than about 30 minutes without progress, handle it as **Blocked** with a plain explanation of what fails and what you tried.

7. **Checkpoint "code":** stage only the files for this issue (check `git status`), commit `WIP issue-N: code`, push, update the progress comment.
   - **Hand-over** (here, and after every fix round): a report never claims a pass the committed code doesn't have. With everything committed and pushed (`git status --porcelain` empty), run the quick check once more with the same names, on that commit, after the last change. Then note the commit you hand over (`git log -1 --format=%h`) and the quick check's exit code on it: 0 when the command succeeded, otherwise the code it failed with. "Already passed on this exact code" counts as 0, because `scripts/test.sh` ties it to that exact code; a pass from earlier code doesn't count. Both go into every checking agent's prompt (step 8) and, in batch mode, into the builder's READY FOR CHECKS reply.

8. **Independent checks** by the project agents in `.claude/agents/` that the size calls for (see "Size and path"), on the change on `issue-N` compared with `main`: the `reviewer` alone for S and M; `test-checker`, then the `reviewer`, for L. No pull request opens until every agent of the path says PASS. Skip this step on a resume whose checks already passed on the same code (step 0).
   - First make sure the branch holds the latest `main`: `git fetch origin`, and if `origin/main` has moved, `git merge origin/main` into `issue-N` (or, built on an unmerged branch, `git merge issue-M` after `git switch issue-M` and `git pull --ff-only` there; a conflict counts as unclear state) and run the quick check again.
   - **Round 1:** run the agents of the path (Agent tool, `subagent_type` set to each name), one after the other. Prompt each with: `Issue #N. Check the change on branch issue-N against main. Round 1. Quick check: scripts/test.sh <the check names from step 6>. Handed over: commit <short commit>, quick check exit code <code>.` (the hand-over from step 7). On L, run the reviewer even if test-checker failed, so you get every problem at once. Keep every verdict word for word.
   - **Report check:** if an agent's answer has a `Report check:` line (the commit handed over wasn't the branch tip, or the exit code was missing), post that line on the issue as one comment, word for word.
   - **All PASS:** push the reviewer's tidy-up commit if it made one, write `Checks passed on:` in the progress comment, and go on to step 9.
   - **Any FAIL:** fix every numbered problem (app code for the app, a test only if a test is itself wrong), run the quick check again (step 6), commit and push checkpoint "fixes round R", hand over again (step 7, "Hand-over") with the new commit and exit code, then run the path's agents again, as round 2. At most **2 fix rounds** (rounds 2 and 3), and always every agent of the path each round. The reviewer's tidy-ups never count as a FAIL.
   - **Still FAIL after round 3**, or a problem marked "Needs the owner" (that is a hard stop, not something to fix): handle it as **Blocked** (see "Blocked") with one plain-language question or explanation built from the remaining problems. In single mode, then report and stop; in batch mode, move on.

9. **Open the pull request** (checkpoint "pull request open"), only after every agent of the path said PASS in step 8. Nothing is merged here: the merge step merges it once the designer moves the card to Done.
   - Make any "Tidy-ups left" from the reviewer (see "Tidy-ups"), then commit anything left on `issue-N` (such as tests test-checker added) as `WIP issue-N: checked`, and push.
   - **Size L: the full check, once.** On `issue-N`, with everything committed, run `scripts/test.sh full` (everything: the whole unit suite with the timing tests, then every browser check; about half an hour), in the foreground with the longest command timeout. This is the only place an issue's own build runs it (a series with an L also runs it in its review, see "Series", and the merge step again only if `main` moved since); test-checker never does. It says so if it already passed on this exact code (for example on a resume), and that counts. If it fails, nothing is opened: fix on `issue-N`, run the quick check, commit and push checkpoint "fixes round R", hand over again (step 7, "Hand-over") and go back to step 8, so the path's agents check the fix. This counts as one of the 2 fix rounds; with none left, handle it as **Blocked** with what fails. In batch mode the builder can't run the agents: it replies READY FOR CHECKS instead (see "Batch mode", step 4).
   - Run the quick check once more on the pushed tip, with the same check names (it says it already passed on this code).
   - **Already open?** `scripts/board.sh pr N` prints it; for a rework it stays the same pull request, now holding the fixes. Otherwise write the body to a file in the scratchpad: a `Refs #N` line (a bundle: one `Refs #M` line per bundled issue; never "Closes" or "Fixes", so only the merge step closes issues), one plain sentence on what changed, and the attribution line. Then `scripts/board.sh pr-open N <base> <file>`, with base `main`, or `issue-M` when it is built on an unmerged branch (see "Dependencies"). It is titled like the issue. Never force-push.
   - Update the progress comment.

10. **Move to Ready for testing** if it isn't there already (`scripts/board.sh status N "Ready for testing"`), with its pull request open and `main` unchanged. Update the progress comment. **In a series**, only once the series review has passed (see "Series"): until then the card stays in Building. In a bundle, move each issue's card.

11. **Comment on the issue**, unless you already posted a "Ready for testing" comment after this round started. Write it to a file and use `gh issue comment N --body-file ...`, in plain language, with:
   - **First line, only when the branch changes how data or settings are saved** (the data folder, `settings.json`'s format, anything the app writes): `Saves data differently: <what>. Try a branch backs up everything first; "Restore data from before the last switch" undoes it.`
   - **How to try it**: `Settings › About › "Try a branch", pick issue-N` (a bundle: the first issue's branch; a series: in order, each branch holds the ones before it), `then choose "Back to main" when you're done.` Then: `Move the card to Done to merge it, or to More to do with what to change.` and the pull request's address.
   - **For a rework only — Feedback addressed**: each point of the owner's feedback, and what you changed in response (or why nothing needed changing).
   - **Verified automatically**: one line per thing you checked and its result.
   - **Not verified automatically**: anything in "Done when" you could not check from the terminal, and why. Write "nothing" if so.
   - **Things to try**: one short list of things to look at or try with the controller, on whatever device the owner has to hand; not grouped by device. Never commands. Write "nothing visible to check" when that is true. For a rework, give the updated list if it changed, or say it is unchanged.
   - **Size and path**: the size (and any upgrade, with its reason), the path it took (reviewer only, or test-checker, reviewer and the full check), whether it was built in a bundle (with which issues) and whether it belongs to a series.
   - **Checks**: the final verdict of each agent of the path from step 8 (test-checker's then reviewer's on L), word for word, how many rounds it took, and any tidy-ups the reviewer made or left.
   - **Series** (only in a series that isn't finished): the line from "Series" saying the card waits in Building for the series review.
   - **Decided** (only if anything was flagged): one line per "decide and flag" decision made this round, as in its "Decided" comment.
   - **Nova risk**: add this line only when the change might behave differently on ARM, Armada or a different screen shape (for example Flatpak vs system installs, compiled or native code, performance, or a squarer screen). Say what could differ and what to look for. Leave it out only when none of these apply.
   - **Resumed** (only if it was): one line saying it was picked up after an interruption, from which checkpoint.
   Then update the progress comment to its finished form.

12. **Report back** in plain language, no code or jargon, as three short parts:
    - **What changed** for a viewer (say "nothing visible yet" when that is true). Mention it if the issue was resumed from an earlier interruption. Add one line per issue the merge step merged at the start (or sent back, and why).
    - **What to look at** on the devices, or "nothing visible yet": the branch to pick in Settings › About › "Try a branch", then "Back to main"; moving the card to Done merges it.
    - **Decided** and flagged on your behalf (one line each, with "reply on the issue to change it"), and **anything blocked** with its question, or "nothing".

13. **Never merge or close the issue here.** It moves on when the designer moves its card (Done: the next merge step merges and closes it), or through the "failed" phrase in CLAUDE.md ("How we work").

## Refactor issues

Issues labelled `refactor` (proposed by refactor-scout through /tidy, approved by the owner moving them to Ready for dev) change how the code is organised, never what the app does. On top of the steps above:
- **Tests pass before:** right after step 4, run the quick check on the fresh branch before changing anything, naming the checks for the code the refactor touches. If it fails, handle as Blocked ("the tests already fail before the refactor"); never refactor on a failing suite.
- **Tests first:** if the issue's "How the tests cover it" names behaviour without a test, add those tests first and see them pass on the unchanged code.
- **Behaviour stays the same:** nothing a viewer sees or does changes, and no existing test loosened or removed (tests may be added or moved, checking the same things). Anything else is a hard stop (a product change nobody asked for).
- **Tests pass after:** the quick check on the final code, as always, and the full check at the end of `/next all` (see "Full check").
- The testing comment's exploratory checks are a short smoke check ("nothing visible should change").

## Dependencies

An issue depends on another when its body or comments say so ("Needs #M first", "Depends on #M"). Issue M of this repository counts as **built** once its Status is Ready for testing or Done, or it is closed, or it is in a series and waits in Building for the series review (its pull request open; its progress comment says `Next: series review`). It counts as **blocked** if it has the `blocked` label. Anything else (Drafted, Ready for dev, Building, More to do) is **unbuilt**.

**Built but not merged yet** (its pull request is still open, `scripts/board.sh pr M`): issue N is built on top of it. Its branch starts from `issue-M`, and its pull request targets `issue-M`; the merge step points it at `main` once M merges, and never merges N before M. When N needs two or more unmerged branches, skip it until all but one have merged ("Skipped by /next: needs #M merged first"). A rework of M is merged into `issue-N` the next time N is built or reworked.

**Enamel changes** (a dependency on an Enamel issue, written `enamelware/enamel#M` or as a link) count as built only once the change is on Enamel's `main` **and** in a released version: look with `scripts/peek.sh log origin/main --oneline --grep "#M"` for its commit, then `scripts/peek.sh tag --contains <commit>` for a release tag. Built on Enamel's branch, or merged but not released, it is **unbuilt**. Even then, Kettle Video only gets it through a "Bring in Enamel" issue (see "Enamel is pinned"). Dependencies on any other repository are not checked; mention them in the testing comment instead.

Skip an issue whose dependency is blocked or unbuilt. Leave it in its column without a label, and comment once (not again on later runs if your last comment already says the same): "Skipped by /next: needs #M first, which is <blocked / not built yet>." Check this when the issue comes up, not at the start of a batch: a dependency built earlier in the same batch counts as built.

## Blocked

When an issue is blocked (a hard stop, tests that still fail, a problem past the 30-minute time limit, step 8 still failing after round 3, or unclear state found on resume; in either mode): nothing goes to `main`, and no pull request opens. Keep the work on its branch instead of throwing it away:
- if the state is clear, commit what is there as `WIP issue-N: blocked` and push `issue-N`; if it was unclear, leave the branch exactly as it is;
- `git switch main`, so the next issue starts clean;
- comment on the issue, headed "Blocked", unless your latest comment already says the same. Give ONE plain-language question (at most 3 numbered options, your recommendation and one sentence why) or, for failing tests or checks, a plain explanation of what fails and what you tried. When step 8 caused it, include the last verdict of each agent of the path word for word;
- add the label if it isn't there: `scripts/board.sh label N add blocked`;
- move it back to the column it came from (More to do or Ready for dev) if it isn't there already;
- update the progress comment (`Next: blocked: <one line>`).

The branch stays parked. When the owner removes the label, the next /next continues from it (step 4).

## Batch mode (`/next all`, `/next N`)

Start with step 0 (the merge step, housekeeping, then its checks), then **look for a newer Enamel release**:
- `scripts/peek.sh tag --sort=-version:refname` lists Enamel's release tags, newest first (if peek.sh can't find Enamel's folder, `gh api repos/enamelware/enamel/tags --jq .[].name` reads them from GitHub). Compare the newest with the tag in `ENAMEL_PIN`.
- If it is newer, look for an issue for it: `gh issue list --state all --search "Bring in Enamel <version> in:title" --json number,title,state`. If none exists, read that version's changelog (`scripts/peek.sh show <tag>:CHANGELOG.md`) and create one Drafted issue, as `/draft` does (`.claude/commands/draft.md`, steps 4 and 5): title `Bring in Enamel <version>`, label `brand` and a size label, a plain-language summary of each changelog entry newer than the pin (what changes, whether anything was renamed, and what Enamel says Kettle Video must do), and "Done when" the copy matches the new tag, `ENAMEL_PIN` names it, and the app follows the changes. If several versions are newer, one issue for the newest covers them all. Mention it in the final report.
- Never upgrade there and then, and never inside another issue: the owner moves the upgrade issue to Ready for dev like any other.

Resumed issues come first, then every issue in More to do (board order, top to bottom), then every issue in Ready for dev (top to bottom, small neighbours bundled as in "Bundles of small issues"), with `refactor` issues after all the others. A series follow-up issue filed during the run is taken next. Before each issue, list the board again (step 2), since statuses change as you go, and check `git status --porcelain` is empty and you are on `main`.

**Keep the main session small.** It only holds the queue, the checking agents' verdicts and the final summary. Each issue (or bundle) is built in its own fresh helper agent:

1. **Start a builder**: Agent tool, `subagent_type` `general-purpose`, prompt:
   `You are the builder for Kettle issue #N in a /next batch run. Read CLAUDE.md and .claude/commands/next.md, especially "Decide or block". Never ask the owner and never use the interactive question prompt: decide at the handbook's three levels (only a "decide and flag" choice gets the "Decided: ..." comment and the decided label), and handle a hard stop (including a spec read two ways that would look different to the user), tests that still fail, or one problem stuck for about 30 minutes as Blocked. Changes that come from the issue or the design system are in scope; never hardcode a size the design system provides. Write the tests the change needs as part of building it, and upgrade the size label yourself if the change grows past its size (next.md "Size and path"). <"It is size S|M|L." | "It is a bundle of #N, #M: one issue at a time, as next.md \"Bundles of small issues\" says."> Run one plain command at a time (never chain with &&, ; or |), run git from this repo's folder without git -C, and read Enamel's repo only with scripts/peek.sh. Pull requests only through scripts/board.sh; direct gh pr commands that change anything are refused. <"This is a new build from <column>." | "This is a resume: continue from the progress comment, then re-run the quick check.">  Do steps 3 to 7 (or the remaining ones), then stop: you cannot run the checking agents yourself. Before replying READY FOR CHECKS, do step 7's hand-over: everything committed and pushed, then the quick check run on that commit after your last change; a pass from earlier code doesn't count. Reply in at most 5 lines, starting with READY FOR CHECKS or BLOCKED, plus the issue title, its size now (and any upgrade), the quick check's names, the commit handed over and the quick check's exit code on it (READY FOR CHECKS: commit <short commit>, quick check exit code <code>), and any decisions made.`
2. **Run the checks** yourself (step 8, the agents of the issue's size, in order), with the same prompts as single mode. Use the size from the builder's reply: an upgrade changes the path. On a resume whose checks already passed on the same code, skip them (step 0).
3. **Any FAIL**: send the builder every verdict word for word with SendMessage, asking it to fix them, commit and push checkpoint "fixes round R", hand over again (step 7, "Hand-over") and reply READY FOR CHECKS with the new commit and exit code. Then run the path's agents again, with that commit and exit code in their prompts. The same limit applies: at most 2 fix rounds.
4. **All PASS**: send the builder the final verdicts (with any "Tidy-ups left") and the number of rounds, asking it to do steps 9 to 11 (with the full check first on L) and reply in one line: `DONE: #N title — what to look at on the devices` (or "nothing visible yet"), or `WAITING: #N title — pull request open, waits for the series review` for a series issue that isn't the last. **If the full check fails on an L** (step 9), the builder opens no pull request: it fixes the problem, hands over again and replies `READY FOR CHECKS: commit <short commit>, quick check exit code <code>`, saying the full check failed and what it fixed. Run the path's agents again on that commit, as in point 3: it counts as one of the 2 fix rounds, and with none left, point 6 applies.
5. **Last of a series**: after its DONE, run the series review yourself (see "Series"), then move the cards and comment, or file the follow-up issue.
6. **Still FAIL after round 3**, or a "Needs the owner" problem: ask the builder to handle it as Blocked with those verdicts and reply in one line with what the owner needs to answer.

If helper agents aren't available, do the same steps in the main session. If a builder stops without replying, run step 0's checks for that issue and carry on from its progress comment.

For each issue, the steps are the same as in single mode, with these differences:

- **Skip** issues with the `blocked` label, and issues whose dependencies are blocked or unbuilt (see "Dependencies").
- After a **Blocked** issue (a hard stop, failing tests, the time limit), move on to the next issue.
- Skip step 12 per issue; report once at the end instead.

**Never stop to ask.** Every choice is decided or, for a hard stop, blocked; every failing test or check becomes Blocked, and the run moves on. The only early end is step 0's unclear state on `main`.

**Stop** when no issue is left to take in More to do or Ready for dev (apart from blocked and skipped ones), or when N issues have reached Ready for testing.

**Full check** (`/next all` only, once, at the end): if the merge step merged anything into `main` during the run, run `scripts/test.sh full` on `main` (everything: the whole unit suite with the timing tests, then every browser check). If it passes, note that for the report. If it fails, find from the commits which merged issue caused it: for each failing test or check, `git log --oneline` on the files it covers and on the test itself, back to where the run started, and pick the `Refs #N:` commit that changed them (if several could have, the latest one). That issue is already merged and closed, so file one small fix issue as for a series follow-up (title `<its title>: fix the full check`, the failures and why that issue is the likely cause, `size:S` or bigger, "Follows #N"), add it to the board and move it straight to Ready for dev, and comment on #N with a link to it. Nothing is released while the full check fails. `/next N` and single mode run only quick checks; the full check also runs before any `VERSION` bump or release (CLAUDE.md, "How we work").

**Idle work is paused.** Once nothing is left to take, `/next all` runs the full check and gives the final report; it never runs test-writer or refactor-scout. Idle work runs only when the owner starts `/tidy`.

**Final report**, in plain language, no code or jargon:
- **Merged**: one line per issue the merge step merged (`#N title — <short commit>`), sent back (to Ready for testing after a conflict, or to More to do after a failing check, and why), or "nothing".
- **Housekeeping**: the issues closed because their cards were already in Done, or "nothing".
- **Size and path**: one line per issue built or reworked: `#N title — size, path` (reviewer only, or test-checker, reviewer and full), adding "upgraded from S: <why>", "bundled with #M" or "series <name>" where they apply. Then one line per series review: `Series "<name>" (#A, #B, #C): passed` or `found problems, fixes in #F`.
- **Enamel**: "on the newest release (<tag>)", or "<tag> is out: drafted #M Bring in Enamel <version>" (or "already drafted as #M").
- **Resumed**: one line per issue picked up from an earlier interruption: `#N title`, which checkpoint it continued from, and where it ended (Ready for testing or blocked). Write "nothing" if none.
- **Ready for testing**: one line per issue (a series' issues only once its review passed; the others are listed as waiting in Building): `#N title`, and what to look at on the devices (or "nothing visible yet").
- **Decided**: one line per "decide and flag" decision made on your behalf: `#N`, what was decided. "Review them on the board under the decided label; reply on the issue to change one." Write "nothing" if none.
- **Blocked**: one line per issue: `#N title`, and what it needs from the owner. Then: "Answer in the issue comments and remove the blocked label; the next /next picks it up."
- **Skipped**: one line per issue: `#N title`, and which issue it is waiting for.
- **Left over** (only when the N limit was reached): how many issues are still waiting in More to do and Ready for dev.
- **Full check** (`/next all` only): passed, failed (which fix issue was filed, and why), or "not needed, nothing merged".

The `blocked` label is the owner's switch: once they remove it, the issue is picked up again by any /next as normal.
