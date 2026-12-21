"""Compile broad IPA and its accepted Latin spellings into the deck CSVs."""

import argparse
from collections import defaultdict
import csv
from dataclasses import dataclass
import io
from itertools import product
from pathlib import Path
import re
from tempfile import TemporaryDirectory
from unicodedata import normalize

from letter_frequency import DECK, FILES
from sort_deck import ORDER_FIELDS


LEXICON = Path(__file__).with_name("word_readings.csv")
READING_FIELDS = ("ipa", "ipa_aliases")
# Each entry spells a sound that is actually present in the IPA. Shared Latin
# spellings are checked for conflicts across the deck below.
SPELLINGS = {
    "a": ("a", "aa"), "i": ("i", "ee"), "u": ("u", "oo"),
    "e": ("e",), "æ": ("e", "ae"), "ɔ": ("o", "ô"), "o": ("o",),
    "ã": ("ã",), "ẽ": ("ẽ",), "õ": ("õ",), "æ̃": ("æ̃",),
    "i̯": ("i",), "u̯": ("u",), "o̯": ("o",), ".": ("",),
    "k": ("k",), "kʰ": ("kh",), "ɡ": ("g",), "ɡʱ": ("gh",),
    "tʃ": ("ch",), "tʃʰ": ("chh",), "dʒ": ("j",), "dʒʱ": ("jh",),
    "ʈ": ("t", "ṭ"), "ʈʰ": ("th", "ṭh"), "ɖ": ("d", "ḍ"), "ɖʱ": ("dh", "ḍh"),
    "t̪": ("t",), "t̪ʰ": ("th",), "d̪": ("d",), "d̪ʱ": ("dh",),
    "p": ("p",), "pʰ": ("ph",), "b": ("b",), "bʱ": ("bh",),
    "m": ("m",), "n": ("n",), "ŋ": ("ng",), "ɲ": ("ny",),
    "ɾ": ("r",), "ɽ": ("r", "ṛ"), "ɽʱ": ("rh", "ṛh"),
    "l": ("l",), "s": ("s",), "ʃ": ("sh",), "f": ("f",),
    "h": ("h",), "j": ("y",), "w": ("w",),
}
SOUNDS = re.compile("|".join(map(re.escape, sorted(SPELLINGS, key=len, reverse=True))))


@dataclass(frozen=True)
class Token:
    ipa: str
    spellings: set[str]
    authored: set[str]
    always_accepted: set[str]


def latin_words(text):
    text = normalize("NFKC", text).lower().replace("‘", "'").replace("’", "'")
    return re.sub(r"[.!?।,;:]+(?=\s|$)", "", text).split()


def ipa_spellings(ipa, extra="", label=""):
    sounds = SOUNDS.findall(ipa)
    if not sounds or "".join(sounds) != ipa:
        raise ValueError(f"{label} contains unsupported IPA: {ipa!r}")
    overrides = {}
    for entry in filter(None, extra.split("|")):
        sound, *spellings = entry.split("=")
        if sound not in sounds or not spellings or not all(re.fullmatch("[a-z]+", s) for s in spellings):
            raise ValueError(f"{label} contains an invalid sound spelling: {entry!r}")
        overrides[sound] = tuple(spellings)
    return {"".join(letters) for letters in product(*(
        SPELLINGS[sound] + overrides.get(sound, ()) for sound in sounds
    ))}


def read_lexicon():
    lexicon = {}
    with LEXICON.open(encoding="utf-8", newline="") as source:
        for row in csv.DictReader(source):
            word = normalize("NFC", row["bn"])
            ipa = normalize("NFC", row["ipa"])
            if word in lexicon or not ipa or not word:
                raise ValueError(f"Duplicate or incomplete pronunciation entry: {word!r}")
            lexicon[word] = (ipa, ipa_spellings(ipa, row["spellings"], word))
    return lexicon


