"""Write the modern Bangla script practice inventory as UTF-8 CSV."""

import csv
from pathlib import Path

DESTINATION = Path(__file__).resolve().parents[1] / "public/data/script.csv"
FIELDS = ("id", "bn", "roman", "aliases", "answer", "distractors", "prompt", "topic", "context")

# ID, independently written vowel, dependent sign, model reading, and other readings.
VOWELS = [
    ("inherent", "অ", "", "o", "ô|aw"),
    ("aa", "আ", "া", "a", "aa"),
    ("i", "ই", "ি", "i", "ee"),
    ("ii", "ঈ", "ী", "i", "ii|ee"),
    ("u", "উ", "ু", "u", "oo"),
    ("uu", "ঊ", "ূ", "u", "uu|oo"),
    ("ri", "ঋ", "ৃ", "ri", "rri"),
    ("e", "এ", "ে", "e", ""),
    ("oi", "ঐ", "ৈ", "oi", "ai"),
    ("o", "ও", "ো", "o", "oh"),
    ("ou", "ঔ", "ৌ", "ou", "ow|au"),
]
VOWEL_LABELS = (
    "অ · inherent vowel", "আ · a", "ই · short i", "ঈ · long i spelling",
    "উ · short u", "ঊ · long u spelling", "ঋ · ri", "এ · e",
    "ঐ · oi", "ও · written o", "ঔ · ou",
)
# Bare consonants are read here as isolated syllables. In words the vowel varies or drops.
CONSONANTS = [
    ("k", "ক", "k", "", "Unaspirated k"),
    ("kh", "খ", "kh", "", "Aspirated kh"),
    ("g", "গ", "g", "", "Unaspirated g"),
    ("gh", "ঘ", "gh", "", "Aspirated gh"),
    ("ng", "ঙ", "ng", "", "Ng, as in sing"),
    ("ch", "চ", "ch", "c", "Unaspirated ch"),
    ("chh", "ছ", "chh", "", "Aspirated chh"),
    ("j", "জ", "j", "", "J sound (জ)"),
    ("jh", "ঝ", "jh", "", "Aspirated jh"),
    ("ny", "ঞ", "ny", "n", "Palatal n"),
    ("tt", "ট", "t", "tt", "Retroflex t"),
    ("tth", "ঠ", "th", "tth", "Aspirated retroflex t"),
    ("dd", "ড", "d", "dd", "Retroflex d"),
    ("ddh", "ঢ", "dh", "ddh", "Aspirated retroflex d"),
    ("nn", "ণ", "n", "nn", "Retroflex n spelling"),
    ("t", "ত", "t", "", "Dental t"),
    ("th", "থ", "th", "", "Aspirated dental t"),
    ("d", "দ", "d", "", "Dental d"),
    ("dh", "ধ", "dh", "", "Aspirated dental d"),
    ("n", "ন", "n", "", "Dental n"),
    ("p", "প", "p", "", "Unaspirated p"),
    ("ph", "ফ", "ph", "f", "Aspirated ph or f"),
    ("b", "ব", "b", "", "Unaspirated b"),
    ("bh", "ভ", "bh", "", "Aspirated bh"),
    ("m", "ম", "m", "", "M"),
    ("ja", "য", "j", "y", "J sound (য)"),
    ("r", "র", "r", "", "Tapped r (র)"),
    ("l", "ল", "l", "", "L"),
    ("sh", "শ", "sh", "s", "Palatal sh spelling"),
    ("ss", "ষ", "sh", "s|ss", "Retroflex sh spelling"),
    ("s", "স", "sh", "s", "Dental s spelling"),
    ("h", "হ", "h", "", "H"),
    ("rr", "ড়", "r", "rr", "Retroflex flap r"),
    ("rrh", "ঢ়", "rh", "rrh", "Aspirated retroflex flap"),
    ("y", "য়", "y", "", "Y sound (য়)"),
]
SIGNS = [
    ("hasant", "◌্", "hoshonto", "hasant|hosonto|hasanta", "Hasant", "Suppresses the inherent vowel"),
    ("anusvara", "◌ং", "onushar", "anusvara|onushshar|ng", "Anusvara", "Marks an ng sound"),
    ("visarga", "◌ঃ", "bishorgo", "visarga|bisorgo", "Visarga", "Marks visarga in the spelling"),
    ("candrabindu", "◌ঁ", "chondrobindu", "chandrabindu|chondrobindu", "Chandrabindu", "Marks vowel nasalization"),
    ("khanda-ta", "ৎ", "t", "khondo to|khanda ta", "Khanda ta", "Represents a t with no inherent vowel"),
    ("nukta", "◌়", "nukta", "", "Nukta", "Modifies the consonant it is attached to"),
]
# Each model reading is tied to the example shown on the card, with the inherent vowel omitted.
CONJUNCTS = [
    ("kkh", "ক্ষ", "kkh", "kh|ksh", "ক্ + ষ", "শিক্ষা"),
    ("gg", "জ্ঞ", "gg", "g|gy|jn", "জ্ + ঞ", "বিজ্ঞান"),
    ("kt", "ক্ত", "kt", "", "ক্ + ত", "শক্তি"),
    ("nd", "ন্দ", "nd", "", "ন্ + দ", "আনন্দ"),
    ("nt", "ন্ত", "nt", "", "ন্ + ত", "শান্তি"),
    ("ngk", "ঙ্ক", "ngk", "nk", "ঙ্ + ক", "অঙ্ক"),
    ("ngg", "ঙ্গ", "ngg", "ng", "ঙ্ + গ", "বঙ্গ"),
    ("ngkh", "ঙ্খ", "ngkh", "nkh", "ঙ্ + খ", "শঙ্খ"),
    ("nc", "ঞ্চ", "nch", "nc", "ঞ্ + চ", "পঞ্চম"),
    ("nj", "ঞ্জ", "nj", "", "ঞ্ + জ", "অঞ্জলি"),
    ("cc", "চ্চ", "chch", "ch", "চ্ + চ", "উচ্চ"),
    ("cch", "চ্ছ", "chchh", "chh|cch", "চ্ + ছ", "ইচ্ছা"),
    ("st", "স্ত", "st", "", "স্ + ত", "রাস্তা"),
    ("sk", "স্ক", "sk", "", "স্ + ক", "স্কুল"),
    ("shch", "শ্চ", "shch", "shc", "শ্ + চ", "নিশ্চয়"),
    ("sht", "ষ্ট", "sht", "st", "ষ্ + ট", "কষ্ট"),
    ("shth", "ষ্ঠ", "shth", "sth", "ষ্ + ঠ", "ষষ্ঠ"),
    ("sp", "স্প", "sp", "", "স্ + প", "স্পষ্ট"),
    ("sm", "স্ম", "sh", "sm|ss", "স্ + ম", "স্মৃতি"),
    ("tt", "ত্ত", "tt", "t", "ত্ + ত", "উত্তর"),
    ("dm", "দ্ম", "dd", "dm|d", "দ্ + ম", "পদ্ম"),
    ("dp", "দ্ব", "dd", "d|dw", "দ্ + ব", "বিদ্বান"),
    ("shn", "ষ্ণ", "shn", "sn", "ষ্ + ণ", "উষ্ণ"),
    ("mp", "ম্প", "mp", "", "ম্ + প", "সম্পদ"),
    ("mb", "ম্ব", "mb", "", "ম্ + ব", "লম্বা"),
    ("mm", "ম্ম", "mm", "m", "ম্ + ম", "সম্মান"),
    ("ll", "ল্ল", "ll", "l", "ল্ + ল", "উল্লাস"),
    ("lp", "ল্প", "lp", "", "ল্ + প", "গল্প"),
    ("rb", "র্ব", "rb", "", "র্ + ব", "গর্ব"),
    ("rm", "র্ম", "rm", "", "র্ + ম", "কর্ম"),
    ("rt", "র্ত", "rt", "", "র্ + ত", "শর্ত"),
    ("tr", "ত্র", "tr", "", "ত্ + র", "মিত্র"),
    ("pr", "প্র", "pr", "", "প্ + র", "প্রথম"),
    ("gr", "গ্র", "gr", "", "গ্ + র", "গ্রাম"),
    ("kr", "ক্র", "kr", "", "ক্ + র", "চক্র"),
    ("br", "ব্র", "br", "", "ব্ + র", "ব্রত"),
    ("shra", "শ্র", "shr", "sr", "শ্ + র", "শ্রম"),
    ("bhy", "ভ্য", "bh", "bhyo|bhy", "ভ্ + য", "সভ্য"),
    ("ty", "ত্য", "tt", "ty|t", "ত্ + য", "সত্য"),
    ("nyya", "ন্য", "nn", "ny|n", "ন্ + য", "অন্য"),
]

