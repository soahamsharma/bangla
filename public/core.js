export const KINDS = ["script", "word", "phrase"];
export const LABELS = {
  all: "All items", script: "Script", word: "Words", phrase: "Phrases",
};
export const DAY = 86_400_000;
const INTERVALS = [1, 3, 7, 14, 30];
const RETRY_DELAY = 180_000;

export function localDay(epoch) {
  return new Date(epoch).toDateString();
}

export function normalize(value) {
  return value.normalize("NFKC").toLowerCase()
    .replace(/[‘’]/gu, "'")
    .replace(/[.!?।,;:]+(?=\s|$)/gu, "")
    .replace(/\s+/gu, " ").trim();
}

export function matches(value, accepted) {
  const text = normalize(value);
  return Boolean(text) && accepted.some(answer => normalize(answer) === text);
}

export function readingMatches(value, item) {
  const text = normalize(value);
  if (!text) return false;
  const typed = text.split(" ");
  return [item.roman, ...item.aliases].some(reading => {
    const reference = normalize(reading).split(" ");
    const ipaAliases = reference.length === item.ipaAliases?.length ? item.ipaAliases : [];
    return typed.length === reference.length && typed.every((token, i) =>
      token === reference[i]
      || (item.kind === "phrase" && item.wordAliases?.[reference[i]]?.includes(token))
      || ipaAliases[i]?.includes(token));
  });
}

export function parseCSV(source) {
  const records = [];
  let fields = [];
  let value = "";
  let quoted = false;
  for (let i = 0; i < source.length; i++) {
    const char = source[i];
    if (char === '"') {
      if (quoted && source[i + 1] === '"') {
        value += '"';
        i++;
      } else {
        quoted = !quoted;
      }
    } else if (!quoted && (char === "," || char === "\n")) {
      fields.push(value);
      value = "";
      if (char === "\n") {
        records.push(fields);
        fields = [];
      }
    } else if (quoted || char !== "\r") {
      value += char;
    }
  }
  if (quoted) throw new Error("A deck CSV contains an unclosed quote.");
  if (fields.length || value) records.push([...fields, value]);
  const headers = records.shift()?.map(field => field.replace(/^\uFEFF/u, ""));
  if (!headers?.includes("id")) throw new Error("A deck CSV is missing its ID column.");
  return records.filter(row => row.some(Boolean)).map(row => {
    if (row.length !== headers.length) throw new Error("A deck CSV row has the wrong number of fields.");
    return Object.fromEntries(headers.map((name, i) => [name, row[i].trim()]));
  });
}

function split(value) {
  return value ? value.split("|").map(part => part.trim()).filter(Boolean) : [];
}

export async function loadDeck() {
  const groups = await Promise.all(KINDS.map(async kind => {
    const file = {script: "script", word: "words", phrase: "phrases"}[kind];
    const response = await fetch(`./data/${file}.csv`);
    if (!response.ok) throw new Error(`Could not load ${file}.csv.`);
    return parseCSV(await response.text()).map((row, i) => {
      const wordAliases = Object.fromEntries(split(row.word_aliases).map(group => {
        const [first, ...alternatives] = group.split("=").map(normalize);
        return [first, alternatives];
      }));
      const item = {
        ...row, kind, order: Number(row.order), complexity: Number(row.complexity), wordAliases,
        prerequisites: split(row.prerequisites),
        aliases: split(row.aliases), ipaAliases: row.ipa_aliases?.split(";").map(split),
        accepted: split(row.accepted),
        distractors: split(row.distractors), clozeAnswers: split(row.cloze_answers),
      };
      if (!item.id || !item.bn || !item.roman || !item.ipa || !item.ipaAliases || !item.answer
          || (kind === "script" && (!item.prompt || item.distractors.length < 2))
          || (item.cloze && (!item.cloze.includes("___") || !item.clozeAnswers.length))) {
        throw new Error(`Incomplete deck item ${item.id || i + 1}.`);
      }
      if (!Number.isSafeInteger(item.order) || item.order < 1 || row.prerequisites === undefined
          || (kind !== "script" && (!Number.isSafeInteger(item.complexity) || item.complexity < 1 || !item.prerequisites.length))) {
        throw new Error(`Missing or invalid lesson order for ${item.id}. Run tools/sort_deck.py.`);
      }
      return item;
    });
  }));
  const items = groups.flat().sort((a, b) => a.order - b.order);
  const byId = new Map(items.map(item => [item.id, item]));
  if (byId.size !== items.length) throw new Error("Duplicate deck IDs.");
  if (new Set(items.map(item => item.order)).size !== items.length) throw new Error("Duplicate lesson order.");
  for (const item of items) {
    if (item.prerequisites.some(id => {
      const parent = byId.get(id);
      return parent?.kind !== "script" || parent.order >= item.order;
    })) throw new Error(`Invalid script prerequisites for ${item.id}. Run tools/sort_deck.py.`);
  }
  return items;
}

