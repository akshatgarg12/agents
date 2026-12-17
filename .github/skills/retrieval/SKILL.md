---
name: retrieval
description: Rank passages within an extracted document run for synthesis or original text delivery.
---

Run the selected module from `.github/tools/`. Substitute the extractor's ID for `RUN_ID`. Single-quote each term separately, escaping apostrophes with `'\''`. Never read or reproduce the document. Use one operation:

- **Rank for synthesis:** `python3 -m workflows.ranked_evidence --run-id RUN_ID -- 'soil' 'corm'`. Pass Hyde terms or explicit keywords. The [workflow](../../tools/workflows/ranked_evidence.py) runs [query.py](../../tools/retrieval/query.py), verifies its receipt and prints the bounded [evidence view](../../tools/retrieval/evidence.py) for synthesis in the same call. Ranking uses distinct case-insensitive literal terms at word boundaries, deduplicates paragraphs, and keeps up to three across sections in descending coverage, breaking ties in document order. A refinement reruns this command, replacing the selection and printing new evidence.
- **Original passages:** `python3 -m retrieval.query --run-id RUN_ID --raw -- 'soil' 'corm'`. No paraphrasing. Verify `status: success` and the same `run_id`.

The tools cache their results. Original passages produce a completed response ready for delivery. Pass only the ID onward. Stop on error.
