# Resume and hand off work

Use the agreed task record or a [small note](Templates/Task.md). Follow existing review points. Specs and numbered stages are optional unless explicitly adopted. A direct request covers the routine steps in scope. Planning and inspection alone grant no production changes.

Keep one accountable owner. Split work where separate evidence or parallel progress justifies it. The owner verifies the combined result. For [delegated decisions](Delegation.md), report significant choices together with their effects and what the requester should check.

## Before writing a change

Use the [testing standard](Testing.md) for new behaviour, fixes and refactors. Confirm the expected outcome before implementation. Use a focused check while iterating. Reuse evidence only for the same revision, configuration and scope. Repeat a check when something it depends on changes.

## Test output

Before creating a test build, copy or temporary workspace, follow [test builds and temporary files](TestFiles.md). At completion or interruption, account for this run’s files. Ask once about cleanup and any baseline to keep. Preserve a pending choice when handing over.

## Repeated checks

Look for an existing command or test first. If the project permits small tools, compare the effort to build, test and explain a local check with the repeat work still left in this task. Build it within scope when it will repay that effort here. Otherwise use the current method and propose larger or cross-project work separately. Include one real example, the missing capability and who would maintain it.

Keep the test expectation visible. Try a known success and a known failure. If evidence can be missing, stale or from a different run, check that none of those cases reports success. See [when a test measures the wrong thing](Review.md#when-a-test-measures-the-wrong-thing).

## Record the outcome

| What changed | Where to record it |
| --- | --- |
| Goal, permissions or acceptance criteria | Task or spec. Keep the original baseline and date any scope changes. |
| Last verified result | Replace State. Give the input revision, saved result, uncertainty, next action and owner. |
| Durable choice | Link to the [scoped ADR](Decisions.md). Link back to supporting detail. |
| Question for later | Link the owning heading from its topic and open list. |
| A check ran | Record the initial failure or passing baseline and unchanged rerun with the revision and expected outcome. Link logs and record any user-approved test change. |
| Material handoff | Replace one [current row](../../Documentation/AgentHandover.md). Preserve history with its owner before retiring a row. |

On restart, verify project identity, revision, saved outputs and outstanding changes before repeating a write. An export alone cannot prove an import. Preserve unresolved approvals, previous failed checks and the next safe step. Distinguish current results from older observations.

At completion lead with the actual result, remaining risk and next action. Distinguish pending and submitted changes and identify unrelated shared files. Keep a teammate walkthrough separate from the task checkpoint. A routine answer needs no progress file.
