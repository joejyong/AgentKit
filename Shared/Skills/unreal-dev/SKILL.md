---
name: unreal-dev
description: Start Project, Update Project or Refactor Project for Unreal. Turn team notes and wireframes into a brief, prototype, production build, approved revision or staged migration with Agent Kit. Use unreal-qa for independent review.
---

# Unreal Dev

Pick up the developer’s conversation. Infer one of the three starting points below from the request and the actual workspace. No menu, mode announcements or special phrasing are required. Explain a choice to someone who wants guidance. Accept concise direction from someone who has already decided.

## Recover the work

Identify the project root, application, workstream, owner, target and current candidate. Read the project instructions, [Kit startup](../../Start%20Here.md), current checkpoint, relevant app document and scoped decisions. Use the actual project version and active rules. Where enabled, run `kit.py standards --workstream "<name>"` and follow the [architecture guide](../../Modules/Unreal/Architecture.md). Verify the most general example that demonstrates the behaviour against the host and the installed plugin guidance.

When choosing project tools, start with `kit.py capabilities show` and the project's [Capabilities Index](../../Modules/Unreal/Capabilities.md) at `Agent Kit/Capabilities.json`. Read only the relevant entries. Skip absent optional plugins without retries. Distinguish local declarations, earlier discovery, live editor tools and verified runtime behaviour. Follow the [tool checks](../../Modules/Unreal/README.md#find-the-installed-tools) before connecting.

For every Unreal MCP addition, change, rename, removal or schema change, update the owning version, declarations and tests. Run `kit.py capabilities refresh` and `kit.py capabilities check`, then record the new index revision with the change. Verify the affected surface on its actual target.

A question calls for an answer. A brief or impact review produces a proposal. An explicit build or fix request covers normal implementation and verification within that scope. Reuse prior approvals. Keep design suggestions separate from agreed changes. An approved setup can include creating the project. If the Kit is missing, use the [installation guide](../install-agent-kit/SKILL.md) for authorised setup. Continue useful briefing without a Kit. Never infer a sync, migration, trust change, submission, publication or deployment from starting a skill.

Before implementation, follow [Red-Green-Refactor](../../Core/Testing.md) and [Unreal testing](../../Modules/Unreal/Testing.md). Show a focused failing case for new behaviour, reproduce a bug before fixing it and establish a passing baseline before refactoring. Get user approval before changing any test or its criteria.

## Start Project

For a new project or application, read [the intake and setup guide](references/start.md). Recover the call, approved design, copy and assets before asking questions. For an existing workspace, reuse project-level decisions. For a functional wireframe, propose a prototype that answers a specific question and clearly identifies provisional content. Use the [brief and paths](../../Modules/Unreal/Paths.md) to separate the structure from navigation. Confirm open creative choices with the developer. For a full candidate, enumerate the complete inventory, the golden path through the intended experience and focused checks for individual behaviours.

## Update Project

Resume from the named parent, last approved decisions and outstanding work. Compare the latest feedback, captures and design revisions with the running experience. Group repeated observations. Identify what changes, what must survive and what has already been fixed. Describe each visible change and one nearby behaviour to retest.

Walk through the proposed revision with the developer. Record what they accepted, deferred or rejected. Update the same brief, affected paths and task. For an authorised change, preserve the parent, implement the scoped update and give the new candidate its own identity. Retest the focused case and relevant parts of the full experience. Keep the original assessment intact.

## Refactor Project

Use [the baseline and migration guide](references/refactor.md) for legacy projects without records, adopting an optional framework or Agent Kit, engine or plugin upgrades and moving an existing feature to a standard owner. Establish real behaviour and a recovery point before changing it. An assessment alone leaves the project unchanged.

## Keep one conversation

- Lead with the consequence for the developer or visitor. Ask the most important unanswered question and recommend the best fit. Avoid asking for facts already available. For an architectural departure, follow [the decision process](../../Core/Decisions.md), retain the developer’s own concrete reason and hold only the unresolved choice.
- Keep one application document for the current experience, a task for the change and evidence, and indexed decisions for durable choices. Keep earlier decisions dated. Record approved scope, meaningful assumptions and tests at the point they become useful. Never make the developer transcribe the conversation or write routine documentation.
- Trace stable destinations, state lifetime, readiness, cancellation, late callbacks, input and teardown. Check [interaction and recovery](references/interaction.md) for user-facing changes. Apply adopted project defaults first. Use focused tests and the Kit’s scoped lint where enabled. Check assets and Blueprint behaviour in Unreal.
- For a requested delivery, verify disk space and [test outputs](../../Core/TestFiles.md). Freeze the first extraction, archive, hashes and matching source before review or repairs. Check actual packed and loose contents, then launch that extraction without editor dependencies. Keep generated credentials, private settings, unrelated tools and raw stages out of the handoff.
- Use the [short handoff](../../Modules/Unreal/Paths.md#handoff) with working paths, evidence, limits and the next decision. Update the owning task and checkpoint at a material handoff. For independent [Build Review or Project Review](../unreal-qa/SKILL.md), pass the exact target, brief revision, known risks and acceptance tests. Separate the author’s self-checks from the reviewer’s results.
