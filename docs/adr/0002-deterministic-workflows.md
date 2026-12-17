# Batch fixed tool sequences into workflow modules

[ADR 0001](0001-independent-tools.md) keeps sequencing with the agent so Python does not duplicate routing. A session trace of a three-topic Wikipedia request showed the cost: 25 model calls for 76 seconds of wall time, while all Python steps together took under 9 seconds. Most calls only issued the next command in a chain that never branches: rank then show evidence, and save draft then render then final read.

We now allow small workflow modules under `.github/tools/workflows/` for such fixed chains. Each runs the existing tool CLIs as subprocesses, verifies every receipt and stops before any later or destructive step on failure. The agent keeps every decision: topic plan, alternate lookups, refinement, synthesis, format choice and failure fallback. This removes about ten model round trips for that trace without changing tool contracts, cache files or what the model sees.

We rejected a single end-to-end Python dispatcher (it would re-own routing, as ADR 0001 warns) and shell `&&` chains in instructions (they work, but leave receipt identity unchecked and are easier for the model to mistype).
