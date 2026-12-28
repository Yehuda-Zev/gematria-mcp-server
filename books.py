"""English book names."""
from tanach import BOOKS

_NAMES = """Genesis|Exodus|Leviticus|Numbers|Deuteronomy|Joshua|Judges|1 Samuel|
2 Samuel|1 Kings|2 Kings|Isaiah|Jeremiah|Ezekiel|Hosea|Joel|Amos|Obadiah|Jonah|
Micah|Nahum|Habakkuk|Zephaniah|Haggai|Zechariah|Malachi|Psalms|Proverbs|Job|
Song of Songs|Ruth|Lamentations|Ecclesiastes|Esther|Daniel|Ezra|Nehemiah|
1 Chronicles|2 Chronicles"""

NAMES = dict(zip(BOOKS, (n.strip() for n in _NAMES.split("|"))))
_LOOKUP = {k.lower(): k for k in BOOKS}
_LOOKUP.update({v.lower(): k for k, v in NAMES.items()})


def book_code(name: str) -> str:
    try:
        return _LOOKUP[name.strip().lower()]
    except KeyError:
        raise ValueError(f"unknown book: {name}") from None
