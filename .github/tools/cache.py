"""Local JSON storage for independent tools."""

import json
from pathlib import Path
import re
from uuid import uuid4


ROOT = Path(__file__).resolve().parents[2]


def workspace(name: str) -> Path:
    path = ROOT / name
    if path.is_symlink():
        raise ValueError(f"{name} must be a local directory")
    path.mkdir(exist_ok=True)
    return path


def create_run() -> Path:
    run = workspace(".cache") / uuid4().hex
    run.mkdir(mode=0o700)
    return run


def run_path(run_id: str) -> Path:
    if not re.fullmatch(r"[0-9a-f]{32}", run_id):
        raise ValueError("invalid run ID")
    path = workspace(".cache") / run_id
    if path.is_symlink() or not path.is_dir():
        raise ValueError("unknown run ID")
    return path


def drop_run(run_id: str) -> None:
    """Remove only the known cache files of a validated run."""
    run = run_path(run_id)
    for name in ("document.json", "source.json", "results.json", "queries.json", "response.json",
                 "artifact.json"):
        (run / name).unlink(missing_ok=True)
    run.rmdir()


def save(path: Path, data: dict, *, replace: bool = False) -> None:
    if path.is_symlink():
        raise ValueError("invalid cache file")
    with path.open("w" if replace else "x", encoding="utf-8") as output:
        json.dump(data, output, ensure_ascii=False)


def load(path: Path) -> dict:
    if path.is_symlink():
        raise ValueError("invalid cache file")
    with path.open(encoding="utf-8") as source:
        data = json.load(source)
    if not isinstance(data, dict):
        raise ValueError(f"expected a JSON object in {path.name}")
    return data
