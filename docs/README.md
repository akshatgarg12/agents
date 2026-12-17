# Document Search architecture

Read this guide and the [run contract](run-contract.md) before implementing a change. Use the [glossary](../GLOSSARY.md) for project terminology. These pages describe current behavior, not a backlog.

## Choose the owner first

The [agent](../.github/agents/document-search.agent.md) decides **which steps run and in what order**. A skill describes **how to perform one step**. A Python tool performs deterministic work and enforces its own input and output contract. A [workflow module](../.github/tools/workflows/) chains a fixed sequence of tools that needs no model decision in between, so it costs one tool call instead of several. Do not add a general orchestrator in Python or duplicate a skill's procedure in the agent. See [why tools exchange run IDs](adr/0001-independent-tools.md) and [why fixed sub-workflows are batched](adr/0002-deterministic-workflows.md).

| If the change concerns... | Implement it here | Keep out of this layer |
| --- | --- | --- |
| Accepted requests, scope, stage order, optional steps, final chat answer | [Agent](../.github/agents/document-search.agent.md) | Parsing documents, ranking algorithms, HTML |
| Finding or decoding a source | [Document extraction](../.github/skills/document-extraction/SKILL.md) selects an [extractor](../.github/tools/extractors/) | Selecting relevant passages or writing summaries |
| Topics and vocabulary for a question | [Hyde](../.github/skills/hyde/SKILL.md) proposes focused public search phrases for Wikipedia queries without a topic, and independently generates 2-5 local terms per article | Network calls, factual claims, ranking |
| Passage selection | [Retrieval](../.github/skills/retrieval/SKILL.md) runs [ranking](../.github/tools/retrieval/query.py) | Source-specific parsing, paraphrasing |
| Interpreting ranked evidence | [Synthesis](../.github/skills/synthesis/SKILL.md) authors findings; [response assembly](../.github/tools/response.py) validates IDs and attaches citations | Inventing sources or deciding layout |
| Artifact format or layout | [Renderer](../.github/skills/renderer/SKILL.md) selects a [renderer or template](../.github/tools/renderers/) | New factual content, another lookup or synthesis |
| Fixed tool chains without a model decision between steps | [Workflows](../.github/tools/workflows/): `ranked_evidence` (rank → evidence view) and `deliver` (save draft → render → final read) run unchanged tool CLIs and verify each receipt | Routing, refinement choices, synthesis, new tool logic |
| Run storage, path validation and deletion | [Cache](../.github/tools/cache.py) | Knowledge of handlers, matching algorithms or stage order |

## Supported flows

