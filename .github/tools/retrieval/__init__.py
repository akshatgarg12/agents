"""Inputs and result storage for passage retrieval."""

from pathlib import Path

from cache import load, save
from document import Document, read_document, required_text
from response import passage_response


def inputs(run: Path) -> tuple[Document, str]:
    source = load(run / "source.json")
    if (run / "response.json").exists():
        raise ValueError("this run already has a final response")
    return read_document(run), required_text(source, "topic")


def store(run: Path, results: dict, query: str, *, raw: bool) -> None:
    history = run / "queries.json"
    queries = load(history)["queries"] if history.exists() else []
    queries.append(query)
    save(run / "results.json", results, replace=True)
    save(history, {"queries": queries}, replace=True)
    if raw:
        save(run / "response.json", passage_response(results, queries))
