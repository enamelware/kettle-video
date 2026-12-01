# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Mario Carabotta

"""Testing before main: scripts/board.sh's pull request steps.

/next leaves each issue's pull request open, and only a card the designer
moved to Done gets merged (the testing-before-main work). These tests run
the real script with stand-ins for `gh` and `git` that serve a mixed board
and a list of open pull requests, and record every call:

- to-merge lists only this repo's cards in Done that have an open pull
  request; close-done only closes Done cards without one (merged the old
  way), and leaves the others for the merge step;
- merge acts only on a card in Done, only into main, only when GitHub's
  branch is the one the quick check passed on; a pull request built on an
  unmerged branch waits for that one, and is pointed at main once it merges;
- pr-open opens one pull request per issue, from issue-N, never with words
  that would close the issue on merge.

Nothing here talks to GitHub.

Run: python3 -m unittest tests.test_board_pull_requests
"""

import json
import os
import subprocess
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SCRIPT = os.path.join(ROOT, "scripts", "board.sh")
with open(os.path.join(ROOT, ".claude", "board.json"), encoding="utf-8") as f:
    BOARD_SETTINGS = json.load(f)
REPO = BOARD_SETTINGS["repo"]
OTHER = f"{BOARD_SETTINGS['owner']}/enamel"


def card(item_id, repo, number, status, title="An invented issue"):
    content = {"number": number, "repository": repo, "type": "Issue"} if repo else {"type": "DraftIssue"}
    return {"id": item_id, "content": content, "status": status, "title": title, "labels": []}


def pr(number, issue, base="main", cross=False, bundle=()):
    body = "".join(f"Refs #{m}\n" for m in (issue, *bundle))
    return {"number": number, "headRefName": f"issue-{issue}", "baseRefName": base, "body": body,
            "url": f"https://github.com/{REPO}/pull/{number}", "isCrossRepository": cross}


BOARD = {"items": [
    card("M1", REPO, 40, "Done"),               # tested: its pull request waits to merge
    card("M2", REPO, 41, "Done"),               # merged the old way: no pull request
    card("M3", REPO, 42, "Ready for testing"),  # not tested yet: never merged
    card("M4", REPO, 43, "Done"),               # built on issue-40's branch
    card("K1", OTHER, 44, "Done"),              # Enamel's card in Done
    card("D1", None, None, "Done"),             # a draft card
    card("M5", REPO, 46, "Done"),               # a bundle with 47: both tested
    card("M6", REPO, 47, "Done"),
    card("M7", REPO, 48, "Done"),               # a bundle with 49, which isn't tested yet
    card("M8", REPO, 49, "Ready for testing"),
]}
BOARD["totalCount"] = len(BOARD["items"])

PRS = [pr(140, 40), pr(142, 42), pr(143, 43, base="issue-40"), pr(144, 44, cross=True),
       pr(146, 46, bundle=(47,)), pr(148, 48, bundle=(49,)),
       {"number": 150, "headRefName": "a-feature", "baseRefName": "main", "url": "x", "isCrossRepository": False}]

FAKE_GH = """#!/usr/bin/env python3
import json, os, sys
args = sys.argv[1:]
with open(os.environ["FAKE_LOG"], "a") as log:
    log.write("gh " + " ".join(args) + "\\n")
if args[:2] == ["project", "item-list"]:
    print(os.environ["FAKE_GH_BOARD"])
elif args[:2] == ["pr", "list"]:
    print(os.environ["FAKE_GH_PRS"])
elif args[:2] == ["pr", "view"]:
    print("0123456789abcdef")
elif args[:2] == ["pr", "create"]:
    print("https://github.com/" + os.environ["FAKE_REPO"] + "/pull/199")
elif args[:2] == ["issue", "view"] and "title" in args:
    print("An invented issue")
elif args[:2] == ["issue", "view"]:
    print(json.loads(os.environ.get("FAKE_GH_STATES", "{}")).get(args[2], "OPEN"))
"""

# git: fetch does nothing; rev-parse answers from FAKE_GIT_TIPS ("ref=sha"
# pairs); diff --quiet succeeds unless FAKE_GIT_DIFFERS is set.
FAKE_GIT = """#!/usr/bin/env python3
import os, sys
args = sys.argv[1:]
with open(os.environ["FAKE_LOG"], "a") as log:
    log.write("git " + " ".join(args) + "\\n")
if args[0] == "rev-parse":
    tips = dict(pair.split("=", 1) for pair in os.environ.get("FAKE_GIT_TIPS", "").split())
    ref = args[-1]
    if ref not in tips:
        sys.exit(1)
    print(tips[ref])
elif args[0] == "diff":
    sys.exit(1 if os.environ.get("FAKE_GIT_DIFFERS") else 0)
"""


