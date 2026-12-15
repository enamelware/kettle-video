# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Mario Carabotta

"""Copy the files of one Enamel git tag into vendor/enamel/ (the pinned tag work).

Run from anywhere:  python3 tools/update_enamel.py TAG

TAG is one of Enamel's release tags, such as v0.15.0. The script asks GitHub
which commit the tag points to, downloads the files Kettle Video uses at that
commit, and replaces vendor/enamel/ with them, unchanged. A branch name, a
commit or a tag that doesn't exist is refused.

ENAMEL_PIN at the repo's root records the tag and its commit, in one place.
Run again for the pinned tag, the script refuses if the tag now points to a
different commit. All or nothing: the copy and the pin change only once every
file has arrived, and both stay as they were when anything fails.

This script goes online, and only when a person runs it, in an "Update Enamel
to <version>" issue. The app never calls it. It needs no sign-in and sends none.
"""

from __future__ import annotations

import http.client
import json
import os
import re
import shutil
import sys
import tempfile
import urllib.error
import urllib.request
from pathlib import Path

API = "https://api.github.com/repos/enamelware/enamel"
VENDOR_DIR = Path(__file__).resolve().parent.parent / "vendor" / "enamel"
PIN_FILE = Path(__file__).resolve().parent.parent / "ENAMEL_PIN"
# The files Kettle Video takes from Enamel, at the same paths in both places.
# LICENSE and NOTICE.md must come with every copy (Enamel is MIT).
FILES = (
    "tokens/enamel.css",
    "components/enamel-components.css",
    "components/enamel-components.js",
    "DESIGN.md",
    "LICENSE",
    "NOTICE.md",
    "MIGRATION.md",
)
PIN_COMMENT = """\
# The Enamel release Kettle Video has adopted: its git tag, then the commit
# the tag points to. The copy in vendor/enamel/ holds that commit's files,
# and this is the only place the version is recorded.
# Changed only by tools/update_enamel.py, in an "Update Enamel to <version>" issue.
"""
_TAG = re.compile(r"v\d+\.\d+\.\d+")
_COMMIT = re.compile(r"[0-9a-f]{40}")
_TIMEOUT = 30  # seconds, for each request


class Refused(Exception):
    """Why nothing was changed, in plain words."""


def read_pin(pin: Path | None = None) -> tuple[str, str | None]:
    """The adopted release's tag and commit: ENAMEL_PIN's lines that aren't comments.

    The commit is None in a pin written before commits were recorded.
    """
    pin = pin or PIN_FILE
    lines = [line.strip() for line in pin.read_text(encoding="utf-8").splitlines()]
    values = [line for line in lines if line and not line.startswith("#")]
    if (len(values) not in (1, 2) or not _TAG.fullmatch(values[0])
            or not all(_COMMIT.fullmatch(value) for value in values[1:])):
        raise ValueError(f"{pin.name} must hold one release tag, such as v0.15.0, then its commit")
    return values[0], values[1] if len(values) == 2 else None


def pinned_version(pin: Path | None = None) -> str:
    """The adopted release's version: v0.15.0 is 0.15.0."""
    return read_pin(pin)[0].removeprefix("v")


def _get(path: str, accept: str) -> bytes:
    request = urllib.request.Request(f"{API}/{path}", headers={"Accept": accept})
    with urllib.request.urlopen(request, timeout=_TIMEOUT) as response:
        return response.read()


def _get_object(path: str) -> dict:
    """What a tag (or a tag object) points to: its "type" and "sha"."""
    return json.loads(_get(path, "application/vnd.github+json"))["object"]


def tag_commit(tag: str) -> str:
    """The commit a tag points to on GitHub."""
    if not _TAG.fullmatch(tag):
        raise Refused(f"{tag} isn't a release tag, such as v0.15.0")
    try:
        target = _get_object(f"git/ref/tags/{tag}")
    except urllib.error.HTTPError as exc:
        if exc.code == 404:
            raise Refused(f"Enamel has no tag {tag}") from exc
        raise
    if target["type"] == "tag":  # an annotated tag: an object that names the commit
        target = _get_object(f"git/tags/{target['sha']}")
    if target["type"] != "commit" or not _COMMIT.fullmatch(target["sha"]):
        raise Refused(f"Enamel's tag {tag} doesn't point to a commit")
    return target["sha"]


