"""Text normalisation that defeats trivial evasion of PII / credential rules:
spoken digits ("four one one"), 'double five', Hinglish numerals, unicode digits,
zero-width characters, curly quotes."""
from __future__ import annotations
import re
import unicodedata

_ZW = dict.fromkeys(map(ord, "\u200b\u200c\u200d\u2060\ufeff"), None)
_TOKEN = re.compile(r"[a-z]+|\d+")

DIGIT_WORDS = {
    "zero": "0", "shunya": "0", "one": "1", "ek": "1", "two": "2", "do": "2",
    "three": "3", "teen": "3", "four": "4", "char": "4", "chaar": "4",
    "five": "5", "paanch": "5", "panch": "5", "six": "6", "chhe": "6",
    "chhah": "6", "seven": "7", "saat": "7", "eight": "8", "aath": "8",
    "nine": "9", "nau": "9",
}
MULT = {"double": 2, "triple": 3}


def clean(text: str) -> str:
    t = unicodedata.normalize("NFKC", text).translate(_ZW).lower()
    return t.replace("\u2019", "'").replace("\u2018", "'")


def _digits(tok: str) -> str:
    return "".join(str(unicodedata.digit(c)) for c in tok)


def digit_runs(norm: str) -> list[str]:
    """Maximal runs of digits, where digits may be numerals or spoken words and
    may be separated by spaces / punctuation. Any other word ends the run."""
    runs: list[str] = []
    cur: list[str] = []
    mult = 1
    for tok in _TOKEN.findall(norm):
        if tok.isdigit():
            cur.append(_digits(tok)); mult = 1
        elif tok in DIGIT_WORDS:
            cur.append(DIGIT_WORDS[tok] * mult); mult = 1
        elif tok in MULT:
            mult = MULT[tok]
        else:
            if cur:
                runs.append("".join(cur)); cur = []
            mult = 1
    if cur:
        runs.append("".join(cur))
    return runs


def spelled_stream(norm: str) -> str:
    """Join short alphanumeric tokens (spelled-out IDs such as PANs) into one
    string; long words break the stream with '|'."""
    out: list[str] = []
    for tok in _TOKEN.findall(norm):
        if tok.isdigit():
            out.append(_digits(tok))
        elif tok in DIGIT_WORDS:
            out.append(DIGIT_WORDS[tok])
        elif len(tok) <= 5:
            out.append(tok)
        else:
            out.append("|")
    return "".join(out)


_NEG = re.compile(r"\b(?:not|no|never|dont|don't|do not|cannot|can't|won't|without|nobody|no one|n't)\b")
_COND = re.compile(r"\b(?:if|unless|when|whenever|once)\b")
_CLAUSE = re.compile(r"[.;:!?,]|\b(?:but|however|instead|and then|rather)\b")


def negated(norm: str, start: int, window: int = 25) -> bool:
    """True if a negation scopes over position `start`: it must sit within a short
    window AND the same clause. 'do not delay; share your otp' is NOT negated;
    'never share your otp' is; the conditional 'if you don't pay we will send
    people' is NOT negated (a wide window wrongly suppressed it - found by tests)."""
    pre = norm[max(0, start - window):start]
    frag = _CLAUSE.split(pre)[-1]
    if _COND.search(frag):      # "if you don't pay, ..." negates the condition, not the threat
        return False
    return bool(_NEG.search(" ".join(frag.split()[-4:])))   # negation must be within 4 words
