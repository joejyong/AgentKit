# Build Review

Choose the expected outcome from the delivery class. A prototype should answer its design question. A full internal candidate covers the approved inventory. A revision must resolve the original failure without losing accepted behaviour. A migration must preserve the agreed baseline and demonstrate its rollback plan.

## Before running

Apply [Unreal testing](../../../Modules/Unreal/Testing.md). For a focused retest, repeat the original case and affected paths. At a milestone or QA release, verify the full automation report against the exact revision and validate the supplied package. Record missing evidence and keep the user's acceptance separate.

Identify the exact build, hash, platform, flags, extracted root, device, source snapshot, effective rules and applicable rubric. Record the comparison target and any intentional differences. Separate builder results, fresh reviewer tests and human approval. Keep the original package untouched and use a separate profile. Use approved devices, input, data and test paths.

## Reuse a deterministic run

1. Read the [brief and paths](../../../Modules/Unreal/Paths.md). Confirm the expected results independently. For a JSON plan, `kit.py paths <plan>` checks structure offline. It cannot drive the build or judge the experience.
2. Find the existing runner through the [local project workflow](../../../Modules/Unreal/README.md#local-test-workflow). Verify its documented options and target. Check its detector against a known pass and failure, including missing or stale results. Prefer a single command that runs the selected path from a known start through reset. Record the exact command, working directory, build identity, case ID, input route, fixed data or seed, clean profile, timeouts and output location. If there is no compatible runner, follow the same checkpoints manually. State the limit.
3. Run a short smoke test before full coverage. Prove launch, first useful input, one visible response, reset and evidence capture. Wait for observable readiness with a fixed deadline. Keep the first failure and stop dependent cases when setup, identity or evidence is wrong. An exit code alone cannot establish the visible outcome.
4. For a full review, run the complete golden path on one client. Exercise focused paths independently from their own starting conditions, including changed behaviour and neighbouring regressions. Check each end and reset explicitly. Record blocked and unrun paths. A smoke pass covers only the actions exercised.
5. Keep a compact result per checkpoint with expected and observed state, status, elapsed time and an evidence link. Capture key frames and failures by default. Keep larger logs local and bring only relevant lines into the discussion. Record overall elapsed time and token use when available. Label missing measurements. Collect a trace only on demand for a defined question.

For the colour preview example, `visit/choose` needs the amber sample and enabled Apply button in the same run. A log saying the input was sent leaves that checkpoint unverified. If the sample changes and Apply stays disabled, keep the frame and report the failed checkpoint. Reuse that ID for the retest.

## Prove the visit

- Launch the extraction without special flags or development dependencies. Check cold startup, progress, unavailable base content, first usable frame and first accepted contact. Separate offline operation from use on a connected machine with no observed traffic.
- Reconcile expected and observed destinations with an independent inventory. Test both direct and sequential entry, endpoints, wrap, Back, Home, idle and a second visitor. Confirm the displayed content, order, selected item, text, focus, audio and active indicator. A screenshot cannot be its own expected result.
- Inspect the package at the target resolution. Check the [visual direction](../../../Modules/Unreal/Paths.md#visual-direction) at entry, in the main view and in detail where relevant. Review adjacent and disabled states, different aspect ratios, text extremes, masks, overdraw, shadows and contrast. Distinguish design gaps from defects. Reserve subjective acceptance for the user.
- Capture each important transition before, midway, at arrival and after settling. Measure when related layers arrive and when input actually works again. Check repeated taps on both sides of the boundary, the exact tie, a cancelled swipe, a held first contact during motion, a second finger, focus loss and the subsequent valid press. Label physical, simulated and mouse checks separately.
- Test direct media replacement both ways, via a still, after looping and after a normal collection cycle. Measure from initial request including retries. Verify poster, first processed sample, ongoing progress, release of outgoing resources and no stale callbacks. Include the [isolated fault cases](team.md).
- For requested profiling, compare cold, warm, interactive and repeated operations in Unreal Insights on a matching trace-capable target. Distinguish game thread, render wait, source footage and capture cadence. Test the actual packaged target separately. Report configuration, sampling method, median, tail and worst frame, memory limitations and untested hardware.
- Inspect the archive, extraction and packed listing for missing assets, unrelated tools and private files. Report sensitive findings by category and path without printing secrets. Verify identity again after testing.

## Make feedback easy

Link the route evidence and preserve failed attempts. A new capture without input is a reread. A new input starts another attempt. Keep diagnostic captures even when the user will inspect the runnable build directly.

Deliver any media and comparison coverage specified by the user or review agreement. The [developer default](../../../Core/Testing.md#visual-verification-and-presentation) leaves those obligations intact. For a required side-by-side film, record clients separately, label the reference and candidate, align measured inputs, preserve response timing and label skipped waits, joins and repeats. For a requested timed walkthrough, compare the prototype with the agreed wireframe.

Give the developer a concise result, links to the exact evidence, proposed revisions in priority order and what remains open. For a missing binary or unusable reference, explain the limitations and return any independent checks still possible.
