# Test-driven development

Use Red-Green-Refactor for new or changed deterministic behaviour. Reproduce bugs before fixing them. Agents own these checks and the baseline for a refactor within the authorised task. The user decides changes to test expectations, visual quality and acceptance of the complete experience.

## Before editing production code

Identify one observable outcome and its source in the brief, decision, contract or reported defect. Specify the starting state, trigger and expected result independently of the implementation. Reuse an existing test if it proves that outcome. Choose the smallest reliable check at the real boundary affected.

| Work | First evidence | Completion evidence |
| --- | --- | --- |
| New or changed behaviour | Write a focused failing test first. | The same test passes and affected neighbours still work. |
| Bug fix | Reproduce the failure on the original revision. Record the steps, environment, expected result and actual result. Capture the sequence in a regression test. | The unchanged reproduction passes on the fix. Keep the test. |
| Behaviour-preserving refactor | Run relevant tests before editing. Add passing characterisation tests for uncovered behaviour. | Rerun the same checks after the change. Explain any pre-existing failures separately. |

## Red-Green-Refactor

1. **Red.** Run the focused automated test against the original behaviour before implementing the change. Confirm the intended assertion failed for the expected reason. Check that the case ran. An unrelated build failure, broken fixture or zero selected tests does not establish red. If it already passes, investigate the premise or coverage before changing production code. An existing test that already exposes the defect can serve as red.
2. **Green.** Make the smallest change that meets the requirement. Run the same test with the same inputs and expectations. Check the original failure path and a relevant success or boundary case.
3. **Refactor.** Improve the implementation where useful. Rerun the focused checks after edits. Keep the evidence from the first failure.

For example, if the requirement is a readable package manifest, run the packager and parse the file it wrote. A check that compares two ZIPs can pass even when the separate manifest is unreadable.

If the bug is intermittent, capture the event order, seed or timing needed to expose it. If you cannot reproduce it, report that and the next diagnostic step. Do not claim a fix. If automation is impractical, use a repeatable observable check, preserve the before and after evidence and disclose the limitation. Never describe a retrospective replay as test-first work.

## Protect the test

Never weaken a test to obtain a pass. Keep the original failure visible. Do not hide it by skipping the case, reducing inputs, changing a fixture to avoid the fault, widening tolerances, replacing expected output or retrying until it passes.

If a test appears wrong, stop that change. Show the user the original expectation, the opposing evidence, the proposed correction and what it could stop detecting. **Get explicit user approval before changing the test or its acceptance criteria.** A general instruction to fix the feature does not authorise that change. Reuse an explicit approval already given for this exact correction. Keep the original result, record the decision and rerun the corrected case against a known bad and a known good result where possible.

## Choose scope and get acceptance

Use focused checks during development. Follow real dependencies and expand when a failure or shared change warrants it. Run the full automation suite and validate the exact packaged candidate at agreed milestones and releases for QA. Honour stricter project gates. Never infer broad coverage from a count of passes.

For the complete experience, have an independent reviewer exercise the intended paths and recovery on the actual candidate. Record missing coverage. Only the user can approve the creative result and end-to-end experience. Leave approval pending until they do.

## Desktop access

Use deterministic replay wherever supported. Run unattended tests offscreen by default, including overnight. Prefer a bounded command that waits for readiness, replays inputs, checks actual outcomes, releases input and exits. Keep detailed traces local. Check the recorded outcome before reporting a pass.

| Mode | Desktop use during testing |
| --- | --- |
| Present (default) | Assume someone is working, including over a remote session. Do not take focus, move the system pointer, acquire input or use the clipboard. Use offscreen or isolated checks. Leave a specific foreground check for the owner unless separately arranged. |
| Away | The user can explicitly say “Away for this run” once. For that assignment only, use a visible test when required and within the authorised scope. Keep offscreen checks first. Stop automated interaction and release control immediately on human input or the owner's return. Resume Present. |

Away lasts for one run. It ends on completion, interruption, user return or handoff to a new assignment. Never infer it from silence, time of day or a remote connection. Do not save it as a project default. One owner controls the desktop. Other workers stay offscreen. No mode changes permissions for files, accounts, devices, security settings, publication or cleanup.

If a check cannot run without taking the desktop, or cannot reliably yield to the user, defer that check, record what remains and continue independent work. Do not repeatedly prompt or leave an unattended run waiting for an answer. A required check stays outstanding. Never mark it passed by omission.

Test foreground behaviour, focus loss and restoration separately. A human must check the physical touchscreen on the actual device. Simulated input cannot certify it.

## Visual verification and presentation

Exercise the actual result. Inspect visible changes against the brief, including how the view settles after input. Test deterministic parts separately. Use local diagnostic captures where helpful. Keep enough failure evidence to reproduce the problem, including the revision, starting state, steps, expected and observed result and any useful frame or log. Report anything you could not inspect.

By default, return the working deliverable, how to run it, focused results, gaps and decisions needed. For a runnable result, give the user an exact scene, state or short sequence to inspect directly.

Create presentation media only when requested or required by the deliverable or review agreement. A short clip calls for that clip alone. Skip unsolicited walkthrough videos, screenshot packs, galleries, interactive review sites, decks and custom recording code or encoders.

Honour independent QA requirements, including any agreed comparison media and coverage. Requested websites, videos, research outputs, artwork and media used in the product stay in scope.

## Record enough to review

Use the [existing task](Templates/Task.md#evidence). Keep a short entry with the requirement, test or command, revision, observed red or passing baseline, unchanged rerun and result after any refactor. Link detailed logs on demand. Record any test change, who approved it and why. Keep technical results, independent QA and user acceptance separate.

A short example for the task record follows.

> The CLI must write readable JSON. On the previous revision the manifest test failed while parsing the generated file. After the writer fix, the same check parsed the file and verified both archive hashes. No test or acceptance criteria changed.
