# Build Review

Choose the expected outcome from the delivery class. A prototype should answer its design question. A full internal candidate covers the approved inventory. A revision must resolve the original failure without losing accepted behaviour. A migration must preserve the agreed baseline and demonstrate its rollback plan.

## Before running

Apply [Unreal testing](../../../Modules/Unreal/Testing.md). Identify the exact build, hash, extracted root, source, platform, flags, device, applicable rules and rubric. Record the comparison target and intentional differences. Preserve the original and use a separate profile with approved inputs.

Derive checkpoints from the [brief and paths](../../../Modules/Unreal/Paths.md), then [review developer evidence](../../../Modules/Unreal/Testing.md#review-developer-evidence). At milestones and QA releases, verify the full automation report against the exact revision and validate the supplied package. Check every agreed outcome. Rerun the developer’s [selected suite](../../../Modules/Unreal/Suites.md) independently. Reuse matching evidence for checks outside that selection. Do not invent replacement paths before inspecting the handoff.

Before queuing replays, identify which outcomes already have reliable evidence, which need a new observation and which are blocked. Group cases with the same reason. A stale report, wrong build or missing assertion leaves the affected outcome unverified. For a requested defect retest, reproduce the original case and exercise affected neighbours.

For a full review, [check review controls](../../../Modules/Unreal/Testing.md#check-review-controls) at the start of the independent visit. Use its opening steps as the smoke check. If that route is blocked, lead with the blocker and leave affected visual judgements open.

## Reuse a deterministic run

1. For an optional structural JSON plan, `kit.py paths <plan>` checks structure offline. It cannot drive the build or judge the experience.
2. Find the existing runner in the project or the [Capabilities Index](../../../Modules/Unreal/Capabilities.md). Verify its documented options and target. Check its detector against a known pass and failure, including missing or stale results. Prefer a single command that runs the selected path from a known start through reset. Record the exact command, working directory, build identity, case ID, input route, fixed data or seed, clean profile, timeouts and output location. If there is no compatible runner, follow the same checkpoints manually. State the limit.
3. Start with a short smoke check for readiness, first input, visible response and capture. Use a fixed deadline. Stop dependent cases on a setup, identity or evidence failure. A smoke pass covers only what it exercised.
4. In a full review, run the golden path on one client through reset and fresh entry. Include the smoke steps where possible. Start extra cases from the relevant state. For example, observe idle recovery once and check matching logs for other screens. Repeat a long wait only for a distinct risk, missing proof or required independent check. Keep the agreed timing.
5. Report expected and observed outcomes, status, elapsed time and links. Label developer evidence reviewed, QA observations and unverified outcomes separately. Keep key frames and failures. Link large logs, report overall time and available usage, and request a trace only for a defined question.

For the colour preview example, `visit/choose` needs the amber sample and enabled Apply button in the same run. A log saying the input was sent leaves that checkpoint unverified. If the sample changes and Apply stays disabled, keep the frame and report the failed checkpoint. Reuse that ID for the retest.

## Prove the visit

- Check ordinary launch from the extraction without special flags or development dependencies. Verify cold startup, progress, unavailable base content, first usable frame and first accepted contact. Separate offline operation from use on a connected machine with no observed traffic.
- Reconcile direct and sequential entry, destinations, endpoints, wrap, Back, Home, idle and a second visitor with the independent inventory. Confirm content, order, selection, text, focus, audio and active indicator. A screenshot cannot be its own expected result.
- Inspect the package at the target resolution. Check the [visual direction](../../../Modules/Unreal/Paths.md#visual-direction) at entry, in the main view and in detail where relevant. Review adjacent and disabled states, different aspect ratios, text extremes, masks, overdraw, shadows and contrast. Distinguish design gaps from defects. Reserve subjective acceptance for the user.
- Inspect important transitions before, midway, at arrival and after settling. Check layer timing, readiness for input, repeated taps around and at the boundary, cancelled swipes, held contacts, a second finger, focus loss and the next valid press. Label physical, simulated and mouse checks separately.
- Check evidence for media replacement both ways, via a still, after looping and after collection. Measure from initial request including retries. Verify poster, first processed sample, ongoing progress, release of outgoing resources and no stale callbacks. Use [isolated fault cases](team.md) for authorised recovery questions.
- For requested profiling, compare cold, warm, interactive and repeated operations in Unreal Insights on a matching trace-capable target. Distinguish game thread, render wait, source footage and capture cadence. Test the actual packaged target separately. Report configuration, sampling method, median, tail and worst frame, memory limitations and untested hardware.
- Inspect the archive, extraction and packed listing for missing assets, unrelated tools and private files. Report sensitive findings by category and path without printing secrets. Verify identity again after testing.

## Make feedback easy

Link the route evidence and preserve failed attempts. A new capture without input is a reread. A new input starts another attempt. Keep diagnostic captures even when the user will inspect the runnable build directly.

Deliver video or comparison media when requested or required by the review agreement. Follow the [presentation rule](../../../Core/Testing.md#visual-verification-and-presentation). Reuse suitable footage with attribution where allowed. Capture missing views during the golden path or a short targeted run. A video request does not require another test suite.

For a side-by-side film, record clients separately, label reference and candidate, align measured inputs, preserve response timing and label skipped waits, joins, repeats and missing coverage. For a requested timed walkthrough, compare the prototype with the agreed wireframe.

Give the developer a concise result, links to the exact evidence, proposed revisions in priority order and what remains open. For a missing binary or unusable reference, explain the limitations and return any independent checks still possible.
