// SPDX-License-Identifier: GPL-3.0-or-later
// Copyright (C) 2026 Mario Carabotta

// How the shelf and the page move (the moving shelf work): in the time and
// with the curve Enamel's tiles take to grow into the focus, read from its
// tokens. Null when nothing may move: the device asks for reduced motion, or
// the page does, as for Enamel's own parts (data-en-motion).
export function movement() {
  const root = document.documentElement;
  const asked = root.dataset.enMotion;
  const reduced = asked === "reduced" || (asked !== "full" && window.matchMedia("(prefers-reduced-motion: reduce)").matches);
  if (reduced) return null;
  const tokens = getComputedStyle(root);
  return {
    duration: parseFloat(tokens.getPropertyValue("--en-motion-slow")),
    easing: tokens.getPropertyValue("--en-ease-standard").trim(),
  };
}
