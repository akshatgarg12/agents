# Let the agent orchestrate independent tools by run ID

We chose agent-controlled sequencing and a shared local run ID over a central Python dispatcher. A dispatcher duplicated the agent's routing decisions and required changes for every new operation; relaying full tool output through the model instead would consume context and risk changing evidence. Independent tools therefore enforce their own contracts and exchange payloads on disk, while the agent sees only receipts, selected evidence and the delivery result (a report title and path, or a full answer for chat-only delivery).

The trade-off is a short-lived run: all artifacts must be rendered before the final read deletes the cached response. Retaining a report does not retain a reusable run.

Refined by [ADR 0002](0002-deterministic-workflows.md): fixed tool chains with no decision between steps may run as one workflow module; the agent still owns all branching.
