# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Mario Carabotta

"""Pull requests only through the board script (the pull-requests-through-the-
script work).

A session that types a `gh pr` command that changes a pull request, or a
`gh api` call that writes to one, is refused by `.claude/settings.json`; it
is never only asked about or allowed. Reading pull requests stays allowed.
The board script still opens, retargets, merges and closes them: the rules
match only the command a session types, never the `gh` calls inside a
script (tests/test_board_pull_requests.py, with a stand-in gh).

Rules are matched as tests/test_agent_guard.py matches them: the rule's
pattern, with or without the space before a star.

Run: scripts/test.sh unit tests.test_pr_permissions
"""

import fnmatch
import json
import os
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

CHANGING = [
    "gh pr create --head issue-5 --base main --title x --body-file b.md",
    "gh pr create",
    "gh pr merge 42 --squash",
    "gh pr edit 42 --base main",
    "gh pr close 42",
    "gh pr reopen 42",
    "gh pr ready 42",
    "gh pr review 42 --approve",
    "gh pr comment 42 --body hi",
    "gh pr checkout 42",
    "gh pr lock 42",
    "gh pr unlock 42",
    "gh pr revert 42",
    "gh pr update-branch 42",
    "gh api repos/enamelware/kettle-video/pulls -X POST -f title=x",
    "gh api -X PATCH repos/enamelware/kettle-video/pulls/42 -f base=main",
    "gh api repos/enamelware/kettle-video/pulls/42/merge --method PUT",
    "gh api --method PUT repos/enamelware/kettle-video/pulls/42/merge",
    "gh api repos/enamelware/kettle-video/pulls -F title=x",
    "gh api repos/enamelware/kettle-video/pulls --input body.json",
    "gh api graphql -f query='mutation { mergePullRequest(input: {}) { clientMutationId } }'",
]

STILL_ALLOWED = [
    "gh pr list --head issue-5 --state all",
    "gh pr view 42 --json title,body",
    "gh pr diff 42",
    "gh api repos/enamelware/kettle-video/pulls/42",
    "gh api repos/enamelware/kettle-video/pulls/42/files",
    "gh api repos/enamelware/kettle-video/pulls --jq '.[].number'",
    "scripts/board.sh pr-open 5 main body.md",
    "scripts/board.sh merge 5 message.md",
]


def rules(kind):
    with open(os.path.join(ROOT, ".claude", "settings.json"), encoding="utf-8") as f:
        permissions = json.load(f)["permissions"]
    return [r[5:-1] for r in permissions.get(kind, []) if r.startswith("Bash(")]


def matches(command, rule):
    return fnmatch.fnmatchcase(command, rule) or fnmatch.fnmatchcase(command, rule.replace(" *", "*"))


def decision(command):
    """deny beats ask, ask beats allow; None when no rule matches."""
    for kind in ("deny", "ask", "allow"):
        if any(matches(command, rule) for rule in rules(kind)):
            return kind
    return None


class PullRequestRules(unittest.TestCase):

    def test_changing_a_pull_request_is_refused(self):
        for command in CHANGING:
            with self.subTest(command=command):
                self.assertEqual(decision(command), "deny")

    def test_no_changing_gh_pr_command_is_only_asked_or_allowed(self):
        # Deny wins anyway, but a leftover ask or allow rule would come
        # back the moment a deny rule is loosened. (gh api keeps its broad
        # rules on purpose: reading is allowed, and every other write asks.)
        for kind in ("ask", "allow"):
            for rule in rules(kind):
                for command in [c for c in CHANGING if c.startswith("gh pr ")]:
                    with self.subTest(rule=f"{kind}: Bash({rule})", command=command):
                        self.assertFalse(matches(command, rule))

    def test_reading_pull_requests_and_the_board_script_stay_allowed(self):
        for command in STILL_ALLOWED:
            with self.subTest(command=command):
                self.assertEqual(decision(command), "allow")


if __name__ == "__main__":
    unittest.main()
