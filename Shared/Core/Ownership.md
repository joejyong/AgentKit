# Ownership and delivery

Confirm the folder and purpose at setup. An editor window or the first attached directory cannot decide where shared knowledge belongs. One project can support many workstreams. The project root is the parent of its installed Agent Kit. A confirmed Ownership.json records a stable ID, purpose and relative root. A checkout location is local. Keep IDs stable across clones, and give independent projects distinct IDs.

| Purpose | Expected lifetime and audience |
| --- | --- |
| shared | Team project with a portable record and controlled delivery |
| local | Permanent work on one machine |
| research | Temporary investigations and private evidence |
| coordination | Work across independently owned projects |

From the matching distribution use `python -B Shared/kit.py setup <folder> --entry --purpose shared --project-id Example`. Review the plan, then repeat with --apply. Interactive --confirm asks for missing ownership on a terminal. Legacy unattended callers without both answers leave ownership unconfirmed. They retain strict checks and cannot prepare a transfer or publish a component index through the ownership commands. Confirm on the next setup. Existing settings, provider selection and manual updates stay independent. To deliberately change identity, review local work and component owners with the maintainers before editing the project-owned file.

## Start work

Resolve the project silently for an ordinary assignment. Run `context owner` from the installed Kit. With more than one candidate use `context owner --workspace <other-root> --target <destination>`. Include each additional relevant workspace. A unique target selects its closest confirmed root. If still ambiguous, ask once where the result must survive. Record the answer in the task. Keep the same choice until the target or scope changes.

Keep private experiments at the source. A local check in a confirmed private project reports absolute historical file links in project notes as warnings. Required files, missing project-relative dependencies and links escaping the project remain strict. Delivery checks reject workstation references. Never send private paths, transcripts or client content to a shared owner. Ask to consolidate only the approved findings and needed evidence with the receiving work. Use [Agent Kit Handover](../Skills/agent-kit-handover/SKILL.md) when reusable knowledge is held elsewhere.

## Portable components

Each maintained component can carry its own AgentContext folder. Keep concise guides and Decisions/*.md there. Use stable component names and distinct decision IDs. Write the approved decision, rationale, applicability, version, limits and evidence in Markdown. Mention other components by stable name and look them up separately. A manifest may list sibling names in `"related": ["Example"]` for optional links to their AgentContext Markdown. Those links are never a dependency on another database. Declare actual technical dependencies in the build system. Keep project exceptions and speculative work outside the component.

From a confirmed owning project with search enabled run the following using its installed kit.py. Preview first, then append --apply. Register an existing reviewed Component.json to consume another owner's work. Only create a new manifest in a component this project maintains. Register additional components in the same way. The registry stores project-relative paths. Use `context list` to check the actual owner.

~~~text
context register --path Libraries/Example/AgentContext --name Example
context prepare
context verify
search "loading" --component Example
search "ADR-EX-0001" --component Example --json
~~~

Each owner distributes Component.json, portable Markdown and a generated Context.sqlite. The project index covers its own Documentation and registered decision folders. Keep those folders separate from components. Version 2 includes stable paths, normalized file hashes, owner, headings and search data. The producer refreshes on source changes and upgrades an old component format on its next maintenance. Project and component schema versions need not match. The local cache accelerates unchanged reads using metadata. A content check at delivery always rereads the sources. After restoring timestamps and sizes use `context verify` and clear only the local generated cache if necessary.

Read-only imports stay unchanged. On absent, old, unreadable or incompatible indexes the reader searches the bundled records in memory without upgrade prompts. No consumer can approve an upstream change. For a consciously independent writable fork, confirm a new owner, preserve lineage and record the maintenance boundary. Do not silently reassign an imported component.

## Submission

Always prepare from the exact candidate before an authorised submission. Review the preview. Repeat with --apply to refresh only generated indexes and include them in the same candidate. Never add private caches. The commands do not commit or submit.

- For Git run `context prepare --staged`, repeat with --apply and run `check --staged`. This reads the staged files, preserves unstaged drafts, and refuses competing database edits. Use the same checks in team automation. A local hook is optional and bypassable.
- For Perforce run `context prepare --change N`, repeat with --apply and run `check --change N`. Check the workspace and ownership first. The command reads depot revisions and overlays the named change. It opens only the generated indexes for edit or add in that change. Regenerate after a competing submission. Use the [server gate](#perforce-server-gate) for universal enforcement.
- For an isolated export run `context prepare --apply` before export, then `check --copy <folder>`. For shared projects include Ownership.json, Components.json when used, and the generated indexes. Review external references and offer to consolidate approved knowledge before retrying. A source-only discussion is invisible to submission automation.

## Perforce server gate

Administrators can deploy a reviewed distribution including Search outside all submitted roots. Keep the interpreter, validator, owner ID, depot prefix, service credentials and configuration under administrator control. Test with a disposable server before deployment. Set a change-content trigger on the exact owned subtree. For example, use the following command in a trigger entry with server-specific paths.

~~~text
python -I -B /trusted/Shared/Validation/context_trigger.py --depot //Depot/Team --owner Team %changelist%
~~~

The validator reads submitted head revisions and the incoming change, using @=change for new content. It never runs candidate code. It checks the project and affected registered components, rejecting absent or stale output. Never register overlapping triggers blindly. Restrict edits to ownership and component manifests to maintainers. The gate checks indexes only. Pair it with normal checks for links, evidence, integration and review. Installing the Kit does not alter server settings.

## Transfer commands

Use a reviewed Markdown summary, one outcome per ID. The sender keeps the packet until disposition. Share it only through an authorised channel. The recipient previews the exact packet and confirms its digest. One immutable proposal per ID lives under Documentation/Transfers. Record a separate disposition with the maintainer's rationale and durable decision link. Use a new ID for a later revision.

~~~text
handover prepare --id Load01 --to Team --component Example --revision 42 --kind defect --title "Loading issue" --body-file findings.md --output Load01.json
handover receive Load01.json
handover receive Load01.json --expect <reviewed-sha256> --apply
handover list
handover resolve Load01 --status accepted --reason "See ADR-EX-0001" --apply
~~~

Append --apply to the preparation preview to write the packet. Preparation, review, acceptance and publication are separate. A packet hash detects changes since review. Verify author and authority independently.
