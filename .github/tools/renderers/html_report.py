"""Render a structured response as standalone HTML."""

import argparse
from datetime import datetime
from html import escape
from pathlib import Path
import re
import sys
from urllib.parse import urlsplit
from uuid import uuid4

from cache import load, run_path, save, workspace
from cli import execute, success
from document import required_text


def citation(card: dict) -> str:
    source = card.get("source")
    if isinstance(source, str):
        # Existing Hyde reports use a title and a separate URL.
        label = required_text(card, "source")
        url = required_text(card, "url")
    else:
        kind = required_text(source, "type")
        url = required_text(source, "location")
        if kind == "pdf":
            page = card.get("page")
            if type(page) is not int or page < 1:
                raise ValueError("PDF citations require a positive page number")
            return f'<span>Source: {escape(Path(url).name)}, page {page}</span>'
        if kind != "wikipedia":
            raise ValueError("unsupported citation source")
        label = required_text(card, "source_title")
    parsed = urlsplit(url)
    if (
        parsed.scheme != "https"
        or parsed.netloc != "en.wikipedia.org"
        or not parsed.path.startswith("/wiki/")
        or any(ord(char) <= 32 or ord(char) == 127 or char == "\\" for char in url)
    ):
        raise ValueError("card url must be an HTTPS English Wikipedia article link")
    return f'<a href="{escape(url)}">Source: {escape(label)}</a>'


def render(report: dict) -> str:
    title = escape(required_text(report, "title"))
    summary = escape(required_text(report, "summary"))
    queries = report.get("queries")
    cards = report.get("findings")
    if not isinstance(queries, list) or not queries or not all(
        isinstance(query, str) and query.strip() for query in queries
    ):
        raise ValueError("queries must be a non-empty array of strings")
    if not isinstance(cards, list):
        raise ValueError("findings must be an array")

    query_items = "".join(f"<li>{escape(query)}</li>" for query in queries)
    findings = []
    for card in cards:
        heading = escape(required_text(card, "title"))
        text = escape(required_text(card, "text"))
        findings.append(
            f'<article class="card"><h3>{heading}</h3><p>{text}</p>'
            f'{citation(card)}</article>'
        )

    if not findings:
        findings.append("<p>No relevant passages were found.</p>")
    template = Path(__file__).with_name("templates") / "research-report.html"
    return template.read_text(encoding="utf-8").format(
        title=title, summary=summary, findings="\n".join(findings), queries=query_items,
    )


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run-id", required=True)
    args = parser.parse_args()
    run = run_path(args.run_id)
    response = load(run / "response.json")
    html = render(response)
    slug = re.sub(r"[^a-z0-9]+", "-", response["title"].lower()).strip("-")[:60] or "report"
    filename = f"{slug}-{datetime.now():%Y%m%d-%H%M%S}-{uuid4().hex[:8]}.html"
    path = workspace("artifacts") / filename
    with path.open("x", encoding="utf-8") as output:
        output.write(html)
    save(run / "artifact.json", {"artifact": str(path)}, replace=True)
    success(run, artifact=str(path))
    return 0


if __name__ == "__main__":
    sys.exit(execute(main))