def download(tag: str, commit: str) -> dict[str, bytes]:
    """Every file Kettle Video uses, as it is at the commit."""
    files = {}
    for name in FILES:
        try:
            files[name] = _get(f"contents/{name}?ref={commit}", "application/vnd.github.raw+json")
        except urllib.error.HTTPError as exc:
            if exc.code == 404:
                raise Refused(f"{name} isn't in Enamel's {tag}") from exc
            raise
    return files


def differences(files: dict[str, bytes], vendor: Path) -> list[str]:
    """What replacing the copy with these files changes, one line per file."""
    old = {path.relative_to(vendor).as_posix(): path.read_bytes()
           for path in vendor.rglob("*") if path.is_file()}
    return ([f"Added: {name}" for name in files if name not in old]
            + [f"Changed: {name}" for name in files if name in old and old[name] != files[name]]
            + [f"Removed: {name}" for name in sorted(old) if name not in files])


def replace(files: dict[str, bytes], tag: str, commit: str, vendor: Path, pin: Path) -> None:
    """Swap in the new copy and its pin together, or leave both as they were."""
    vendor.parent.mkdir(parents=True, exist_ok=True)
    # Next to the copy, so each swap is a rename on the same disk.
    work = Path(tempfile.mkdtemp(prefix=".enamel-update-", dir=vendor.parent))
    new, old, new_pin = work / "new", work / "old", work / "pin"
    try:
        for name, data in files.items():
            (new / name).parent.mkdir(parents=True, exist_ok=True)
            (new / name).write_bytes(data)
        new_pin.write_text(f"{PIN_COMMENT}{tag}\n{commit}\n", encoding="utf-8")
        had_copy = vendor.exists()
        if had_copy:
            vendor.rename(old)
        try:
            new.rename(vendor)
            os.replace(new_pin, pin)
        except BaseException:
            if vendor.exists():
                vendor.rename(new)
            if had_copy:
                old.rename(vendor)
            raise
    finally:
        shutil.rmtree(work, ignore_errors=True)


def update(tag: str, vendor: Path | None = None, pin: Path | None = None) -> tuple[str, list[str]]:
    """Make the copy and the pin those of a tag; return its commit and what changed."""
    vendor, pin = vendor or VENDOR_DIR, pin or PIN_FILE
    commit = tag_commit(tag)
    if pin.exists():
        pinned_tag, pinned_commit = read_pin(pin)
        if tag == pinned_tag and pinned_commit not in (None, commit):
            raise Refused(f"Enamel's tag {tag} has moved: ENAMEL_PIN records commit {pinned_commit}, "
                          f"and the tag now points to {commit}")
    files = download(tag, commit)
    changes = differences(files, vendor)
    replace(files, tag, commit, vendor, pin)
    return commit, changes


def main(argv: list[str]) -> int:
    if len(argv) != 2:
        print("Usage: python3 tools/update_enamel.py TAG  (for example v0.15.0)", file=sys.stderr)
        return 2
    tag = argv[1]
    try:
        commit, changes = update(tag)
    except urllib.error.HTTPError as exc:
        reason = f"GitHub answered with error {exc.code}"
        if exc.code in (403, 429):
            reason += " (it allows 60 requests an hour without signing in; try again later)"
    except (Refused, OSError, http.client.HTTPException, ValueError, KeyError, TypeError) as exc:
        reason = str(exc) or type(exc).__name__
    else:
        print(f"Pinned in ENAMEL_PIN: {tag}, commit {commit}")
        print("\n".join(changes) or "The files are the same as before.")
        return 0
    print(f"Couldn't update Enamel: {reason}. Nothing was changed.", file=sys.stderr)
    return 1


if __name__ == "__main__":
    sys.exit(main(sys.argv))
