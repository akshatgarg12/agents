"""Save an optional synthesis draft, render HTML, then print the delivery result and clear the run."""

import argparse
import sys

from cache import run_path
from cli import execute
from workflows import receipt, step


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run-id", required=True)
    parser.add_argument("--draft", action="store_true",
                        help="read a synthesis draft from stdin and assemble the response first")
    parser.add_argument("--chat-only", action="store_true", help="finalize without a rendered report")
    args = parser.parse_args()
    run_id = run_path(args.run_id).name
    if args.draft:
        receipt("response", step("response", "--run-id", run_id, stdin=sys.stdin.read()), run_id)
    if not args.chat_only:
        receipt("renderers.html_report", step("renderers.html_report", "--run-id", run_id),
                run_id, artifact=True)
    final = step("response", "--run-id", run_id, "--show",
                 *(["--chat-only"] if args.chat_only else []))
    # Forward as-is: a cleanup failure still prints the delivery result before its error.
    sys.stdout.write(final.stdout)
    sys.stderr.write(final.stderr)
    return final.returncode


if __name__ == "__main__":
    sys.exit(execute(main))
