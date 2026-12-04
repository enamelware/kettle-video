// SPDX-License-Identifier: GPL-3.0-or-later
// Copyright (C) 2026 Mario Carabotta

// The pointer arrow (the touch work). Enamel's pointer switch,
// data-en-pointer="hidden" on the root, hides it; Kettle Video decides when.
// It starts hidden, since the app opens for a controller. A tap, a pen or a
// key (the controller sends keys) hides it again; only a real mouse or
// trackpad moving shows it. The browser can send a mouse move without the
// pointer moving (after a scroll, or as a page changes under it), so the move
// counts only when the pointer is somewhere new.
export function followPointer(root = document.documentElement) {
  let lastAt = null;
  const hide = () => { root.dataset.enPointer = "hidden"; };
  hide();
  window.addEventListener("pointermove", (event) => {
    if (event.pointerType !== "mouse") return;
    const at = `${event.screenX},${event.screenY}`;
    if (lastAt !== null && at !== lastAt) delete root.dataset.enPointer;
    lastAt = at;
  }, true);
  window.addEventListener("pointerdown", (event) => {
    if (event.pointerType === "touch" || event.pointerType === "pen") hide();
  }, true);
  window.addEventListener("keydown", hide, true);
}
