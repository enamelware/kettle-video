// SPDX-License-Identifier: GPL-3.0-or-later
// Copyright (C) 2026 Mario Carabotta

const PLAY_KEYS = new Set(["Enter", " ", "Spacebar"]);
const QUIT_KEYS = new Set(["q", "Q", "Escape"]);
// Interim parsed library view (the parsed library view): d shows paths, r rescans.
const DETAILS_KEYS = new Set(["d", "D"]);
const RESCAN_KEYS = new Set(["r", "R"]);
// The controller's X sends Backspace (the Continue watching work, docs/decisions.md).
const REMOVE_KEYS = new Set(["Backspace"]);
// The controller's Start sends m: it opens Home's menu (the Home actions work).
const MENU_KEYS = new Set(["m", "M"]);
// The controller's Y sends a: Look again in onboarding (the folder choice screens).
const LOOK_KEYS = new Set(["a", "A"]);

// A held key sends itself again and again (event.repeat). For A, B and X
// that counts as one press (the held button fix): otherwise holding A on a show opens
// it and plays the first episode, and holding B goes back and then quits.
// The arrows keep repeating, so holding the D-pad still scrolls.
function isHeldRepeat(event) {
  return event.repeat && (PLAY_KEYS.has(event.key) || QUIT_KEYS.has(event.key) || REMOVE_KEYS.has(event.key)
    || MENU_KEYS.has(event.key) || LOOK_KEYS.has(event.key));
}

// The room a row keeps above itself when it is scrolled to.
function marginAbove(row) {
  return parseFloat(getComputedStyle(row).scrollMarginTop) || 0;
}

// The room above the hint bar. Bottom padding: the page keeps that much clear.
function roomBottom() {
  const padding = parseFloat(getComputedStyle(document.documentElement).scrollPaddingBottom) || 0;
  return window.innerHeight - padding;
}

// The focused tile's name is said in one place (the hero work): in the hero,
// or under the tile while the hero's title isn't wholly in view (a short
// window, or a page scrolled by hand). True when the tile says it.
export function placeTileName() {
  const title = document.querySelector("#hero .hero-item[data-current] .hero-title");
  if (!title) return false;
  const box = title.getBoundingClientRect();
  const underTile = box.top < -1 || box.bottom > roomBottom() + 1;
  document.getElementById("continue-watching").toggleAttribute("data-name-under-tile", underTile);
  return underTile;
}

// The focused tile's picture, with its ring, is always wholly above the hint
// bar (the hero work). In a short window a tile with its name can be taller
// than the room, and scrollIntoView also keeps clear of the pinned tabs,
// which are never above the shelf: so the page is moved by what is missing.
// When the tile says its own name, as much of that as fits comes up too.
export function showTilePicture(tile) {
  const frame = tile.querySelector(".continue-frame");
  if (!frame) return;
  const margin = parseFloat(getComputedStyle(frame).scrollMarginBottom) || 0;
  const box = frame.getBoundingClientRect();
  const under = box.bottom + margin - roomBottom();
  if (under > 0) window.scrollBy(0, under);
  else if (box.top - margin < 0) window.scrollBy(0, Math.max(box.top - margin, under));
  if (!placeTileName()) return;
  // The same margin under the name: the tile is still growing into its focus.
  const nameUnder = tile.getBoundingClientRect().bottom + margin - roomBottom();
  const spare = frame.getBoundingClientRect().top - margin;
  if (nameUnder > 0 && spare > 0) window.scrollBy(0, Math.min(nameUnder, spare));
}

// Enamel 0.11.0 (the Enamel 0.11.0 upgrade): a focused button or picker row drops while A is
// held, but a stylesheet can't see a controller's press, so the app marks it
// with data-pressed="true" until A comes up or the focus moves on (A on Menu
// opens the menu, and its first row must not look pressed). It only changes
// how things look: what A does is still decided on the press, below.
const PRESSABLE = ".en-button, .en-picker__row";

