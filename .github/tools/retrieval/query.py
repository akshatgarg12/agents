#!/usr/bin/env python3
"""Rank document paragraphs by literal term coverage across sections."""

import argparse
import re
import sys

from cache import run_path
from cli import execute, success
from retrieval import inputs, store


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run-id", required=True)
    parser.add_argument("--raw", action="store_true")
    parser.add_argument("--limit", type=int, choices=(1, 2, 3), default=3)
    parser.add_argument("terms", nargs="+", help="literal words or phrases to match")
    args = parser.parse_args()
    run = run_path(args.run_id)

    terms = {}
    for raw_term in args.terms:
        term = raw_term.strip()
        if not term:
            parser.error("search terms must not be empty")
        terms.setdefault(term.lower(), term)
    patterns = [
        (term, re.compile(rf"(?<!\w){re.escape(term)}(?!\w)", re.IGNORECASE))
        for term in terms.values()
    ]

    document, topic = inputs(run)

    passages = []
    seen = set()
    for section in document["sections"]:
        for line in section["text"].splitlines():
            text = line.strip()
            if not text or text in seen or re.fullmatch(r"==+ .+ ==+", text):
                continue
            seen.add(text)
            matched_terms = [term for term, pattern in patterns if pattern.search(text)]
            if matched_terms:
                passages.append({"text": text, "matched_terms": matched_terms,
                                 "page": section.get("page")})

    passages.sort(key=lambda passage: -len(passage["matched_terms"]))
    result = {"title": document["title"], "source": document["source"],
              "passages": passages[:args.limit]}
    store(run, result, f"{topic} ({', '.join(terms.values())})", raw=args.raw)
    success(run)
    return 0


if __name__ == "__main__":
    sys.exit(execute(main))