rows = []


def add(key, bn, roman, aliases, answer, distractors, prompt, topic, context=""):
    aliases = "|".join(dict.fromkeys(a for a in aliases.split("|") if a and a != roman))
    rows.append(dict(zip(FIELDS, (
        f"script-{key}", bn, roman, aliases, answer, "|".join(distractors), prompt, topic, context,
    ))))


def other(values, i):
    return [values[(i + shift) % len(values)] for shift in (1, 2, 3)]


def vowel(i):
    key, letter, _, roman, aliases = VOWELS[i]
    add(f"vowel-{key}", letter, roman, aliases, VOWEL_LABELS[i], other(VOWEL_LABELS, i),
        "Which independent vowel is shown?", "Vowels")


def bare(i):
    key, letter, roman, aliases, label = CONSONANTS[i]
    alternatives = [f"{stem}o" for stem in aliases.split("|") if stem]
    add(f"{key}-bare", letter, roman + "o", "|".join([roman, roman + "ô", *alternatives]),
        label, other([consonant[-1] for consonant in CONSONANTS], i),
        "Which consonant does this letter represent?", "Consonants")


def form(i, j):
    c_key, c_letter, c_sound, c_aliases, _ = CONSONANTS[i]
    v_key, _, v_mark, v_sound, v_aliases = VOWELS[j]
    aliases = [c + v for c in [c_sound, *c_aliases.split("|")] if c
               for v in [v_sound, *v_aliases.split("|")] if v]
    add(f"{c_key}-{v_key}", c_letter + v_mark, c_sound + v_sound, "|".join(aliases),
        VOWEL_LABELS[j], other(VOWEL_LABELS, j),
        "Which independent vowel matches the attached sign?", "Consonant forms")


