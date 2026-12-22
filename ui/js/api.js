// SPDX-License-Identifier: GPL-3.0-or-later
// Copyright (C) 2026 Mario Carabotta

// Every POST says its body is JSON; the backend refuses a POST without it.
const JSON_HEADERS = { "Content-Type": "application/json" };

// One request to the backend, and its answer read as JSON. Each request
// says plainly how it differs from a plain GET:
//   post     a POST (a body makes it one too)
//   body     sent as JSON
//   limitMs  how long it may take before the backend counts as not answering
//   cache    the browser's cache rule, e.g. "no-store"
//   failure  names the request in the error thrown for an error answer;
//            without it, an error answer is read like any other
//   busyOk   a "busy" answer (409) is read, not thrown
//   read     false: the answer isn't read, and nothing is returned
// A backend that doesn't answer, or answers with something that isn't JSON,
// always throws.
async function request(path, { post = false, body, limitMs, cache, failure, busyOk = false, read = true } = {}) {
  const init = {};
  if (post || body !== undefined) {
    init.method = "POST";
    init.headers = JSON_HEADERS;
    if (body !== undefined) init.body = JSON.stringify(body);
  }
  if (limitMs) init.signal = AbortSignal.timeout(limitMs);
  if (cache) init.cache = cache;
  const res = await fetch(path, init);
  if (!read) return undefined;
  if (failure && !res.ok && !(busyOk && res.status === 409)) {
    throw new Error(`${failure} failed: ${res.status}`);
  }
  return res.json();
}

// How long the first mpv check may take before the loading screen gives up
// on it (the settings mistakes work). It answers at once in normal use; a cold Flatpak check
// can take a few seconds.
const MPV_STATUS_TIMEOUT_MS = 30000;

// Throws unless the answer is { available: true | false, ... }, so a broken
// or silent backend never leaves the loading screen spinning.
async function mpvStatus(path, post) {
  const status = await request(path, { post, limitMs: MPV_STATUS_TIMEOUT_MS, failure: "mpv status request" });
  if (!status || typeof status.available !== "boolean") {
    throw new Error("unexpected mpv status answer");
  }
  return status;
}

export function getMpvStatus() {
  return mpvStatus("/api/mpv-status", false);
}

// Look again on the "mpv not found" screen (the mpv missing screen): the same answer, with
// mpv_command read again from settings.json first.
export function lookForMpvAgain() {
  return mpvStatus("/api/mpv-status/look-again", true);
}

export function getLibrary() {
  return request("/api/library", { failure: "library request" });
}

// The saved library (the saved library work): loads at once, never scans. A fixture
// count (developer only, the Movies list work) asks for that many invented films.
export function getParsedLibrary(fixture) {
  return request(fixture ? `/api/library/parsed?fixture=${fixture}` : "/api/library/parsed",
    { failure: "parsed library request" });
}

// Starts a scan of both folders, or joins the one already running. While a
// film plays it answers { busy: true } instead (the quick rescan and Remove work).
export function startScan() {
  return request("/api/library/scan", { post: true, failure: "scan request", busyOk: true });
}

// Deletes everything marked missing from the saved library (the quick rescan and Remove work):
// { ok, removed } or { ok: false, error }.
export function removeMissing() {
  return request("/api/library/remove-missing", { post: true });
}

export function getScanStatus() {
  return request("/api/library/scan/status", { failure: "scan status request" });
}

// Developer options: { fresh_start, size_readout } when on (the fresh start mode, the sizing spike).
export function getDevInfo() {
  return request("/api/dev", { failure: "dev info request" });
}

// Check for updates (issue 111): the only request that goes online, and only
// when the viewer chooses the row. The server makes it and answers with
// { state: "current" | "newer" | "error", text, last_checked, notes, ... }.
export function checkForUpdates() {
  return request("/api/updates/check", { body: {}, failure: "update check" });
}

// Update and restart, Pull the latest version (issue 112). Each starts only
// after the viewer's yes in Settings; the server does the work in the
// background and the page follows it with getUpdateStatus().
function postUpdate(path, body) {
  return request(path, { body, failure: path, busyOk: true });
}

// { ok: true, boot, state, text } once started, or { ok: false, text }.
export function startUpdate(version) {
  return postUpdate("/api/updates/install", { version });
}

export function startPull() {
  return postUpdate("/api/updates/pull", {});
}

// Only while downloading: { ok }.
export function cancelUpdate() {
  return postUpdate("/api/updates/cancel", {});
}

// Try a branch (the "Try a branch" work), development copies only. The list
// goes online, only when the viewer chooses the row: { ok, branches, titles }
// or { ok: false, text }. The others start like Pull, after the viewer's yes.
export function listBranches() {
  return postUpdate("/api/branches/list", {});
}

export function switchBranch(branch) {
  return postUpdate("/api/branches/switch", { branch });
}

export function backToMain() {
  return postUpdate("/api/branches/main", {});
}

export function restoreData(id) {
  return postUpdate("/api/branches/restore", { id });
}

// { state, text, running, boot }: boot changes once the restarted server answers.
export function getUpdateStatus() {
  return request("/api/updates/status", { cache: "no-store", failure: "update status" });
}

// After a restart in place: { note } ("Updated to 1.1.0"), given once.
export function takeUpdateNote() {
  return postUpdate("/api/updates/note", {});
}

