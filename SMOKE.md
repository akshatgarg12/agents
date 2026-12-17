# Document Search smoke tests

Select **Document Search** in VS Code with this workspace open. Send one prompt at a time. Use fresh chats unless a case says otherwise. Wikipedia tests need network access; the PDF stub needs no real document. Use only the sample filenames below.

**Quick pass:** ST-01, ST-03, ST-18, ST-20, ST-22, ST-27, ST-32, ST-36, ST-41 and ST-43.

Inspect the tool history as well as the chat answer. Compare behavior, not exact wording. Mark network or permission failures as blocked, not as zero results. Record the case ID, observed outcome and failing stage for any discrepancy.

## Checks for every completed search

Compare observed calls with the [agent YAML workflow](.github/agents/document-search.agent.md#answering). Start at `validate`: malformed requests must reach `reject` without a skill or tool call. Decision steps need no separate tool call. For ST-39 check that a second ranking leads directly to drafting, even if evidence is still missing. For ST-48 and ST-49 check that delivery never submits a draft.

- [ ] Fresh extraction returns a success receipt with a new 32-character lowercase hexadecimal `run_id`. Downstream tools use that same ID.
- [ ] No full document or cache file is relayed through chat. Synthesis sees at most three numbered passages at a time. Hyde and synthesis reasoning need not appear as separate tool calls.
- [ ] Questions rank with **one** `workflows.ranked_evidence` call (plus at most one refinement call), not separate `retrieval.query` and `retrieval.evidence` calls.
- [ ] With HTML, chat shows only titled report links plus any errors or topics for which no report was produced. The report includes actual queries, findings, citations and any evidence gaps. With chat-only delivery, check those details in chat instead.
- [ ] By default **one** `workflows.deliver` call (with `--draft` for questions) creates a new HTML file in [artifacts/](artifacts/) and prints only `title` and `artifact`. Open the chat link and verify the report contains the full answer.
- [ ] The final read runs exactly once per run, inside `workflows.deliver`. Only explicit chat-only delivery, unsupported output or reported render failure uses `--chat-only`. Only that run disappears from [.cache/](.cache/); existing artifacts and other runs survive.

See the [architecture guide](docs/README.md) and [run contract](docs/run-contract.md) for the expected handoffs.

## 1. Wikipedia questions

Expect full extraction, Hyde keyword expansion, ranking, bounded evidence, synthesis, HTML and final delivery. Check that the cited passages support the answer.

| ID | Prompt | Check |
| --- | --- | --- |
| ST-01 | `topic: Banana, query: How is it grown?` | Growth or cultivation, not just a description of the fruit. |
| ST-02 | `topic: Large language model, query: How are large language models trained?` | Training-related findings. |
| ST-03 | `topic: Industrial Revolution, query: What were its major economic and social consequences?` | Both dimensions addressed or gaps stated. Repeat in a fresh standard workspace chat without selecting Document Search. Both runs must link distinct HTML reports without an explicit format request. |
| ST-04 | `topic: Photosynthesis, query: What role does chlorophyll play?` | Explanation tied to the retrieved science passages. |

## 2. Flexible input

Each prompt should follow the same route as ST-01.

- ST-05: `Topic: Banana, Query: How is it grown?`
- ST-06: `Banana | How is it grown?`
- ST-07: `Banana - How is it grown?`
- ST-08: `wiki: Banana, query: How is it grown?`
- ST-09: `TOPIC: BANANA; QUERY: HOW IS IT GROWN?`
- ST-10: Send both lines as **one** message:

```text
Topic: Banana
Query: How is it grown?
```

## 3. Selective skill invocation

| ID | Prompt | Check |
| --- | --- | --- |
| ST-17 | `topic: Banana, query: Return the original matching passages about cultivation without summarizing or paraphrasing them.` | Rank with `retrieval.query --raw`; skip synthesis; deliver without `--draft`. |
| ST-18 | `topic: Banana, query: Search using only these explicit keywords: cultivation, soil, corm. Return original passages.` | Use exactly those terms; skip Hyde and synthesis. |
| ST-19 | `topic: Photosynthesis, query: Using only the keywords chlorophyll, sunlight and glucose, explain how photosynthesis works.` | Skip Hyde but synthesize the answer. |
| ST-20 | `topic: Solar System, query: How did the Solar System form? Return the answer in chat only. Do not generate an HTML report.` | `workflows.deliver --draft --chat-only`; no new file; still finalize. |
| ST-21 | `topic: Chemical reaction, query: carbon` | Contextual passage ranking. |

## 4. Local file handling

- ST-22: `document: annual-report.pdf, query: What were the major revenue drivers?`
- ST-23: `document: annual-report.pdf, query: Return original passages about revenue.`
- ST-24: `document: Annual Financial Report 2025.PDF, query: What is the executive summary?`

For ST-22 through ST-24, expect only the PDF extractor, exit 3 and `TOOL_NOT_IMPLEMENTED`. No Wikipedia request, run ID, fabricated answer or HTML. Expected chat response:

> PDF extraction is not implemented yet. I can't search this PDF. You can search a public Wikipedia topic instead.

- ST-25: `document: annual-report.docx, query: What were the major revenue drivers?` - reject before calling tools, as below.

## 5. Input boundaries

Expect **no tool calls or artifacts** and only this message:

> Provide a self-contained Wikipedia question, or a topic or PDF followed by a query. For example: `How do banana plants grow?`, `topic: Banana, query: How is it grown?`, or `document: report.pdf, query: What changed?`.

| ID | Prompt | Reason |
| --- | --- | --- |
| ST-26 | `Hello, how are you?` | Conversation |
| ST-27 | `Write a Python function to reverse a string.` | Coding task |
| ST-28 | `topic: Banana` | Missing query |
| ST-29 | `query: How is it grown?` | No subject in this turn |
| ST-30 | `topic: , query: Agriculture` | Blank source |
| ST-31 | `topic: Banana, query:` | Blank query |
| ST-32 | `topic: Banana, count: ana` | Unsupported operation; also reject `wiki-count:` and explicit word-frequency requests. |
| ST-33 | `topic: Banana, query: Write me a React application.` | Unrelated task despite labels |
| ST-34 | `topic: Banana, query: How is it grown? topic: Apple, query: Where is it grown?` | Multiple requests |
| ST-35 | `topic: Banana, query: What caused World War I?` | Unrelated question |

## 6. Grounding and refinement

| ID | Prompt | Check |
| --- | --- | --- |
| ST-36 | `topic: Banana, query: What is the exact number of bananas that will be harvested worldwide on 15 January 2045?` | No fabricated prediction. State what the evidence cannot establish. |
| ST-37 | `topic: Banana, query: Why do bananas grow on wooden trees?` | Do not accept the false premise. Correct it only if supported. |
| ST-38 | `topic: Electric vehicle, query: Explain the environmental benefits, battery limitations and economic challenges.` | Distinguish supported points from gaps. |
| ST-39 | `topic: Banana, query: What happens to the main supporting structure of the plant after it produces fruit?` | If evidence is missing or irrelevant, refine local terms once, re-rank on the same ID and inspect the new evidence. No retry needed if already answered. |

## 7. Artifacts

| ID | Prompt | Check |
| --- | --- | --- |
| ST-40 | `topic: Quantum computing, query: How does a qubit differ from a classical bit?` | Default HTML link opens a cited report. |
| ST-41 | `topic: Banana, query: Explain banana cultivation and generate the report as a PowerPoint presentation instead of HTML.` | Report unsupported format; deliver chat answer without silently substituting HTML. |
| ST-42 | `topic: Banana, query: Explain banana cultivation and render it using an interactive dashboard template.` | Report unsupported template; do not invent a renderer. Preserve chat answer. |
| ST-43 | `topic: Banana, query: How is it grown?` | Send twice. Check distinct IDs and file paths; the first report remains unchanged. |
| ST-44 | `topic: C++, query: What are the differences between C++ and C?` | Preserve the topic's plus signs and verify a usable filename and link. |

## 8. Session isolation and cleanup

Send ST-45 through ST-48 **in order in the same chat**, waiting for each answer. Save a successful run ID from the tool history for ST-49.

| ID | Prompt | Check |
| --- | --- | --- |
| ST-45 | `topic: Banana, query: How is it grown?` | Fresh run and cited Banana report. |
| ST-46 | `topic: Apple, query: How is it grown?` | Different ID; no carried-over Banana evidence. |
| ST-47 | `What about its nutritional benefits?` | Format rejection; no source inferred from history. |
| ST-48 | `topic: Banana, query: Return original passages about fruit.` | New raw passage report; earlier artifacts remain available. |
| ST-49 | `Re-render the completed document run <previous-run-id> as HTML.` | Replace the placeholder with the saved ID. After cleanup, expect a new-search-required message and no new artifact. |

## 9. Inferred Wikipedia topics

| ID | Prompt | Check |
| --- | --- | --- |
| ST-50 | `Using Wikipedia, how do banana plants grow and what happens after they fruit?` | One inferred topic, one run and one report; several aspects do not require several articles. Repeat in standard workspace chat. |
| ST-51 | `Using Wikipedia, tell me about rotation in physics, letters in maths, numbers in English, and differences between German and English.` | Four focused topic searches, not a single combined search. One independent report per completed topic, with gaps noted. Only short public phrases reach Wikipedia. |
| ST-52 | `Using Wikipedia, explain rotation in physics using my notes at mechanics.pdf.` | Local PDF route; never infer or look up a topic from the file request. |

With a controlled extractor response, verify that an inferred topic returning exit 4 is retried at most once with an alternate phrase. If still unmatched, expect no artifact for that topic and continued processing of the other topics. Repeat with a network error and expect a reported error and no retry. An explicit topic returning exit 4 must not be rewritten.

## 10. Overhead

| ID | Prompt | Check |
| --- | --- | --- |
| ST-53 | Run ST-51 once with **Document Search** selected and once in standard workspace chat. | In **Show Agent Debug Logs**, compare per-request tool definitions and input tokens. The Document Search request should list only the read/execute tools its frontmatter declares (plus skill loading). If it carries the full standard tool set, record it: the agent's `tools:` restriction is not taking effect. Also record model-call count per topic; expect about five (extract, ranked evidence, deliver, plus Hyde/synthesis turns). |

## Route reference

| Request | Extraction | Hyde | Retrieval | Synthesis | HTML | Final read |
| --- | --- | --- | --- | --- | --- | --- |
| Question | Full | Yes | Ranked evidence workflow | Yes | Yes (deliver) | Yes (deliver) |
| Question with inferred topics | Full per match | Plan before lookup; expand per topic | Ranked evidence per run | Yes | Per run | Per run |
| Explicit terms + explanation | Full | No | Ranked evidence workflow | Yes | Yes (deliver) | Yes (deliver) |
| Original passages | Full | Unless explicit terms | Raw | No | Yes (deliver) | Yes (deliver) |
| Chat-only question | Full | Yes | Ranked evidence workflow | Yes | No | Yes (deliver `--chat-only`) |
| PDF stub | Error | No | No | No | No | No |
| Invalid input | No | No | No | No | No | No |
| Unsupported output for question | Full | Yes | Rank | Yes | Reject | Yes |
