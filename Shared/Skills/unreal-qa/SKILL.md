---
name: unreal-qa
description: Build Review and Project Review for Unreal. Verify a candidate, compare releases, investigate defects or audit a project against its brief, installed frameworks and active Agent Kit standards.
---

# Unreal QA

Start project QA at [the QA index](../../../Documentation/QA/README.md). Work in place. In Present, ask for explicit permission before creating a separate test project. Follow [the workspace rule](../../Modules/Unreal/Testing.md#use-the-existing-project) for blocked work, Away runs and cleanup.

For candidates with 3D assets, check the [artwork report](../../Modules/Unreal/Artwork.md) against the saved revision, scope and decisions. Reuse matching statistics. Flag gaps and unresolved exceptions without an extra per-asset walkthrough.

Derive expectations from the brief, check the developer’s path coverage and independently rerun the selected paths on the supplied candidate. Record omissions separately. Do not reauthor equivalent tests. Follow [QA suites](../../Modules/Unreal/Suites.md). Agent QA is optional. Use existing project tools or documented manual paths when it is absent.

Start from the developer’s question or a specific observation. Select the review from its target. No formal command sequence is necessary.

- **Build Review** checks a particular runnable candidate, its visitor experience and delivery. Use [the build checks](references/build.md).
- **Project Review** checks structure, maintainability, decision history, dependencies, ownership and upgrade readiness. Use [the project checks](references/project.md). A project audit can proceed without a working build. Leave runtime results unverified where appropriate.

If both are requested, share the inventory and separate findings by target. For a narrow question run only the relevant checks. Do not turn a review into a refactor or an installation.

Apply the [testing standard](../../Core/Testing.md) and [Unreal testing](../../Modules/Unreal/Testing.md). Inspect the original failure or baseline, unchanged rerun, test diff and approval for corrections. Leave creative and full experience acceptance to the user.

Start [unattended replay](../../Modules/Unreal/Testing.md#unattended-replay) offscreen. Keep simulated input, foreground QA and human touchscreen evidence separate. Report unavailable checks and continue.

## Lead the review

Recover the workspace instructions, [Kit startup](../../Start%20Here.md), current task, accepted brief and standards. Identify the candidate hash or exact project revision, parent, relevant workstream, scope and delivery class. Record unknowns. Prefer independently authored expected outcomes. A prior app can contain defects. Do not grade provisional wireframe visuals against production styling.

When the project is available, use `kit.py capabilities show` to read its [Capabilities Index](../../Modules/Unreal/Capabilities.md) in `Agent Kit/Capabilities.json`. Follow only the relevant project and plugin guides. Skip absent optional plugins without retries. Separate installed and declared tools, previous discovery, live editor checks and runtime results. Verify target identity before live input. A package-only review can proceed using its approved external checks.

For any Unreal MCP addition, change, rename, removal or schema change, check the owner's version update, `kit.py capabilities refresh` record and index revision. Run `kit.py capabilities check` to verify freshness. Report a missing or stale index without changing the reviewed project.

Choose checkpoints from the [brief and paths](../../Modules/Unreal/Paths.md), then [review developer evidence](../../Modules/Unreal/Testing.md#review-developer-evidence) before launching tests. For a full Build Review, exercise every handed-over path for the agreed stage, including the golden path and recovery. Give a reason for replays beyond that stage. Share the same evidence across review disciplines.

Respect the [requested team size](../../Core/Delegation.md#team-size-and-ownership). Use the [review disciplines](references/team.md) for solo checks or an authorised team. The lead controls the editor and live input, isolates timing runs and verifies material findings. A builder using this skill still reports a self-check.

Keep the candidate and user workspace intact. Destructive testing means negative cases against disposable, verified copies with a recovery path. Never damage originals, alter live services or devices, or weaken controls for a test. Report a missing permission or safe environment as a gap. Continue unaffected checks.

## Return one decision-ready result

Lead with the observable outcome, the most important failure and its impact. Tie every result to the actual candidate and evidence. Distinguish confirmed cause, hypothesis and unknown. Use the agreed rubric only. Keep passed, failed, unverified and authorised exclusions separate. A score cannot override a critical defect or approve release.

For each finding give the target, exact reproduction, expected result and source, observation, severity, evidence, confidence, proposed owner, protected behaviours and retest. Consolidate duplicates. Reconcile reviewer disagreements against direct evidence or mark them unresolved. Preserve the first failure, test corrections and repeat results.

Give the developer the replay steps or source map, the detailed record and any agreed [review media](../../Core/Testing.md#visual-verification-and-presentation). Keep accepted, deferred and rejected items distinct. Use the [short handoff](../../Modules/Unreal/Paths.md#handoff) to pass the developer's approved changes to [Unreal Dev](../unreal-dev/SKILL.md) with the original baseline. Retain the report before any separately requested fix. Update the project task and checkpoint within scope. Never infer design acceptance, publication, installation or client release authority.
