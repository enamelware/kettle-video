# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Mario Carabotta

"""Finding a file in the saved library (the shared lookup work): the one
walk over a folder's saved films or shows with their files, and the
lookups built on it (Continue watching, and the Movies list's play by ID),
each keeping its own small rule. Invented titles, a saved library built
by hand, no real video files.

Run from the repo root:  python3 -m unittest tests.test_saved_lookup -v
"""

import tempfile
import unittest

from backend import continue_watching as cw
from backend import library_index
from tests.test_continue_watching import AVAILABLE, FILMS, INDEX, ROOTS, SHOW, SPLIT, library, movie


class MoviePlayPathTest(unittest.TestCase):
    """The Movies list's play by ID: its first part still there, else its
    first part; the first saved film with that ID and at least one part."""

    def play(self, index, movie_id):
        return library_index.movie_play_path(index, ROOTS["movies"], movie_id)

    def test_first_part_missing_plays_the_next_one(self):
        split = movie("Split", "Split Film", [("Part 1", "Split/a.mkv"), ("Part 2", "Split/b.mkv")],
                      part_status=(0, "missing"))
        self.assertEqual(self.play(library([split]), split["id"]), "Split/b.mkv")

    def test_every_part_missing_plays_the_first(self):
        split = movie("Split", "Split Film", [("Part 1", "Split/a.mkv"), ("Part 2", "Split/b.mkv")],
                      status="missing", part_status=(0, "missing"))
        split["parts"][1]["status"] = "missing"
        self.assertEqual(self.play(library([split]), split["id"]), "Split/a.mkv")

    def test_a_film_with_no_parts_gives_way_to_the_next_with_its_id(self):
        empty = movie("Twin", "Twin Film", [])
        twin = movie("Twin", "Twin Film", [("", "Twin/b.mkv")])
        later = movie("Twin", "Twin Film", [("", "Twin/c.mkv")])
        self.assertEqual(self.play(library([empty, twin, later]), twin["id"]), "Twin/b.mkv")

    def test_whole_library(self):
        self.assertEqual(self.play(INDEX, FILMS[2]["id"]), FILMS[2]["parts"][0]["path"])
        self.assertEqual(self.play(INDEX, SPLIT["id"]), "Split/Split.cd1.mkv")
        self.assertIsNone(self.play(INDEX, SHOW["id"]))
        self.assertIsNone(library_index.movie_play_path(INDEX, ROOTS["tv"], FILMS[0]["id"]))


class ContinueLookupTest(unittest.TestCase):
    """Continue watching finds a stop by file alone, but a tile by its
    item's ID first, then the file inside that item."""

    def test_a_stop_belongs_to_the_first_saved_item_holding_the_file(self):
        first = movie("One", "One Film", [("", "Shared/a.mkv")])
        second = movie("Two", "Two Film", [("", "Shared/a.mkv")])
        target = cw.locate(library([first, second]), ROOTS, "movies", "Shared/a.mkv")
        self.assertEqual(target, {"key": first["id"], "kind": "movie", "source": "movies"})
        self.assertEqual(cw.play_title(library([first, second]), ROOTS, "movies", "Shared/a.mkv"), "One Film")

    def test_an_episode_belongs_to_its_show(self):
        self.assertEqual(cw.locate(INDEX, ROOTS, "tv", "Show/Specials/sp3.mkv"),
                         {"key": SHOW["id"], "kind": "episode", "source": "tv"})

    def test_a_tile_whose_file_moved_to_another_film_is_gone(self):
        with tempfile.TemporaryDirectory() as tmp:
            store = cw.ContinueWatching(tmp, ROOTS.values(), lambda line: None)
            first = movie("One", "One Film", [("", "One/a.mkv")])
            target = cw.locate(library([first]), ROOTS, "movies", "One/a.mkv")
            store.record_stop(target, "One/a.mkv", {"position": 600.0, "duration": 3600.0}, None, 1000.0)
            self.assertEqual([i["name"] for i in store.items(library([first]), ROOTS, AVAILABLE)], ["One Film"])
            moved = movie("Two", "Two Film", [("", "One/a.mkv")])
            emptied = movie("One", "One Film", [("", "One/b.mkv")])
            self.assertEqual(store.items(library([emptied, moved]), ROOTS, AVAILABLE), [])
            self.assertEqual(store.prune(library([emptied, moved]), ROOTS), 1)


if __name__ == "__main__":
    unittest.main()
