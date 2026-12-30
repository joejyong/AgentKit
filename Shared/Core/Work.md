# Resume and hand off work

Use the agreed task record or a [small note](Templates/Task.md). Follow existing review points. Specs and numbered stages are optional unless explicitly adopted. A direct request covers the routine steps in scope. Planning and inspection alone grant no production changes.

Respect the [requested team size](Delegation.md#team-size-and-ownership). Report significant choices, their effects and what the requester should check.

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
| Phase boundary, material pause or completion | Replace one [current row](../../Documentation/AgentHandover.md) with the latest verified result, next step and a link to the task's State. |

## Phase boundaries

When moving between briefing, implementation, review and revision, refresh [State in the existing task](Templates/Task.md#state). Use short links to the current sources. Keep failures and dated results in the task and lasting choices in the indexed ADRs. Skip transcripts and duplicate status files.

Continue in the same conversation or [resume from the checkpoint](Context.md). Before writing, verify the project, revision, saved outputs, outstanding changes and authority against State. If the revision conflicts or authority is missing, flag it and pause only the affected work. Ask the owner about material gaps.

At completion follow the [delivery guidance](Testing.md#visual-verification-and-presentation). Distinguish pending and submitted changes and identify unrelated shared files. A routine answer needs no progress file.
