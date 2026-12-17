"""Deterministic sub-workflows that chain existing tools without model turns in between.

Each step runs the unchanged tool CLI in a subprocess so its own contract and guards apply.
The agent still owns routing, refinement and synthesis decisions.
"""

import json
from pathlib import Path
import subprocess
import sys

TOOLS = Path(__file__).resolve().parents[1]


def step(module: str, *args: str, stdin: str | None = None) -> subprocess.CompletedProcess:
    return subprocess.run([sys.executable, "-m", module, *args], cwd=TOOLS, input=stdin,
                          capture_output=True, text=True)


def failure(stage: str, result: subprocess.CompletedProcess) -> ValueError:
    detail = result.stderr.strip() or result.stdout.strip() or f"exit {result.returncode}"
    return ValueError(f"{stage} failed: {detail}")


def receipt(stage: str, result: subprocess.CompletedProcess, run_id: str, *,
            artifact: bool = False) -> dict:
    if result.returncode != 0:
        raise failure(stage, result)
    try:
        data = json.loads(result.stdout)
    except json.JSONDecodeError:
        raise ValueError(f"{stage} returned an invalid receipt") from None
    expected = {"run_id", "status", "artifact"} if artifact else {"run_id", "status"}
    if (not isinstance(data, dict) or set(data) != expected or data["status"] != "success"
            or data["run_id"] != run_id
            or (artifact and not (isinstance(data["artifact"], str) and data["artifact"]))):
        raise ValueError(f"{stage} returned a missing or mismatched receipt")
    return data
