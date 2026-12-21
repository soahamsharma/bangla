"""Write the modern Bangla script practice inventory as UTF-8 CSV."""

import csv
from pathlib import Path

DESTINATION = Path(__file__).resolve().parents[1] / "public/data/script.csv"
FIELDS = ("id", "bn", "roman", "aliases", "answer", "distractors", "prompt", "topic", "context", "ipa")

# ID, independent vowel, dependent sign, model reading, other readings, and broad IPA.
VOWELS = [
    ("inherent", "অ", "", "o", "ô|aw", "ɔ"),
    ("aa", "আ", "া", "a", "aa", "a"),
    ("i", "ই", "ি", "i", "ee", "i"),
    ("ii", "ঈ", "ী", "i", "ii|ee", "i"),
    ("u", "উ", "ু", "u", "oo", "u"),
    ("uu", "ঊ", "ূ", "u", "uu|oo", "u"),
    ("ri", "ঋ", "ৃ", "ri", "rri", "ɾi"),
    ("e", "এ", "ে", "e", "", "e"),
    ("oi", "ঐ", "ৈ", "oi", "ai", "oi̯"),
    ("o", "ও", "ো", "o", "oh", "o"),
    ("ou", "ঔ", "ৌ", "ou", "ow|au", "ou̯"),
]
VOWEL_LABELS = (
    "অ · inherent vowel", "আ · a", "ই · short i", "ঈ · long i spelling",
    "উ · short u", "ঊ · long u spelling", "ঋ · ri", "এ · e",
    "ঐ · oi", "ও · written o", "ঔ · ou",
)
# Bare consonants are read here as isolated syllables. In words the vowel varies or drops.
CONSONANTS = [
    ("k", "ক", "k", "", "Unaspirated k", "k"),
    ("kh", "খ", "kh", "", "Aspirated kh", "kʰ"),
    ("g", "গ", "g", "", "Unaspirated g", "ɡ"),
    ("gh", "ঘ", "gh", "", "Aspirated gh", "ɡʱ"),
    ("ng", "ঙ", "ng", "", "Ng, as in sing", "ŋ"),
    ("ch", "চ", "ch", "c", "Unaspirated ch", "tʃ"),
    ("chh", "ছ", "chh", "", "Aspirated chh", "tʃʰ"),
    ("j", "জ", "j", "", "J sound (জ)", "dʒ"),
    ("jh", "ঝ", "jh", "", "Aspirated jh", "dʒʱ"),
    ("ny", "ঞ", "ny", "n", "Palatal n", "ɲ"),
    ("tt", "ট", "t", "tt", "Retroflex t", "ʈ"),
    ("tth", "ঠ", "th", "tth", "Aspirated retroflex t", "ʈʰ"),
    ("dd", "ড", "d", "dd", "Retroflex d", "ɖ"),
    ("ddh", "ঢ", "dh", "ddh", "Aspirated retroflex d", "ɖʱ"),
    ("nn", "ণ", "n", "nn", "Retroflex n spelling", "n"),
    ("t", "ত", "t", "", "Dental t", "t̪"),
    ("th", "থ", "th", "", "Aspirated dental t", "t̪ʰ"),
    ("d", "দ", "d", "", "Dental d", "d̪"),
    ("dh", "ধ", "dh", "", "Aspirated dental d", "d̪ʱ"),
    ("n", "ন", "n", "", "Dental n", "n"),
    ("p", "প", "p", "", "Unaspirated p", "p"),
    ("ph", "ফ", "ph", "f", "Aspirated ph or f", "pʰ"),
    ("b", "ব", "b", "", "Unaspirated b", "b"),
    ("bh", "ভ", "bh", "", "Aspirated bh", "bʱ"),
    ("m", "ম", "m", "", "M", "m"),
    ("ja", "য", "j", "y", "J sound (য)", "dʒ"),
    ("r", "র", "r", "", "Tapped r (র)", "ɾ"),
    ("l", "ল", "l", "", "L", "l"),
    ("sh", "শ", "sh", "s", "Palatal sh spelling", "ʃ"),
    ("ss", "ষ", "sh", "s|ss", "Retroflex sh spelling", "ʃ"),
    ("s", "স", "sh", "s", "Dental s spelling", "ʃ"),
    ("h", "হ", "h", "", "H", "h"),
    ("rr", "ড়", "r", "rr", "Retroflex flap r", "ɽ"),
    ("rrh", "ঢ়", "rh", "rrh", "Aspirated retroflex flap", "ɽʱ"),
    ("y", "য়", "y", "", "Y sound (য়)", "j"),
]
# Signs without an independent pronunciation use their spoken names.
SIGNS = [
    ("hasant", "◌্", "hoshonto", "hasant|hosonto|hasanta", "Suppresses the inherent vowel", "hɔʃont̪o"),
    ("anusvara", "◌ং", "onushar", "anusvara|onushshar|ng", "Marks an ng sound", "onuʃʃaɾ"),
    ("visarga", "◌ঃ", "bishorgo", "visarga|bisorgo", "Marks visarga in the spelling", "biʃɔɾɡo"),
    ("candrabindu", "◌ঁ", "chondrobindu", "chandrabindu", "Marks vowel nasalization", "tʃɔnd̪ɾobind̪u"),
    ("khanda-ta", "ৎ", "t", "khondo to|khanda ta", "Represents a t with no inherent vowel", "t̪"),
    ("nukta", "◌়", "nukta", "", "Modifies the consonant it is attached to", "nukt̪a"),
]
# Each model reading is tied to the example shown on the card, with the inherent vowel omitted.
CONJUNCTS = [
    ("kkh", "ক্ষ", "kkh", "kh|ksh", "ক্ + ষ", "শিক্ষা", "kkʰ"),
    ("gg", "জ্ঞ", "gg", "g|gy|jn", "জ্ + ঞ", "বিজ্ঞান", "ɡɡ"),
    ("kt", "ক্ত", "kt", "", "ক্ + ত", "শক্তি", "kt̪"),
    ("nd", "ন্দ", "nd", "", "ন্ + দ", "আনন্দ", "nd̪"),
    ("nt", "ন্ত", "nt", "", "ন্ + ত", "শান্তি", "nt̪"),
    ("ngk", "ঙ্ক", "ngk", "nk", "ঙ্ + ক", "অঙ্ক", "ŋk"),
    ("ngg", "ঙ্গ", "ngg", "ng", "ঙ্ + গ", "বঙ্গ", "ŋɡ"),
    ("ngkh", "ঙ্খ", "ngkh", "nkh", "ঙ্ + খ", "শঙ্খ", "ŋkʰ"),
    ("nc", "ঞ্চ", "nch", "nc", "ঞ্ + চ", "পঞ্চম", "ntʃ"),
    ("nj", "ঞ্জ", "nj", "", "ঞ্ + জ", "অঞ্জলি", "ndʒ"),
    ("cc", "চ্চ", "chch", "ch", "চ্ + চ", "উচ্চ", "tʃtʃ"),
    ("cch", "চ্ছ", "chchh", "chh|cch", "চ্ + ছ", "ইচ্ছা", "tʃtʃʰ"),
    ("st", "স্ত", "st", "", "স্ + ত", "রাস্তা", "st̪"),
    ("sk", "স্ক", "sk", "", "স্ + ক", "স্কুল", "sk"),
    ("shch", "শ্চ", "shch", "shc", "শ্ + চ", "নিশ্চয়", "ʃtʃ"),
    ("sht", "ষ্ট", "sht", "st", "ষ্ + ট", "কষ্ট", "ʃʈ"),
    ("shth", "ষ্ঠ", "shth", "sth", "ষ্ + ঠ", "ষষ্ঠ", "ʃʈʰ"),
    ("sp", "স্প", "sp", "", "স্ + প", "স্পষ্ট", "sp"),
    ("sm", "স্ম", "sh", "sm|ss", "স্ + ম", "স্মৃতি", "ʃ"),
    ("tt", "ত্ত", "tt", "t", "ত্ + ত", "উত্তর", "t̪t̪"),
    ("dm", "দ্ম", "dd", "dm|d", "দ্ + ম", "পদ্ম", "d̪d̪"),
    ("dp", "দ্ব", "dd", "d|dw", "দ্ + ব", "বিদ্বান", "d̪d̪"),
    ("shn", "ষ্ণ", "shn", "sn", "ষ্ + ণ", "উষ্ণ", "ʃn"),
    ("mp", "ম্প", "mp", "", "ম্ + প", "সম্পদ", "mp"),
    ("mb", "ম্ব", "mb", "", "ম্ + ব", "লম্বা", "mb"),
    ("mm", "ম্ম", "mm", "m", "ম্ + ম", "সম্মান", "mm"),
    ("ll", "ল্ল", "ll", "l", "ল্ + ল", "উল্লাস", "ll"),
    ("lp", "ল্প", "lp", "", "ল্ + প", "গল্প", "lp"),
    ("rb", "র্ব", "rb", "", "র্ + ব", "গর্ব", "ɾb"),
    ("rm", "র্ম", "rm", "", "র্ + ম", "কর্ম", "ɾm"),
    ("rt", "র্ত", "rt", "", "র্ + ত", "শর্ত", "ɾt̪"),
    ("tr", "ত্র", "tr", "", "ত্ + র", "মিত্র", "t̪ɾ"),
    ("pr", "প্র", "pr", "", "প্ + র", "প্রথম", "pɾ"),
    ("gr", "গ্র", "gr", "", "গ্ + র", "গ্রাম", "ɡɾ"),
    ("kr", "ক্র", "kr", "", "ক্ + র", "চক্র", "kɾ"),
    ("br", "ব্র", "br", "", "ব্ + র", "ব্রত", "bɾ"),
    ("shra", "শ্র", "shr", "sr", "শ্ + র", "শ্রম", "ʃɾ"),
    ("bhy", "ভ্য", "bh", "bhyo|bhy", "ভ্ + য", "সভ্য", "bbʱ"),
    ("ty", "ত্য", "tt", "ty|t", "ত্ + য", "সত্য", "t̪t̪"),
    ("nyya", "ন্য", "nn", "ny|n", "ন্ + য", "অন্য", "nn"),
]

