# Local search

Run `python "Agent Kit/Shared/kit.py" search "door timer"` from the project root. Try a class, alias or exact ADR ID. Inspect the top results, then read only the relevant headings and supporting detail. Search rank confers no approval. Use `--json` for tools and `--archive` only for authorised historical questions.

The finder searches Markdown inside the kit's Documentation folder. It skips hidden, linked, private, excluded, raw, inbox, handover, template and source directories. It recognises the simple one-line metadata in [the context guide](../../Core/Context.md). For mixed decisions, use explicit status in the heading or on the first line under it. Indeterminate sections require reading. Never store restricted files inside a searchable tree.
