#!/usr/bin/env python3
"""Cache the top English Wikipedia article and return a fresh run ID."""

import argparse
import json
import sys
from urllib.error import URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

from cache import create_run, save
from cli import execute, success


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("keyword", help="public topic or search phrase sent to Wikipedia")
    args = parser.parse_args()
    keyword = args.keyword.strip()
    if not keyword:
        parser.error("keyword must not be empty")
    if keyword.lower().endswith(".pdf") or keyword.startswith(("/", "./", "../", "~/")):
        parser.error("local files cannot be sent to Wikipedia")

    params = urlencode({
        "action": "query",
        "format": "json",
        "formatversion": "2",
        "generator": "search",
        "gsrsearch": keyword,
        "gsrnamespace": "0",
        "gsrlimit": "1",
        "prop": "extracts|info",
        "explaintext": "1",
        "inprop": "url",
    })
    request = Request(
        f"https://en.wikipedia.org/w/api.php?{params}",
        headers={"User-Agent": "WikipediaKeywordLookup/1.0 (local workspace CLI)"},
    )
    try:
        with urlopen(request, timeout=10) as response:
            data = json.load(response)
    except (URLError, TimeoutError, json.JSONDecodeError, UnicodeDecodeError) as error:
        print(f"Wikipedia request failed: {error}", file=sys.stderr)
        return 1

    try:
        if "error" in data:
            print(f"Wikipedia API error: {data['error']['info']}", file=sys.stderr)
            return 1
        pages = data.get("query", {}).get("pages", [])
        if not isinstance(pages, list):
            raise TypeError("pages must be a list")
        if not pages:
            print("No matching English Wikipedia article found.", file=sys.stderr)
            return 4
        page = pages[0]
        excerpt = page["extract"]
        if not isinstance(excerpt, str):
            raise TypeError("article extract must be a string")
        result = {
            "title": page["title"],
            "source": {"type": "wikipedia", "location": page["fullurl"]},
            "sections": [{"page": None, "text": excerpt}],
        }
    except (AttributeError, KeyError, TypeError) as error:
        print(f"Unexpected Wikipedia response: {error}", file=sys.stderr)
        return 1
    run = create_run()
    save(run / "document.json", result)
    save(run / "source.json", {"topic": keyword})
    success(run)
    return 0


if __name__ == "__main__":
    sys.exit(execute(main))
