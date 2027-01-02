# Find a decision or task

From the project root run `python "Agent Kit/Shared/kit.py" search "door timer"`. Try an exact decision ID, class, alias or distinctive phrase. Inspect the best two or three headings. Each result gives the path relative to `Agent Kit/Documentation`, line, heading, section status and document status. Open the matching section and verify its authority, scope and approval source. An accepted document can contain an open question.

Use `--json` for tools. Use `--archive` only for an authorised historical question. When a lookup misses, follow the decision directory and topic links before asking the owner again. A miss covers only the searched folders.

## Which files are searchable?

The default is Markdown under `Agent Kit/Documentation`, including decisions, open questions, tasks and handover notes there. Hidden, linked, private, excluded, raw, inbox, handover feed, template and source directories are skipped. Follow the [metadata rules](../../Core/Context.md). Put useful names in headings and one-line `aliases` and `summary` fields. Give a mixed decision an explicit section status in the heading or first line.

For existing app decisions, list approved project-relative folders in `Agent Kit/DecisionRoots.json`. An example follows.

```json
["App/Documentation/Decisions"]
```

Register dedicated decision folders only. The same directories participate in search, link and heading checks, decision validation and the open list. Follow the [decision format](../../Core/Decisions.md) and link each record from the Kit topic index. Resolve duplicate IDs before relying on one. A linked file outside these folders can exist without being indexed. Keep private files outside all searchable folders.

## Portable search

Use [component lookup](../../Core/Ownership.md#portable-components) for a single named component. Each confirmed owner can generate a portable Context.sqlite with the approved records. The local cache below remains disposable. A project with no portable database continues to use its local index.

## Local SQLite index

Markdown holds the reviewed records. Edit those files directly. Search refreshes `Agent Kit/.cache/search.sqlite3` on demand. Keep this disposable folder out of Git, Perforce and delivery packages. A project can rebuild it from the permitted Markdown alone. With all searches stopped, removing the generated database forces a fresh build after a restore that preserved timestamps and sizes.

An ID search checks matching filenames for additions, changes and duplicates. A topic search checks all permitted filenames, timestamps and sizes and parses changed files. The first topic search builds the full index. SQLite uses a decision ID index and, where supported, FTS5 trigram search for partial names. Short terms and older SQLite versions use substring scoring across indexed sections. Archive searches use memory only. A cache failure reports a warning and uses an in-memory index for that invocation. Validation reads the original records directly.