rows = []


def add(key, bn, roman, aliases, answer, distractors, prompt, topic, ipa, context=""):
    aliases = "|".join(dict.fromkeys(a for a in aliases.split("|") if a and a != roman))
    rows.append(dict(zip(FIELDS, (
        f"script-{key}", bn, roman, aliases, answer, "|".join(distractors), prompt, topic, context, ipa,
    ))))


def other(values, i):
    return [values[(i + shift) % len(values)] for shift in (1, 2, 3)]


def vowel(i):
    key, letter, _, roman, aliases, ipa = VOWELS[i]
    add(f"vowel-{key}", letter, roman, aliases, VOWEL_LABELS[i], other(VOWEL_LABELS, i),
        "Which independent vowel is shown?", "Vowels", ipa)


def bare(i):
    key, letter, roman, aliases, label, ipa = CONSONANTS[i]
    alternatives = [f"{stem}o" for stem in aliases.split("|") if stem]
    add(f"{key}-bare", letter, roman + "o", "|".join([roman, roman + "ô", *alternatives]),
        label, other([consonant[4] for consonant in CONSONANTS], i),
        "Which consonant does this letter represent?", "Consonants", ipa + "ɔ")


def form(i, j):
    c_key, c_letter, c_sound, c_aliases, _, c_ipa = CONSONANTS[i]
    v_key, _, v_mark, v_sound, v_aliases, v_ipa = VOWELS[j]
    aliases = [c + v for c in [c_sound, *c_aliases.split("|")] if c
               for v in [v_sound, *v_aliases.split("|")] if v]
    add(f"{c_key}-{v_key}", c_letter + v_mark, c_sound + v_sound, "|".join(aliases),
        VOWEL_LABELS[j], other(VOWEL_LABELS, j),
        "Which independent vowel matches the attached sign?", "Consonant forms", c_ipa + v_ipa)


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
for i, (key, _, mark, roman, aliases, ipa) in enumerate(VOWELS[1:], start=1):
    add(f"sign-{key}", "◌" + mark, roman, aliases, VOWEL_LABELS[i], other(VOWEL_LABELS, i),
        "Which independent vowel matches this sign?", "Vowel signs", ipa)
for j in range(1, len(VOWELS)):
    for i in range(len(CONSONANTS)):
        if (i, j) not in {(0, 1), (0, 2)}:
            form(i, j)
for i, (key, bn, roman, aliases, description, ipa) in enumerate(SIGNS):
    add(key, bn, roman, aliases, description, other([sign[4] for sign in SIGNS], i),
        "What does this sign or letter do?", "Special forms", ipa, "Type its name or reading.")
for i, (key, bn, roman, aliases, composition, example, ipa) in enumerate(CONJUNCTS):
    add(f"conjunct-{key}", bn, roman, aliases, composition, other([conjunct[4] for conjunct in CONJUNCTS], i),
        "Which consonants form this conjunct?", "Conjuncts", ipa, example)

with DESTINATION.open("w", encoding="utf-8", newline="") as file:
    writer = csv.DictWriter(file, fieldnames=FIELDS)
    writer.writeheader()
    writer.writerows(rows)
