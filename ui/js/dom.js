// SPDX-License-Identifier: GPL-3.0-or-later
// Copyright (C) 2026 Mario Carabotta

// Small helpers for building the page, shared by the screens.

export function addSpan(parent, className, text) {
  const span = document.createElement("span");
  if (className) span.className = className;
  span.textContent = text;
  parent.appendChild(span);
  return span;
}

// One of Enamel's buttons for a screen's own actions: the app's class first,
// data-kind saying which action, primary or not. The app moves the focus
// itself, so it can't be reached with Tab (the onboarding tidy-up: shared by onboarding's
// buttons and the "mpv not found" screen's Look again).
export function actionButton(className, kind, words, primary) {
  const button = document.createElement("button");
  button.type = "button";
  button.className = `${className} en-button${primary ? " en-button--primary" : ""}`;
  button.tabIndex = -1;
  button.dataset.kind = kind;
  button.textContent = words;
  return button;
}

// Rows the app moves the focus to itself (the shared focus marker work).
// Enamel lifts a row marked data-focused="true", so the mark goes on the row
// that takes the focus and comes off the row that loses it; a tap chooses a
// row, as A does. Shared by Settings and onboarding. rows: a selector for the
// rows inside container. onFocus(row) and onLeave(row): what the screen adds
// on focus and on leaving; canTap(): false while a tap must do nothing (the
// screen closed or busy); choose(row): what A does.
export function markFocusAndTaps(container, rows, { onFocus, onLeave, canTap, choose }) {
  container.addEventListener("focusin", (event) => {
    const row = event.target.closest(rows);
    if (!row) return;
    row.dataset.focused = "true";
    if (onFocus) onFocus(row);
  });
  container.addEventListener("focusout", (event) => {
    const row = event.target.closest(rows);
    if (!row) return;
    delete row.dataset.focused;
    if (onLeave) onLeave(row);
  });
  container.addEventListener("click", (event) => {
    const row = event.target.closest(rows);
    if (!row || !canTap()) return;
    if (document.activeElement !== row) row.focus({ preventScroll: true });
    choose(row);
  });
}
