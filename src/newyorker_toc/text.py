"""Pure text helpers: normalisation, typographic quotes and title case."""

import re
import unicodedata
from difflib import SequenceMatcher

_SMALL_WORDS = frozenset(
    "a an and as at but by for from in nor of on or the to vs with".split()
)
_ROMAN_NUMERAL = re.compile(r"(?:II|III|IV|VI|VII|VIII|IX|XI|XII|XIII|XIV|XV)$")
_INITIALS = re.compile(r"(?:[A-Z]\.){2,}")


def normalize(text: str) -> str:
    """Keep only unaccented upper-case letters and digits, for comparisons."""
    decomposed = unicodedata.normalize("NFKD", text).upper()
    return re.sub(r"[^A-Z0-9]", "", decomposed)


def similar(a: str, b: str, threshold: float = 0.88) -> bool:
    """Compare two strings, tolerating a small OCR slip."""
    a, b = normalize(a), normalize(b)
    return bool(a and b) and SequenceMatcher(None, a, b, autojunk=False).ratio() >= threshold


def is_upper(text: str) -> bool:
    letters = [c for c in text if c.isalpha()]
    return bool(letters) and all(c.isupper() for c in letters)


def parse_number(text: str) -> int | None:
    """Read a page number, fixing the usual letter-for-digit confusions."""
    digits = text.strip(" .,").translate(str.maketrans("OoIl|", "00111"))
    return int(digits) if re.fullmatch(r"[0-9]{1,3}", digits) else None


def clean(text: str) -> str:
    """Collapse spaces and make every quotation mark typographic."""
    text = re.sub(r"\s+", " ", text).strip()
    text = re.sub(r'["“”„]+', '"', text)
    text = re.sub(r"['‘’`´]", "'", text)
    text = re.sub(r"(^|[\s(\[—–\"'])\"(?=\S)", r"\1“", text).replace('"', "”")
    text = re.sub(r"(^|[\s(\[—–“])'(?=\S)", r"\1‘", text).replace("'", "’")
    return text


def title_case(text: str) -> str:
    """Convert an all-capitals heading to English title case."""
    words = text.split()
    result = []
    for i, word in enumerate(words):
        starts_phrase = i == 0 or words[i - 1][-1] in ":?!—"
        parts = word.split("-")
        cased = []
        for part in parts:
            core = re.sub(r"[^A-Za-z]", "", part)
            if _INITIALS.search(part) or _ROMAN_NUMERAL.match(core):
                cased.append(part)
            elif (
                core.lower() in _SMALL_WORDS
                and len(parts) == 1
                and not starts_phrase
                and i != len(words) - 1
            ):
                cased.append(part.lower())
            else:
                lowered = part.lower()
                first = re.search(r"[^\W\d_]", lowered)
                at = first.start() if first else 0
                cased.append(lowered[:at] + lowered[at : at + 1].upper() + lowered[at + 1 :])
        result.append("-".join(cased))
    return " ".join(result)
