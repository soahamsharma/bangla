"""Report base-letter counts in the deck's Bangla prompts as CSV."""

from collections import Counter
import csv
from pathlib import Path
import re
import sys
from unicodedata import normalize


DECK = Path(__file__).resolve().parents[1] / "public" / "data"
FILES = ("script", "words", "phrases")


def read_cards(name):
    with (DECK / f"{name}.csv").open(encoding="utf-8-sig", newline="") as file:
        return list(csv.DictReader(file))


def base_letter_cards(cards):
    return [
        card for card in cards
        if card["id"].startswith("script-vowel-")
        or card["id"].endswith("-bare")
        or card["id"] == "script-khanda-ta"
    ]


def main():
    decks = {name: read_cards(name) for name in FILES}
    letters = {
        normalize("NFD", card["bn"]): card["bn"]
        for card in base_letter_cards(decks["script"])
    }
    if not letters:
        raise ValueError("No base letters found in script.csv")

    # Prefer nukta letters over their shorter base, so ড় counts separately from ড.
    matcher = re.compile("|".join(re.escape(letter) for letter in sorted(letters, key=len, reverse=True)))
    counts = {name: Counter() for name in FILES}
    phrase_rows = Counter()
    for name, cards in decks.items():
        for card in cards:
            matches = matcher.findall(normalize("NFD", card["bn"]))
            counts[name].update(matches)
            if name == "phrases":
                phrase_rows.update(set(matches))

    writer = csv.writer(sys.stdout, lineterminator="\n")
    writer.writerow(["letter", "script_occurrences", "word_occurrences", "phrase_occurrences",
                     "total_occurrences", "phrase_rows"])
    for letter in sorted(letters, key=lambda letter: (phrase_rows[letter], counts["phrases"][letter])):
        script, words, phrases = (counts[name][letter] for name in FILES)
        writer.writerow([letters[letter], script, words, phrases, script + words + phrases, phrase_rows[letter]])


if __name__ == "__main__":
    main()
