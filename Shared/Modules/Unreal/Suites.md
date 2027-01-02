# QA suites and executable handover

Choose the scope from the assignment and the approved brief. Development is the default for a feature edit. Use first playable for an early review of the implemented experience. Do not treat the first Windows package as a production milestone. Preserve stronger checks agreed for this project.

| Suite | Developer and reviewer coverage |
| --- | --- |
| development | Run the focused path for the change and affected neighbours. Prefer a small deterministic logic test where it observes the promised result. Use the real input path for interactive work. |
| first-playable | Prove the reviewer controls on cold launch first. Run the complete golden visit, return and reset. Cover every distinct requested feature and meaningful branch at least once with its intended inputs. A missing feature is a gap. Sample repeated content only when the interaction and layout are equivalent. Record representative visuals for human review. |
| feature-complete | Include first playable, then all content branches, variants, known regressions, interruption and recovery paths. Add bounded generated exploration where supported. |
| production | Add real-time waits, prolonged use, actual hardware, connectivity and display transitions, restarts, Shipping exclusions and deployment checks in scope. Destructive work needs its own explicit authorisation and isolated target. |

A selected suite never grants permission to install tools, change a test expectation, interact with the desktop, disrupt a device or deploy. A regression affecting a later concern can justify a focused check now. A local software pass cannot approve a physical panel, visual quality or delivery.

## Define paths while building

1. List the installation inputs and the review inputs separately in the [brief](Paths.md#brief). For a touchscreen with a Windows mouse review, test touch and relevant multi-contact gestures as visitor actions. Use the mouse for the review route. Skip keyboard or wheel assertions unless the brief exposes those controls. A touch pass cannot clear a mouse failure.
2. Map each requested feature to its input methods and at least one first-playable path. Include each distinct interaction, endpoint and return. For example, a short caption, a scrollable reader and an embedded film need different representatives. Ten captions sharing the same behaviour can use one representative at this stage.
3. As the feature lands, create a stable path ID, reproducible start, real inputs, handler and visible outcome checks, reset, deadline and evidence points. Keep these definitions in the project. Update them with deliberate behaviour changes under the [test policy](../../Core/Testing.md). The developer runs them before handoff.
4. Use a controllable **application** clock for idle boundaries during iteration. Check just before and at expiry, interaction postponement and reset. Keep safety timeouts on elapsed time. Use real time for visual evidence, media and final timing checks. Do not wait out every idle interval on an early review.
5. Define visual questions from the approved frames and creative brief. Check first visible, moving and settled views of UI, world, models, lighting, framing, materials and media where applicable. Include legibility, occlusion, loading and transitions. Identify provisional look development explicitly. Supply a playable recording or labelled frames with the checkpoint times. Automated state checks do not establish visual approval.

## Choose the runner

For a review launch, add `--resolution 1920x1080` to the same `qa` preview and apply commands. The default is 1280×720. Omit this option with an existing PID. The Kit requests the viewport and leaves capture settings to the pinned provider. Inspect `kitReview` in the JSON result for the request, observed viewport, reported recording sizes and any mismatch. A missing observation stays unknown. Check the linked report and decoded film before accepting visual evidence. A functional pass alone cannot establish the recording size.

Agent QA is optional. Check the selected project and target with the [Capabilities Index](Capabilities.md) and check live discovery separately. No plugin is fetched or installed by a QA run. If it is absent, disabled, incompatible or unbound, use the existing project runner. Where none exists, hand over exact manual steps with the same expected results and untested gaps. Do not fake a pass or broaden the scope to compensate.

For a trusted installation of Agent QA 1.1.0, use its own AgentContext guides and the project-owned QA/Paths.json. This is an executable binding to registered native profiles. The optional [structural path plan](Paths.md) remains a separate offline check. Use the provider's reviewed AgentContext/Install.json explicitly with setup for a new host. Review the source and helper pins before applying. The plugin is maintained separately from the Kit.

Run from the installed project root. Preview first. The default target is the local Win64 Development slot under Publish/Windows. The [launcher](Publish.md) verifies the build and listeners. The adapter requires Python 3.11+, and local FFmpeg and ffprobe for recording. Use --mode PIE for an editor fixture that supports automatic startup, or --pid for an existing opted-in offscreen session. Only --apply executes the reviewed adapter. Replace the sample ID and handover with actual project values.

~~~powershell
python -B "Agent Kit/Shared/kit.py" qa development --focus reader --mode PIE
python -B "Agent Kit/Shared/kit.py" qa development --focus reader --mode PIE --apply
python -B "Agent Kit/Shared/kit.py" qa first-playable --role developer --apply
python -B "Agent Kit/Shared/kit.py" qa first-playable --role qa --handover "$report" --apply
~~~

Submit a batch once. Inspect the compact result first. Open individual traces for failures or coverage questions. A failed control gate stops dependent paths. Report skipped paths and incomplete recordings separately. A named production suite runs only registered checks. Use a tooling-enabled Development build for the visits and separately verify the exclusion of the tooling in Shipping.

## Independent review

Hand over the exact build, path definitions and command, report, traces, visual checkpoints, recordings and limitations. QA first derives expectations from the brief, checks the requested features and input matrix against the developer's paths and challenges weak assertions. Rerun **all paths selected for the agreed stage** on the same candidate with a fresh run ID and separate evidence. Reuse path definitions, not the developer's verdict. Add missing tests or investigate a discrepancy without silently rewriting the supplied acceptance criteria. For more detail see [review evidence](Testing.md#review-developer-evidence).

Record stage, role, tool requests, time and available token counters separately for authoring and execution. When comparing workflows, hold the candidate, expected outcomes and coverage constant. Report unavailable telemetry and attribute reused evidence.