vowel(0)
bare(0)
vowel(1)
form(0, 1)
vowel(2)
form(0, 2)
for i in range(3, len(VOWELS)):
    vowel(i)
for i in range(1, len(CONSONANTS)):
    bare(i)
for i, (key, _, mark, roman, aliases) in enumerate(VOWELS[1:], start=1):
    add(f"sign-{key}", "◌" + mark, roman, aliases, VOWEL_LABELS[i], other(VOWEL_LABELS, i),
        "Which independent vowel matches this sign?", "Vowel signs")
for j in range(1, len(VOWELS)):
    for i in range(len(CONSONANTS)):
        if (i, j) not in {(0, 1), (0, 2)}:
            form(i, j)
for i, (key, bn, roman, aliases, label, description) in enumerate(SIGNS):
    add(key, bn, roman, aliases, description, other([sign[-1] for sign in SIGNS], i),
        "What does this sign or letter do?", "Special forms", "Type its name or reading.")
for i, (key, bn, roman, aliases, composition, example) in enumerate(CONJUNCTS):
    add(f"conjunct-{key}", bn, roman, aliases, composition, other([conjunct[-2] for conjunct in CONJUNCTS], i),
        "Which consonants form this conjunct?", "Conjuncts", example)

with DESTINATION.open("w", encoding="utf-8", newline="") as file:
    writer = csv.DictWriter(file, fieldnames=FIELDS)
    writer.writeheader()
    writer.writerows(rows)
