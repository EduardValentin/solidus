# Solidus

A web app and a data service for factual research on US-listed companies. The service stores each company's figures and documents, agents write and check research from them, and returns are projected and judged. A personal project.

Deterministic procedures should be enforced with code, while agents are left to judge pieces of data that cannot be deterministically extracted and categorized easily.

The system should be continuously evolvable: when agentic workflows are used to close data gaps then reusable general mappings and rules are saved for future companies to use, and any company specific mappings and rules are saved in company specific database mapping tables and rules.

The system relies on the idea of ports and adapters so that we can apply the same algorithms on different data sources or even expand to non-US companies in the future.

See the [developer guide](docs/development.md) for project rules, commands, recipes and the tool reference.
