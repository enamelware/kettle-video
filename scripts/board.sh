#!/usr/bin/env bash
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Mario Carabotta
#
# The one way /next changes the Kettle board and progress comments, so a
# single narrow permission rule covers them (see CLAUDE.md, "How we work").
# It only ever touches this repo's issues and the Kettle project, both read
# from .claude/board.json. The board also holds other repositories' issues
# (Enamel): this script never lists, reads or moves those. A card counts
# as this repo's only when its issue lives here (GitHub's own Repository
# field); draft cards with no issue are left out too.
#
#   scripts/board.sh list                     this repo's cards: number, status, labels, title
#   scripts/board.sh add N                    put issue N on the board (no-op if there)
#   scripts/board.sh status N "Ready for dev" move issue N's card to that column
#   scripts/board.sh label N add|remove NAME  add or remove a label on issue N
#   scripts/board.sh progress N               print issue N's progress comment
#   scripts/board.sh progress N FILE          create or update it from FILE
#   scripts/board.sh close-done               close every open issue of this repo whose card is in Done
#                                             and has no open pull request (merged the old way)
#
# Pull requests (testing before main, the handbook's operations skill): an
# issue's pull request is always the one from its own branch, issue-N.
#   scripts/board.sh pr N                     print issue N's open pull request: issue, number, base,
#                                             address, the issues it covers
#   scripts/board.sh pr-open N BASE FILE      open it from issue-N into BASE (main or issue-M), titled
#                                             like the issue, body from FILE (with "Refs #N", never
#                                             "Closes"); prints the address of the one already open
#   scripts/board.sh to-merge                 this repo's open pull requests whose cards are all in
#                                             Done: issue, pull request, base, the issues it covers
#                                             (a bundle's body has a "Refs #M" line per issue)
#   scripts/board.sh merge N FILE             squash-merge issue N's pull request into main (card in
#                                             Done, base main, GitHub's branch the same as the local
#                                             one), with FILE as the one commit's message (first line
#                                             "Refs #N: <summary>"); points the pull requests built on
#                                             issue-N at main, then closes the issue (never a bundle)
#   scripts/board.sh pr-close N FILE          a bundle, pushed to main one commit per issue: close
#                                             its pull request with FILE as the comment, then every
#                                             issue it covers, once all their cards are in Done and
#                                             main on GitHub holds the same files
#
# A progress comment starts with the line <!-- kettle-progress -->; FILE must
# start with it too. There is only ever one per issue: it is edited in place.

set -euo pipefail
cd "$(dirname "$0")/.."

MARKER="<!-- kettle-progress -->"

# Values from .claude/board.json, by key path (e.g. statusOptions.Building).
board() {
    python3 -c '
import json, sys
value = json.load(open(".claude/board.json"))
for key in sys.argv[1].split("."):
    value = value.get(key) if isinstance(value, dict) else None
if value is None:
    sys.exit(1)
print(value)
' "$1"
}

REPO="$(board repo)"
OWNER="$(board owner)"
NUMBER="$(board projectNumber)"

fail() { echo "board.sh: $*" >&2; exit 2; }

issue_number() {
    [[ "$1" =~ ^[0-9]+$ ]] || fail "not an issue number: $1"
}

items_json() {
    gh project item-list "$NUMBER" --owner "$OWNER" --format json --limit 1000
}

# This repo's cards on the board, one per line: card ID, issue number,
# status, labels (comma-separated) and title. The one place the rule lives:
# a card counts only when its issue lives in this repo (GitHub's own
# Repository field); other repositories' cards (Enamel) and draft cards,
# which have no issue, are left out. Every command that reads the board's
# card list goes through here.
our_cards() {
    items_json | python3 -c '
import json, sys
repo = sys.argv[1]
for item in json.load(sys.stdin)["items"]:
    content = item.get("content") or {}
    if content.get("repository") != repo or not content.get("number"):
        continue  # another repository (Enamel) or a draft card
    labels = ",".join(item.get("labels") or [])
    print(item["id"], content["number"], item.get("status"), labels, item.get("title"), sep="\t")
' "$REPO"
}

