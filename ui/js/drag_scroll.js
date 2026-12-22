// SPDX-License-Identifier: GPL-3.0-or-later
// Copyright (C) 2026 Mario Carabotta

// A press-and-drag that arrives as a mouse scrolls, as a finger drag does (the
// second touch look). Where the system hands Firefox a finger as a mouse,
// Firefox scrolls nothing by itself, so the app moves what is under the press:
// the Continue watching row sideways, a list or a picker that scrolls by
// itself, or else the page. A drag never counts as a tap: its click goes
// nowhere. A finger that arrives as a finger is left to Firefox.

// Sent on the window each time a drag scrolls, for what follows a scroll by
// hand (keyboard.js, home_scroll.js).
export const DRAG_SCROLL = "kettle-drag-scroll";

// How far a press may slide, in CSS pixels, and still be a tap.
const TAP_SLIDE = 10;

// What scrolls that way under the press; null when nothing does. Behind an
// open dialog the page stays where it is.
function scrollerFor(target, sideways) {
  for (let el = target; el && el !== document.body && el !== document.documentElement; el = el.parentElement) {
    const style = getComputedStyle(el);
    const overflow = sideways ? style.overflowX : style.overflowY;
    const more = sideways ? el.scrollWidth > el.clientWidth : el.scrollHeight > el.clientHeight;
    if (more && (overflow === "auto" || overflow === "scroll")) return el;
    if (el.matches("dialog")) return null;
  }
  return sideways ? null : document.scrollingElement;
}

// likeFinger(): whether the press was like a finger's (pointer.js). A real
// mouse on text a person may copy still selects it.
export function dragToScroll(likeFinger) {
  let press = null; // { target, x, y, focus, dragging, sideways, scroller }
  let released = null; // the press just ended: its click is still to come

  window.addEventListener("pointerdown", (event) => {
    press = null;
    released = null;
    if (event.pointerType !== "mouse" || event.button !== 0 || !(event.target instanceof Element)) return;
    if (event.target.closest("[data-en-selectable]") && !likeFinger()) return;
    press = { target: event.target, x: event.clientX, y: event.clientY, focus: null, dragging: false };
  }, true);

  // The focus waits for the tap, as with a finger: taking it on the press can
  // move the page (Settings), under a drag that has just started. After every
  // other listener, so a press that must not take the focus still doesn't.
  // A picker's layer, around its panel or under its title, never takes it:
  // focused from here it would draw the browser's ring along its edge.
  window.addEventListener("mousedown", (event) => {
    if (!press || event.defaultPrevented) return;
    event.preventDefault();
    const focus = press.target.closest("button, [tabindex]");
    press.focus = focus && !focus.matches("dialog") ? focus : null;
  });

  window.addEventListener("pointermove", (event) => {
    if (!press || event.pointerType !== "mouse") return;
    if (!(event.buttons & 1)) { // released where the page couldn't see it
      press = null;
      return;
    }
    const across = press.x - event.clientX;
    const down = press.y - event.clientY;
    if (!press.dragging) {
      if (Math.hypot(across, down) < TAP_SLIDE) return;
      press.dragging = true;
      press.sideways = Math.abs(across) > Math.abs(down);
      press.scroller = scrollerFor(press.target, press.sideways);
    } else if (press.scroller) {
      const { scroller } = press;
      if (scroller === document.scrollingElement) window.scrollTo(window.scrollX, window.scrollY + down);
      else if (press.sideways) scroller.scrollTo(scroller.scrollLeft + across, scroller.scrollTop);
      else scroller.scrollTo(scroller.scrollLeft, scroller.scrollTop + down);
    }
    press.x = event.clientX;
    press.y = event.clientY;
    if (press.scroller) window.dispatchEvent(new Event(DRAG_SCROLL));
  }, true);

  window.addEventListener("pointerup", () => {
    released = press;
    press = null;
    // Firefox sends the click straight after the release, before this runs.
    setTimeout(() => { released = null; }, 0);
  }, true);
  window.addEventListener("pointercancel", () => { press = null; }, true);

  window.addEventListener("click", (event) => {
    if (!released) return;
    const { dragging, focus } = released;
    released = null;
    if (dragging) {
      event.preventDefault();
      event.stopImmediatePropagation();
    } else if (focus) focus.focus({ preventScroll: true });
  }, true);

  // Firefox's own drags, of a picture or a selection, would end this one.
  for (const type of ["dragstart", "selectstart"]) {
    window.addEventListener(type, (event) => {
      if (press) event.preventDefault();
    }, true);
  }
}
