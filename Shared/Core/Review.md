# Final review

## Before inviting someone to try the result

Test the action they are about to take, including the return or retry when relevant. Shared code needs a combined check of the affected build. An isolated preview can stand on its own evidence. State which revision ran, what passed, what failed and what still needs human judgement. A successful exit or a completion message alone can hide a failed assertion. Flag any change to the acceptance rule.

For [an additional reviewer](Delegation.md#spend-review-time-where-it-helps), explain what remains uncertain. Distinguish the author’s checks from independent checks and human approval.

### When a test measures the wrong thing

If the agreed behaviour is clear and the task authorises a test correction, the owner can fix the check and report both results. Preserve the original failure. Cite the intended behaviour, explain why the old check mismeasured it and rerun the same case. Where practical, show that a genuinely wrong result still fails. State whether the implementation changed too.

If the proposed check would change the requirement, or the intended behaviour remains unclear, ask the decision owner first. A passing rerun alone does not establish that a change to the test was justified.

## Before publication

Account for [test outputs](TestFiles.md), including failed runs. Keep temporary copies out of the change. Preserve the evidence needed to reproduce the result.

Before publishing, verify the current request covers the exact operation. Respect pins and the [active refresh policy](../Start%20Here.md). After refreshing, reread instructions, the project rules and affected decisions even if changed files do not overlap.

1. Inspect the final files, diff, additions, dependencies, locally edited work and unsaved assets. Preserve other owners. Exclude generated output, private settings and unrelated work.
2. Check the latest approval against the actual change. A final message approving two attempts while requesting submission changes the earlier draft of three. A request to submit alone leaves proposals unresolved.
3. Where decision tracking applies, verify directory → topic → scoped entry → detail and return link. Verify open questions in both indexes. Include affected corrections, tests and checkpoint changes with the work. Leave accurate records alone.
4. Check the configured naming rules, review whitespace by purpose, and run relevant project tests. Separate automated checks from human acceptance. Include one shared note if the handover rule applies.
5. Run `python "Agent Kit/Shared/kit.py" check`. Use `--submit` with the exact file list and proposed description as documented in the [manual](../README.md). Confirm all manual checks as well. Repeat affected checks when scope changes.
6. Publish only with authority. Verify the actual submitted revision and pending work. If rejected as stale, refresh safely under local policy and repeat the affected checks.

A local check reports what it inspected. It cannot enforce behaviour on a manual submit or grant approval.