export function showPresses() {
  function release() {
    for (const element of document.querySelectorAll('[data-pressed="true"]')) delete element.dataset.pressed;
  }
  window.addEventListener("keydown", (event) => {
    if (!PLAY_KEYS.has(event.key) || event.repeat) return;
    const target = document.activeElement;
    if (target && target.matches(PRESSABLE) && !target.disabled) target.dataset.pressed = "true";
  }, true);
  window.addEventListener("keyup", (event) => {
    if (PLAY_KEYS.has(event.key)) release();
  }, true);
  document.addEventListener("focusout", release);
  window.addEventListener("blur", release);
}

// Whether an Enamel picker (the remove question, the picker confirm work, or Home's
// menu, the Home actions work) is open.
export function pickerOpen() {
  return Boolean(window.EnamelUI && window.EnamelUI.picker.isOpen());
}

// While a picker is open, Enamel answers Up, Down, Enter, Escape and Tab
// itself and they never get here. The app acts on nothing else, except the
// controller's A (Space) and B (q), which go to the picker: A chooses the
// focused row, B is Cancel. So one press is never acted on twice: B that
// closes the menu never quits, and Start does nothing while it is open.
function handlePickerKey(event) {
  event.preventDefault();
  if (isHeldRepeat(event)) return;
  if (PLAY_KEYS.has(event.key)) window.EnamelUI.picker.select();
  else if (QUIT_KEYS.has(event.key)) window.EnamelUI.picker.cancel();
}

