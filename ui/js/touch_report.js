// SPDX-License-Identifier: GPL-3.0-or-later
// Copyright (C) 2026 Mario Carabotta

// The touch report (the second touch look): what the first few presses of
// a launch arrived as, for one line each in the launch log, so a device where
// a finger drag doesn't scroll can say why. Numbers and fixed words only,
// never what was pressed. It only listens: nothing here changes the page.

import { DRAG_SCROLL } from "./drag_scroll.js";

// Reports for each launch: of presses, and of a pointer that moves about with
// no press at all (a finger that only moves the arrow).
const MOST_PRESSES = 8;
const MOST_MOVEMENTS = 2;
// How long after the end a report waits for the click and the last scrolling.
const SETTLE_MS = 400;
// Fewer moves than this with no press are a finger's jump, not a movement.
const LEAST_MOVES = 5;

const arrowShown = () => document.documentElement.dataset.enPointer !== "hidden";

function newReport(pointer, event, movesBefore) {
  return {
    report: {
      pointer, moves_before: movesBefore, moves: 0, across: 0, down: 0, ms: 0,
      touch_starts: 0, touch_moves: 0, end: "none", tap: false, scrolls: 0,
      app_drag: false, arrow: arrowShown(),
      touch_points: navigator.maxTouchPoints, touch_events: "ontouchstart" in window,
    },
    x: event.clientX, y: event.clientY, at: event.timeStamp, id: event.pointerId, timer: null,
  };
}

// send(report) sends one to the backend.
export function reportTouches(send) {
  let press = null;
  let movement = null;
  let movesSince = 0; // with no button held, since the last press
  let presses = 0;
  let movements = 0;

  function follow(what, event) {
    const { report } = what;
    report.moves += 1;
    report.across = Math.round(event.clientX - what.x);
    report.down = Math.round(event.clientY - what.y);
    report.ms = Math.round(event.timeStamp - what.at);
    report.arrow = report.arrow || arrowShown();
  }

  function finishPress() {
    if (!press) return;
    clearTimeout(press.timer);
    const { report } = press;
    report.arrow = report.arrow || arrowShown();
    press = null;
    presses += 1;
    send(report);
  }

  function finishSoon() {
    clearTimeout(press.timer);
    press.timer = setTimeout(finishPress, SETTLE_MS);
  }

  function finishMovement() {
    if (!movement) return;
    clearTimeout(movement.timer);
    const { report } = movement;
    movement = null;
    if (report.moves < LEAST_MOVES || movements >= MOST_MOVEMENTS) return;
    movements += 1;
    send(report);
  }

  const listen = (type, handler) => window.addEventListener(type, handler, { capture: true, passive: true });

  // touchstart comes after pointerdown, touchend after pointerup.
  listen("pointerdown", (event) => {
    if (!event.isPrimary) return;
    finishMovement();
    finishPress();
    if (presses < MOST_PRESSES) press = newReport(event.pointerType, event, movesSince);
    movesSince = 0;
  });
  listen("pointermove", (event) => {
    if (press && press.report.end === "none") {
      if (event.pointerId === press.id) follow(press, event);
      return;
    }
    if (event.pointerType !== "mouse" || event.buttons) return;
    movesSince += 1;
    if (movements >= MOST_MOVEMENTS) return;
    if (!movement) movement = newReport("none", event, 0);
    follow(movement, event);
    clearTimeout(movement.timer);
    movement.timer = setTimeout(finishMovement, SETTLE_MS);
  });
  for (const [type, end] of [["pointerup", "up"], ["pointercancel", "cancel"]]) {
    listen(type, (event) => {
      if (!press || event.pointerId !== press.id || press.report.end !== "none") return;
      press.report.end = end;
      press.report.ms = Math.round(event.timeStamp - press.at);
      // Firefox cancels a finger's pointer once it scrolls with it, while the
      // finger is still down: the end is then the finger's own.
      if (end === "up" || press.report.touch_starts === 0) finishSoon();
    });
  }
  listen("touchstart", () => { if (press) press.report.touch_starts += 1; });
  listen("touchmove", () => { if (press) press.report.touch_moves += 1; });
  for (const type of ["touchend", "touchcancel"]) {
    listen(type, () => { if (press) finishSoon(); });
  }
  listen("click", () => { if (press) press.report.tap = true; });
  listen("scroll", () => { if (press) press.report.scrolls += 1; });
  listen(DRAG_SCROLL, () => { if (press) press.report.app_drag = true; });
}
