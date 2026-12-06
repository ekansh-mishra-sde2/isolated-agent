"""Phrase matching shared by the verifier and the eval scorer."""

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


def _normalise(text: str) -> str:
    """Typographic spaces, quotes, hyphens and en dashes match their plain forms, and
    "2.5 %" matches "2.5%"."""
    return _SPACED_PERCENT.sub(r"\1%", text.translate(_PLAIN))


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