// Home shell (the Home shell work): getTab returns the selected tab while the tab
// strip shows (else null), and onSwitchTab(-1 | 1) is Left or Right on it.
// onSideStep(-1 | 1) is Left or Right inside a list (letter jumps, the Movies list work).
// Continue watching (the Continue watching work): getTiles returns the carousel's tiles while
// it shows (else []); A on a tile is onPlay(tile), X is onRemove(tile).
// Home actions (the Home actions work): getBarButtons returns the action bar's buttons
// while it shows (else []); A on one is onBarSelect(button), and Start (m)
// is onMenu(). Onboarding (the folder choice screens): Y (a) is onLookAgain().
export function createKeyboardController({
  onPlay, onQuit, onDetails, onRescan, getTab, onSwitchTab, onSideStep, getTiles, onRemove,
  getBarButtons, onBarSelect, onMenu, onLookAgain,
}) {
  let rows = [];
  let currentIndex = -1;
  let busy = false;
  // Where the focus is: "row" (in the list), "tabs" (the tab strip), "tile"
  // (a Continue watching tile) or "bar" (the action bar). One setting, so
  // the focus is only ever in one place.
  let focusOn = "row";
  // While it is on the bar, where it came from, so Down goes back there.
  let cameFrom = "row";
  let tileIndex = 0; // the tile focused last, for Up from the tabs
  let barIndex = 0;
  let upDownScroll = false; // see setRows
  let wordsAboveFirst = false; // see setRows
  // A finger drag or a mouse wheel since the last key (the touch work): only
  // then can the focus have been scrolled out of sight by hand. A window made
  // smaller, or the app's own scrolling, never counts.
  let scrolledByHand = false;
  let afterScrollByHand = false; // for the key being handled

  function tiles() {
    return getTiles ? getTiles() : [];
  }

  function barButtons() {
    return getBarButtons ? getBarButtons() : [];
  }

  // The place under the bar: where the focus is, or, on the bar, where it
  // came from.
  function place() {
    return focusOn === "bar" ? cameFrom : focusOn;
  }

  // The focus moves onto the bar, remembering where it came from.
  function enterBar(index) {
    if (focusOn !== "bar") cameFrom = focusOn;
    focusOn = "bar";
    barIndex = index;
  }

  // Focuses a button on the action bar (stopping at the ends). Since the Home polish
  // the bar isn't docked: its buttons sit at the top of the page, so the
  // page goes to the top. False when the bar isn't shown.
  function focusBar(index = barIndex) {
    const list = barButtons();
    if (list.length === 0) return false;
    enterBar(Math.max(0, Math.min(index, list.length - 1)));
    list[barIndex].focus({ preventScroll: true });
    window.scrollTo(0, 0);
    return true;
  }

  // Down from the bar: back to the tile, tab or row it came from.
  function leaveBar() {
    focusOn = cameFrom;
    refocus();
  }

  // Focuses a tile (stopping at the ends) with the top of the page in view,
  // and scrolls the row sideways to show it. False when there are none.
  function focusTile(index) {
    const list = tiles();
    if (list.length === 0) return false;
    focusOn = "tile";
    tileIndex = Math.max(0, Math.min(index, list.length - 1));
    const tile = list[tileIndex];
    tile.focus({ preventScroll: true });
    window.scrollTo(0, 0);
    tile.scrollIntoView({ block: "nearest", inline: "nearest" });
    showTilePicture(tile);
    return true;
  }

  function focusRow(index) {
    if (rows.length === 0) return;
    focusOn = "row";
    currentIndex = Math.max(0, Math.min(index, rows.length - 1));
    const row = rows[currentIndex];
    // A row can change height when it takes or loses the focus (a long film
    // title shows in full, the Movies list work). Keep the new row where it was, so
    // the list doesn't jump, then make sure it is wholly on screen.
    const before = row.getBoundingClientRect().top;
    row.focus({ preventScroll: true });
    // The page's end, which holds the one focusable thing. Not
    // scrollIntoView: Firefox then keeps pulling the page back to the focused
    // element, so Up and Down couldn't scroll away from it.
    if (upDownScroll) {
      window.scrollTo(0, document.documentElement.scrollHeight);
      // With a second button under it (the Browse somewhere else work), the first may now start
      // above the window: back up just enough, keeping its focus ring in view.
      const above = row.getBoundingClientRect().top - marginAbove(row);
      if (above < 0) window.scrollBy(0, above);
      return;
    }
    const shift = row.getBoundingClientRect().top - before;
    if (shift) window.scrollBy(0, shift);
    row.scrollIntoView({ block: "nearest" });
    // A row that only just fits, with no room left for its margins, is placed
    // exactly; one taller than the room shows from its start, where its name is.
    if (wordsAboveFirst && !rowInView(row)) {
      const box = row.getBoundingClientRect();
      if (box.height > roomBottom()) window.scrollBy(0, box.top - marginAbove(row));
      else window.scrollBy(0, box.top < 0 ? box.top : box.bottom - roomBottom());
    }
  }

  // scrollPage: Up and Down scroll the page instead of moving the focus, for
  // a screen with one thing to focus and words to read around it (the No videos found screen).
  // readAboveFirst: words above the first row may not fit with it in a short
  // window (the first onboarding review fixes), so on that row Up scrolls up to them and Down comes back.
  function setRows(newRows, { scrollPage: scrolls = false, readAboveFirst = false } = {}) {
    rows = newRows;
    currentIndex = rows.length > 0 ? 0 : -1;
    upDownScroll = scrolls;
    wordsAboveFirst = readAboveFirst;
  }

  // Focuses the selected tab and shows the top of the page, or as near to it
  // as keeps the tabs on screen. False when the tab strip isn't shown.
  function focusTabs() {
    const tab = getTab ? getTab() : null;
    if (!tab) return false;
    focusOn = "tabs";
    tab.focus({ preventScroll: true });
    window.scrollTo(0, 0);
    // Under the hero and the shelf (the hero work) the tabs can start below a
    // short window's hint bar: the whole strip comes up, room for the ring too.
    tab.parentElement.scrollIntoView({ block: "nearest" });
    return true;
  }

  function focusFirst() {
    focusRow(0);
  }

  function focusAt(index) {
    focusRow(index);
  }

  function refocus() {
    if (focusOn === "bar" && focusBar(barIndex)) return;
    if (place() === "tile" && focusTile(tileIndex)) return;
    if (place() === "tabs" && focusTabs()) return;
    focusRow(currentIndex);
  }

  // The row the list is on; null while the focus is on the bar, the tabs or
  // a tile.
  function currentRow() {
    return focusOn === "row" && currentIndex >= 0 ? rows[currentIndex] : null;
  }

  // The tile's place in the carousel while one has the focus, else -1.
  function currentTileIndex() {
    return focusOn === "tile" ? tileIndex : -1;
  }

  function isOnBar() {
    return focusOn === "bar";
  }

  // A message on its own ("mpv not found", the responsive layout work) has nothing to focus.
  // Up and Down then scroll the page, so a message taller than a short
  // window can still be read to the end with the controller.
  function nothingToFocus() {
    return upDownScroll || (rows.length === 0 && tiles().length === 0 && !(getTab && getTab()));
  }

  // How far one press scrolls: never more than the room, with some of it left
  // on screen, so whole lines of words stay readable from one view to the next.
  function scrollStep() {
    return Math.min(window.innerHeight / 2, (roomBottom() * 3) / 4);
  }

  function scrollPage(step) {
    window.scrollBy(0, step * scrollStep());
  }

  // Wholly in the room above the hint bar; a row taller than the room, once it
  // starts on screen.
  function rowInView(row) {
    const box = row.getBoundingClientRect();
    if (box.top < -1) return false;
    return box.bottom <= roomBottom() + 1 || (box.height > roomBottom() && box.top < roomBottom());
  }

  // The room rows show in: under the page's top room (the pinned tabs) and
  // above the hint bar.
  function roomTop() {
    return parseFloat(getComputedStyle(document.documentElement).scrollPaddingTop) || 0;
  }

  // On screen: wholly in that room; a row taller than it, once it starts there.
  function onScreen(row) {
    const box = row.getBoundingClientRect();
    if (box.height === 0 || box.top < roomTop() - 1) return false;
    return box.bottom <= roomBottom() + 1 || (box.height > roomBottom() - roomTop() && box.top < roomBottom());
  }

  // Out of sight: no part of it in the room.
  function outOfSight(row) {
    const box = row.getBoundingClientRect();
    return box.height > 0 && (box.bottom <= roomTop() + 1 || box.top >= roomBottom() - 1);
  }

  // A finger drag (the touch work), or a mouse wheel, can scroll the focused
  // row out of sight. The next Up or Down after it lands on the row on screen
  // nearest to it, without scrolling the list back. -1 unless the focused row
  // is out of sight and another row is on screen.
  function nearestRowOnScreen() {
    const row = rows[currentIndex];
    if (!afterScrollByHand || !row || !outOfSight(row)) return -1;
    const shown = rows.map((r, i) => (onScreen(r) ? i : -1)).filter((i) => i >= 0);
    if (shown.length === 0) return -1;
    return row.getBoundingClientRect().top < roomTop() ? shown[0] : shown[shown.length - 1];
  }

  // The same for the Continue watching row dragged sideways: once the focused
  // tile is out of the row's sight, Left or Right lands on the tile nearest to
  // it whose middle is in sight. Measured against the row itself.
  function nearestTileOnScreen() {
    const list = tiles();
    const tile = list[tileIndex];
    if (!afterScrollByHand || !tile) return -1;
    const shelf = tile.parentElement.getBoundingClientRect();
    const box = tile.getBoundingClientRect();
    if (box.right > shelf.left + 1 && box.left < shelf.right - 1) return -1;
    const middleIn = (t) => {
      const b = t.getBoundingClientRect();
      const middle = (b.left + b.right) / 2;
      return middle >= shelf.left && middle <= shelf.right;
    };
    const shown = list.map((t, i) => (middleIn(t) ? i : -1)).filter((i) => i >= 0);
    if (shown.length === 0) return -1;
    return box.left < shelf.left ? shown[0] : shown[shown.length - 1];
  }

  // Brings the focused row back into view.
  function showRow(row) {
    focusRow(rows.indexOf(row));
  }

  // A screen that scrolls with Up and Down can have a second button under the
  // first (the Browse somewhere else work). Down scrolls until the focused button is in view, never
  // past it, so no words are skipped, and only then moves on; Up moves back,
  // and then scrolls.
  function hasNextButton() {
    return upDownScroll && currentIndex < rows.length - 1;
  }

  function stepToNextButton() {
    const row = rows[currentIndex];
    const room = row.getBoundingClientRect().top - marginAbove(row);
    const atEnd = window.scrollY + window.innerHeight >= document.documentElement.scrollHeight - 2;
    if (atEnd || room < 1) focusRow(currentIndex + 1);
    else window.scrollBy(0, Math.min(scrollStep(), room));
  }

  // Down on the first row while it is still below the room above the hint bar:
  // scrolls towards it, a step at a time so no words are skipped. False once
  // it is in view, and Down then moves on as usual.
  function scrollDownToFirstRow() {
    if (!wordsAboveFirst || currentIndex !== 0) return false;
    const row = rows[0];
    const box = row.getBoundingClientRect();
    // A row taller than the room is in view once it starts at the top.
    const needed = Math.min(box.bottom - roomBottom(), box.top - marginAbove(row));
    if (needed < 1) return false;
    window.scrollBy(0, Math.min(scrollStep(), needed));
    return true;
  }

  function previousButton() {
    return upDownScroll && currentIndex > 0;
  }

  function isBusy() {
    return busy;
  }

  function setBusy(value) {
    busy = value;
  }

  function handleKeydown(event) {
    if (pickerOpen()) {
      handlePickerKey(event);
      return;
    }
    if (isHeldRepeat(event)) {
      event.preventDefault();
      return;
    }
    if (event.key === "ArrowDown") {
      event.preventDefault();
      if (busy) return;
      if (focusOn === "bar") {
        leaveBar();
        return;
      }
      if (hasNextButton()) {
        stepToNextButton();
        return;
      }
      if (nothingToFocus()) {
        scrollPage(1);
        return;
      }
      // From the carousel, Down goes to the tabs.
      if (focusOn === "tile") {
        focusTabs();
        return;
      }
      const nearDown = nearestRowOnScreen();
      if (nearDown >= 0) {
        focusRow(nearDown);
        return;
      }
      if (scrollDownToFirstRow()) return;
      // From the tabs, Down goes into the list, onto the row it was on.
      focusRow(focusOn === "tabs" ? currentIndex : currentIndex + 1);
      return;
    }
    if (event.key === "ArrowUp") {
      event.preventDefault();
      if (busy || focusOn === "bar") return;
      // Up from the top row of content (a tile, or the tabs without the
      // carousel) goes to the action bar.
      if (focusOn === "tile") {
        focusBar(0);
        return;
      }
      if (previousButton()) {
        focusRow(currentIndex - 1);
        return;
      }
      if (nothingToFocus()) {
        scrollPage(-1);
        return;
      }
      // Up from the tabs goes to the tile focused last, if the carousel shows.
      if (focusOn === "tabs") {
        if (!focusTile(tileIndex)) focusBar(0);
        return;
      }
      const nearUp = nearestRowOnScreen();
      if (nearUp >= 0) {
        focusRow(nearUp);
        return;
      }
      // At the page's top too: moving the focus to this row again would scroll
      // the words back out of view.
      if (wordsAboveFirst && currentIndex === 0) {
        scrollPage(-1);
        return;
      }
      // Up from the first row goes back to the tabs.
      if (currentIndex <= 0 && focusTabs()) return;
      focusRow(currentIndex - 1);
      return;
    }
    if (event.key === "ArrowLeft" || event.key === "ArrowRight") {
      event.preventDefault();
      if (busy) return;
      const step = event.key === "ArrowLeft" ? -1 : 1;
      // On the bar: the next button, stopping at the ends.
      if (focusOn === "bar") focusBar(barIndex + step);
      // On the carousel: the next tile, stopping at the ends (no letter jumps).
      else if (focusOn === "tile") {
        const near = nearestTileOnScreen();
        focusTile(near >= 0 ? near : tileIndex + step);
      }
      else if (focusOn === "tabs" && onSwitchTab) onSwitchTab(step);
      else if (focusOn === "row" && currentIndex >= 0 && onSideStep) onSideStep(step);
      return;
    }
    if (PLAY_KEYS.has(event.key)) {
      event.preventDefault();
      if (busy) return;
      if (focusOn === "bar") {
        const button = barButtons()[barIndex];
        if (button && onBarSelect) onBarSelect(button);
      } else if (focusOn === "tile") {
        const tile = tiles()[tileIndex];
        if (tile) onPlay(tile);
      } else if (focusOn === "row" && currentIndex >= 0 && rows[currentIndex]) {
        onPlay(rows[currentIndex]);
      }
      return;
    }
    if (REMOVE_KEYS.has(event.key)) {
      event.preventDefault();
      const tile = focusOn === "tile" ? tiles()[tileIndex] : null;
      if (!busy && tile && onRemove) onRemove(tile);
      return;
    }
    if (QUIT_KEYS.has(event.key)) {
      event.preventDefault();
      onQuit();
      return;
    }
    if (MENU_KEYS.has(event.key)) {
      event.preventDefault();
      if (!busy && onMenu) onMenu();
      return;
    }
    if (LOOK_KEYS.has(event.key) && onLookAgain) {
      event.preventDefault();
      if (!busy) onLookAgain();
      return;
    }
    if (DETAILS_KEYS.has(event.key) && onDetails) {
      event.preventDefault();
      onDetails();
      return;
    }
    if (RESCAN_KEYS.has(event.key) && onRescan) {
      event.preventDefault();
      if (!busy) onRescan();
    }
  }

  // A click or tap focuses a row through the browser (the click-then-Enter fix). Follow it,
  // so Enter and A play the row that looks selected and the arrows carry on
  // from there. While busy (loading screen, "Playing…"), a press must not
  // move the focus at all, so the browser's default is cancelled.
  function handleMousedown(event) {
    if (busy) event.preventDefault();
  }

  function handleFocusin(event) {
    const button = barButtons().indexOf(event.target);
    if (button >= 0) {
      if (busy && !(focusOn === "bar" && button === barIndex)) refocus();
      else if (!busy) enterBar(button);
      return;
    }
    const tab = getTab ? getTab() : null;
    if (tab && event.target === tab) {
      if (busy && focusOn !== "tabs") refocus();
      else focusOn = "tabs";
      return;
    }
    const tile = tiles().indexOf(event.target);
    if (tile >= 0) {
      if (busy && !(focusOn === "tile" && tile === tileIndex)) refocus();
      else if (!busy) {
        focusOn = "tile";
        tileIndex = tile;
      }
      return;
    }
    const index = rows.indexOf(event.target);
    if (index < 0) return;
    if (busy) {
      if (focusOn !== "row" || index !== currentIndex) refocus();
      return;
    }
    focusOn = "row";
    currentIndex = index;
  }

  // Before handleKeydown (capture comes first): whether this key follows a
  // drag or a wheel. Every key, whatever it does, starts the count again.
  window.addEventListener("keydown", () => {
    afterScrollByHand = scrolledByHand;
    scrolledByHand = false;
  }, true);
  window.addEventListener("keydown", handleKeydown);
  window.addEventListener("touchmove", () => { scrolledByHand = true; }, { capture: true, passive: true });
  window.addEventListener("wheel", () => { scrolledByHand = true; }, { capture: true, passive: true });
  window.addEventListener("mousedown", handleMousedown, true);
  document.addEventListener("focusin", handleFocusin);

  return {
    setRows, rowInView, showRow, focusFirst, focusAt, focusTabs, focusTile, focusBar, isOnBar, refocus, currentRow, currentTileIndex,
    setBusy, isBusy,
  };
}

export function createMinimalQuitController({ onQuit }) {
  function handleKeydown(event) {
    if (isHeldRepeat(event)) {
      event.preventDefault();
      return;
    }
    if (QUIT_KEYS.has(event.key)) {
      event.preventDefault();
      onQuit();
    }
  }
  window.addEventListener("keydown", handleKeydown);
}
