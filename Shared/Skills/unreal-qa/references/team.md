# Organise a comprehensive review

Choose the disciplines that can produce distinct evidence. A solo reviewer can cover several disciplines directly. For [authorised delegation](../../../Core/Delegation.md#team-size-and-ownership), assign independent questions and separate output folders. The lead owns baseline identity, live operation and the combined report.

| Specialist | Build Review | Project Review |
| --- | --- | --- |
| Functional QA | Exercise the route inventory, copy, media, returns and clean re-entry. Prove expected and actual destinations independently. | Map requirements to executable cases. Identify missing fixtures, unowned features and untestable dependencies. |
| UI | Inspect native screens, text, hierarchy, clipping, contrast, states, focus and transition layers against the approved design. | Inspect widget responsibilities, reusable components, layout scaling, styles, data binding and designer controls. |
| UX and input | Verify task completion, alternate reach, gestures, timing, cancellation, accessibility and recovery. Identify assumptions needing user research. | Trace actions to state owners and back. Flag hidden gesture dependencies, ambiguous navigation or duplicated state. |
| Destructive and recovery testing | On disposable copies, try missing, malformed, delayed and stalled resources, interrupted transitions, boundary input and recovery. | Inspect migration, rollback, stale callbacks and save compatibility. Exercise faults only in an authorised isolated environment. |
| Performance | Reproduce one scenario at a time. Compare cold and warm behaviour, media churn, memory and frame pacing. Collect traces only on demand. | Identify expensive paths and measurement gaps. Recheck actual costs before calling a suspected hotspot a regression. |
| Architecture and delivery | Check runtime ownership, package identity, loose and packed files, platform dependencies and excluded private material. | Check domain ownership, project structure, plugin and module boundaries, Blueprint contracts, Kit decisions and source checks. |

## Assignment to each reviewer

Provide the review target and hash or revision, assigned discipline, deciding question, agreed expectations, permitted inputs and actions, output location, time or resource constraints and required evidence. Do not tell the reviewer what result to find. Each returns passed, failed and unverified cases, reproducible findings, evidence paths, uncertainty and any change to the test environment.

Keep one owner per mutable environment. Coordinate the editor, global cursor, touch injection, capture tools and profiler. Verify window ownership immediately before each contact. Stop input if another window covers the target. Capture and profiling can disturb each other. Avoid multiple clients for performance conclusions. Keep reports separate until the lead reconciles them.

## Fault testing boundaries

1. Verify a known-good baseline and [storage budget](../../../Core/TestFiles.md). Create a private disposable copy. Check the exact paths and ensure no shared targets, linked originals, live saves, production endpoints or sensitive data are reachable through the test writes.
2. Change one variable in the copy, such as an omitted optional movie. Prefer reversible simulation or existing fault hooks. State what the simulation does and does not exercise. Never fill a shared disk, interrupt unrelated processes, change network or trust settings, or use real customer records.
3. Observe the failure, timeout, retry, cancellation, safe exit and next valid action. Stop if isolation is uncertain, resource limits are reached, or the test affects another user. Keep the evidence and verify baseline hashes again. Follow the project's cleanup policy.
4. If a case cannot be tested safely, state the missing fixture or authority. Never mark it passed from source inspection alone.