// Developer option (the sizing spike): the sizes for the launch log's readout line.
export function postSizeReadout(sizes) {
  return request("/api/size-readout", { body: sizes, failure: "size readout request" });
}

// How long a play or status request may take before the backend counts as
// not answering (the stuck Playing fix). Both answer at once in normal use.
const PLAYBACK_REQUEST_TIMEOUT_MS = 10000;

// A refused play (already playing, mpv missing, bad path) still comes back
// as { error, hint }; a backend that doesn't answer, or answers with
// something that isn't JSON, throws. A film from the Movies list is asked
// for by its ID (the Movies list work), everything else by its relative path.
function playRequest(body) {
  return request("/api/play", { body, limitMs: PLAYBACK_REQUEST_TIMEOUT_MS });
}

export function play(source, path, id) {
  return playRequest(id ? { source, id } : { source, path });
}

// A Continue watching tile resumes by its ID (the Continue watching work); same answers as play.
export function resume(id) {
  return playRequest({ continue: id });
}

// B while a video is starting: { ok }. getStatus() says when mpv has gone.
export function cancelPlay() {
  return request("/api/play/cancel", { body: {}, limitMs: PLAYBACK_REQUEST_TIMEOUT_MS, failure: "cancel request" });
}

// The Continue watching carousel (the Continue watching work): { items: [...] }, at most 8.
export function getContinue() {
  return request("/api/continue", { failure: "continue watching request" });
}

// X on a tile: { ok }. The resume position is kept.
export function removeContinue(id) {
  return request("/api/continue/remove", { body: { id }, failure: "continue watching remove" });
}

// Throws unless the answer is { state: "playing" | "idle", ... }.
export async function getStatus() {
  const status = await request("/api/status", { limitMs: PLAYBACK_REQUEST_TIMEOUT_MS, failure: "status request" });
  if (!status || (status.state !== "playing" && status.state !== "idle")) {
    throw new Error("unexpected status answer");
  }
  return status;
}

// Notes in the launch log what happened to the screen wake lock during a
// film (the screen wake lock fix): "held", "lost", "refused", "unsupported" or "released".
// Only a note, so a backend that doesn't answer changes nothing.
export async function reportWakeLock(state) {
  try {
    await request("/api/wake-lock", { body: { state }, read: false });
  } catch (err) {
    // Nothing to do: the film plays on either way.
  }
}

// Notes in the launch log what a press arrived as (the second touch look,
// touch_report.js). Only a note, as above.
export async function reportTouch(report) {
  try {
    await request("/api/touch-report", { body: report, read: false });
  } catch (err) {
    // Nothing to do: the press worked or not either way.
  }
}

export function shutdown() {
  return request("/api/shutdown", { post: true });
}

// Onboarding (the folder choice screens): { needed } is true when settings.json has
// neither folder, so the first launch asks for them. It answers at once from
// memory; the time limit is for a backend that has stopped answering, which is
// also asked when the mpv check has just failed (the mpv missing screen).
const ONBOARDING_TIMEOUT_MS = 10000;

export function getOnboarding() {
  return request("/api/onboarding", { limitMs: ONBOARDING_TIMEOUT_MS, failure: "onboarding request" });
}

// The folders with videos, grouped by place (the folder finder): ids, names and
// counts, never a full path. Searches again on every call.
export function findFolders() {
  return request("/api/onboarding/folders", { failure: "folder search" });
}

// "Browse somewhere else" (the Browse somewhere else work): opens the system's folder dialog, and
// answers when it closes, however long that takes, so no time limit here.
// movies: the id chosen on screen 1, or null. { ok: true, picked: false } for
// a cancel; { ok: true, picked: true, folder, place_kind, message } for a
// folder (message when it can't be used); { ok: false, message } otherwise.
// From Settings (issue 100), settingsKind ("movies" or "tv") checks the
// folder against the other kind's folder as it is.
export function browseFolder(movies, settingsKind) {
  return request("/api/onboarding/browse", {
    body: settingsKind ? { movies, settings: settingsKind } : { movies },
    failure: "folder dialog",
  });
}

// Closes a folder dialog that is open; browseFolder then answers as a cancel.
export function closeBrowse() {
  return request("/api/onboarding/browse/close", { post: true, read: false });
}

// The choice, by id (null for "I don't have ..."): { ok: true } once both
// folders are saved, or { ok: false, message } to show in the row.
export function chooseFolders(movies, tv) {
  return request("/api/onboarding/choose", { body: { movies, tv }, failure: "folder choice" });
}

// What the scan found, for the result screen (the first scan screen): counts, each folder's
// place and name, and the notes, never a full path.
export function getScanResult() {
  return request("/api/onboarding/result", { failure: "scan result" });
}

// The Settings screen (issue 100): { folders, version, licence, credits,
// not_affiliated }. Each folder is its place path and id, never a full path.
export function getSettings() {
  return request("/api/settings", { failure: "settings request" });
}

// A credit's licence text, by the credit's id: { ok, name, text }.
export function getLicence(id) {
  return request(`/api/settings/licence?id=${encodeURIComponent(id)}`, { failure: "licence request" });
}

// One kind's folder from Settings, by id (null for "Stop using ..."):
// { ok: true, changed, scan } or { ok: false, message } to show in the row.
// scan is the rescan the change started (as startScan answers), or null.
export function chooseSettingsFolder(kind, id) {
  return request("/api/settings/folder", { body: { kind, id }, failure: "folder change" });
}