class PullRequestSteps(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.tmp = tmp.name
        for name, body in (("gh", FAKE_GH), ("git", FAKE_GIT)):
            path = os.path.join(tmp.name, name)
            with open(path, "w") as f:
                f.write(body)
            os.chmod(path, 0o755)
        self.log = os.path.join(tmp.name, "calls.log")
        open(self.log, "w").close()
        self.env = dict(
            os.environ,
            PATH=tmp.name + os.pathsep + os.environ["PATH"],
            FAKE_LOG=self.log,
            FAKE_REPO=REPO,
            FAKE_GH_BOARD=json.dumps(BOARD),
            FAKE_GH_PRS=json.dumps(PRS),
            FAKE_GIT_TIPS="refs/heads/issue-40=aaa refs/remotes/origin/issue-40=aaa "
                          "refs/heads/issue-42=bbb refs/remotes/origin/issue-42=bbb",
        )

    def run_script(self, *args):
        return subprocess.run([SCRIPT, *args], env=self.env, capture_output=True, text=True, timeout=30)

    def calls(self, start=""):
        with open(self.log) as f:
            return [c for c in f.read().splitlines() if c.startswith(start)]

    def write(self, name, text):
        path = os.path.join(self.tmp, name)
        with open(path, "w") as f:
            f.write(text)
        return path

    def message(self, number, summary="An invented summary"):
        return self.write(f"msg{number}", f"Refs #{number}: {summary}\n\nWhat changed.\n")

    # Which cards wait to merge, and which are only closed

    def test_to_merge_lists_only_this_repos_done_cards_with_an_open_pull_request(self):
        result = self.run_script("to-merge")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual([line.split("\t") for line in result.stdout.splitlines()],
                         [["40", "140", "main", "40"], ["43", "143", "issue-40", "43"],
                          ["46", "146", "main", "46,47"]])

    def test_close_done_leaves_a_card_with_an_open_pull_request_to_the_merge_step(self):
        result = self.run_script("close-done")
        self.assertEqual(result.returncode, 0, result.stderr)
        closes = self.calls("gh issue close")
        self.assertEqual([c.split()[3] for c in closes], ["41"])
        self.assertIn("#" "40 waits for the merge step", result.stdout)
        # A bundle's other issues have no pull request of their own, and wait too.
        self.assertIn("#" "47 waits for the merge step", result.stdout)
        self.assertIn("#" "48 waits for the merge step", result.stdout)
        self.assertFalse(self.calls("gh pr merge"))

    # Merging

    def test_merge_squashes_a_done_card_into_main_and_closes_the_issue(self):
        result = self.run_script("merge", "40", self.message(40))
        self.assertEqual(result.returncode, 0, result.stderr)
        merges = self.calls("gh pr merge")
        self.assertEqual(len(merges), 1)
        self.assertIn(f"gh pr merge 140 --repo {REPO} --squash --match-head-commit aaa", merges[0])
        self.assertIn("--subject Refs #" "40: An invented summary", merges[0])
        self.assertIn("--body What changed.", merges[0])
        closes = self.calls("gh issue close")
        self.assertEqual(len(closes), 1)
        self.assertTrue(closes[0].startswith(f"gh issue close 40 --repo {REPO} --comment Merged into main"))
        self.assertIn("0123456", closes[0])

    def test_merge_points_the_pull_request_built_on_it_at_main(self):
        self.assertEqual(self.run_script("merge", "40", self.message(40)).returncode, 0)
        edits = self.calls("gh pr edit")
        self.assertEqual(edits, [f"gh pr edit 143 --repo {REPO} --base main"])

    def test_a_pull_request_built_on_an_unmerged_branch_waits(self):
        result = self.run_script("merge", "43", self.message(43))
        self.assertEqual(result.returncode, 2)
        self.assertIn("built on issue-40, which isn't merged yet", result.stderr)
        self.assertFalse(self.calls("gh pr merge"))
        self.assertFalse(self.calls("gh issue close"))

    def test_merge_never_touches_a_card_outside_done(self):
        result = self.run_script("merge", "42", self.message(42))
        self.assertEqual(result.returncode, 2)
        self.assertIn("not in Done", result.stderr)
        self.assertFalse(self.calls("gh pr merge"))
        self.assertFalse(self.calls("gh issue close"))

    def test_merge_never_touches_another_repos_card(self):
        result = self.run_script("merge", "44", self.message(44))
        self.assertEqual(result.returncode, 2)
        self.assertFalse(self.calls("gh pr merge"))

    def test_a_done_card_with_no_pull_request_is_not_merged(self):
        result = self.run_script("merge", "41", self.message(41))
        self.assertEqual(result.returncode, 2)
        self.assertIn("no open pull request", result.stderr)
        self.assertFalse(self.calls("gh pr merge"))

    def test_merge_refuses_when_githubs_branch_is_not_the_checked_one(self):
        self.env["FAKE_GIT_TIPS"] = "refs/heads/issue-40=aaa refs/remotes/origin/issue-40=zzz"
        result = self.run_script("merge", "40", self.message(40))
        self.assertEqual(result.returncode, 2)
        self.assertIn("push it first", result.stderr)
        self.assertFalse(self.calls("gh pr merge"))

    def test_merge_needs_the_one_commit_message_for_this_issue(self):
        for text in ("Refs #" "41: the wrong issue\n", "An invented summary\n", "Refs #" "40:\n"):
            result = self.run_script("merge", "40", self.write("bad", text))
            self.assertEqual(result.returncode, 2, text)
        self.assertFalse(self.calls("gh pr merge"))

    # Opening

    def test_pr_open_opens_one_from_the_issue_branch_titled_like_the_issue(self):
        body = self.write("body", "Refs #" "45\n\nTry the branch issue-45.\n")
        result = self.run_script("pr-open", "45", "main", body)
        self.assertEqual(result.returncode, 0, result.stderr)
        creates = self.calls("gh pr create")
        self.assertEqual(len(creates), 1)
        self.assertIn(f"--repo {REPO} --head issue-45 --base main --title An invented issue", creates[0])

    def test_pr_open_on_an_unmerged_branch_targets_that_branch(self):
        body = self.write("body", "Refs #" "45\n")
        self.assertEqual(self.run_script("pr-open", "45", "issue-40", body).returncode, 0)
        self.assertIn("--base issue-40", self.calls("gh pr create")[0])

    def test_pr_open_gives_the_one_already_open(self):
        body = self.write("body", "Refs #" "40\n")
        result = self.run_script("pr-open", "40", "main", body)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout.strip(), f"https://github.com/{REPO}/pull/140")
        self.assertFalse(self.calls("gh pr create"))

    def test_pr_open_never_closes_the_issue_by_itself(self):
        for text in ("Closes #" "45\n", "Refs #" "45\nFixes #" "45\n", "Refs #" "4\n", "Refs #" "456\n"):
            result = self.run_script("pr-open", "45", "main", self.write("body", text))
            self.assertEqual(result.returncode, 2, text)
        self.assertFalse(self.calls("gh pr create"))

    def test_pr_open_needs_main_or_another_issue_branch(self):
        body = self.write("body", "Refs #" "45\n")
        for base in ("release", "issue-45", "issue-x"):
            self.assertEqual(self.run_script("pr-open", "45", base, body).returncode, 2, base)
        self.assertFalse(self.calls("gh pr create"))

    # A bundle's pull request, merged one commit per issue

    def test_a_bundle_is_never_squashed_into_one_commit(self):
        result = self.run_script("merge", "46", self.message(46))
        self.assertEqual(result.returncode, 2)
        self.assertIn("bundle", result.stderr)
        self.assertFalse(self.calls("gh pr merge"))

    def test_pr_close_only_once_main_holds_the_branchs_files(self):
        comment = self.write("comment", "Merged into main one commit per issue.")
        self.env["FAKE_GIT_DIFFERS"] = "1"
        result = self.run_script("pr-close", "46", comment)
        self.assertEqual(result.returncode, 2)
        self.assertFalse(self.calls("gh pr close"))
        del self.env["FAKE_GIT_DIFFERS"]
        self.assertEqual(self.run_script("pr-close", "46", comment).returncode, 0)
        self.assertEqual(len(self.calls("gh pr close 146")), 1)
        self.assertEqual([c.split()[3] for c in self.calls("gh issue close")], ["46", "47"])

    def test_pr_close_waits_for_every_card_of_the_bundle(self):
        comment = self.write("comment", "Merged into main one commit per issue.")
        result = self.run_script("pr-close", "48", comment)
        self.assertEqual(result.returncode, 2)
        self.assertIn("not every card", result.stderr)
        self.assertFalse(self.calls("gh pr close"))
        self.assertFalse(self.calls("gh issue close"))

    def test_pr_finds_the_issues_own_pull_request_only(self):
        result = self.run_script("pr", "40")
        self.assertEqual(result.stdout.split("\t")[:3], ["40", "140", "main"])
        self.assertEqual(self.run_script("pr", "44").stdout, "")  # from another repository
        self.assertEqual(self.run_script("pr", "41").stdout, "")


if __name__ == "__main__":
    unittest.main()
