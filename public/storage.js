import {updateCard} from "./core.js";

const DATABASE = "bangla-practice";
const FORMAT = "bangla-practice-v1";
let database;

function open() {
  database ??= new Promise((resolve, reject) => {
    const request = indexedDB.open(DATABASE, 1);
    request.onupgradeneeded = () => {
      request.result.createObjectStore("cards", {keyPath: "id"});
      request.result.createObjectStore("reviews", {keyPath: "id", autoIncrement: true});
    };
    request.onsuccess = () => resolve(request.result);
    request.onerror = () => reject(request.error);
    request.onblocked = () => reject(new Error("Close any other Bangla Practice tabs and reload."));
  });
  return database;
}

function done(transaction) {
  return new Promise((resolve, reject) => {
    transaction.oncomplete = resolve;
    transaction.onabort = () => reject(transaction.error || new Error("Storage transaction cancelled."));
  });
}

export async function snapshot() {
  const db = await open();
  const transaction = db.transaction(["cards", "reviews"]);
  const cards = transaction.objectStore("cards").getAll();
  const reviews = transaction.objectStore("reviews").getAll();
  await done(transaction);
  return {cards: new Map(cards.result.map(card => [card.id, card])), reviews: reviews.result};
}

export async function recordReview(review) {
  const db = await open();
  const transaction = db.transaction(["cards", "reviews"], "readwrite");
  const cards = transaction.objectStore("cards");
  const request = cards.get(review.itemId);
  let card;
  request.onsuccess = () => {
    card = updateCard(request.result, review.itemId, review.read && review.meaning, review.time);
    cards.put(card);
    transaction.objectStore("reviews").add(review);
  };
  await done(transaction);
  return card;
}

export function exportProgress(store) {
  return JSON.stringify({format: FORMAT, cards: [...store.cards.values()], reviews: store.reviews}, null, 2);
}

const timestamp = value => Number.isSafeInteger(value) && value >= 0 && value <= 8.64e15;
const itemKey = value => typeof value === "string" && value.length > 0;
const positive = value => Number.isSafeInteger(value) && value > 0;
const MODES = new Set(["script", "choice", "arrange", "cloze"]);

export function validateBackup(raw) {
  const backup = JSON.parse(raw);
  if (backup?.format !== FORMAT || !Array.isArray(backup.cards) || !Array.isArray(backup.reviews)) {
    throw new Error("Choose a Bangla Practice progress backup.");
  }
  const cardIds = new Set();
  for (const card of backup.cards) {
    if (!itemKey(card?.id) || cardIds.has(card.id) || ![card.first, card.last, card.due].every(timestamp)
      || card.first > card.last || card.due < card.last || !Number.isInteger(card.level)
      || card.level < -1 || card.level > 4 || !positive(card.reviews)) {
      throw new Error("This backup contains an invalid review schedule.");
    }
    cardIds.add(card.id);
  }
  const reviewIds = new Set();
  for (const review of backup.reviews) {
    if (!positive(review?.id) || reviewIds.has(review.id) || !cardIds.has(review.itemId) || !timestamp(review.time)
      || typeof review.read !== "boolean" || typeof review.meaning !== "boolean" || !MODES.has(review.mode)) {
      throw new Error("This backup contains an invalid review history.");
    }
    reviewIds.add(review.id);
  }
  return backup;
}

export async function importProgress(backup) {
  const db = await open();
  const transaction = db.transaction(["cards", "reviews"], "readwrite");
  const cards = transaction.objectStore("cards");
  const reviews = transaction.objectStore("reviews");
  cards.clear();
  reviews.clear();
  for (const card of backup.cards) cards.put(card);
  for (const review of backup.reviews) reviews.put(review);
  await done(transaction);
}
