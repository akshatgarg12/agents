"""Common command output for document tools."""

import json
from pathlib import Path
import sys
from collections.abc import Callable


def success(run: Path, **fields: str) -> None:
    print(json.dumps({"run_id": run.name, "status": "success", **fields}))


def execute(main: Callable[[], int]) -> int:
    try:
        return main()
    except (ValueError, OSError, KeyError) as error:
        print(json.dumps({"status": "error", "message": str(error)}), file=sys.stderr)
        return 1
