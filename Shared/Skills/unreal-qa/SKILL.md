---
name: unreal-qa
description: Build Review and Project Review for Unreal. Lead comprehensive QA with specialist agents, compare releases, investigate defects or audit an existing project against its brief, installed frameworks and active Agent Kit standards.
---

# Unreal QA

Start from the developer’s question or a specific observation. Select the review from its target. No formal command sequence is necessary.

- **Build Review** checks a particular runnable candidate, its visitor experience and delivery. Use [the build checks](references/build.md).
- **Project Review** checks structure, maintainability, decision history, dependencies, ownership and upgrade readiness. Use [the project checks](references/project.md). A project audit can proceed without a working build. Leave runtime results unverified where appropriate.

If both are requested, share the inventory and separate findings by target. For a narrow question run only the relevant checks. Do not turn a review into a refactor or an installation.

Use the [testing standard](../../Core/Testing.md) and [Unreal testing](../../Modules/Unreal/Testing.md). Inspect the original failure or passing baseline, the unchanged rerun and the test diff. Verify user approval for corrections. Check actual outcomes independently. Leave creative and full experience acceptance to the user.

## Lead the review

Recover the workspace instructions, [Kit startup](../../Start%20Here.md), current task, accepted brief and standards. Identify the candidate hash or exact project revision, parent, relevant workstream, scope and delivery class. Record unknowns. Prefer independently authored expected outcomes. A prior app can contain defects. Do not grade provisional wireframe visuals against production styling.

When the project is available, use `kit.py capabilities show` to read its [Capabilities Index](../../Modules/Unreal/Capabilities.md) in `Agent Kit/Capabilities.json`. Follow only the relevant project and plugin guides. Skip absent optional plugins without retries. Separate installed and declared tools, previous discovery, live editor checks and runtime results. Verify target identity before live input. A package-only review can proceed using its approved external checks.

For any Unreal MCP addition, change, rename, removal or schema change, check the owner's version update, `kit.py capabilities refresh` record and index revision. Run `kit.py capabilities check` to verify freshness. Report a missing or stale index without changing the reviewed project.

Use the [brief and paths](../../Modules/Unreal/Paths.md) to choose observable checkpoints. A golden path covers the full intended experience. Focused paths isolate individual questions. Smoke test the verified project runner or manual procedure before the full run. Keep evidence compact and request traces only for a defined investigation.

For a comprehensive review, use specialist sub-agents where delegation is authorised and available. Follow [the team plan](references/team.md). Give each reviewer one question, the minimum evidence, its own output folder and explicit limits. The lead controls editor and live input, owns the combined result and verifies material findings. Reviewers may inspect evidence in parallel. Isolate timing runs. If delegation is unavailable, run the applicable disciplines sequentially and state that limitation. A builder checking its own work is a self-check even when it uses this skill.

Keep the candidate and user workspace intact. Destructive testing means negative cases against disposable, verified copies with a recovery path. Never damage originals, alter live services or devices, or weaken controls for a test. Report a missing permission or safe environment as a gap. Continue unaffected checks.

## Return one decision-ready result

Lead with the observable outcome, the most important failure and its impact. Tie every result to the actual candidate and evidence. Distinguish confirmed cause, hypothesis and unknown. Use the agreed rubric only. Keep passed, failed, unverified and authorised exclusions separate. A score cannot override a critical defect or approve release.

For each finding give the target, exact reproduction, expected result and source, observation, severity, evidence, confidence, proposed owner, protected behaviours and retest. Consolidate duplicates. Reconcile reviewer disagreements against direct evidence or mark them unresolved. Preserve the first failure, test corrections and repeat results.

Give the developer a short walkthrough or source map appropriate to the review, plus the detailed record. Let them talk through it in their own words. Keep accepted, deferred and rejected items distinct. Use the [short handoff](../../Modules/Unreal/Paths.md#handoff) to pass the developer's approved changes to [Unreal Dev](../unreal-dev/SKILL.md) with the original baseline. Retain the report before any separately requested fix. Update the project task and checkpoint within scope. Never infer design acceptance, publication, installation or client release authority.
