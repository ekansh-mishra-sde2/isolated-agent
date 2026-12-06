"""Phrase and number matching shared by the verifier and the eval scorer."""

import re

_PLAIN = str.maketrans(
    {
        "\u00a0": " ",  # no-break space
        "\u2009": " ",  # thin space
        "\u202f": " ",  # narrow no-break space
        "\u2018": "'",
        "\u2019": "'",
        "\u2010": "-",  # hyphen
        "\u2011": "-",  # non-breaking hyphen
        "\u2012": "-",  # figure dash
        "\u2013": "-",  # en dash
    }
)


_SPACED_PERCENT = re.compile(r"(\d)\s+%")

# fmt: off
_SMALL = (
    "zero", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine", "ten",
    "eleven", "twelve", "thirteen", "fourteen", "fifteen", "sixteen", "seventeen",
    "eighteen", "nineteen",
)
_TENS_WORDS = ("twenty", "thirty", "forty", "fifty", "sixty", "seventy", "eighty", "ninety")
# fmt: on
_UNITS = {word: value for value, word in enumerate(_SMALL)}
_TENS = {word: 10 * value for value, word in enumerate(_TENS_WORDS, start=2)}
_DIGIT_WORDS = "|".join(w for w, v in _UNITS.items() if 1 <= v <= 9)
# Whole words only: "five", "sixty", "twenty-five" or "twenty five"; not "someone" or "often".
_NUMBER_WORD = re.compile(
    rf"\b(?:({'|'.join(_TENS)})(?:[ -]({_DIGIT_WORDS}))?|({'|'.join(_UNITS)}))\b",
    re.IGNORECASE,
)


def _word_value(match: re.Match[str]) -> int:
    tens, unit, small = match.groups()
    if tens:
        return _TENS[tens.lower()] + (_UNITS[unit.lower()] if unit else 0)
    return _UNITS[small.lower()]


def number_words(text: str) -> list[tuple[int, str]]:
    """Numbers written as words, zero to ninety-nine, with their text as written. The model
    sometimes writes "five working days"; the corpus itself writes "two reversals"."""
    return [(_word_value(m), m.group(0)) for m in _NUMBER_WORD.finditer(text.translate(_PLAIN))]


def _normalise(text: str) -> str:
    """Typographic spaces, quotes, hyphens and en dashes match their plain forms, numbers in
    words match their digits ("five days" is "5 days"), and "2.5 %" matches "2.5%"."""
    text = _NUMBER_WORD.sub(lambda m: str(_word_value(m)), text.translate(_PLAIN))
    return _SPACED_PERCENT.sub(r"\1%", text)


def contains(text: str, term: str) -> bool:
    """Case-insensitive match of a whole figure or phrase: "1,000" is not in "11,000" and
    "640" is not in "SR-A6401"."""
    term = _normalise(term)
    pattern = re.escape(term)
    if term[:1].isalnum():
        pattern = r"(?<![\w.,])" + pattern
    if term[-1:].isalnum():
        pattern += r"(?![\w]|[.,]\d)"
    return re.search(pattern, _normalise(text), re.IGNORECASE) is not None
