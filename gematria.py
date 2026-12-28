"""Gematria methods. Anything that is not a Hebrew letter counts as zero."""

ALPHABET = "אבגדהוזחטיכלמנסעפצקרשת"
_VALUES = dict(zip(ALPHABET, (1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 20, 30, 40, 50,
                              60, 70, 80, 90, 100, 200, 300, 400)))
_FINALS = str.maketrans("ךםןףץ", "כמנפצ")
_GADOL = dict(zip("ךםןףץ", (500, 600, 700, 800, 900)))
_ATBASH = str.maketrans(ALPHABET, ALPHABET[::-1])

# name -> what it does. The standard method is what the assignment requires.
METHODS = {
    "standard": "alef=1 to tav=400, final letters as regular letters",
    "gadol": "like standard, but final letters count 500 to 900",
    "katan": "each letter reduced to one digit (20 is 2, 300 is 3)",
    "ordinal": "each letter counts its place in the alphabet, 1 to 22",
    "atbash": "swap alef with tav, bet with shin and so on, then standard",
}


def letters_only(text: str) -> str:
    """Drop vowels, cantillation and punctuation, keeping letters as written."""
    return "".join(c for c in text if "א" <= c <= "ת")


def letter_value(letter: str, method: str = "standard") -> int:
    if method == "gadol" and letter in _GADOL:
        return _GADOL[letter]
    plain = letter.translate(_FINALS)
    if method == "katan":
        return int(str(_VALUES[plain])[0])
    if method == "ordinal":
        return ALPHABET.index(plain) + 1
    if method == "atbash":
        return _VALUES[plain.translate(_ATBASH)]
    return _VALUES[plain]


def gematria(text: str, method: str = "standard") -> int:
    if method not in METHODS:
        raise ValueError(f"unknown method: {method}")
    return sum(letter_value(c, method) for c in letters_only(text))
