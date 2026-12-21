# Bangla Practice

A static web app for practicing Kolkata Bangla on Android Chrome. A session presents the Bangla item, checks a Latin-script reading, then tests the meaning or written form. Due dates and review history are stored in IndexedDB on the phone.

See the [developer handoff](DEVELOPMENT.md) for the runtime architecture, deck invariants, and release checks.

## Preview on a computer

Run this command from the project directory.

```sh
python3 -m http.server 8000 --directory public
```

Open `http://localhost:8000`. Localhost supports service workers. For phone sharing, serve the contents of `public/` at a static HTTPS address. The first visit needs a connection. Once **Ready for offline use** appears, open the same address in airplane mode or launch it from Chrome's optional home-screen icon.

On the **Progress** tab, download a JSON backup and restore it through the file picker. Restoration replaces the current review history. A progress backup can be restored into an app served at a different address. Keep backups outside Chrome's site storage.

On **Practice**, choose how many due items to review. After the batch, choose how many new items to practice or finish for now. When reviews are pending, enter `0` to go straight to the new-item choice. The initial suggestions are up to 15 reviews and five new items, and you can choose any count up to the items available for the selected deck filter.

Each completed practice attempt covers a letter or vowel sign. Words and phrases unlock as soon as all their base letters and vowel signs are covered, including partway through a mixed session. If the Words or Phrases list is waiting on script practice, continue under **Script** or **All items**.

After an update is published, open the app while connected, reload once, then close every tab or installed app window for the site before reopening it. Choose **Practice → All items** to use the new lesson order. Completed attempts already saved on that device count toward unlocking, and your due reviews keep their scheduled dates.

## Publish to GitHub Pages

In the GitHub repository, open **Settings → Pages** and choose **GitHub Actions** as the source. In **Actions**, run **Publish Bangla Practice** on the default branch. The workflow publishes `public/` and displays the site URL in the deployment result. Subsequent pushes to the default branch with site changes publish automatically. [GitHub Pages setup](https://docs.github.com/en/pages/getting-started-with-github-pages/configuring-a-publishing-source-for-your-github-pages-site)

To upload and deploy an existing personal repository in one step, use a terminal with Git and GitHub CLI. The script opens GitHub's browser sign-in if needed and publishes from a temporary checkout.

```sh
bash tools/publish_github_pages.sh OWNER/REPO
```

The Pages site and deck are publicly reachable on ordinary GitHub Pages hosting. To move existing practice progress from localhost, export it there and restore it once at the new address.

The **Verify published site** job checks the deployed files against the release. It then uses mobile Chromium emulation to reopen the site offline, check the phrase count, complete a review, and verify the saved progress. A phone check can confirm that Android Chrome also offers installation and launches the installed app in airplane mode.

To check the public files from a network-connected terminal without installing a browser test runtime, run `python3 tools/verify_pages.py https://OWNER.github.io/REPO/`.

## Edit the deck

All three UTF-8 CSVs live in `public/data/`. Keep existing IDs stable, and prefix IDs for new rows with the item type.

| File | Contents |
| --- | --- |
| `script.csv` | Eleven independent vowels, 35 consonant bases with 10 dependent vowels each, 10 standalone vowel signs, six special signs/forms, and 40 selected conjuncts |
| `words.csv` | 329 common and practical words, with original English glosses and Kolkata-oriented readings |
| `phrases.csv` | 133 everyday phrases with English translations, authored distractors, and selected cloze prompts |

`roman` is the displayed reading. Put alternate Latin spellings in `aliases`, separated by `|`. Phrases also support noted word-level variants in the form `bhalo=valo|achhi=achi`. The same delimiter works for `accepted`, `distractors`, and `cloze_answers`. Use `___` for the blank in `cloze`. Script prompts are written in `prompt`; `answer` is the correct feature and `distractors` contains the other choices. Conjuncts use their example words as context.

Every card shows its broad Kolkata-oriented IPA in the reading feedback. Script cards use the isolated teaching sound, the spoken name of a mark, or the conjunct's pronunciation in its example. Edit `tools/make_script.py` and run it to regenerate the script CSV. The consonant table covers the regular modern Bangla vowel matrix for study. Rare combinations may lack everyday example words. The conjunct list is a teaching selection.

Edit `tools/word_readings.csv` to set the IPA for a written vocabulary form wherever it appears. The readings are broad transcriptions, with one model per form and one space per word boundary in a phrase. The initial vocabulary transcriptions were drafted with eSpeak NG and adjusted against the deck and Bengali pronunciation references. The deck is pending independent language review.

`tools/build_readings.py` generates `ipa` and `ipa_aliases` for the deck. For example, `/a/` permits `a` and `aa`. A `spellings` entry such as `æ=ai` on কেমন licenses `ai` for that sound in that word. The generator skips spellings that would introduce a match shared by different IPA readings in the deck. The app uses authored `aliases` and `word_aliases` alongside the generated spellings. It checks spellings at their word positions, so variants can combine within a phrase.

After editing the deck, rebuild the readings, then regenerate the lesson order. The sorter measures how often script letters, signs, and forms appear in the word and phrase prompts. It places each word and phrase immediately after the last script card it needs, and starts with the simplest items when several unlock together. Complexity is the number of distinct written base letters. The sorter preserves card IDs so existing review progress still applies.

```sh
python3 tools/build_readings.py
python3 tools/sort_deck.py
```

`python3 tools/build_readings.py --check` verifies the generated columns. Add `--collisions` to see the excluded spellings and their competing IPA readings.

After editing any file served by the service worker, update the cache revision.

```sh
python3 tools/version_release.py
```

This changes the cache revision when a bundled file changes. Publish the complete `public/` directory together. Open tabs can finish using the existing release. The next release becomes active after those tabs close.

## Audit letter coverage

Run this command to get a CSV report, sorted by how many phrase cards contain each letter.

```sh
python3 tools/letter_frequency.py
```

The report counts base letters in the Bangla prompts across script cards, words, and phrases. It counts each consonant in a conjunct, preserves nukta letters such as `ড়`, and counts independent vowels as written. Dependent vowel signs and other marks are skipped. `phrase_occurrences` counts repeated letters, while `phrase_rows` counts each phrase at most once per letter. Letters with zero occurrences are included.

## References

- [W3C Bengali Layout Requirements](https://www.w3.org/International/ilreq/bengali/) and [Unicode Bangla script reference](https://unicode.org/versions/Unicode17.0.0/core-spec/chapter-12/) for script structure.
- The pronunciation references describe the Kolkata sound inventory and give IPA examples for selected words. [Sameer ud Dowla Khan's phonology study](https://linguistics.ucla.edu/general/matheses/Khan_UCLA_MA_2006.pdf#page=42), [Wiktionary Bengali pronunciation guide](https://en.wiktionary.org/wiki/Appendix:Bengali_pronunciation).
- [Hermit Dave's Bangla FrequencyWords list](https://github.com/hermitdave/FrequencyWords/blob/master/content/2018/bn/bn_50k.txt), based on [OpenSubtitles](https://www.opensubtitles.org/), was consulted while selecting frequent everyday forms. The deck uses original glosses and groups vocabulary for practice.
- The bundled Noto Serif Bengali font is distributed under the SIL Open Font License. See the [font license](public/assets/noto-license.txt).
