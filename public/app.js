import {
  KINDS, LABELS, loadDeck, localDay, makeExercise, matches, readingMatches, reviewSummary,
} from "./core.js";
import {
  exportProgress, importProgress, recordReview, snapshot, validateBackup,
} from "./storage.js";

const main = document.querySelector("#main");
const offline = document.querySelector("#offline-status");
const offlineLabel = document.querySelector("#offline-label");
const nav = [...document.querySelectorAll("[data-page]")];
const kinds = ["all", ...KINDS];
const titles = {all: "Mixed practice", script: "Script practice", word: "Word practice", phrase: "Phrase practice"};
const singular = {script: "Script", word: "Word", phrase: "Phrase"};
const defaultBatchSize = {due: 15, fresh: 5};
const lockedMessage = "Practice the required letters and vowel signs under Script or All items to unlock more.";
const number = new Intl.NumberFormat();
let deck;
let store;
let page;
let session;
let filter = "all";
let deckFilter = "all";
let query = "";
let deckLimit = 40;
let statusMessage = "";
let renderVersion = 0;
let refreshTimer;
let requestedPersistence = false;

const escapeChars = {"&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;"};
const h = value => String(value ?? "").replace(/[&<>"']/gu, char => escapeChars[char]);
const fmt = count => number.format(count);

function offlineState(text, ready = false) {
  offlineLabel.textContent = text;
  offline.classList.toggle("ready", ready);
}

function markOfflineReady() {
  if (deck && store && navigator.serviceWorker?.controller) {
    offlineState("Ready for offline use", true);
  }
}

async function prepareOffline() {
  if (!("serviceWorker" in navigator)) {
    offlineState("Offline needs HTTPS");
    return;
  }
  try {
    const registration = await navigator.serviceWorker.register("./sw.js");
    const watch = worker => {
      worker?.addEventListener("statechange", () => {
        if (worker.state === "redundant" && !navigator.serviceWorker.controller) {
          offlineState("Offline setup failed · reload");
        }
      });
    };
    watch(registration.installing);
    registration.addEventListener("updatefound", () => watch(registration.installing));
    navigator.serviceWorker.addEventListener("controllerchange", markOfflineReady);
    markOfflineReady();
  } catch {
    offlineState("Offline setup unavailable");
  }
}

function chips(selected) {
  return kinds.map(kind => `<button type="button" class="chip" data-kind="${kind}" aria-pressed="${selected === kind}">${LABELS[kind]}</button>`).join("");
}

function focus(sel) {
  const element = main.querySelector(sel);
  element?.focus({preventScroll: true});
}

function laterLabel(epoch, now) {
  const date = new Date(epoch);
  if (localDay(epoch) === localDay(now)) {
    return `today at ${date.toLocaleTimeString([], {hour: "numeric", minute: "2-digit"})}`;
  }
  return date.toLocaleString([], {month: "short", day: "numeric", hour: "numeric", minute: "2-digit"});
}

function batchForm(phase, available, canSkipReviews = false) {
  const reviews = phase === "due";
  const value = Math.min(defaultBatchSize[phase], available);
  return `<form id="session-size" class="session-size">
    <label for="item-count">${reviews ? "Items to review" : "New items to practice"}</label>
    <div class="actions">
      <input id="item-count" type="number" inputmode="numeric" required value="${value}"
        min="${canSkipReviews ? 0 : 1}" max="${available}" ${canSkipReviews ? 'aria-describedby="skip-hint"' : ""}>
      <button type="submit" class="primary">${reviews ? "Start review" : "Practice new items"} <span aria-hidden="true">→</span></button>
    </div>
    ${canSkipReviews ? '<p class="muted" id="skip-hint">Choose 0 to go straight to new items.</p>' : ""}
  </form>`;
}

function bindBatchForm(phase) {
  const form = main.querySelector("#session-size");
  form?.addEventListener("submit", event => {
    event.preventDefault();
    const count = main.querySelector("#item-count").valueAsNumber;
    if (count === 0) {
      renderFinished();
      return;
    }
    const queue = reviewSummary(deck, store.cards, filter)[phase].slice(0, count);
    if (!queue.length) {
      renderHome();
      return;
    }
    clearTimeout(refreshTimer);
    session = {phase, queue, index: 0, passed: 0};
    renderReading(true);
  });
}

function renderHome() {
  clearTimeout(refreshTimer);
  const now = Date.now();
  const summary = reviewSummary(deck, store.cards, filter, now);
  const phase = summary.due.length ? "due" : "fresh";
  const available = summary[phase].length;
  const subtext = Number.isFinite(summary.next) ? `Next review ${laterLabel(summary.next, now)}` : "No items are due";
  main.innerHTML = `
    <section class="hero" aria-labelledby="hero-title">
      <div class="hero-content">
        <p class="eyebrow">Kolkata Bangla</p>
        <h1 id="hero-title">Bangla practice</h1>
        <p>Read the script, then recall the meaning.</p>
      </div>
      <div class="hero-type" lang="bn" aria-hidden="true"><span>অ</span><span>কা</span></div>
    </section>
    <section class="panel practice-panel" aria-labelledby="practice-title">
      <div class="section-heading"><div><h2 id="practice-title">Today's practice</h2>
        <p>Review due items and learn a few new ones.</p></div></div>
      <div class="chips" role="group" aria-label="Practice items">${chips(filter)}</div>
      <div class="metrics">
        <div class="metric"><span class="metric-number">${fmt(summary.due.length)}</span><span>Due for review</span></div>
        <div class="metric"><span class="metric-number">${fmt(summary.fresh.length)}</span><span>${filter === "all" ? "New items remaining" : "New items available"}</span></div>
      </div>
      ${available ? batchForm(phase, available, phase === "due" && summary.fresh.length > 0)
        : `<p class="practice-status muted">${h(subtext)}</p>`}
      ${summary.locked ? `<p class="practice-status muted">${fmt(summary.locked)} waiting on script practice. ${h(lockedMessage)}</p>` : ""}
    </section>
    <a class="deck-link" href="#deck"><span>Browse the deck</span><span>${fmt(deck.length)} study items <span aria-hidden="true">↗</span></span></a>`;
  main.querySelector(".chips").addEventListener("click", event => {
    const button = event.target.closest("[data-kind]");
    if (!button) return;
    filter = button.dataset.kind;
    renderHome();
    focus(`[data-kind="${filter}"]`);
  });
  if (available) bindBatchForm(phase);
  const midnight = new Date(now).setHours(24, 0, 0, 0);
  refreshTimer = setTimeout(renderHome, Math.max(100, Math.min(summary.next, midnight) - now));
}

function reviewFrame(item, step, content, caption = item.context) {
  const {index, queue} = session;
  return `
    <section class="review" aria-label="${titles[filter]}">
      <div class="review-top"><button type="button" class="text-button" id="leave">← End session</button>
        <span>Item ${index + 1} of ${queue.length}</span></div>
      <progress class="review-bar" value="${index + (step === 2 ? 0.5 : 0)}" max="${queue.length}" aria-label="Session progress"></progress>
      <div class="prompt-card">
        <span class="item-kind">${singular[item.kind]}</span>
        <p class="bangla prompt-text ${item.kind === "phrase" ? "is-phrase" : ""}" lang="bn">${h(item.bn)}</p>
        ${caption ? `<p class="prompt-context" ${item.kind === "script" && item.topic === "Conjuncts" ? 'lang="bn"' : ""}>${h(caption)}</p>` : ""}
      </div>
      <div class="panel answer-panel">
        <div class="stage-label">Step ${step} of 2</div>
        ${content}
      </div>
    </section>`;
}

function bindLeave() {
  main.querySelector("#leave").addEventListener("click", () => {
    session = null;
    renderHome();
    focus("#hero-title");
  });
}

function renderReading(moveFocus = false) {
  const item = session.queue[session.index];
  main.innerHTML = reviewFrame(item, 1, `
    <h1 id="step-title" tabindex="-1">${item.topic === "Special forms" ? "Type the name or reading" : "How does this read?"}</h1>
    <form id="reading" novalidate>
      <label for="roman">Type the Bangla reading in Latin letters.</label>
      <input type="text" id="roman" autocomplete="off" autocapitalize="none" spellcheck="false" enterkeyhint="done" required>
      <p id="reading-error" class="feedback" role="alert" hidden>Enter a reading or choose Show reading.</p>
      <div class="actions">
        <button type="submit" class="primary">Check reading <span aria-hidden="true">→</span></button>
        <button type="button" id="reveal-reading" class="text-button">Show reading</button>
      </div>
    </form>`);
  bindLeave();
  const input = main.querySelector("#roman");
  main.querySelector("#reading").addEventListener("submit", event => {
    event.preventDefault();
    if (!input.value.trim()) {
      main.querySelector("#reading-error").hidden = false;
      input.focus();
      return;
    }
    renderMeaning(item, readingMatches(input.value, item));
  });
  main.querySelector("#reveal-reading").addEventListener("click", () => renderMeaning(item, false));
  if (moveFocus) {
    window.scrollTo(0, 0);
    focus("#step-title");
  }
}

function renderMeaning(item, read) {
  const exercise = makeExercise(item, deck, store.cards.get(item.id)?.reviews);
  let task;
  if (exercise.choices) {
    task = `<div class="choices" role="group" aria-label="Answer choices">${exercise.choices.map((choice, i) =>
      `<button class="choice" type="button" data-choice="${i}"><span>${String.fromCharCode(65 + i)}</span><span>${h(choice)}</span></button>`).join("")}</div>`;
  } else if (exercise.mode === "cloze") {
    task = `<form id="meaning-form"><label for="meaning-input" class="cloze-line">${h(exercise.sentence)}</label>
      <input type="text" id="meaning-input" autocomplete="off" spellcheck="false" enterkeyhint="done" required>
      <div class="actions"><button type="submit" class="primary">Check answer</button></div></form>`;
  } else {
    task = `<div id="built" class="built-tiles" role="group" aria-label="Your translation"></div>
      <div id="tile-bank" class="tile-bank" role="group" aria-label="Available words"></div>
      <div class="actions"><button type="button" id="check-order" class="primary" disabled>Check answer</button></div>`;
  }
  main.innerHTML = reviewFrame(item, 2, `
    <div class="reading-result ${read ? "correct" : ""}">
      ${read ? "Reading accepted" : "Model reading"} <strong>${h(item.roman)}</strong>
      <span class="reading-ipa">IPA <span lang="bn-fonipa">/${h(item.ipa)}/</span></span>
    </div>
    <h1 id="step-title" tabindex="-1">${h(exercise.prompt)}</h1>
    ${task}
    <div class="actions"><button type="button" id="reveal-answer" class="text-button">Show answer</button></div>
    <p id="save-error" class="feedback" role="alert" hidden></p>`);
  bindLeave();
  focus("#step-title");
  let saving = false;
  const activeSession = session;
  const view = ++renderVersion;
  async function submit(answer) {
    if (saving || activeSession !== session) return;
    saving = true;
    const meaning = answer !== null && matches(answer, exercise.accepted);
    const review = {itemId: item.id, mode: exercise.mode, time: Date.now(), read, meaning};
    try {
      store.cards.set(item.id, await recordReview(review));
      store.reviews.push(review);
      if (!requestedPersistence && matchMedia("(display-mode: standalone)").matches) {
        requestedPersistence = true;
        navigator.storage?.persist?.().catch(() => {});
      }
    } catch {
      saving = false;
      if (view !== renderVersion || activeSession !== session) return;
      const error = main.querySelector("#save-error");
      error.textContent = "Progress couldn't be saved. Try submitting this answer again.";
      error.hidden = false;
      return;
    }
    if (view !== renderVersion || activeSession !== session) {
      if (!session && page === "practice") renderHome();
      return;
    }
    if (read && meaning) session.passed++;
    renderFeedback(item, exercise, review);
  }
  for (const button of main.querySelectorAll("[data-choice]")) {
    button.addEventListener("click", () => submit(exercise.choices[Number(button.dataset.choice)]));
  }
  main.querySelector("#reveal-answer").addEventListener("click", () => submit(null));
  main.querySelector("#meaning-form")?.addEventListener("submit", event => {
    event.preventDefault();
    const answer = main.querySelector("#meaning-input").value;
    if (answer.trim()) submit(answer);
  });
  if (exercise.mode === "arrange") bindTiles(exercise, submit);
}

function bindTiles(exercise, submit) {
  const arrangement = [];
  const built = main.querySelector("#built");
  const bank = main.querySelector("#tile-bank");
  const check = main.querySelector("#check-order");
  const tile = (word, index, action) =>
    `<button type="button" class="tile" data-tile="${index}" aria-label="${action} ${h(word)}">${h(word)}</button>`;
  function drawTiles(focusIndex) {
    built.innerHTML = arrangement.length
      ? arrangement.map(index => tile(exercise.tiles[index], index, "Remove")).join("")
      : '<span class="muted">Tap words below to put them in order.</span>';
    bank.innerHTML = exercise.tiles.map((word, index) =>
      arrangement.includes(index) ? "" : tile(word, index, "Add")).join("");
    check.disabled = !arrangement.length;
    if (focusIndex !== undefined) focus(`[data-tile="${focusIndex}"]`);
  }
  drawTiles();
  built.addEventListener("click", event => {
    const button = event.target.closest("[data-tile]");
    if (!button) return;
    const index = Number(button.dataset.tile);
    arrangement.splice(arrangement.indexOf(index), 1);
    drawTiles(index);
  });
  bank.addEventListener("click", event => {
    const button = event.target.closest("[data-tile]");
    if (!button) return;
    const index = Number(button.dataset.tile);
    arrangement.push(index);
    drawTiles(index);
  });
  check.addEventListener("click", () => submit(arrangement.map(index => exercise.tiles[index]).join(" ")));
}

function renderFeedback(item, exercise, review) {
  const correct = review.read && review.meaning;
  const next = session.index + 1;
  main.innerHTML = reviewFrame(item, 2, `
    <h1 id="step-title" tabindex="-1">${correct ? "Both answers correct" : "You'll review this again soon"}</h1>
    <dl class="result-list">
      <div><dt>Reading <small>${review.read ? "Correct" : "Practice again"}</small></dt><dd>${h(item.roman)}</dd></div>
      <div><dt>${exercise.mode === "script" ? "Written form" : "Meaning"} <small>${review.meaning ? "Correct" : "Practice again"}</small></dt>
        <dd>${h(item.answer)}</dd></div>
    </dl>
    <div class="actions"><button type="button" class="primary" id="next">${next < session.queue.length ? "Next item" : "Finish session"} <span aria-hidden="true">→</span></button></div>`);
  bindLeave();
  focus("#step-title");
  main.querySelector("#next").addEventListener("click", () => {
    session.index = next;
    if (next < session.queue.length) renderReading(true);
    else renderFinished(session);
  });
}

function renderFinished(completed = null) {
  clearTimeout(refreshTimer);
  session = null;
  const summary = reviewSummary(deck, store.cards, filter);
  const fresh = completed?.phase === "fresh" ? 0 : summary.fresh.length;
  const title = completed?.phase === "due" ? "Review complete" : completed ? "Session complete" : "New items";
  main.innerHTML = `<section class="panel finished"><h1 tabindex="-1">${title}</h1>
    ${completed ? `<div class="metrics">
      <div class="metric"><span class="metric-number">${fmt(completed.index)}</span><span>${completed.phase === "due" ? "Items reviewed" : "New items practiced"}</span></div>
      <div class="metric"><span class="metric-number">${fmt(completed.passed)}</span><span>Both steps correct</span></div>
    </div>` : ""}
    ${fresh ? `<p class="practice-status muted">${fmt(fresh)} ${fresh === 1 ? "new item" : "new items"} available.</p>
      ${batchForm("fresh", fresh)}` : ""}
    ${summary.locked && !summary.fresh.length ? `<p class="practice-status muted">${h(lockedMessage)}</p>` : ""}
    <div class="actions"><button type="button" class="${fresh ? "secondary" : "primary"}" id="back">${fresh ? "Finish for now" : "Back to practice"}</button></div></section>`;
  window.scrollTo(0, 0);
  focus("h1");
  if (fresh) bindBatchForm("fresh");
  main.querySelector("#back").addEventListener("click", renderHome);
}

function renderDeck() {
  main.innerHTML = `<section class="panel catalog">
    <div class="section-heading"><div><h1>The deck</h1><p>Look up script forms, common words, and everyday phrases.</p></div></div>
    <div class="chips" role="group" aria-label="Filter the deck">${chips(deckFilter)}</div>
    <label for="deck-search" class="sr-only">Search the deck</label>
    <input id="deck-search" type="search" placeholder="Search Bangla, readings, or meanings" value="${h(query)}">
    <p class="muted" id="deck-count" role="status"></p>
    <ul class="deck-list" id="deck-rows"></ul>
    <button type="button" class="secondary" id="show-more" hidden>Show more</button>
  </section>`;
  function drawList() {
    const needle = query.normalize("NFKC").toLowerCase().trim();
    const results = deck.filter(item => (deckFilter === "all" || item.kind === deckFilter)
      && [item.bn, item.roman, item.answer, item.topic, ...item.aliases].some(value =>
        value.normalize("NFKC").toLowerCase().includes(needle)));
    main.querySelector("#deck-count").textContent = `${fmt(results.length)} ${results.length === 1 ? "item" : "items"}`;
    main.querySelector("#deck-rows").innerHTML = results.slice(0, deckLimit).map(item => `
      <li><div class="bangla deck-bangla" lang="bn">${h(item.bn)}</div>
        <div><strong>${h(item.roman)}</strong><span>${h(item.answer)}</span></div>
        <small>${h(item.topic)}</small></li>`).join("");
    main.querySelector("#show-more").hidden = results.length <= deckLimit;
  }
  drawList();
  main.querySelector(".chips").addEventListener("click", event => {
    const button = event.target.closest("[data-kind]");
    if (!button) return;
    deckFilter = button.dataset.kind;
    deckLimit = 40;
    for (const chip of main.querySelectorAll("[data-kind]")) chip.setAttribute("aria-pressed", chip === button);
    drawList();
  });
  main.querySelector("#deck-search").addEventListener("input", event => {
    query = event.target.value;
    deckLimit = 40;
    drawList();
  });
  main.querySelector("#show-more").addEventListener("click", () => {
    deckLimit += 40;
    drawList();
  });
}

function renderProgress() {
  const known = new Set(deck.map(item => item.id));
  const studied = [...store.cards.keys()].filter(id => known.has(id)).length;
  const today = localDay(Date.now());
  const reviewedToday = store.reviews.filter(review => localDay(review.time) === today).length;
  const readingRate = store.reviews.length
    ? `${Math.round(100 * store.reviews.filter(review => review.read).length / store.reviews.length)}%` : "—";
  const meaningRate = store.reviews.length
    ? `${Math.round(100 * store.reviews.filter(review => review.meaning).length / store.reviews.length)}%` : "—";
  main.innerHTML = `<section class="panel progress-panel">
    <div class="section-heading"><div><h1>Your progress</h1><p>Practice history is saved in this browser.</p></div></div>
    <div class="metrics">
      <div class="metric"><span class="metric-number">${fmt(studied)}</span><span>Items started</span></div>
      <div class="metric"><span class="metric-number">${fmt(reviewedToday)}</span><span>Reviews today</span></div>
      <div class="metric"><span class="metric-number">${readingRate}</span><span>Readings correct</span></div>
      <div class="metric"><span class="metric-number">${meaningRate}</span><span>Meanings correct</span></div>
    </div>
    <div class="backup">
      <h2>Back up progress</h2>
      <p>Save a copy before changing phones or clearing Chrome's site data.</p>
      <div class="actions">
        <button type="button" class="primary" id="export">Export progress</button>
        <button type="button" class="secondary" id="restore">Restore progress</button>
        <input type="file" id="backup-file" accept=".json,application/json" hidden>
      </div>
      <p id="backup-status" role="status" class="muted" ${statusMessage ? "" : "hidden"}>${h(statusMessage)}</p>
    </div>
  </section>`;
  const fileInput = main.querySelector("#backup-file");
  const restore = main.querySelector("#restore");
  const exportButton = main.querySelector("#export");
  restore.addEventListener("click", () => fileInput.click());
  exportButton.addEventListener("click", async () => {
    const current = await snapshot().catch(() => null);
    if (!current) {
      const status = main.querySelector("#backup-status");
      if (status) {
        status.textContent = "Couldn't read saved progress.";
        status.hidden = false;
      }
      return;
    }
    const url = URL.createObjectURL(new Blob([exportProgress(current)], {type: "application/json"}));
    const link = document.createElement("a");
    link.href = url;
    link.download = `bangla-practice-${new Date().toISOString().slice(0, 10)}.json`;
    link.click();
    setTimeout(() => URL.revokeObjectURL(url), 60_000);
  });
  fileInput.addEventListener("change", async () => {
    const file = fileInput.files[0];
    if (!file) return;
    restore.disabled = true;
    try {
      const backup = validateBackup(await file.text());
      if (store.cards.size && !window.confirm("Replace this browser's Bangla progress with the selected backup?")) return;
      await importProgress(backup);
      store = await snapshot();
      statusMessage = "Progress restored.";
    } catch (error) {
      statusMessage = error instanceof SyntaxError ? "This file is not a valid JSON backup." : error.message;
    } finally {
      if (page === "progress") renderProgress();
    }
  });
}

function route(moveFocus = false) {
  if (!deck || !store) return;
  clearTimeout(refreshTimer);
  session = null;
  renderVersion++;
  const location = window.location.hash.slice(1);
  page = ["practice", "deck", "progress"].includes(location) ? location : "practice";
  for (const link of nav) {
    if (link.dataset.page === page) link.setAttribute("aria-current", "page");
    else link.removeAttribute("aria-current");
  }
  if (page === "deck") renderDeck();
  else if (page === "progress") renderProgress();
  else renderHome();
  window.scrollTo(0, 0);
  if (moveFocus) main.focus({preventScroll: true});
}

window.addEventListener("hashchange", () => route(true));
for (const link of document.querySelectorAll(".brand, [data-page]")) {
  link.addEventListener("click", () => {
    if (link.hash === window.location.hash || (!window.location.hash && link.hash === "#practice")) route(true);
  });
}

document.addEventListener("visibilitychange", async () => {
  if (document.hidden || !store || !deck || session) return;
  const version = renderVersion;
  const refreshed = await snapshot().catch(() => null);
  if (!refreshed || version !== renderVersion || session) return;
  store = refreshed;
  if (page === "practice" && main.querySelector("#practice-title")) renderHome();
  if (page === "progress" && !main.querySelector("#restore")?.disabled) renderProgress();
});

prepareOffline();
Promise.all([loadDeck(), snapshot()]).then(([items, progress]) => {
  deck = items;
  store = progress;
  main.setAttribute("aria-busy", "false");
  route();
  markOfflineReady();
}).catch(error => {
  offlineState("Offline setup incomplete");
  main.setAttribute("aria-busy", "false");
  main.innerHTML = `<section class="panel loading"><h1>Couldn't open Bangla Practice</h1>
    <p role="alert">${h(error.message)}</p><button type="button" class="primary" id="reload">Reload</button></section>`;
  main.querySelector("#reload").addEventListener("click", () => window.location.reload());
});
