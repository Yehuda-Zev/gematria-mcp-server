# Tanach gematria

A gematria index of Tanach, a REST API over it, and a remote MCP server so
Claude can use it.

    Claude -> MCP server -> REST API -> SQLite database

## Text source

Westminster Leningrad Codex, from the Open Scriptures Hebrew Bible (morphhb
2.0.2). Original work of the Open Scriptures Hebrew Bible available at
https://github.com/openscriptures/morphhb (CC BY 4.0; the WLC text itself is
public domain). The files are in `data/`.

- Where the written word (ketiv) and read word (qere) differ, the ketiv is
  indexed.
- Words joined by a maqaf count as separate words.
- Vowels and cantillation are ignored in all values.
- Verse numbering is the Hebrew one.

## The database

`python build_index.py` creates `gematria.db` (SQLite, 870,095 rows: 23,213
verses, and 305,507 / 282,294 / 259,081 sequences of 1 / 2 / 3 words).
Sequences do not cross verses. It is built during deployment, so the database
is deployed with the API and is read-only.

## Ranking rule

1. Identical expressions (same letters, same word breaks) are one match, with
   a count of how often they occur. The source shown is the first occurrence.
2. Whole verses come first.
3. Then expressions that occur most often.
4. Ties go in Tanach order (Torah, Neviim, Kesuvim).

The word or name you searched for is not listed as a match of itself. The
response says how often it appears in `query_appears_in_tanach`.

## Run and test locally

    pip install -r requirements.txt
    python build_index.py
    python test_local.py

To run the servers by hand: `uvicorn api:app` and, in a second terminal,
`uvicorn mcp_server:app --port 8001`.

Every request to either server needs `Authorization: Bearer <your-api-key>`.

## API

| Request | Returns |
|---|---|
| `GET /search?q=` | Top matches for a number, word or name. Options: `method`, `book`, `words`, `verses_only`, `limit`, `offset` |
| `GET /calculate?q=` | Letter breakdown and totals by every method |
| `GET /verse/{book}/{chapter}/{verse}` | One verse and its values |
| `GET /find?q=` | Every place a word or phrase (up to 3 words) appears |
| `GET /name-verses?name=` | Verses matching a name's first and last letters |
| `GET /search-english?q=` | Likely Hebrew spellings of English words, each searched. Options: `method`, `spellings`, `matches`, `verses_only` |
| `GET /books` | Book names |

## What I added (Part 4)

| Feature | What it is for |
|---|---|
| Four more methods: gadol, katan, ordinal, atbash | Many traditional gematrias use them |
| Filters by book, phrase length, whole verses | Narrowing thousands of matches |
| Paging and total count | Seeing beyond the top 20 |
| Merged duplicates with occurrence counts | A common phrase does not fill the list |
| Calculator with letter breakdown | Checking the arithmetic; comparing words |
| Verse lookup by reference | Exact text, so it is not quoted from memory |
| Concordance search | "Where does Tanach say this?" |
| Verses for a name | The custom of reciting a verse for one's name after the Amidah |
| English input, several Hebrew spellings | For users who cannot type Hebrew, or are unsure how a name is spelled |

English input is transliterated by sound, not translated. Common names use a
built-in list. Other words are spelled by rule in a Hebrew style and a Yiddish
style (for surnames), and spellings that are real words in Tanach rank higher.
These are guesses, so the response shows every spelling it searched.

## Deploy (Render)

1. Push this folder to a GitHub repository.
2. In Render: New, then Blueprint, and pick the repository (`render.yaml`).
3. When asked for `API_URL`, enter the API service's address, for example
   `https://gematria-api.onrender.com`. Check the real address after the first
   deploy, because Render may add a suffix to the name.
4. In Claude, add a custom connector with the URL
   `https://<mcp service address>/mcp`, sign-in by API key / request header:
   name `Authorization`, value `Bearer <your-api-key>`.
