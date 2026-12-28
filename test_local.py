"""Start both servers and test them.   Run: python test_local.py"""
import asyncio
import os
import subprocess
import sys
import time

import httpx
from mcp import ClientSession
from mcp.client.streamable_http import streamable_http_client

from auth import API_KEY

API, MCP = "http://127.0.0.1:8765", "http://127.0.0.1:8766"
KEY = {"Authorization": f"Bearer {API_KEY}"}
failures = 0


def check(name, ok):
    global failures
    failures += not ok
    print("PASS" if ok else "FAIL", name)


async def mcp_checks():
    async with httpx.AsyncClient(headers=KEY, timeout=30) as http:
        async with streamable_http_client(MCP + "/mcp", http_client=http) as streams:
            async with ClientSession(streams[0], streams[1]) as session:
                await session.initialize()
                tools = (await session.list_tools()).tools
                check("MCP lists 6 tools", len(tools) == 6)
                for name, args in [
                        ("lookup_gematria", {"query": "913"}),
                        ("calculate_gematria", {"text": "שלום"}),
                        ("get_verse", {"book": "Genesis", "chapter": 1, "verse": 1}),
                        ("find_in_tanach", {"phrase": "בראשית ברא"}),
                        ("find_name_verses", {"name": "משה"}),
                        ("search_english", {"text": "Moshe"})]:
                    r = await session.call_tool(name, args)
                    check(f"MCP tool {name}", not r.is_error)


def main():
    env = {**os.environ, "API_URL": API}
    servers = [subprocess.Popen(
        [sys.executable, "-m", "uvicorn", app, "--port", port,
         "--log-level", "warning"], env=env)
        for app, port in (("api:app", "8765"), ("mcp_server:app", "8766"))]
    try:
        for url in (API, MCP):
            for _ in range(100):
                try:
                    httpx.get(url)
                    break
                except httpx.TransportError:
                    time.sleep(0.2)
        for label, url in (("API", API + "/search?q=913"), ("MCP", MCP + "/mcp")):
            for why, headers in (("no key", {}),
                                 ("wrong key", {"Authorization": "Bearer nope"}),
                                 ("no Bearer", {"Authorization": API_KEY})):
                check(f"{label} rejects {why}",
                      httpx.get(url, headers=headers).status_code == 401)
        check("unknown path without key is 401",
              httpx.get(API + "/nothing").status_code == 401)

        def get(path, **params):
            return httpx.get(API + path, params=params, headers=KEY, timeout=30)

        r = get("/search", q="בראשית").json()
        check("word lookup is 913 with 20 matches",
              r["value"] == 913 and len(r["matches"]) == 20)
        check("every match has text and source",
              all(m["text"] and m["ref"] for m in r["matches"]))
        check("name of two words adds up",
              get("/search", q="משה רבינו").json()["value"] == 345 + 268)
        check("maqaf splits words",
              get("/find", q="על־פני").json()["total"] > 0)
        check("Genesis 1:1 is 2701",
              get("/verse/Genesis/1/1").json()["values"]["standard"] == 2701)
        check("final mem is 40, or 600 in gadol",
              get("/calculate", q="ם").json()["totals"]["standard"] == 40
              and get("/calculate", q="ם").json()["totals"]["gadol"] == 600)
        check("English gives Hebrew spellings",
              get("/search-english", q="Yehuda Zev").json()["spellings"][0]["hebrew"]
              == "יהודה זאב")
        check("Hebrew search refuses English", get("/search", q="hello").status_code == 400)
        check("name verses found",
              get("/name-verses", name="משה").json()["results"][0]["verses"])
        asyncio.run(mcp_checks())
    finally:
        for s in servers:
            s.terminate()
    print(f"\n{failures} failed" if failures else "\nAll passed")
    sys.exit(bool(failures))


if __name__ == "__main__":
    main()
