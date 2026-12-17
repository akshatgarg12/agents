"""Expose only ranked passage IDs and text for synthesis."""

import argparse
import json
import sys

from cache import load, run_path
from cli import execute


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run-id", required=True)
    args = parser.parse_args()
    data = load(run_path(args.run_id) / "results.json")
    if not isinstance(data.get("passages"), list):
        raise ValueError("evidence requires ranked passages")
    print(json.dumps([{"id": i, "text": p["text"]}
                      for i, p in enumerate(data["passages"][:3], 1)], ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(execute(main))
