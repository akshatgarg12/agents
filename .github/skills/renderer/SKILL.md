---
name: renderer
description: Render the default HTML report for every completed document search before final delivery, even when no format was requested.
---

Accept a completed run ID and requested format/template. Default to HTML and the [research report template](../../tools/renderers/templates/research-report.html). Reject unsupported formats or templates explicitly. Do not generate content or ask for the response JSON.

From `.github/tools/` run `python3 -m workflows.deliver --run-id RUN_ID` (with `--draft` and stdin when synthesis supplies a draft). The [delivery workflow](../../tools/workflows/deliver.py) runs the [HTML renderer](../../tools/renderers/html_report.py), verifies its `run_id` and `artifact` receipt, then prints only `title` and `artifact` and clears the run. The renderer uses the cached response's title, summary, queries and cited findings and creates a unique file exclusively under `artifacts/`, including for re-renders. Never supply a destination path, print intermediate JSON or write HTML manually.

Link the verified `artifact` path using `title` as the label. Do not repeat the report content in chat. The `--chat-only` path prints the full answer instead. If rendering fails, the workflow stops before the final read and keeps the run: report the error, then run `python3 -m workflows.deliver --run-id RUN_ID --chat-only` without `--draft`. This is `fallback` in the [agent YAML workflow](../../agents/document-search.agent.md#answering). For cleanup failure after printing, use `preserve` instead: return the report link or chat-only answer, report the failure and stop without retrying.
