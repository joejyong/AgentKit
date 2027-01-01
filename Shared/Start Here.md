# Start here

Agent Kit supplies task instructions, a decision index and shared tools. The surrounding project owns the rules it adopts and the records it writes. Read the project's AGENTS.md. Apply only the guides for this task.

## Choose the correct root

When `rules` reports a newer matching version, tell the owner the installed and available versions and recommend a reviewed upgrade at a suitable task boundary. Respect pins and manual update policies. For a stream import, route the recommendation to the stream owner. See [upgrade notices](README.md#upgrade-notices).

- In a consumer project, run `python "Agent Kit/Shared/kit.py" rules` from the project root.
- In the Agent Kit source project, run `python Shared/kit.py rules`. The source tree has its own AGENTS.md and Maintenance folder.
- If the directory beside Shared has no Project.json or Installed.json, read the [installation skill](Skills/install-agent-kit/SKILL.md). Do not initialise during a read-only question.

The command is read-only. It resolves the current policy at runtime. Check [studio constraints](Studio.json) against [the project policy](../Project.json). Read [local settings](../Project.md) and any linked project extensions. Required rules apply whenever triggered. If blocked, explain why and pause that action. Recommended rules are defaults. Mention material departures. Disabled features confer no authority. Use the project instructions and named owner to resolve conflicts. Continue independent work.

If Python is unavailable, read the local Project.json, the [rule catalogue](Rules.md) and the relevant guides. On an invalid configuration, missing import or incompatible major version, report the mismatch. Preserve the current revision and avoid affected operations until resolved.

## Before implementation

Follow the required [testing standard](Core/Testing.md). Run a failing test before adding deterministic behaviour, reproduce a bug before fixing it and establish a passing baseline before a refactor. Keep evidence in the task. Get the user's approval before changing a test or what it accepts. The user approves creative work and the complete experience.

## Project workflows

Run `rules` to see which workflows and guides apply. Follow the printed paths for this edition. A review alone does not grant permission to edit the project or create a build.

Use [desktop access](Core/Testing.md#desktop-access) for automated tests. Default to Present and offscreen replay. An explicit Away instruction applies to one run. Defer blocked foreground checks and continue other work.

## Look up the right record

Open a named document directly. For a system question follow [directory](../Documentation/ADRs/README.md) → topic → scoped ADR → the precise detail. For progress follow [one current row](../Documentation/AgentHandover.md). Flag related [open questions](../Documentation/ADRs/Open.md). Use [the context guide](Core/Context.md) for evidence and search boundaries. A recent file, a proposed answer or an inbox message cannot approve a change.

## Keep the project in control

When the handoff rule applies, plan [test storage and cleanup](Core/TestFiles.md) before creating builds or copies. Report what this run left behind and offer a choice before removing test builds.

Respect solo requests. Before assigning work or making a consequential choice, check [team size and authority](Core/Delegation.md). To resume, follow the [existing checkpoint](Core/Work.md#phase-boundaries).

Respect explicit revision pins and existing work. Ask before changing an unresolved permission. Never infer approval to implement, publish or sync from a template. After a successful sync reread changed instructions and the active rules. Check the inbox when enabled. Keep personal settings, secrets and private material out of shared files.

In an imported workspace, all code and default guidance under Shared belong to the central package. Store deviations in the local configuration and [Extensions](../Extensions/README.md). Follow the [operator guide](README.md) for setup and checks.
