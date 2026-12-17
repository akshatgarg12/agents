---
name: hyde
description: Infer public Wikipedia topics from a self-contained query or expand a known topic into local lexical search terms. No document retrieval or presentation.
---

## Infer Wikipedia topics

Only for a self-contained Wikipedia query with no explicit source. Prefer one article-sized subject when it can cover the question. Split into distinct subjects only when one article is unlikely to cover the requested aspects. Length alone does not determine the number of topics. For instance, a request about a person's role in a war and the countries involved may need both the person and the war; several questions about the war itself may need only the war.

Return a JSON array in request order with one to four entries. Each has a `topic` (short, specific English Wikipedia search phrase), a `query` (the aspect to answer from that article, kept local), and optionally an `alternate` (one distinct public phrase for the same subject, such as a common synonym or less restrictive but still relevant name).

```json
[
  {"topic":"Adolf Hitler","query":"What was Hitler's role in World War II?"},
  {"topic":"World War II","query":"Which countries participated in World War II?","alternate":"Second World War"}
]
```

Only `topic` and `alternate` are candidates for remote search. Use public entities or concepts, not full questions, private details, file references, or text copied from local material. If there is no clear safe plan, or more than four topics are needed, return `[]` and leave clarification to the orchestrator. Do not call tools.

## Expand local terms

Given the topic and question, imagine a short plausible answer solely to identify vocabulary likely to appear in the document. Select two to five distinct, concrete words or short phrases. Prefer terms that distinguish the requested aspect from the topic as a whole. For a refinement, try different vocabulary.

Return only a JSON array of search terms to the orchestrator, for example `["cultivation","soil","corm","harvest"]`. These are local matching terms, not facts or remote queries. Do not call tools, retrieve evidence, summarize, or render.