def tokenize_card(card, group, lexicon):
    item_id = card["id"]
    if group == "script":
        ipa = card.get("ipa", "")
        pronunciations = [(ipa, ipa_spellings(ipa, label=item_id))]
    else:
        words = re.sub(r"[।.!?,;:…]+", " ", normalize("NFC", card["bn"])).split()
        try:
            pronunciations = [lexicon[word] for word in words]
        except KeyError as error:
            raise ValueError(f"Missing IPA for {error.args[0]!r} in {item_id}. Add it to {LEXICON.name}.") from error

    count = len(pronunciations)
    if not count or len(latin_words(card["roman"])) != count:
        raise ValueError(f"Model reading for {item_id} does not align with its IPA tokens.")

    scoped = {}
    for entry in filter(None, card.get("word_aliases", "").split("|")):
        first, *alternates = entry.split("=")
        scoped[" ".join(latin_words(first))] = {" ".join(latin_words(a)) for a in alternates}

    references = []
    for reading in [card["roman"], *card["aliases"].split("|")]:
        words = latin_words(reading)
        if len(words) == count:
            references.append([{word} | scoped.get(word, set()) for word in words])

    tokens = []
    for (ipa, spellings), options in zip(pronunciations, zip(*references)):
        authored = set.union(*options)
        always_accepted = set.intersection(*options) if group == "phrases" else authored
        tokens.append(Token(ipa, spellings, authored, always_accepted))
    return tokens


def compile_decks():
    lexicon = read_lexicon()
    sources = {}
    claims = defaultdict(set)
    for group in FILES:
        with (DECK / f"{group}.csv").open(encoding="utf-8-sig", newline="") as source:
            reader = csv.DictReader(source)
            sources[group] = reader.fieldnames, [
                (card, tokenize_card(card, group, lexicon)) for card in reader
            ]
        for _, tokens in sources[group][1]:
            for token in tokens:
                for spelling in token.spellings | token.authored:
                    claims[spelling].add(token.ipa)

    outputs = {}
    collisions = set()
    count = 0
    for group, (fields, cards) in sources.items():
        fieldnames = [f for f in fields if f not in READING_FIELDS + ORDER_FIELDS]
        fieldnames.extend(READING_FIELDS)
        fieldnames.extend(f for f in ORDER_FIELDS if f in fields)
        buffer = io.StringIO(newline="")
        writer = csv.DictWriter(buffer, fieldnames=fieldnames)
        writer.writeheader()
        for card, tokens in cards:
            expansions = []
            for token in tokens:
                allowed = []
                for spelling in sorted(token.spellings - token.always_accepted):
                    if len(claims[spelling]) == 1:
                        allowed.append(spelling)
                    elif spelling not in token.authored:
                        collisions.add(spelling)
                expansions.append("|".join(allowed))
            card["ipa"] = " ".join(token.ipa for token in tokens)
            card["ipa_aliases"] = ";".join(expansions)
            writer.writerow(card)
            count += 1
        outputs[group] = buffer.getvalue().encode("utf-8")
    return outputs, count, {spelling: sorted(claims[spelling]) for spelling in sorted(collisions)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="check that the generated columns are current")
    parser.add_argument("--collisions", action="store_true", help="list skipped spellings and their competing IPA readings")
    args = parser.parse_args()
    outputs, count, collisions = compile_decks()
    if args.check:
        stale = [group for group, data in outputs.items() if (DECK / f"{group}.csv").read_bytes() != data]
        if stale:
            parser.exit(1, f"Rebuild the IPA and spelling columns in {', '.join(stale)}.\n")
    else:
        with TemporaryDirectory(prefix=".build-readings-", dir=DECK.parent.parent) as directory:
            staging = Path(directory)
            for group, data in outputs.items():
                (staging / f"{group}.csv").write_bytes(data)
            for group in outputs:
                (staging / f"{group}.csv").replace(DECK / f"{group}.csv")

    print(f"IPA and spellings for {count} cards. Skipped {len(collisions)} conflicting spellings.")
    if args.collisions:
        for spelling, readings in collisions.items():
            print(f"{spelling}\t{' '.join(readings)}")


if __name__ == "__main__":
    main()
