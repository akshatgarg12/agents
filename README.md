# Agent Testing

This is a test project for exploring architectural patterns for agent workflows and evaluating which approaches work best for different use cases. The current example is **Document Search**, a Copilot agent that answers questions from Wikipedia and produces cited HTML reports.

## Try it

Select **Document Search** in VS Code and ask:

```text
topic: Banana, query: How is it grown?
```

The [Wikipedia extractor](.github/tools/extractors/wikipedia.py) searches English Wikipedia for a public topic and stores the top article's plain-text extract locally. The agent ranks relevant passages, drafts an answer grounded in them, and saves an HTML report under [artifacts/](artifacts/). Chat receives a link rather than a copy of the report.

## Architecture in brief

- The [agent workflow](.github/agents/document-search.agent.md) makes routing decisions; skills define each stage, and Python tools enforce data contracts.
- Tools pass a local `run_id` instead of sending full documents through the model. Only bounded evidence reaches synthesis. See [ADR 0001](docs/adr/0001-independent-tools.md).
- [Workflow modules](.github/tools/workflows/) group fixed tool sequences to reduce model round trips while leaving decisions with the agent. See [ADR 0002](docs/adr/0002-deterministic-workflows.md).
- Only public search phrases go to Wikipedia; local questions and files stay local. PDF extraction is not implemented yet.

For details, see the [architecture guide](docs/README.md), [run contract](docs/run-contract.md), and [smoke tests](SMOKE.md).
