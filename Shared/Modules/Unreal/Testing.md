# Testing Unreal changes

Apply [Red-Green-Refactor](../../Core/Testing.md) to deterministic behaviour. Use the project's existing runner, Automation filters and [paths](Paths.md). Choose a check that can observe the promised result.

## Visual review before reuse

Before repeating a new or materially changed visual or interaction pattern, inspect one working path in the running app against the approved design at the intended viewport. Include an awkward case where relevant. Check the first interaction, a meaningful frame in motion, the settled view and cancellation or return as applicable. A passing endpoint alone cannot establish visual quality. Correct defects and recheck before reuse. If proof is missing, record the gap, hold that pattern and continue unrelated work.

The solo developer or designated lead records the revision, path, expected and observed results and a short evidence reference. Recheck affected moments after material changes and on the exact candidate. Reuse matching Agent QA evidence when available. With DT Core, use existing scene transition events to locate the moments and inspect the rendered result. Equivalent project checks work without either plugin. Keep iteration focused. No extra suite, recording, foreground session or approval is required per checkpoint. The owner retains creative acceptance.

## Use the existing project

Build, edit and test in place in the authoritative project. Use the existing source control workspace and incremental products. Do not duplicate a project, create another worktree or extract another editable project for convenience. Start with existing automation and the smallest relevant check. A package, evidence directory or isolated user profile is separate from an editable development project.

- **Present is the default.** If completely blocked, explain the blocker, why the current project cannot answer it, the smallest proposed fixture, location, likely disk use and cleanup plan. Ask for explicit permission before creating any separate test project, including a blank host, clone, copy or worktree. Wait for the answer. Continue unrelated work. A build or testing request alone does not grant this permission.
- **Away for this run.** If genuinely blocked, the agent may create the smallest necessary isolated fixture within the authorised task. Prefer a tiny empty host. Avoid duplicating the working project. Confirm available space, record ownership, keep evidence separate and verify cleanup of disposable scratch. Follow [test storage](../../Core/TestFiles.md) for retained builds. Stop unattended interaction on human return. Never infer Away from inactivity.

A required clean-workstation check remains a separate release gate. Record it as pending until authorised and completed. Never create a second development tree to claim that proof.

## Find the QA record

Start with [project QA](../../../Documentation/QA/README.md). Follow the acceptance criteria to the exact test command and latest review. Keep QA/Paths.json, Tests/ and Saved/AgentQA/ in their existing locations. Agent QA can run independently of the Kit.

On upgrade, first inventory any existing QA/Acceptance.md and QA/Lead-review.md, their revisions, links, owners and permissions. Preserve reviewer-only access. Use a versioned move in the owning project after checking destination access. Preserve history, update incoming and outgoing links, check the new route and leave one authoritative copy. Never copy private material into a broader search or source control scope. If access differs, keep the restricted original where it is and record only a permitted summary or pointer. Keep ADRs in the decision index. The installer seeds missing guidance and reports legacy locations. It never moves authored records automatically.

## Build from a clean workstation

Keep required project and third-party plugins under the project's `Plugins/` directory. Include descriptors, source, content, config, third-party libraries and required prebuilt files in the submitted project, subject to distribution rights. Record essential files such as plugin descriptors in `Agent Kit/RequiredFiles.json`. Verify which enabled plugins come with the specified engine version. Flag any additional dependency that resolves only through a personal engine installation, absolute path or local junction.