# The card ID of issue N on the board (only cards from this repo). The board's
# card list can take a minute or more to include a card that was just added
# (the board script fix), so when the list doesn't have it, ask through the issue itself, which
# is up to date at once. Both ways only ever find this repo's issue. awk reads
# the whole list (no early exit), so the list is never cut short.
item_id() {
    our_cards | awk -F'\t' -v n="$1" '!found && $2 == n { print $1; found = 1 } END { exit !found }' \
        || issue_card_id "$1" || fail "issue #$1 is not on the board"
}

# The card ID of issue N on the board, read from the issue's own list of cards.
issue_card_id() {
    gh api graphql -F owner="${REPO%%/*}" -F name="${REPO#*/}" -F number="$1" -f query='
query($owner: String!, $name: String!, $number: Int!) {
  repository(owner: $owner, name: $name) {
    issue(number: $number) {
      projectItems(first: 50) {
        nodes { id project { number owner { ... on User { login } ... on Organization { login } } } }
      }
    }
  }
}' 2>/dev/null | python3 -c '
import json, sys
project, owner = int(sys.argv[1]), sys.argv[2]
try:
    answer = json.load(sys.stdin)
except ValueError:
    sys.exit(1)  # no answer, e.g. no network
issue = ((answer.get("data") or {}).get("repository") or {}).get("issue") or {}
for node in (issue.get("projectItems") or {}).get("nodes") or []:
    board = node.get("project") or {}
    if board.get("number") == project and (board.get("owner") or {}).get("login") == owner:
        print(node["id"])
        sys.exit(0)
sys.exit(1)
' "$NUMBER" "$OWNER"
}

# This repo's open pull requests from issue branches, one per line:
# issue number, pull request number, base branch, address, and the issues it
# covers (the branch's own issue, then every other "Refs #M" in its body: a
# bundle), comma-separated.
open_prs() {
    gh pr list --repo "$REPO" --state open --limit 200 \
        --json number,headRefName,baseRefName,url,isCrossRepository,body | python3 -c '
import json, re, sys
for pr in json.load(sys.stdin):
    match = re.fullmatch(r"issue-(\d+)", pr.get("headRefName") or "")
    if match and not pr.get("isCrossRepository"):
        covers = [match.group(1)]
        for m in re.findall(r"\bRefs #(\d+)\b", pr.get("body") or ""):
            if m not in covers:
                covers.append(m)
        print(match.group(1), pr["number"], pr["baseRefName"], pr["url"], ",".join(covers), sep="\t")
'
}

# Issue N's open pull request (one line, as open_prs), or nothing.
issue_pr() {
    open_prs | awk -F'\t' -v n="$1" '$1 == n { print; exit }'
}

