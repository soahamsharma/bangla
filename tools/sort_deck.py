"""Sort the practice CSVs and write the prerequisites for introducing new cards."""

from collections import Counter, defaultdict
import csv
from pathlib import Path
import re
from tempfile import TemporaryDirectory
from unicodedata import category, normalize

from letter_frequency import DECK, FILES, base_letter_cards


ORDER_FIELDS = ("order", "prerequisites", "complexity")
HASANT = "্"


def glyph(text):
    return normalize("NFC", text.removeprefix("◌"))


def alternatives(values):
    # Longest first keeps letters such as ড় distinct from ড followed by a mark.
    return "(?:" + "|".join(map(re.escape, sorted(values, key=lambda text: (-len(text), text)))) + ")"


def read_deck(name):
    with (DECK / f"{name}.csv").open(encoding="utf-8-sig", newline="") as file:
        reader = csv.DictReader(file)
        cards = list(reader)
        fields = [field for field in reader.fieldnames if field not in ORDER_FIELDS]
    return fields, cards


def script_components(script):
    by_glyph = {glyph(card["bn"]): card["id"] for card in script}
    if len(by_glyph) != len(script):
        raise ValueError("Script prompts must have distinct spellings.")
    base = {glyph(card["bn"]) for card in base_letter_cards(script)}
    signs = {glyph(card["bn"]) for card in script if card["id"].startswith("script-sign-")}
    marks = {glyph(card["bn"]) for card in script if card["bn"].startswith("◌")}
    atomic = base | marks
    return by_glyph, base, signs, atomic


def rank_script(script, prerequisites, frequency):
    priority = {card["id"]: frequency[glyph(card["bn"])] for card in script}
    # Put a common vowel sign's independent vowel early enough to teach it.
    for card in script:
        if card["id"].startswith("script-sign-"):
            vowel, = prerequisites[card["id"]]
            priority[vowel] = max(priority[vowel], priority[card["id"]])

    pending = sorted(priority, key=lambda item_id: (-priority[item_id], len(prerequisites[item_id]), item_id))
    covered = set()
    ordered = []
    while pending:
        for i, item_id in enumerate(pending):
            if prerequisites[item_id] <= covered:
                ordered.append(pending.pop(i))
                covered.add(item_id)
                break
        else:
            raise ValueError("Could not resolve the script card order.")
    return ordered


def order_deck(decks):
    script = decks["script"]
    by_glyph, base, signs, atomic = script_components(script)
    token_pattern = re.compile(alternatives(atomic) + r"|[\u0980-\u09ff]")
    consonant = alternatives(glyph(card["bn"]) for card in script if card["id"].endswith("-bare"))
    syllable_pattern = re.compile(rf"({consonant}(?:{HASANT}\u200d?{consonant})*)({alternatives(signs)})?")

    prerequisites = {}
    complexity = {}
    frequency = Counter()
    for card in script:
        item_id = card["id"]
        symbol = glyph(card["bn"])
        if item_id.startswith("script-sign-"):
            prerequisites[item_id] = {item_id.replace("script-sign-", "script-vowel-", 1)}
        elif symbol in atomic:
            prerequisites[item_id] = set()
        else:
            prerequisites[item_id] = {by_glyph[token] for token in token_pattern.findall(symbol)}

    kind_rank = {}
    for i, name in enumerate(("words", "phrases")):
        for card in decks[name]:
            item_id = card["id"]
            text = glyph(card["bn"])
            tokens = token_pattern.findall(text)
            for token in tokens:
                if token not in atomic and category(token).startswith(("L", "M")):
                    raise ValueError(f"{item_id} contains a character without a script card: {token!r}")

            letters = base.intersection(tokens)
            if not letters:
                raise ValueError(f"{item_id} has no Bangla base letters.")
            prerequisites[item_id] = {by_glyph[token] for token in letters | signs.intersection(tokens)}
            complexity[item_id] = len(letters)
            kind_rank[item_id] = i

            frequency.update(tokens)
            for cluster, sign in syllable_pattern.findall(text):
                cluster = cluster.replace("\u200d", "")
                if HASANT in cluster:
                    frequency[cluster] += 1
                if sign:
                    frequency[cluster + sign] += 1

    script_order = rank_script(script, prerequisites, frequency)
    positions = {item_id: i for i, item_id in enumerate(script_order)}
    released_after = defaultdict(list)
    for item_id in complexity:
        last = max(positions[parent] for parent in prerequisites[item_id])
        released_after[script_order[last]].append(item_id)

    order = []
    for item_id in script_order:
        order.append(item_id)
        order.extend(sorted(released_after[item_id], key=lambda key: (complexity[key], kind_rank[key], key)))
    return order, prerequisites, complexity


def main():
    sources = {name: read_deck(name) for name in FILES}
    decks = {name: cards for name, (_, cards) in sources.items()}
    ids = [card["id"] for cards in decks.values() for card in cards]
    if len(set(ids)) != len(ids):
        raise ValueError("Deck card IDs must be unique.")

    order, prerequisites, complexity = order_deck(decks)
    ranks = {item_id: i for i, item_id in enumerate(order, start=1)}
    with TemporaryDirectory(prefix=".sort-deck-", dir=DECK.parent.parent) as directory:
        staging = Path(directory)
        for name, (fields, cards) in sources.items():
            cards.sort(key=lambda card: ranks[card["id"]])
            for card in cards:
                item_id = card["id"]
                card["order"] = ranks[item_id]
                card["prerequisites"] = "|".join(sorted(prerequisites[item_id], key=ranks.__getitem__))
                card["complexity"] = complexity.get(item_id, "")

            with (staging / f"{name}.csv").open("w", encoding="utf-8", newline="") as file:
                writer = csv.DictWriter(file, fieldnames=[*fields, *ORDER_FIELDS])
                writer.writeheader()
                writer.writerows(cards)

        for name in sources:
            (staging / f"{name}.csv").replace(DECK / f"{name}.csv")

    print(f"Sorted {len(order)} cards across {', '.join(FILES)}.")


if __name__ == "__main__":
    main()
