"""Shared input contract for document processing tools."""

from pathlib import Path
from typing import TypedDict

from cache import load


class Source(TypedDict):
    type: str
    location: str


class Section(TypedDict):
    page: int | None
    text: str


class Document(TypedDict):
    title: str
    source: Source
    sections: list[Section]


def required_text(record: object, key: str) -> str:
    value = record.get(key) if isinstance(record, dict) else None
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{key} must be a non-empty string")
    return value


def read_document(run: Path) -> Document:
    data = load(run / "document.json")
    title = required_text(data, "title")
    source = data.get("source")
    kind = required_text(source, "type")
    location = required_text(source, "location")
    sections = data.get("sections")
    if not isinstance(sections, list) or not sections:
        raise ValueError("sections must be a non-empty array")
    for section in sections:
        if not isinstance(section, dict) or not isinstance(section.get("text"), str):
            raise ValueError("each section must contain a text string")
        page = section.get("page")
        if page is not None and (type(page) is not int or page < 1):
            raise ValueError("page must be a positive integer or null")
    return {"title": title, "source": {"type": kind, "location": location},
            "sections": sections}
