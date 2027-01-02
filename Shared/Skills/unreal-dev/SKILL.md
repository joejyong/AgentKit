---
name: unreal-dev
description: Brief Project, Start Project, Update Project or Refactor Project for Unreal. Turn notes and designs into a brief, assess changes or implement authorised work. Use unreal-qa for independent review.
---

# Unreal Dev

Start project QA at [the QA index](../../../Documentation/QA/README.md). Work in place. In Present, ask for explicit permission before creating a separate test project. Follow [the workspace rule](../../Modules/Unreal/Testing.md#use-the-existing-project) for blocked work, Away runs and cleanup.

For 3D work, apply [Artwork](../../Modules/Unreal/Artwork.md) as assets arrive. Run `kit.py artwork audit` after layout and before sign-off. Bring the user one batch of exceptions.

Declare visitor and reviewer inputs separately. Build runnable paths and visual checkpoints alongside each feature. Run the selected stage and hand over the same definitions and evidence. Follow [QA suites](../../Modules/Unreal/Suites.md). Agent QA is optional. Use existing project tools or documented manual paths when it is absent.

Choose the starting point from the request and the actual workspace. Follow the [current task](../../Core/Work.md#phase-boundaries) in this conversation or a new one. Respect the [requested team size](../../Core/Delegation.md#team-size-and-ownership).

## Brief Project

For a briefing request, use the [six briefing questions](references/start.md#six-briefing-questions). Work from current sources and decisions. Return the proposed experience, agreed choices and material open questions. Write briefing documents only when authorised, then stop for review.

An approved design or a description of the eventual build does not authorise setup or implementation. If intent is mixed, finish the brief and clarify the next action before creating a project, importing assets, coding or packaging. An explicit build request can use an agreed brief directly.

## Recover the work

Identify the project root, application, workstream, owner, target and current candidate. Read the project instructions, [Kit startup](../../Start%20Here.md), current checkpoint, relevant app document and scoped decisions. Use the actual project version and active rules. Where enabled, run `kit.py standards --workstream "<name>"` and follow the [architecture guide](../../Modules/Unreal/Architecture.md). Verify the most general example that demonstrates the behaviour against the host and the installed plugin guidance.

Before recommending an architecture or implementing a capability, check relevant enabled local plugins and read their Agent Context guidance where provided. Start with `kit.py capabilities show plugin:Name`. Look beside the plugin descriptor in `Plugins/<PluginName>/AgentContext/` or the older `Docs/AgentContext/`. Skip missing guidance. Trace a real caller and prefer existing functionality where it fits. Explain the specific gap before proposing a replacement.

When choosing project tools, start with `kit.py capabilities show` and the project's [Capabilities Index](../../Modules/Unreal/Capabilities.md) at `Agent Kit/Capabilities.json`. Read only the relevant entries. Skip absent optional plugins without retries. Distinguish local declarations, earlier discovery, live editor tools and verified runtime behaviour. Follow the [tool checks](../../Modules/Unreal/README.md#find-the-installed-tools) before connecting.

For every Unreal MCP addition, change, rename, removal or schema change, update the owning version, declarations and tests. Run `kit.py capabilities refresh` and `kit.py capabilities check`, then record the new index revision with the change. Verify the affected surface on its actual target.

A question calls for an answer. A brief or impact review produces a proposal. An explicit build or fix request covers normal implementation and verification within that scope. Reuse prior approvals. Keep design suggestions separate from agreed changes. An approved setup can include creating the project. If the Kit is missing, use the [installation guide](../install-agent-kit/SKILL.md) for authorised setup. Continue useful briefing without a Kit. Never infer a sync, migration, trust change, submission, publication or deployment from starting a skill.

Before implementation, follow [Red-Green-Refactor](../../Core/Testing.md) and [Unreal testing](../../Modules/Unreal/Testing.md). Show a focused failing case for new behaviour, reproduce a bug before fixing it and establish a passing baseline before refactoring. Get user approval before changing any test or its criteria.

Before repeating a visual or interaction pattern, follow [visual review before reuse](../../Modules/Unreal/Testing.md#visual-review-before-reuse).

For an authorised Win64 package, preview [`kit.py publish build`](../../Modules/Unreal/Publish.md#build-in-place) before writing a local script. Use the selected project in place, review the plan and verify the resulting receipt. Keep clean-workstation validation separate.

For automated checks use [unattended replay](../../Modules/Unreal/Testing.md#unattended-replay) offscreen first. Respect the assigned desktop mode and leave physical touch to a human.

## Start Project

For a new project or application, read [the intake and setup guide](references/start.md). Use the [brief and paths](../../Modules/Unreal/Paths.md) to separate structure from navigation and describe visible outcomes. Reuse approved design, copy, assets and project decisions. A separately authorised first build starts from those records. Ask only about material gaps.

For a functional wireframe, propose a prototype that answers a specific question and identify provisional content. For a full candidate, enumerate the complete inventory, the golden path through the intended experience and focused checks for individual behaviours.

## Update Project

Start with an impact assessment. Revisit only the [briefing areas](references/start.md#six-briefing-questions) affected by the change or its dependencies. Preserve the rest. A new film may reopen audio and playback choices. A label edit rarely does. Ask only about material gaps and stop at the assessment if that is all the developer requested.

Recover the exact parent package and matching source, approved feedback and outstanding work. Check the identities before editing. Use the [project records](../../Core/Context.md). Do not search unrelated projects, private review material or historical chats. If the parent conflicts or authority is unclear, ask the owner before proceeding with that change.

Reproduce defects on that baseline. Compare the running experience with the approved design and feedback. Group repeated observations and distinguish accepted, deferred and rejected changes. Preserve the parent, original assessment and agreed behaviour. Update the same brief, affected paths and task. For authorised changes, retest the focused case and nearby behaviour. Give each candidate its own identity and apply the [milestone checks](../../Modules/Unreal/Testing.md#milestones-and-packages-for-qa).

## Refactor Project

Use [the baseline and migration guide](references/refactor.md) for legacy projects without records, adopting an optional framework or Agent Kit, engine or plugin upgrades and moving an existing feature to a standard owner. Establish real behaviour and a recovery point before changing it. An assessment alone leaves the project unchanged.

## Keep the project record current

- Lead with the consequence for the developer or visitor. Ask the most important unanswered question and recommend the best fit. Avoid asking for facts already available. For an architectural departure, follow [the decision process](../../Core/Decisions.md), retain the developer’s own concrete reason and hold only the unresolved choice.
- Keep one application document for the current experience, a task for the change and evidence, and indexed decisions for durable choices. Keep earlier decisions dated. Record approved scope, meaningful assumptions and tests at the point they become useful. Never make the developer transcribe the conversation or write routine documentation.
- Trace stable destinations, state lifetime, readiness, cancellation, late callbacks, input and teardown. Check [interaction and recovery](references/interaction.md) for user-facing changes. Apply adopted project defaults first. Use focused tests and the Kit’s scoped lint where enabled. Check assets and Blueprint behaviour in Unreal.
- For a requested delivery, verify disk space and [test outputs](../../Core/TestFiles.md). Freeze the first extraction, archive, hashes and matching source before review or repairs. Check actual packed and loose contents, then launch that extraction without editor dependencies. Keep generated credentials, private settings, unrelated tools and raw stages out of the handoff.
- Return the working deliverable under the [presentation rule](../../Core/Testing.md#visual-verification-and-presentation). Update the existing task and checkpoint with the [short handoff](../../Modules/Unreal/Paths.md#handoff). Give [independent QA](../unreal-qa/SKILL.md) the exact target, brief revision, acceptance tests, steps to reach the changed states and known limits. Keep self-checks separate from independent results.
