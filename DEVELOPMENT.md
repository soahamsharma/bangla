# Bangla Practice developer handoff

## Phase baseline

Bangla Practice is a static, offline-first web app for personal study of Kolkata Bangla on Android Chrome. It runs from the browser or an optional home-screen shortcut. The release consists of the files under `public/` and requires a static HTTPS host for offline use on a phone. The repository uses GitHub Pages. [Repository](https://github.com/soahamsharma/bangla), [app](https://soahamsharma.github.io/bangla/).

The deck has 914 cards across 452 script forms, 329 words, and 133 phrases. Learners choose the size of the due-review batch and then the new-item batch. Each card checks a Latin-script reading and shows the model reading with IPA before the script or translation exercise. Vocabulary exercises use multiple choice, word arrangement, or a cloze prompt as available.

## Runtime map

| Area | Source | Responsibility |
| --- | --- | --- |
| Practice, Deck, and Progress screens | [public/app.js](public/app.js) | Loads the deck and progress, runs sessions, renders exercises, and handles backups. |
| Grading and scheduling | [public/core.js](public/core.js) | Parses deck CSVs, checks readings, plans new items, selects exercises, and computes due dates. |
| Local progress | [public/storage.js](public/storage.js) | Stores schedule records and review events in one IndexedDB transaction and imports or exports JSON backups. |
| Offline app | [public/sw.js](public/sw.js) and [public/manifest.webmanifest](public/manifest.webmanifest) | Caches the bundled app, deck, and font and provides home-screen metadata. |

Card IDs are the link between the CSVs, schedules, and backups. Preserve IDs when revising a prompt or changing deck order. The IndexedDB database is `bangla-practice` at schema version 1. Its `cards` store holds due dates and practice counts, and its `reviews` store holds the two grading results and timestamp for each attempt. Both answers must pass for the interval to advance through 1, 3, 7, 14, and 30 days. A miss resets the level and schedules a retry after three minutes. Progress is scoped to the browser origin. A `bangla-practice-v1` backup can move progress to another origin and replaces the destination history on import.

## Lesson order and readings

`tools/sort_deck.py` calculates `order`, `prerequisites`, and `complexity` from the deck. Script order is frequency-informed. Each word or phrase needs its written base letters and dependent vowel signs. One completed attempt covers a prerequisite even if either answer was missed. In a mixed batch, the planner can schedule a vocabulary card after its prerequisites earlier in that same batch. When multiple items unlock together, fewer distinct base letters come first, with words ahead of phrases at equal complexity.

`tools/make_script.py` owns the script inventory and its IPA. `tools/word_readings.csv` maps written vocabulary forms to broad IPA and optional sound-specific spellings. `tools/build_readings.py` compiles those readings into `ipa` and `ipa_aliases` in the three public CSVs. The grading path combines exact model or authored readings with generated spellings at the corresponding word positions. The generator excludes new spellings that would be shared by different IPA readings. For example, the scoped `æ=ai` entry for কেমন allows `kaimon` in that word and in phrases containing it. Explicit exceptions belong in the deck's `aliases` or phrase `word_aliases` columns.

Follow the [deck editing instructions](README.md#edit-the-deck) when adding content. Rebuild readings before sorting the deck. Run `python3 tools/build_readings.py --check` to verify the generated CSVs and use `--collisions` to inspect excluded spellings. Run `python3 tools/letter_frequency.py` to check phrase coverage after changing prompts. The full deck is pending independent Bengali language review, including the new IPA transcriptions.

## Verify and release

Use the [local preview instructions](README.md#preview-on-a-computer) for normal development. The Python deck tools use the standard library. The browser app serves the files in `public/` directly.

The phase-close checks covered all 914 IPA rows, 49 targeted grading cases, lesson unlocks, review persistence, and service-worker caching using simulated browser APIs. The committed Chromium verifier covers an offline reload, phrase deck loading, accepted and rejected readings, IPA feedback, and progress persistence.

Before publishing changes under `public/`, run `python3 tools/version_release.py` and include the updated `public/sw.js`. It fingerprints the precached files so the browser installs one complete asset revision. An open app tab can keep using the previous revision until the tab closes.

A push with site changes to the repository's default branch triggers [the Pages workflow](.github/workflows/pages.yml). It publishes `public/`, checks the live bytes against the release, then runs mobile Chromium offline on Ubuntu 24.04. The same checks can be run from a network-connected terminal. The `--browser` option uses Playwright and Chromium.

```sh
python3 tools/verify_pages.py https://soahamsharma.github.io/bangla/
python3 tools/verify_pages.py https://soahamsharma.github.io/bangla/ --browser
```

An Android smoke check for a new release starts by loading the app online, then reopening it in airplane mode after **Ready for offline use** appears. Complete a review and reopen the app to confirm the result persisted.
