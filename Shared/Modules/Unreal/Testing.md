# Testing Unreal changes

Apply [Red-Green-Refactor](../../Core/Testing.md) to deterministic behaviour. Use the project's existing runner, Automation filters and [paths](Paths.md). Choose a check that can observe the promised result.

## During development

- **Feature.** Pick one outcome from the agreed brief. Write the smallest focused test that fails for the missing behaviour. Implement it, rerun the same test and repeat after any refactor.
- **Bug.** Reproduce it on the original revision. Record the build, map, starting state, input order and expected and observed results. Preserve that case as a regression test. Include timing, device or seed when relevant.
- **Refactor.** Run the affected checks first. Add a passing test to capture existing behaviour where coverage is missing. Compare each step with this baseline. Keep unrelated failures visible.

For example, suppose Back should restore the previous camera view. Start away from the default view, open a detail and go back. Compare the resulting camera transform with the one recorded before opening the detail, using the agreed tolerance. Confirm the test detects a reset to the default view. Seeing a Back event in a log proves only that an event fired.

Use a focused feature suite and affected neighbours on each change. Prefer a fast logic test where it covers the contract. Exercise the actual level, input or packaged runtime when the behaviour depends on it. Expand coverage for a shared dependency or a new failure. Avoid running every suite or recooking after every edit. Respect stricter project checks.

Record the exact filter, target, revision, expected case names and observed results. Verify the intended cases ran and reached their assertions. Zero matches, a timeout or a missing report cannot count as a pass. Keep the first failure and the unchanged rerun. Summarise them in the task and link the detailed reports.

## Milestones and packages for QA

At an agreed milestone or when preparing a release package for QA, run the full automation suite and validate the exact package. Record the build identity, configuration and hash. Cold-launch the staged or extracted candidate. Exercise the golden path, affected focused paths and recovery on that candidate. Check the visible outcome at each step. Keep editor, packaged and device results separate. Record skipped or blocked checks.

An independent reviewer checks the original failure, the test changes and evidence on the supplied build. Reuse matching reports where appropriate. Keep the agreed tests intact. Never weaken a check for a pass. Preserve the failure and obtain explicit user approval before changing a test, reference image, fixture, tolerance or expected result.

For lighting, composition and other creative decisions, show comparable captures. Report technical results separately. Only the user can accept artistic work and the complete experience.
