#!/usr/bin/env python3
"""Extract a local PDF as a document on stdout."""

import argparse
import json
from pathlib import Path
import sys
from typing import NoReturn


class ToolNotImplementedError(NotImplementedError):
    """The selected extractor is not available yet."""


def extract(path: Path) -> NoReturn:
    raise ToolNotImplementedError("PDF extraction is not implemented yet.")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("path", type=Path)
    args = parser.parse_args()
    if args.path.suffix.lower() != ".pdf":
        parser.error("expected a .pdf file")
    try:
        extract(args.path)
    except ToolNotImplementedError as error:
        print(json.dumps({"error": "TOOL_NOT_IMPLEMENTED", "message": str(error)}),
              file=sys.stderr)
        return 3


if __name__ == "__main__":
    sys.exit(main())