# Whether every issue in a comma-separated list has its card in Done.
all_done() {
    local cards="$1" m
    for m in ${2//,/ }; do
        printf '%s\n' "$cards" | grep -qx "$m" || return 1
    done
}

# This repo's issue numbers whose cards are in Done.
done_cards() {
    our_cards | awk -F'\t' '$3 == "Done" { print $2 }'
}

in_done() {
    done_cards | grep -qx "$1"
}

progress_comment_id() {
    gh api "repos/$REPO/issues/$1/comments" --paginate \
        --jq ".[] | select(.body | startswith(\"$MARKER\")) | .id" | head -n 1
}

case "${1:-}" in
    list)
        our_cards | cut -f2-
        ;;
    add)
        [ "$#" -eq 2 ] || fail "usage: board.sh add N"
        issue_number "$2"
        gh project item-add "$NUMBER" --owner "$OWNER" \
            --url "https://github.com/$REPO/issues/$2" >/dev/null
        echo "#$2 is on the board"
        ;;
    status)
        [ "$#" -eq 3 ] || fail 'usage: board.sh status N "Column name"'
        issue_number "$2"
        option="$(board "statusOptions.$3")" || fail "no column called \"$3\""
        item="$(item_id "$2")"
        gh project item-edit --project-id "$(board projectId)" --id "$item" \
            --field-id "$(board statusFieldId)" --single-select-option-id "$option" >/dev/null
        echo "#$2 moved to $3"
        ;;
    label)
        [ "$#" -eq 4 ] || fail "usage: board.sh label N add|remove NAME"
        issue_number "$2"
        [[ "$4" =~ ^[A-Za-z0-9:_.\ -]+$ ]] || fail "not a label name: $4"
        case "$3" in
            add) gh issue edit "$2" --repo "$REPO" --add-label "$4" >/dev/null ;;
            remove) gh issue edit "$2" --repo "$REPO" --remove-label "$4" >/dev/null ;;
            *) fail "label: say add or remove" ;;
        esac
        echo "#$2 label $3: $4"
        ;;
    progress)
        [ "$#" -eq 2 ] || [ "$#" -eq 3 ] || fail "usage: board.sh progress N [FILE]"
        issue_number "$2"
        id="$(progress_comment_id "$2")"
        if [ "$#" -eq 2 ]; then
            [ -n "$id" ] || fail "issue #$2 has no progress comment yet"
            gh api "repos/$REPO/issues/comments/$id" --jq .body
            exit 0
        fi
        [ -f "$3" ] || fail "no such file: $3"
        [ "$(head -n 1 "$3")" = "$MARKER" ] || fail "the file must start with $MARKER"
        if [ -n "$id" ]; then
            gh api -X PATCH "repos/$REPO/issues/comments/$id" -F "body=@$3" --jq .html_url
        else
            gh issue comment "$2" --repo "$REPO" --body-file "$3"
        fi
        ;;
    close-done)
        [ "$#" -eq 1 ] || fail "usage: board.sh close-done"
        cards="$(done_cards)"
        waiting="$(open_prs | cut -f5 | tr ',' '\n')"
        closed=0
        for n in $cards; do
            if printf '%s\n' "$waiting" | grep -qx "$n"; then
                echo "#$n waits for the merge step (a pull request for it is open)"
                continue
            fi
            [ "$(gh issue view "$n" --repo "$REPO" --json state --jq .state)" = "OPEN" ] || continue
            gh issue close "$n" --repo "$REPO" \
                --comment "Closed by /next: its card is in Done but the issue was still open." >/dev/null
            echo "#$n closed (its card is in Done)"
            closed=$((closed + 1))
        done
        echo "close-done: $closed closed"
        ;;
    pr)
        [ "$#" -eq 2 ] || fail "usage: board.sh pr N"
        issue_number "$2"
        issue_pr "$2"
        ;;
    pr-open)
        [ "$#" -eq 4 ] || fail "usage: board.sh pr-open N BASE FILE"
        issue_number "$2"
        [ "$3" = "main" ] || [[ "$3" =~ ^issue-[0-9]+$ ]] || fail "the base must be main or issue-M: $3"
        [ "$3" != "issue-$2" ] || fail "issue-$2 can't be built on itself"
        [ -f "$4" ] || fail "no such file: $4"
        grep -q "Refs #$2\b" "$4" || fail "the body must say Refs #$2"
        ! grep -qiE "\b(close[sd]?|fix(e[sd])?|resolve[sd]?) #[0-9]+" "$4" \
            || fail "the body must not close an issue (only the merge step does)"
        existing="$(issue_pr "$2")"
        if [ -n "$existing" ]; then
            printf '%s\n' "$existing" | cut -f4
            exit 0
        fi
        title="$(gh issue view "$2" --repo "$REPO" --json title --jq .title)"
        gh pr create --repo "$REPO" --head "issue-$2" --base "$3" --title "$title" --body-file "$4"
        ;;
    to-merge)
        [ "$#" -eq 1 ] || fail "usage: board.sh to-merge"
        cards="$(done_cards)"
        open_prs | while IFS=$'\t' read -r n pr base url covers; do
            if all_done "$cards" "$covers"; then
                printf '%s\t%s\t%s\t%s\n' "$n" "$pr" "$base" "$covers"
            fi
        done
        ;;
    merge)
        [ "$#" -eq 3 ] || fail "usage: board.sh merge N FILE"
        issue_number "$2"
        [ -f "$3" ] || fail "no such file: $3"
        subject="$(head -n 1 "$3")"
        [[ "$subject" == "Refs #$2: "?* ]] || fail "the message must start with \"Refs #$2: <summary>\""
        in_done "$2" || fail "issue #$2's card is not in Done; nothing merged"
        line="$(issue_pr "$2")"
        [ -n "$line" ] || fail "issue #$2 has no open pull request"
        pr="$(printf '%s\n' "$line" | cut -f2)"
        base="$(printf '%s\n' "$line" | cut -f3)"
        [ "$(printf '%s\n' "$line" | cut -f5)" = "$2" ] \
            || fail "issue #$2's pull request is a bundle; it lands one commit per issue (pr-close)"
        [ "$base" = "main" ] || fail "issue #$2 is built on $base, which isn't merged yet; nothing merged"
        git fetch --quiet origin
        local_tip="$(git rev-parse --verify --quiet "refs/heads/issue-$2")" || fail "no local branch issue-$2"
        [ "$local_tip" = "$(git rev-parse "refs/remotes/origin/issue-$2")" ] \
            || fail "issue-$2 on GitHub differs from the local branch; push it first"
        gh pr merge "$pr" --repo "$REPO" --squash --match-head-commit "$local_tip" \
            --subject "$subject" --body "$(tail -n +2 "$3" | sed '/./,$!d')"
        commit="$(gh pr view "$pr" --repo "$REPO" --json mergeCommit --jq .mergeCommit.oid)"
        open_prs | while IFS=$'\t' read -r n other b url covers; do
            [ "$b" = "issue-$2" ] || continue
            gh pr edit "$other" --repo "$REPO" --base main >/dev/null
            echo "pull request #$other (issue #$n) now points at main"
        done
        gh issue close "$2" --repo "$REPO" \
            --comment "Merged into main by /next as ${commit:0:7}, from pull request #$pr." >/dev/null
        echo "#$2 merged as ${commit:0:7} and closed"
        ;;
    pr-close)
        [ "$#" -eq 3 ] || fail "usage: board.sh pr-close N FILE"
        issue_number "$2"
        [ -f "$3" ] || fail "no such file: $3"
        line="$(issue_pr "$2")"
        [ -n "$line" ] || fail "issue #$2 has no open pull request"
        covers="$(printf '%s\n' "$line" | cut -f5)"
        all_done "$(done_cards)" "$covers" || fail "not every card of $covers is in Done; nothing closed"
        git fetch --quiet origin
        git diff --quiet origin/main "refs/remotes/origin/issue-$2" \
            || fail "main on GitHub doesn't hold issue-$2's files yet; nothing closed"
        gh pr close "$(printf '%s\n' "$line" | cut -f2)" --repo "$REPO" --comment "$(cat "$3")" >/dev/null
        echo "pull request for #$2 closed"
        for m in ${covers//,/ }; do
            [ "$(gh issue view "$m" --repo "$REPO" --json state --jq .state)" = "OPEN" ] || continue
            gh issue close "$m" --repo "$REPO" \
                --comment "Merged into main by /next, one commit per issue (Refs #$m)." >/dev/null
            echo "#$m closed"
        done
        ;;
    *)
        fail "usage: board.sh list | add N | status N COLUMN | label N add|remove NAME | progress N [FILE] | close-done | pr N | pr-open N BASE FILE | to-merge | merge N FILE | pr-close N FILE"
        ;;
esac