function planNewItems(candidates, cards) {
  const scripts = candidates.filter(item => item.kind === "script");
  const positions = new Map(scripts.map((item, i) => [item.id, i + 1]));
  const vocabulary = Array.from({length: scripts.length + 1}, () => []);
  let locked = 0;
  for (const item of candidates) {
    if (item.kind === "script") continue;
    // A new script card earlier in the batch is saved before the next card is shown.
    const after = Math.max(...item.prerequisites.map(id => cards.has(id) ? 0 : positions.get(id) ?? Infinity));
    if (after === Infinity) locked++;
    else vocabulary[after].push(item);
  }
  for (const group of vocabulary) {
    group.sort((a, b) => a.complexity - b.complexity
      || Number(a.kind === "phrase") - Number(b.kind === "phrase") || a.order - b.order);
  }
  const fresh = [...vocabulary[0]];
  for (const [i, script] of scripts.entries()) fresh.push(script, ...vocabulary[i + 1]);
  return {fresh, locked};
}

export function reviewSummary(items, cards, kind, now = Date.now()) {
  const due = [];
  const candidates = [];
  const later = [];
  for (const item of items) {
    if (kind !== "all" && item.kind !== kind) continue;
    const card = cards.get(item.id);
    if (!card) candidates.push(item);
    else if (card.due <= now) due.push(item);
    else later.push(card.due);
  }
  due.sort((a, b) => cards.get(a.id).due - cards.get(b.id).due);
  return {due, ...planNewItems(candidates, cards), next: Math.min(...later)};
}

export function updateCard(previous, itemId, passed, now) {
  const level = passed ? Math.min((previous?.level ?? -1) + 1, INTERVALS.length - 1) : -1;
  return {
    id: itemId, first: previous?.first ?? now, last: now, level,
    due: now + (passed ? INTERVALS[level] * DAY : RETRY_DELAY),
    reviews: (previous?.reviews ?? 0) + 1,
  };
}

function shuffle(items) {
  const result = [...items];
  for (let i = result.length - 1; i > 0; i--) {
    const other = Math.floor(Math.random() * (i + 1));
    [result[i], result[other]] = [result[other], result[i]];
  }
  return result;
}

function englishTiles(text) {
  return text.trim().replace(/[.!?]+$/u, "").split(/\s+/u);
}

export function makeExercise(item, deck, reviews = 0) {
  if (item.kind === "script") {
    return {
      mode: "script", prompt: item.prompt, accepted: [item.answer],
      choices: shuffle([item.answer, ...item.distractors]),
    };
  }
  const accepted = [item.answer, ...item.accepted];
  const modes = ["choice"];
  const tiles = englishTiles(item.answer);
  if (item.kind === "phrase" && tiles.length >= 3) modes.push("arrange");
  if (item.cloze) modes.push("cloze");
  const offset = item.order - 1;
  const mode = modes[(reviews + offset) % modes.length];
  if (mode === "arrange") {
    const options = shuffle(tiles);
    if (options.join(" ") === tiles.join(" ")) {
      const differing = options.findIndex(tile => tile !== options[0]);
      if (differing > 0) [options[0], options[differing]] = [options[differing], options[0]];
    }
    return {mode, prompt: "Build the English translation.", accepted, tiles: options};
  }
  if (mode === "cloze") {
    return {mode, prompt: "Complete the English translation.", sentence: item.cloze, accepted: item.clozeAnswers};
  }
  const seen = new Set(accepted.map(normalize));
  const available = deck.filter(candidate => candidate.kind === item.kind && candidate.id !== item.id);
  const ordered = [
    ...item.distractors,
    ...shuffle(available.filter(candidate => candidate.topic === item.topic)).map(candidate => candidate.answer),
    ...shuffle(available).map(candidate => candidate.answer),
  ];
  const wrong = [];
  for (const answer of ordered) {
    if (seen.has(normalize(answer))) continue;
    seen.add(normalize(answer));
    wrong.push(answer);
    if (wrong.length === 3) break;
  }
  return {mode, prompt: "What does this mean in English?", accepted, choices: shuffle([item.answer, ...wrong])};
}
