"""Build gematria.db: one row per verse and per 1-, 2- and 3-word sequence."""
import sqlite3
import sys
from pathlib import Path

from gematria import METHODS, gematria, letters_only
from tanach import join, verses

HERE = Path(__file__).parent
MAX_WORDS = 3
VALUE_COLUMNS = list(METHODS)   # one indexed column per method

SCHEMA = f"""
DROP TABLE IF EXISTS entries;
CREATE TABLE entries (
    id         INTEGER PRIMARY KEY,   -- ascends in Tanach order
    kind       TEXT    NOT NULL,      -- 'verse' or 'phrase'
    book       TEXT    NOT NULL,
    chapter    INTEGER NOT NULL,
    verse      INTEGER NOT NULL,
    position   INTEGER NOT NULL,      -- first word of the sequence, from 1
    word_count INTEGER NOT NULL,
    text       TEXT    NOT NULL,      -- with vowels and cantillation
    letters    TEXT    NOT NULL,      -- letters only, words split by spaces
    {", ".join(f"{m} INTEGER NOT NULL" for m in VALUE_COLUMNS)}
);
"""


def rows():
    for book, chapter, verse, words in verses(HERE / "data" / "wlc"):
        plain = [letters_only(w) for w, _ in words]
        values = [[gematria(w, m) for m in VALUE_COLUMNS] for w, _ in words]

        def row(kind, start, count):
            end = start + count
            return (kind, book, chapter, verse, start + 1, count,
                    join(words[start:end]), " ".join(plain[start:end]),
                    *map(sum, zip(*values[start:end])))

        yield row("verse", 0, len(words))
        for n in range(1, MAX_WORDS + 1):
            for i in range(len(words) - n + 1):
                yield row("phrase", i, n)


def main(path):
    db = sqlite3.connect(path)
    db.executescript(SCHEMA)
    columns = ("kind, book, chapter, verse, position, word_count, text,"
               " letters, " + ", ".join(VALUE_COLUMNS))
    marks = ",".join("?" * (8 + len(VALUE_COLUMNS)))
    db.executemany(f"INSERT INTO entries ({columns}) VALUES ({marks})", rows())
    for m in VALUE_COLUMNS:
        db.execute(f"CREATE INDEX entries_{m} ON entries ({m})")
    db.execute("CREATE INDEX entries_letters ON entries (letters)")
    db.execute("CREATE INDEX entries_ref ON entries (book, chapter, verse)")
    db.commit()
    for label, where in (("1-word phrases", "kind='phrase' AND word_count=1"),
                         ("2-word phrases", "kind='phrase' AND word_count=2"),
                         ("3-word phrases", "kind='phrase' AND word_count=3"),
                         ("verses", "kind='verse'"), ("total rows", "1")):
        n = db.execute(f"SELECT COUNT(*) FROM entries WHERE {where}").fetchone()[0]
        print(f"{label}: {n:,}")


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else HERE / "gematria.db")
