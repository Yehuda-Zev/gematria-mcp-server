"""REST API over gematria.db.   Run: uvicorn api:app"""
import os
import re
import sqlite3
from contextlib import closing
from pathlib import Path

from fastapi import FastAPI, HTTPException, Query

from auth import RequireKey
from books import NAMES, book_code
from gematria import METHODS, gematria, letter_value, letters_only
from translit import phrase_candidates

DB = Path(os.environ.get("GEMATRIA_DB", Path(__file__).parent / "gematria.db"))
if not DB.exists():
    raise SystemExit("gematria.db is missing. Run: python build_index.py")

api = FastAPI(title="Tanach gematria", docs_url=None, redoc_url=None,
              openapi_url=None)

RANKING = ("Identical expressions are merged. Whole verses come first, then "
           "expressions that occur most often, then Tanach order.")


def query(sql, args=()):
    with closing(sqlite3.connect(f"file:{DB}?mode=ro", uri=True)) as db:
        db.row_factory = sqlite3.Row
        return db.execute(sql, args).fetchall()


def bad(message):
    raise HTTPException(400, message)


def hebrew_words(q: str) -> list[str]:
    """Split Hebrew input into words of bare letters. A maqaf splits words."""
    q = q.strip()
    if re.search(r"[^\u0591-\u05f4\s\-'\"]", q):
        bad("use Hebrew letters only (or a number)")
    words = [letters_only(w) for w in re.split(r"[\s\-\u05be]+", q)]
    words = [w for w in words if w]
    if not words:
        bad("no Hebrew letters in the query")
    return words


def check_method(method):
    if method not in METHODS:
        bad(f"method must be one of: {', '.join(METHODS)}")
    return method


def check_book(book):
    try:
        return book_code(book)
    except ValueError as e:
        bad(str(e))


def source(row):
    return {"book": NAMES[row["book"]], "chapter": row["chapter"],
            "verse": row["verse"],
            "ref": f"{NAMES[row['book']]} {row['chapter']}:{row['verse']}"}


@api.get("/search")
def search(q: str = Query(max_length=200), method: str = "standard",
           book: str | None = None,
           words: int | None = Query(None, ge=1, le=3),
           verses_only: bool = False,
           limit: int = Query(20, ge=1, le=100),
           offset: int = Query(0, ge=0)):
    """Matches for a number, or for the gematria of a Hebrew word or name."""
    check_method(method)
    q = q.strip()
    own = ""
    if re.fullmatch(r"[0-9]{1,9}", q):
        value = int(q)
    else:
        parts = hebrew_words(q)
        own = " ".join(parts)
        value = sum(gematria(w, method) for w in parts)

    where, args = [f"{method} = ?", "letters != ?"], [value, own]
    if book:
        where.append("book = ?")
        args.append(check_book(book))
    if verses_only:
        where.append("kind = 'verse'")
    elif words:
        where.append("kind = 'phrase' AND word_count = ?")
        args.append(words)
    where = " AND ".join(where)

    # A one-word verse is stored both as a verse and as a phrase, so count
    # distinct places. The join takes the text and source from the first one.
    matches = query(f"""
        SELECT e.text, e.book, e.chapter, e.verse, g.is_verse, g.occurrences
        FROM (SELECT MIN(id) AS first, MAX(kind = 'verse') AS is_verse,
                     COUNT(DISTINCT book || ' ' || chapter || ':' || verse
                           || ':' || position) AS occurrences
              FROM entries WHERE {where}
              GROUP BY letters
              ORDER BY is_verse DESC, occurrences DESC, first
              LIMIT ? OFFSET ?) g
        JOIN entries e ON e.id = g.first
        ORDER BY g.is_verse DESC, g.occurrences DESC, g.first""",
        (*args, limit, offset))
    total = query(f"SELECT COUNT(DISTINCT letters) FROM entries WHERE {where}",
                  args)[0][0]

    result = {
        "query": q, "method": method, "value": value,
        "total_matches": total, "ranking": RANKING,
        "matches": [{"text": m["text"],
                     "type": "verse" if m["is_verse"] else "phrase",
                     "occurrences": m["occurrences"], **source(m)}
                    for m in matches],
    }
    if own:
        result["query_appears_in_tanach"] = query(
            "SELECT COUNT(*) FROM entries WHERE letters = ? AND kind = 'phrase'",
            (own,))[0][0]
    return result


