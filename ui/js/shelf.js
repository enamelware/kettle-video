// SPDX-License-Identifier: GPL-3.0-or-later
// Copyright (C) 2026 Mario Carabotta

import { movement } from "./motion.js";

// The Continue watching shelf (the moving shelf work): the tile focused last
// is the large one and stands in the first place, the row moving under it. At
// the row's end the row stops, so there the tile stands further right.
//
// The page is always laid out as it ends up: the sizes and the row's place
// change at once, and the tiles are then drawn gliding from where they were
// seen. So a press halfway through a movement only starts a new glide, and
// nothing can queue up or end in the wrong place.

// A tile's parts that are drawn at its size: its frame, and the ring over it.
function sizedParts(tile) {
  return [[tile.querySelector(".continue-frame")], [tile, "::after"]];
}

// Where a tile is seen in the row and how wide, halfway through a glide too.
// Enamel's own growth of the focused tile is left out: it adds to this.
function seen(tile, row) {
  const shift = parseFloat(getComputedStyle(tile).translate) || 0;
  const scale = parseFloat(getComputedStyle(tile.querySelector(".continue-frame")).scale) || 1;
  return { left: tile.offsetLeft - row.scrollLeft + shift, width: tile.offsetWidth * scale };
}

function setLarge(tile, large) {
  tile.classList.toggle("en-tile--large", large);
  tile.dataset.size = large ? "large" : "small";
}

export function createShelf(row) {
  let glides = [];

  function current() {
    return row.querySelector('.continue-tile[data-size="large"]');
  }

  // Makes a tile the large one, in its place. smooth: the tiles glide there.
  function show(tile, smooth = false) {
    const tiles = [...row.children];
    const how = smooth ? movement() : null;
    const before = how ? tiles.map((t) => seen(t, row)) : [];
    for (const glide of glides) glide.cancel();
    glides = [];
    for (const t of tiles) setLarge(t, t === tile);
    // The browser stops it at the row's end.
    row.scrollLeft = tile.offsetLeft - tiles[0].offsetLeft;
    before.forEach((was, i) => {
      const now = seen(tiles[i], row);
      const shift = was.left - now.left;
      const scale = was.width / now.width;
      if (Math.abs(shift) >= 1) glides.push(tiles[i].animate({ translate: [`${shift}px 0`, "0 0"] }, how));
      if (Math.abs(scale - 1) < 0.01) return;
      for (const [part, pseudoElement] of sizedParts(tiles[i])) {
        glides.push(part.animate({ scale: [String(scale), "1"] }, { ...how, pseudoElement }));
      }
    });
  }

  // The row shows again, or is wider or narrower: its place is worked out again.
  new ResizeObserver(() => {
    const tile = current();
    if (tile && row.clientWidth > 0) show(tile);
  }).observe(row);

  return { show, current };
}
