// SPDX-License-Identifier: GPL-3.0-or-later
// Copyright (C) 2026 Mario Carabotta

import { DRAG_SCROLL } from "./drag_scroll.js";
import { movement } from "./motion.js";

// Where Home's page stands for what has the focus (the moving shelf work),
// like Gaming Mode: at its top for the Menu button and the shelf, or with the
// tabs at the top of the window for the tabs and the list. Every place is
// worked out from the layout, never from what is on screen, so it is right
// halfway through a movement too.

const stripEl = document.getElementById("tab-strip");
// Where the tabs stand on the page: they are pinned, so their own box can't say.
const tabsPlaceEl = document.getElementById("tabs-place");
const continueEl = document.getElementById("continue-watching");

function rootPadding(side) {
  return parseFloat(getComputedStyle(document.documentElement)[`scrollPadding${side}`]) || 0;
}

// The room rows show in: under the pinned tabs and above the hint bar.
export function roomTop() {
  return rootPadding("Top");
}

export function roomBottom() {
  return window.innerHeight - rootPadding("Bottom");
}

// The room an element keeps round itself when it is scrolled to.
export function marginOf(el, side) {
  return parseFloat(getComputedStyle(el)[`scrollMargin${side}`]) || 0;
}

// An element's top and bottom on the page.
function onPage(el) {
  const box = el.getBoundingClientRect();
  return { top: box.top + window.scrollY, bottom: box.bottom + window.scrollY };
}

// The same for a part of a tile, as laid out: a tile grows and glides.
function laidOut(el) {
  let top = 0;
  for (let at = el; at; at = at.offsetParent) top += at.offsetTop;
  return { top, bottom: top + el.offsetHeight };
}

function tabsTop() {
  return onPage(tabsPlaceEl).top;
}

// The page's place with the tabs at the top of the window: the whole pixel
// before it, which the page reaches over a list of any length (its end is
// rounded to a whole pixel, up or down).
function tabsPlace() {
  return Math.floor(tabsTop());
}

// Whether the tabs are at the top of the window, or on their way there. In a
// short window they can also have scrolled away above it.
export function tabsAtTop() {
  return (moving ? moving.to : window.scrollY) - tabsTop() >= -1;
}

function pageEnd() {
  return Math.max(document.documentElement.scrollHeight - window.innerHeight, 0);
}

// --- Moving ---

let moving = null; // { to, clock }: the one movement there can be

function stop() {
  if (moving) moving.clock.cancel();
  moving = null;
}

function step() {
  if (!moving) return;
  const { from, to, clock } = moving;
  const share = clock.effect.getComputedTiming().progress;
  if (share === null || clock.playState === "finished") {
    stop();
    window.scrollTo(0, to);
    showPlace();
    return;
  }
  window.scrollTo(0, from + (to - from) * share);
  requestAnimationFrame(step);
}

// Takes the page there, at once or in one movement. A new place replaces the
// movement under way, from where the page is; the same place lets it finish.
function movePage(y, smooth) {
  const to = Math.min(Math.max(y, 0), pageEnd());
  // With nothing to continue, Home has one place and moves at once, as before.
  const how = smooth && !continueEl.hidden ? movement() : null;
  if (moving && how && Math.abs(moving.to - to) < 1) return;
  stop();
  const from = window.scrollY;
  if (!how || Math.abs(to - from) < 1) {
    window.scrollTo(0, to);
    showPlace();
    return;
  }
  // Nothing is drawn by it: it keeps the time and the curve for step().
  moving = { from, to, clock: document.documentElement.animate([], how) };
  if (!nameUnderTile(to)) sayNameUnderTile(false);
  requestAnimationFrame(step);
}

// --- The places ---

export function goToTop(smooth) {
  movePage(0, smooth);
}

// The tabs at the top of the window, whatever the list under them holds.
// With no shelf the page stays at its top, as near as keeps the tabs in view.
export function goToTabs(smooth) {
  movePage(continueEl.hidden ? tabsTop() + stripEl.offsetHeight - roomBottom() : tabsPlace(), smooth);
}

// The page's top, or as near to it as keeps the tile's picture, with its
// ring, wholly above the hint bar. In a short window that can leave the hero's
// title out of view: the tile then says its own name (the hero work), and as
// much of that as fits comes up too.
export function goToTile(tile, smooth) {
  const frameEl = tile.querySelector(".continue-frame");
  const margin = marginOf(frameEl, "Bottom");
  const frame = laidOut(frameEl);
  let y = Math.max(frame.bottom + margin - roomBottom(), 0);
  if (nameUnderTile(y)) {
    const under = laidOut(tile).bottom + margin - roomBottom() - y;
    const spare = frame.top - margin - y;
    y += Math.max(Math.min(under, spare), 0);
  }
  movePage(y, smooth);
}

// A row of the list, from where the page was (before: see rowPlace) with the
// least movement that brings it into the room. The first row brings the top of
// the list with it, the last one the end of the page. With the shelf showing,
// the tabs never leave the top of the window.
export function goToRow(row, { first, last, before, smooth }) {
  const box = onPage(row);
  const top = box.top - marginOf(row, "Top") - roomTop();
  const bottom = box.bottom + marginOf(row, "Bottom") - roomBottom();
  const listTop = continueEl.hidden ? 0 : tabsPlace();
  // A row can change height with the focus (a long film title shows in full,
  // the Movies list work): the new row stays where it was.
  let y = before.page + box.top - before.row;
  if (first) y = Math.min(y, tabsPlace());
  if (last) y = pageEnd();
  y = Math.min(Math.max(y, listTop, bottom), top);
  // At once, as rows go by or a screen is put back; for a key, smoothly from
  // the hero, or with a movement to join.
  movePage(y, smooth && (moving !== null || window.scrollY < listTop - 1));
}

// Where the page and a row are, read before the focus moves to the row.
export function rowPlace(row) {
  return { page: moving ? moving.to : window.scrollY, row: onPage(row).top };
}

// --- What follows the page's place ---

// The focused tile's name is said in one place (the hero work): in the hero,
// or under the tile while the hero's title isn't wholly in view (a short
// window, or a page scrolled by hand). True when the tile says it, with the
// page at y.
function nameUnderTile(y) {
  const title = document.querySelector("#hero .hero-item[data-current] .hero-title");
  if (!title) return false;
  const box = onPage(title);
  return box.top - y < -1 || box.bottom - y > roomBottom() + 1;
}

function sayNameUnderTile(under) {
  continueEl.toggleAttribute("data-name-under-tile", under);
}

// The tabs' bar and the Movies list's letters follow the page, however it was
// moved. The tile's name waits for the end of a movement.
export function showPlace() {
  const past = window.scrollY - tabsTop();
  stripEl.toggleAttribute("data-at-top", past >= -1);
  stripEl.toggleAttribute("data-over-list", past > 1);
  if (!moving) sayNameUnderTile(nameUnderTile(window.scrollY));
}

window.addEventListener("scroll", showPlace, { passive: true });
// A finger or a wheel takes the page over.
for (const type of ["touchstart", "wheel", DRAG_SCROLL]) window.addEventListener(type, stop, { capture: true, passive: true });