Follow [workstation verification](../../Core/Review.md#reproduce-the-project-on-another-workstation). Use a clean workspace with the declared engine, SDK and toolchain. Build the editor target from the delivered files, open the project and exercise the affected plugin. Package and launch the required target for deployment. Record which steps ran. The descriptor check covers explicit additional plugin folders. The clean build tests whether the full dependency set is present.

## Unattended replay

Apply [desktop access](../../Core/Testing.md#desktop-access). Prefer deterministic replay whenever it covers the test. Start offscreen in both modes, including for a single case. Use a virtual input user or equivalent that exercises the real application controls without driving the desktop. Direct state changes can prepare a scene but do not prove the visitor route.

1. Identify the exact build, world, target resolution and runner. For projects with JourneyReplay, use the project's verified file runner or supported runtime binding. Do not assume either exists. Otherwise use the smallest supported automation that observes the same behaviour.
2. Run one offscreen smoke check with rendering enabled. Where supported pass `-RenderOffscreen`. Confirm the actual viewport and image, ready state and intended handler. Verify the desktop keeps focus and pointer control. A hidden console or a windowed game does not establish this.
3. Use a bounded command to wait, replay, verify and exit. Check the build ID, intended cases, visible result, timeout, cancellation and zero residual contacts. Zero executed cases or a missing trace cannot pass. Retain first failures and return a compact result without repeated model polling.
4. If offscreen execution is unsupported or takes focus, stop the affected test. In Present mode defer foreground work and continue independent tests. Away permits foreground checks for that run only when the runner can yield on human input. No automatic visible retry. Browser or editor interaction follows the same desktop boundary.

Check foreground behaviour, focus loss, window activation and restoration separately. Record simulated touches as simulated. A human must verify the physical touchscreen, reach and real contact behaviour. Leave those results pending until observed.

For packaged Win64 tests, use [the test launcher](Publish.md#unattended-tests).

## During development

- **Feature.** Pick one outcome from the agreed brief. Write the smallest focused test that fails for the missing behaviour. Implement it, rerun the same test and repeat after any refactor.
- **Bug.** Reproduce it on the original revision. Record the build, map, starting state, input order and expected and observed results. Preserve that case as a regression test. Include timing, device or seed when relevant.
- **Refactor.** Run the affected checks first. Add a passing test to capture existing behaviour where coverage is missing. Compare each step with this baseline. Keep unrelated failures visible.

For example, suppose Back should restore the previous camera view. Start away from the default view, open a detail and go back. Compare the resulting camera transform with the one recorded before opening the detail, using the agreed tolerance. Confirm the test detects a reset to the default view. Seeing a Back event in a log proves only that an event fired.

Use a focused feature suite and affected neighbours on each change. Prefer a fast logic test where it covers the contract. Exercise the actual level, input or packaged runtime when the behaviour depends on it. Expand coverage for a shared dependency or a new failure. Avoid running every suite or recooking after every edit. Respect stricter project checks.

Record the exact filter, target, revision, expected case names and observed results. Verify the intended cases ran and reached their assertions. Zero matches, a timeout or a missing report cannot count as a pass. Keep the first failure and the unchanged rerun. Summarise them in the task and link the detailed reports.

## Milestones and packages for QA

Developers run the full automation suite for the [agreed stage](Suites.md) and validate the exact package at agreed milestones and QA releases. First playable covers every distinct requested behaviour, applicable visuals and the reviewer controls. Defer exhaustive content variants, Shipping and resilience work to their stages. Preserve explicit project requirements. For every candidate, identify the package, configuration, hash and matching source revision or snapshot. Preserve the previous candidate.

Cold-launch the staged or extracted candidate at the target resolution. Exercise the golden path, affected focused paths, reset and recovery. Inspect each visible outcome against the [brief](Paths.md#visual-direction), including transitions and settled states. Local captures can help. Keep editor, packaged and device results separate. Give independent QA the [replay steps](Paths.md#handoff) and known limits, including skipped or blocked checks.

Keep the agreed tests intact. Never weaken a check for a pass. Preserve the failure and obtain explicit user approval before changing a test, reference image, fixture, tolerance or expected result.

Follow [visual verification and presentation](../../Core/Testing.md#visual-verification-and-presentation). Give the user the runnable candidate and the exact sequence to inspect. Honour agreed QA deliverables. Only the user can accept artistic work and the complete experience.

## Check review controls

Name the controls for the installation and for review separately. Prove the first interaction early and on the packaged candidate before long tests or recording. For a Windows mouse review, start cold with a single click, use the first ready control after a transition, drag in the world, release, open a detail and return. Adapt the steps to the product. Check both the receiving handler and the visible result where observable.

Use the actual input route for each required control. Simulated touch cannot prove a mouse click. Offscreen pointer replay cannot prove foreground focus or physical touch. Respect the desktop permissions for this run. Report unavailable checks separately.

If a required route fails, report the first failed action and stop dependent runs. Preserve evidence. Continue only useful independent checks in scope. Never treat a different device passing as clearance for the failed route.

## Review developer evidence

Derive expected outcomes from the brief before reading results. Use the [handoff](Paths.md#handoff) to check coverage before scheduling tests. Match the package hash, source revision, relevant settings and inputs. Check what each assertion, log or frame actually proves. A successful tap alone cannot verify the resulting screen.

Credit matching evidence to the developer. Independent QA reruns the handed-over paths for the selected stage. Inspect the expected results against the brief first and keep separate observations. Reuse other matching evidence unless another run answers a specific question. For gaps, conflicts, changed conditions or material risks, run the smallest case that resolves the question. Preserve failures and report gaps you cannot test. Respect explicit independent checks and stricter release gates.

For a full Build Review, independently exercise the golden path, recovery and the other selected paths on the supplied candidate. Use that run for requested footage where possible. Keep developer evidence, QA observations and human acceptance distinct.