The [agent's YAML workflow](../.github/agents/document-search.agent.md#answering) is the routing reference. Keep the workflow in one fenced block separate from Copilot frontmatter. `entry` names the first step, `execution` holds shared rules, `steps` defines actions and their `next` outcomes, and `terminals` defines final responses. Edit these fields rather than maintaining a second prose procedure in the agent. The agent interprets YAML as instructions, not an executable dispatcher. Skills still own invocation details and Python workflows enforce tool contracts.

Validate each turn before any tool call. Route local file references first. Accept one explicit source followed by one query, a self-contained public Wikipedia query without a topic, or an explicit re-render by ID. Topic inference does not repair malformed explicit sources or use chat history. Outside the custom agent, implicit topic inference requires the user to request Wikipedia. Reject ambiguous, mixed or unrelated work with the agent's format message.

| Request | Steps before delivery |
| --- | --- |
| `topic: Banana, query: How is it grown?` | Extract full article, expand terms, rank and print bounded evidence in one `workflows.ranked_evidence` call, synthesize. If evidence is missing or unrelated, refine terms and rerun that workflow **once** on the same run before synthesis. State any remaining gaps. Deliver with one `workflows.deliver --draft` call. |
| `Using Wikipedia, explain how banana plants grow and how apples are pollinated.` | Hyde infers one to four public search phrases and local queries before Wikipedia extraction. Use one topic when one article suffices; split only where needed for coverage. Complete each topic sequentially using the explicit-source stages above, with its own cited response and default HTML report. On no article match, try at most one alternate phrase for that topic, then report a gap and continue. Broader requests that cannot fit the limit need clarification. |
| Explicit search keywords | Skip Hyde's local expansion; rank the supplied terms. Infer a topic first if needed. Synthesize only if an explanation is requested. |
| Original passages | Infer topics first if needed, extract, expand unless explicit keywords were supplied, rank with `retrieval.query --raw`. Preserve wording; skip synthesis. Deliver with `workflows.deliver` without `--draft`. |
| `document: report.pdf, query: What changed?` | Select the local PDF extractor. It currently reports `TOOL_NOT_IMPLEMENTED`. Stop; no Wikipedia fallback or artifact. |
| Re-render by ID | Run `workflows.deliver` without `--draft` only while the response remains cached. After cleanup a new search is required. |

Literal occurrence tallies are out of scope. Reject them before extraction. Factual questions about quantities still use normal search.

Topic inference is separate from local term expansion: only a short public phrase goes to Wikipedia. The extractor already searches by phrase, so inference need not guess the exact title. Each successful lookup still starts an independent single-article run; the agent groups titled report links (or chat-only answers) by topic without merging evidence, citations, or reports. This keeps ranking and cleanup bounded per source. A top result can still be irrelevant: refine local terms once, then state any unsupported parts rather than claiming coverage.

Both the [workspace instructions](../.github/copilot-instructions.md) and custom agent require HTML by default. Render every completed response, including original passages and empty results, before the single final read; `workflows.deliver` does both in order. The final read checks for a renderer receipt so accidentally skipping rendering cannot discard the only copy of a response. See [delivery and exceptions](run-contract.md#delivery-and-failure). A failed extraction is not an empty result. For example, a successful Banana search returns only a titled report link in chat; its summary, findings, citations, terms and evidence gaps stay in the report. Chat-only delivery still returns the complete answer, and failures and unmatched topics are reported in chat.

## Extending the system

- **New source:** add an extractor and teach the extraction skill how to select it. Update agent input validation. Validate the source in code, normalize to the shared document shape and preserve citation locations. Update citation handling where needed, not the ranking algorithm.
- **New search operation:** define input scope, matching semantics, result shape and whether synthesis is needed. Add an independent retrieval module. Wire the route in the agent and retrieval skill. Do not couple it to Hyde or an extractor.
- **New artifact:** reuse the completed response. Add a template for a layout variation or an independent renderer for a new format. Update renderer selection and unsupported-format handling. If new facts are required, change the upstream response contract explicitly rather than generating them in a template.
- **New skill or agent:** reuse existing stages first. Give each skill one responsibility, matching directory and frontmatter names, explicit inputs, outputs and failure behavior. Keep agent tool permissions minimal and declare only needed skills. Update relative links and the repository instructions if invocation rules change.
- **New workflow module:** only for a fixed sequence with no model decision between steps. Invoke the existing tool CLIs, verify every receipt, stop before any destructive step on failure and print only what the agent needs next. Keep branching (refinement, fallback, format choice) in the agent.

## Change checklist

1. **Before editing:** trace a representative request and failure through the affected files. Identify the owner, inputs, outputs and downstream consumers. Check the code against these docs; resolve discrepancies rather than copying stale behavior.
2. **In the same change:** for every new, changed or removed flow, edit the flow table and affected procedures. Include an example, stage order, skipped stages, output and failure path. For architectural changes, update the ownership table or [run contract](run-contract.md) as applicable and explain the reason. Remove obsolete guidance. Even a change confined to an agent or skill can change a flow.
3. **Record durable decisions:** when a choice is costly to reverse, surprising and involves a real trade-off, add a numbered decision under [adr/](adr/) and link it here. Explain why and what alternative was rejected. Replace superseded guidance and update links. Keep routine changes in the current guide, not a change log. Update the glossary when terminology changes.
4. **Verify:** add focused offline unit tests for new behavior and edge cases, and command-level tests for changed handoffs. Mock network calls and isolate cache and artifact files in temporary directories. Install test-only dependencies with `python3 -m pip install -r .github/tools/tests/requirements.txt` in a virtual environment. From the repository root run `python3 -B -m unittest discover -s .github/tools/tests -v`. Check changed examples, relative links and skill declarations. The YAML tests check reachability and selected routes, not live model compliance; use [smoke checks](../SMOKE.md) for that.
5. **Completion gate:** do not finish an architecture or flow change without the matching `docs/` edits. Report which docs changed and what was verified. For internal refactoring with no change to decisions, contracts or behavior, explain why the existing docs still apply.
