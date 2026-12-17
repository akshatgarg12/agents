---
name: document-extraction
description: Select and run the document extractor for a Wikipedia topic or local PDF. Start here for document searches.
---

Choose the source before doing any web lookup. Run the selected module from `.github/tools/`. Single-quote arguments and replace embedded apostrophes with `'\''`. Never supply a run ID to an extractor.

- Attachments, paths, `file:` and `document:` are local, even if the request mentions Wikipedia. Reject unsupported extensions. For `.pdf` (case-insensitive), use the [PDF extractor](../../tools/extractors/pdf.py): `python3 -m extractors.pdf -- 'annual report.pdf'`.
- Otherwise use the [Wikipedia extractor](../../tools/extractors/wikipedia.py) only for a clear public topic or search phrase. With no explicit source, the orchestrator gets the topic from [Hyde](../hyde/SKILL.md) before invoking the extractor. Send only one public phrase at a time, never private content, local paths, the local query or the full user message. Ask for clarification if ambiguous. Use `python3 -m extractors.wikipedia -- 'Banana cultivation'` for the full plain-text extract of the top match; no exact title is required.

On exit 0 with `status: success`, pass only the new `run_id` to the caller. The extractor stores the [document contract](../../tools/document.py) in the local [cache](../../tools/cache.py). Do not open it.

On exit 3 with `TOOL_NOT_IMPLEMENTED` in stderr JSON, stop and reply only:

> PDF extraction is not implemented yet. I can't search this PDF. You can search a public Wikipedia topic instead.

Exit 4 means Wikipedia found no matching article and no run was created. For an inferred topic only, hand control back to the orchestrator for at most one alternate phrase or to report the gap. For an explicit topic, report the no-match error and stop.

On any other failure report the actual error and stop. Never switch source types or render a failed lookup.
