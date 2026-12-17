"""Assemble cited responses from cached evidence or finalize a completed run."""

import argparse
import json
from pathlib import Path
import sys

from cache import drop_run, load, run_path, save
from cli import execute, success
from document import required_text


def finding(data: dict, evidence: dict, title: str, text: str) -> dict:
    return {"title": title, "text": text, "source": data["source"],
            "source_title": data["title"], "page": evidence.get("page")}


def passage_response(data: dict, queries: list[str]) -> dict:
    return {
        "title": data["title"], "queries": queries, "source": data["source"],
        "source_title": data["title"], "summary": f'Ranked passages: {len(data["passages"])}.',
        "findings": [
            finding(data, item, f"Passage {index}", item["text"])
            for index, item in enumerate(data["passages"], 1)
        ],
    }


def synthesize(run: Path) -> None:
    data = load(run / "results.json")
    passages = data.get("passages")
    if not isinstance(passages, list):
        raise ValueError("synthesis requires ranked passages")
    draft = json.load(sys.stdin)
    title = required_text(draft, "title")
    summary = required_text(draft, "summary")
    items = draft.get("findings")
    if not isinstance(items, list) or len(items) > len(passages):
        raise ValueError("expected at most one finding per passage")
    findings = []
    used = set()
    for item in items:
        index = item.get("evidence_id") if isinstance(item, dict) else None
        if type(index) is not int or not 1 <= index <= len(passages) or index in used:
            raise ValueError("invalid or duplicate evidence_id")
        used.add(index)
        findings.append(finding(data, passages[index - 1], required_text(item, "title"),
                                required_text(item, "text")))
    save(run / "response.json", {
        "title": title, "summary": summary, "queries": load(run / "queries.json")["queries"],
        "source": data["source"], "source_title": data["title"], "findings": findings,
    })


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run-id", required=True)
    parser.add_argument("--show", action="store_true", help="print the report link metadata (or chat-only response) and clear the run")
    parser.add_argument("--chat-only", action="store_true", help="finalize without a rendered report")
    args = parser.parse_args()
    if args.chat_only and not args.show:
        parser.error("--chat-only requires --show")
    run = run_path(args.run_id)
    if args.show:
        answer = load(run / "response.json")
        if not args.chat_only:
            if not (run / "artifact.json").exists():
                raise ValueError("HTML not rendered; run renderers.html_report before --show")
            answer = {
                "title": required_text(answer, "title"),
                "artifact": required_text(load(run / "artifact.json"), "artifact"),
            }
        print(json.dumps(answer, ensure_ascii=False), flush=True)
        try:
            drop_run(args.run_id)
        except (OSError, ValueError) as error:
            print(f"Response printed, but cache cleanup failed: {error}", file=sys.stderr)
            return 1
    else:
        synthesize(run)
        success(run)
    return 0


if __name__ == "__main__":
    sys.exit(execute(main))
