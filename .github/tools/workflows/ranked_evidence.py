"""Rank passages for synthesis and print the bounded evidence view in one call."""

import argparse
import sys

from cache import run_path
from cli import execute
from workflows import failure, receipt, step


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run-id", required=True)
    parser.add_argument("--limit", type=int, choices=(1, 2, 3), default=3)
    parser.add_argument("terms", nargs="+", help="literal words or phrases to match")
    args = parser.parse_args()
    run_id = run_path(args.run_id).name
    receipt("retrieval.query", step("retrieval.query", "--run-id", run_id,
                                    "--limit", str(args.limit), "--", *args.terms), run_id)
    result = step("retrieval.evidence", "--run-id", run_id)
    if result.returncode != 0:
        raise failure("retrieval.evidence", result)
    sys.stdout.write(result.stdout)
    return 0


if __name__ == "__main__":
    sys.exit(execute(main))