@api.get("/calculate")
def calculate(q: str = Query(max_length=2000)):
    """Value of a Hebrew text by every method, with a letter breakdown."""
    parts = hebrew_words(q)
    return {
        "words": [{"word": w, "value": gematria(w),
                   "letters": [[c, letter_value(c)] for c in w]} for w in parts],
        "totals": {m: sum(gematria(w, m) for w in parts) for m in METHODS},
        "methods": METHODS,
    }


@api.get("/verse/{book}/{chapter}/{verse}")
def get_verse(book: str, chapter: int, verse: int):
    found = query("SELECT * FROM entries WHERE kind='verse' AND book=? AND "
                  "chapter=? AND verse=?", (check_book(book), chapter, verse))
    if not found:
        raise HTTPException(404, "no such verse")
    row = found[0]
    return {"text": row["text"], **source(row),
            "word_count": row["word_count"],
            "values": {m: row[m] for m in METHODS}}


@api.get("/find")
def find(q: str = Query(max_length=200), book: str | None = None,
         limit: int = Query(20, ge=1, le=100), offset: int = Query(0, ge=0)):
    """Where a word, or a run of up to 3 words, appears."""
    parts = hebrew_words(q)
    if len(parts) > 3:
        bad("search for at most 3 words")
    where, args = "letters = ? AND kind = 'phrase'", [" ".join(parts)]
    if book:
        where += " AND book = ?"
        args.append(check_book(book))
    total = query(f"SELECT COUNT(*) FROM entries WHERE {where}", args)[0][0]
    rows = query(f"""
        SELECT e.text AS text, e.book, e.chapter, e.verse, v.text AS whole
        FROM (SELECT * FROM entries WHERE {where} ORDER BY id LIMIT ? OFFSET ?) e
        JOIN entries v ON v.kind='verse' AND v.book=e.book
             AND v.chapter=e.chapter AND v.verse=e.verse
        ORDER BY e.id""", (*args, limit, offset))
    return {"query": " ".join(parts), "total": total,
            "matches": [{"text": r["text"], "verse_text": r["whole"], **source(r)}
                        for r in rows]}


@api.get("/name-verses")
def name_verses(name: str = Query(max_length=100),
                limit: int = Query(10, ge=1, le=50)):
    """Verses that begin and end with a name's first and last letters."""
    finals = str.maketrans("ךםןףץ", "כמנפצ")
    results = []
    for word in hebrew_words(name)[:6]:
        first = word[0].translate(finals)
        last = word[-1].translate(finals)
        endings = [last] + [f for f, plain in zip("ךםןףץ", "כמנפצ")
                            if plain == last]
        marks = ",".join("?" * len(endings))
        # Shortest first, because they are the easiest to memorize.
        rows = query(f"""
            SELECT * FROM entries WHERE kind='verse'
            AND substr(letters, 1, 1) = ?
            AND substr(letters, -1) IN ({marks})
            ORDER BY word_count, id LIMIT ?""", (first, *endings, limit))
        results.append({"name": word, "first_letter": word[0],
                        "last_letter": word[-1],
                        "verses": [{"text": r["text"], **source(r)}
                                   for r in rows]})
    return {"results": results}


def attested(spellings):
    """How often each spelling occurs in Tanach as a single word."""
    marks = ",".join("?" * len(spellings))
    return dict(query(f"""SELECT letters, COUNT(*) FROM entries
        WHERE letters IN ({marks}) AND kind = 'phrase' AND word_count = 1
        GROUP BY letters""", spellings)) if spellings else {}


@api.get("/search-english")
def search_english(q: str = Query(max_length=100), method: str = "standard",
                   spellings: int = Query(5, ge=1, le=10),
                   matches: int = Query(5, ge=1, le=20),
                   verses_only: bool = False):
    """Spell English words in Hebrew letters several ways and search each."""
    check_method(method)
    if re.search(r"[^A-Za-z\s\-'.]", q):
        bad("use English letters only")
    try:
        candidates = phrase_candidates(q, attested, spellings)
    except ValueError as e:
        bad(str(e))
    results = []
    for c in candidates:
        found = search(q=c["hebrew"], method=method, book=None, words=None,
                       verses_only=verses_only, limit=matches, offset=0)
        results.append({
            "hebrew": c["hebrew"], "word_sources": c["from"],
            "value": found["value"],
            "appears_in_tanach": found.get("query_appears_in_tanach", 0),
            "total_matches": found["total_matches"],
            "matches": found["matches"]})
    return {"english": q, "method": method,
            "note": "Spellings are guesses by sound, most likely first.",
            "spellings": results}


@api.get("/books")
def books():
    return {"books": list(NAMES.values())}


app = RequireKey(api)
