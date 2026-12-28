"""Remote MCP server (Streamable HTTP). It only talks to the REST API.

Run: uvicorn mcp_server:app --port 8001
"""
import os
from typing import Annotated, Literal
from urllib.parse import quote

import httpx
from mcp.server.mcpserver import MCPServer
from mcp.server.mcpserver.exceptions import ToolError
from pydantic import Field

from auth import API_KEY, RequireKey

API_URL = os.environ.get("API_URL", "http://127.0.0.1:8000").rstrip("/")
Method = Literal["standard", "gadol", "katan", "ordinal", "atbash"]

server = MCPServer("tanach-gematria", instructions=(
    "Gematria lookups over the Hebrew text of Tanach. For English input, call "
    "search_english right away without asking about spelling first. Then show "
    "the Hebrew spellings it tried and invite a correction, because spelling "
    "changes the value. Quote sources with every match."))


async def call(path: str, **params):
    params = {k: v for k, v in params.items() if v is not None}
    try:
        async with httpx.AsyncClient(timeout=90) as client:
            r = await client.get(API_URL + path, params=params,
                                 headers={"Authorization": f"Bearer {API_KEY}"})
    except httpx.HTTPError:
        raise ToolError("The gematria API could not be reached. Try again "
                        "in a minute.") from None
    if r.status_code in (400, 404, 422):
        raise ToolError(str(r.json().get("detail")))
    if r.status_code != 200:
        raise ToolError(f"The gematria API failed with status {r.status_code}.")
    return r.json()


@server.tool()
async def lookup_gematria(
    query: Annotated[str, Field(description="A number, a Hebrew word, or a "
                                "Hebrew name of one or more words")],
    method: Method = "standard",
    book: Annotated[str | None, Field(description="Limit to one book, in "
                                      "English, e.g. Genesis")] = None,
    words: Annotated[int | None, Field(description="Only 1, 2 or 3 word "
                                       "phrases", ge=1, le=3)] = None,
    verses_only: bool = False,
    limit: Annotated[int, Field(ge=1, le=100)] = 20,
    offset: Annotated[int, Field(ge=0)] = 0,
) -> dict:
    """Find verses and phrases in Tanach with a given gematria.

    Use this when the user asks what equals a number, or what shares the value
    of a word or name. Returns the value, the total number of distinct matches
    and the top matches, each with Hebrew text, source and how often it occurs.
    Use offset to get more. Use standard unless the user asks for another
    method.
    """
    return await call("/search", q=query, method=method, book=book,
                      words=words, verses_only=verses_only, limit=limit,
                      offset=offset)


@server.tool()
async def calculate_gematria(text: str) -> dict:
    """Calculate the gematria of Hebrew text without searching Tanach.

    Use this for any "what is the gematria of" question, or to check or compare
    values, instead of adding letters yourself. Returns a letter by letter
    breakdown and the totals under all five methods.
    """
    return await call("/calculate", q=text)


@server.tool()
async def get_verse(book: str, chapter: int, verse: int) -> dict:
    """Get the Hebrew text and gematria of one verse by its reference.

    Use this when the user names a verse, e.g. Genesis 1:1, and instead of
    quoting Hebrew from memory. Book names are in English. Numbering follows
    the Hebrew Bible, which differs from some English editions in places.
    """
    return await call(f"/verse/{quote(book, safe='')}/{chapter}/{verse}")


@server.tool()
async def find_in_tanach(phrase: str, book: str | None = None,
                         limit: int = 20, offset: int = 0) -> dict:
    """Find where a Hebrew word, or a phrase of up to 3 words, appears.

    Use this for "where does it say" questions. It matches whole words spelled
    exactly as given, so a prefix such as a leading vav makes a different word.
    Returns the total and each place with the full verse.
    """
    return await call("/find", q=phrase, book=book, limit=limit, offset=offset)


@server.tool()
async def find_name_verses(name: str, limit: int = 10) -> dict:
    """Find verses that start and end with the first and last letters of a name.

    Use this when the user wants a verse for their Hebrew name, as in the
    custom of reciting one at the end of the Amidah. Give the name in Hebrew.
    Each word of the name gets its own list, shortest verses first.
    """
    return await call("/name-verses", name=name, limit=limit)


@server.tool()
async def search_english(
    text: Annotated[str, Field(description="1 to 8 words or names written in "
                               "English letters, e.g. Moshe Cohen")],
    method: Method = "standard",
    spellings: Annotated[int, Field(ge=1, le=10)] = 5,
    matches: Annotated[int, Field(ge=1, le=20)] = 5,
    verses_only: bool = False,
) -> dict:
    """Search by a word or name typed in English letters.

    Use this whenever the input is not in Hebrew, right away, without first
    asking how to spell it. It transliterates by sound
    into several likely Hebrew spellings (it does not translate meaning) and
    returns each spelling with its gematria and top matches. Tell the user the
    spellings differ, and if they give the correct Hebrew, use lookup_gematria.
    """
    return await call("/search-english", q=text, method=method,
                      spellings=spellings, matches=matches,
                      verses_only=verses_only)


# host="0.0.0.0" turns off the localhost-only Host check, which would reject
# requests arriving at a public address. RequireKey guards every request.
app = RequireKey(server.streamable_http_app(
    host="0.0.0.0", stateless_http=True, json_response=True))
