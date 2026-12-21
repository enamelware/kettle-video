// SPDX-License-Identifier: GPL-3.0-or-later
// Copyright (C) 2026 Mario Carabotta

// The pointer arrow (the touch work). Enamel's pointer switch,
// data-en-pointer="hidden" on the root, hides it; Kettle Video decides when.
// It starts hidden, since the app opens for a controller. A tap, a pen or a
// key (the controller sends keys) hides it again; only a real mouse or
// trackpad moving shows it. The browser can send a mouse move without the
// pointer moving (after a scroll, or as a page changes under it), so the move
// counts only when the pointer is somewhere new.
//
// A finger can also arrive as a mouse (the second touch look). It is told
// from a real one by how it gets to where it presses: a finger is there in one
// jump, a mouse passes other places on its way. A press like a finger's hides
// the arrow, and so does moving with the button held; after a finger's press
// one jump, the next tap, doesn't show it.
//
// Returns whether the latest mouse press was like a finger's.
export function followPointer(root = document.documentElement) {
  let lastAt = null;
  let places = 0; // new places since the last press, with no button held
  let likeFinger = false;
  const hide = () => { root.dataset.enPointer = "hidden"; };
  hide();
  window.addEventListener("pointermove", (event) => {
    if (event.pointerType !== "mouse") return;
    const at = `${event.screenX},${event.screenY}`;
    const moved = lastAt !== null && at !== lastAt;
    lastAt = at;
    if (!moved) return;
    if (event.buttons) {
      hide();
      return;
    }
    places += 1;
    if (!likeFinger || places > 1) delete root.dataset.enPointer;
  }, true);
  window.addEventListener("pointerdown", (event) => {
    if (event.pointerType === "mouse") {
      likeFinger = places <= 1;
      places = 0;
    }
    if (event.pointerType === "touch" || event.pointerType === "pen" || likeFinger) hide();
  }, true);
  window.addEventListener("keydown", hide, true);
  return () => likeFinger;
}
