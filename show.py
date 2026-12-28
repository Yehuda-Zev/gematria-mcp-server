"""Print every row stored for one verse:  python show.py Gen 1 1"""
import sqlite3
import sys
from pathlib import Path

book, chapter, verse = sys.argv[1], int(sys.argv[2]), int(sys.argv[3])
db = sqlite3.connect(Path(__file__).parent / "gematria.db")
found = db.execute(
    "SELECT word_count, kind, standard, text FROM entries "
    "WHERE book=? AND chapter=? AND verse=? ORDER BY kind DESC, word_count, position",
    (book, chapter, verse)).fetchall()

# A file is used because the Windows console garbles Hebrew.
out = Path("rows.txt")
out.write_text("".join(f"{k}\t{n} words\t{g}\t{t}\n" for n, k, g, t in found),
               encoding="utf-8")
print(f"{len(found)} rows written to {out}")
