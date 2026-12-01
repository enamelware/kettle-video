---
description: Idle work for the Kettle board, run only when the owner starts it (/next all no longer runs it). Has test-writer add up to 2 missing tests or doc fixes (one at a time on the run's branch, each checked by test-checker and reviewer), in one pull request on one "tests" issue in Ready for testing, merged by /next's merge step once the card is in Done; then has refactor-scout propose up to 3 refactors as Drafted "refactor" issues (on Sonnet; "/tidy deep" runs it on Opus).
argument-hint: "[deep]"
---

Idle work: small tests and docs improvements, then refactor proposals. Never changes what the app does. Argument: $ARGUMENTS

Follow CLAUDE.md throughout, especially "Hard rules", "How we work" and "How to talk to me", the handbook plugin's skills (`enamelware:operations`, "Sizes", for idle work), and the shared rules in `.claude/commands/next.md` ("Safe to interrupt", "Progress comment", "Blocked", step 8 and step 9), which apply here as written unless this file says otherwise. Board changes only through `scripts/board.sh`; tests only through `scripts/test.sh`. One simple command at a time: no `&&`, `;` or pipes, no `cd`, no `export`. Run git from this repo's folder without `git -C`; read Enamel's repo only with `scripts/peek.sh`.

**This repo only.** The Kettle board also holds issues from other repositories (Enamel). Read, build, move, label, comment on and create only issues that belong to this repository. `scripts/board.sh list` already leaves the others out, and `gh issue` commands without `--repo` stay in this repository; never pass `--repo` or follow a link to act on another repository's issue.

**Never stop to ask the owner,** whether run on its own or from /next all, and never use the interactive question prompt. Choices are decided as in next.md ("Decide or block"); a hard stop or a check that still fails becomes a "Blocked" comment and label (next.md, "Blocked"); then go on with the next part.

## 0. Before starting

- `git fetch origin --prune`, then `git status --porcelain` must be empty and `git branch --show-current` must be `main`; then `git pull --ff-only`. If the folder isn't clean or isn't on `main`: when run on its own, touch nothing, do nothing and report what you found; from /next all, this can't happen (its step 0 already checked).
- **Resume first.** List open issues labelled `tests` (`gh issue list --state open --label tests --json number,title,labels`). One without the `blocked` label that has an `issue-T` branch (local or on GitHub) is unfinished idle work: continue it (see "Resume") before anything new. A `blocked` one is parked: leave its branch alone.

## A. Tests and docs (at most 2 improvements)

1. **Propose.** Run the `test-writer` agent (Agent tool, `subagent_type` `test-writer`) with: `Propose mode: at most 2 improvements.` Keep its proposals word for word. If it says NOTHING WORTH DOING, note that for the report and go to part B.

2. **The run's issue.** Create one issue for this run (`gh issue create --title "Tests and docs tidy-up, <YYYY-MM-DD>" --body-file <file> --label tests --label size:S`; create the `tests` label first with `gh label create` if it is missing). Body, in plain language:
   - **What**: idle work while nothing was waiting to be built: missing tests and out-of-date docs, no change to what the app does. Then the proposals, numbered, each with its "What".
   - **Watch for**: only `tests/`, `docs/` and `README.md` may change.
   - **Done when**: **Checked automatically by Claude Code:** each proposal's "Done when", the quick check passes, and nothing outside `tests/`, `docs/` and `README.md` changed. **Checked by eye on the devices:** a quick smoke check on any device.
   Then `scripts/board.sh add T` and `scripts/board.sh status T "Ready for testing"` (it goes straight there: there is nothing for the owner to approve first). Create the progress comment (`From: idle work`).

3. **For each proposal k, in order:**
   - The first improvement starts from a clean, up-to-date `main` (`git switch main`, `git pull --ff-only`, then `git switch -c issue-T`); later ones carry on on `issue-T`. Then `git commit --allow-empty -m "WIP issue-T: improvement k plan"` and `git push -u origin issue-T`. One improvement at a time, each checked on its own before the next starts.
   - Send `Make k. You are on branch issue-T.` to the same test-writer (SendMessage; a fresh `test-writer` agent with the proposals pasted in if it has gone).
   - `git status --porcelain`: only files in `tests/`, `docs/` and `README.md` may have changed. Anything else counts as unclear: handle as Blocked and end part A.
   - `scripts/test.sh`, then stage those files, commit `WIP issue-T: improvement k code`, push, update the progress comment.
   - **Checks** (next.md step 8, at most 2 fix rounds): `test-checker` then `reviewer`, each prompted with `Issue #T. Check the change on branch issue-T against main. Round R. Check only improvement k in the issue body, the change since commit <the branch tip before improvement k> (tests and docs only; the app's behaviour must not change); earlier improvements on this branch already passed. Quick check: scripts/test.sh. Handed over: commit <short commit>, quick check exit code <code>.` The commit and exit code come from the hand-over (next.md step 7, "Hand-over"): with everything committed and pushed, `scripts/test.sh` run on that commit after the last change. On a FAIL, send both verdicts word for word to test-writer as `Fix.`, run the suite, commit and push `WIP issue-T: fixes round R`, hand over again, and check again with the new commit and exit code. A `Report check:` line in a verdict goes on T as one comment, as in next.md step 8.
   - **Both PASS:** commit anything left as `WIP issue-T: improvement k checked`, push, update the progress comment, and go on to the next improvement.
   - **Still FAIL after round 3, or "Needs the owner":** take it back out, so the branch only holds checked work: `git restore --source=<the branch tip before improvement k> --staged --worktree .`, commit `WIP issue-T: improvement k left out` and push. Then handle as Blocked (next.md, "Blocked"; the card stays in Ready for testing) and end part A, skipping any later proposal.
   - Note any bug or out-of-date CLAUDE.md that test-writer reported. Never fix them here.

4. **Pull request**, once, when part A ends with at least one improvement that passed: as next.md step 9 says (`scripts/board.sh pr-open T main <file>`, body `Refs #T` and one line per improvement). Nothing is merged: when the designer moves T to Done, /next's merge step merges it as one commit, `Refs #T: Tests and docs tidy-up`. A blocked improvement stays out of it (see the Blocked line above).

5. **Results comment** on T, once, when part A ends (skip it if you already posted one this run). Plain language:
   - **Made**: one line per improvement that passed its checks; one line per improvement blocked or not made, and why.
   - **Verified automatically**: one line per thing checked and its result (suite count, the files changed, nothing outside tests and docs).
   - **Not verified automatically**: "nothing" unless something couldn't be checked.
   - **Things to try**: pick `issue-T` in Settings › About › "Try a branch", open the app, see both tabs list as before, play a film and stop it with B, then choose "Back to main". Move the card to Done to merge it.
   - **Checks**: for each improvement, both final verdicts word for word and how many rounds.
   - **Found along the way**: bugs found by a test that failed, and anything in CLAUDE.md that is out of date, each as one line for the owner to decide on. "nothing" if none.
   If nothing passed and nothing is blocked, say so and that moving the card to Done closes it (there is no pull request).
   Then update the progress comment to its finished form.

## B. Refactor proposals (at most 3)

1. Run the `refactor-scout` agent (`subagent_type` `refactor-scout`) with: `At most 3 proposals.` Set the Agent tool's `model` to `sonnet`, to save allowance; only when the argument is `deep` ("/tidy deep"), set it to `opus` instead. If it says NOTHING WORTH PROPOSING, note that for the report and finish.
2. For each proposal, check it again yourself before filing it: `gh issue list --state all --label refactor --json number,title,state` and `gh issue list --state open --json number,title,labels`. Drop it if it repeats an existing refactor issue or plainly overlaps an open or blocked issue, and note why for the report.
3. File each one left: write its body to a file in the scratchpad (the scout's sections as given, then a last line `Proposed by refactor-scout during idle work, <YYYY-MM-DD>. Refactors keep the app's behaviour the same; /next builds them only after every other Ready for dev issue.`), then `gh issue create --title "<title>" --body-file <file> --label refactor --label <size>` (create the `refactor` label first if it is missing), `scripts/board.sh add N`, `scripts/board.sh status N Drafted`.

## Report

When run on its own, end with this; from /next all, it goes into the final report. Plain language, no code or jargon:
- **Tests and docs**: `#T title`: what was added or fixed, and "quick smoke check on any device"; or blocked and what it needs; or "nothing worth doing".
- **Refactor proposals**: one line per issue filed, `#N title (size)`; then "They are in Drafted: move the ones you want into Ready for dev; /next builds them after all other Ready for dev issues." Or "nothing worth proposing". Mention any dropped as duplicates or overlaps.
- **Found along the way**: bugs and out-of-date CLAUDE.md lines from part A, or "nothing".
- **Resumed**: one line if unfinished idle work was picked up, from which checkpoint.

## Resume

For an unfinished `tests` issue T: read the issue and its progress comment (it says which improvement and checkpoint). Continue that improvement from its checkpoint on `issue-T` with a fresh test-writer (paste in the proposals from the issue body, then `Make k. You are on branch issue-T; part of it may already be there: finish it.`), then **re-run the quick check before the pull request opens**, and both checks only if the code changed since they last passed, as next.md step 0 says. Then carry on with any later proposal in the issue body, post the results comment, and go on to part B. Unclear or broken state: as next.md step 0 says (leave the branch, comment "Blocked", add the label).
