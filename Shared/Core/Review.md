# Final review

## Before inviting someone to try the result

Test the action they are about to take, including the return or retry when relevant. Shared code needs a combined check of the affected build. An isolated preview can stand on its own evidence. State which revision ran, what passed, what failed and what still needs human judgement. A successful exit or a completion message alone can hide a failed assertion. Flag any change to the acceptance rule.

Follow [visual verification and presentation](Testing.md#visual-verification-and-presentation). Check that the user can reach the changed state and that agreed comparison coverage is complete. For [an additional reviewer](Delegation.md#spend-review-time-where-it-helps), explain what remains uncertain. Distinguish the author’s checks from independent checks and human approval.

### When a test measures the wrong thing

Preserve the original failure. The agent can diagnose the test and propose a correction. Show the user the requirement, original result, proposed change and coverage at risk. [Get user approval before changing the test](Testing.md#protect-the-test). This applies even when the correction looks obvious. Continue independent work while waiting.

Review the test diff separately from the implementation. Verify the recorded approval covers the actual correction. Rerun the corrected test on a known bad case and a known good case where possible. Report both outcomes. No agent can approve its own change to an expectation.

## Confirm ownership before submission

For a confirmed project, [prepare and verify the candidate](Ownership.md#submission) before every authorised commit or submit. Recommend consolidating missing decisions and evidence in their owning project. Show proposed changes and obtain authority for transfers. Preserve unrelated work and read-only imports.

## Reproduce the project on another workstation

Every project must carry its own build inputs, source, assets, configuration, project plugins, dependency manifests and required evidence. Use project-relative paths. Include these files in source control whenever present. Without source control, include them in the delivered directory. Document the supported base toolchain and versions, credentials provisioning and any service prerequisites. Keep secrets, local settings and generated caches out of the delivery.

When adding a dependency, check its location and what makes it available on a clean machine. Record critical input paths in `Agent Kit/RequiredFiles.json` as a JSON array such as `["Plugins/Example/descriptor.json", "Build/dependencies.lock"]`. Use project-relative file paths with forward slashes. Include the list itself in the delivery. The validator checks listed files and links in the inspected notes. Review build scripts and actual dependency resolution for unlisted inputs.

Before submitting, verify that required changes travel together. Run `python "Agent Kit/Shared/kit.py" check --staged` for the proposed Git tree or `check --change N` for a numbered Perforce change. For any provider, validate a separate clean tree with `check --copy "path/to/project"`. Use the intended revision plus the proposed change. Review missing files before including them. Replace local-only evidence links with a portable summary where appropriate.

At first delivery and after dependency or setup changes, build and launch from a clean checkout or delivered copy using only the documented prerequisites. Verify the intended deployment and record the revision, environment, result and gaps. A successful file check alone leaves compilation and launch unverified.

## Before publication

Account for [test outputs](TestFiles.md), including failed runs. Keep temporary copies out of the change. Preserve the evidence needed to reproduce the result.

Before publishing, verify the current request covers the exact operation. Respect pins and the [active refresh policy](../Start%20Here.md). After refreshing, reread instructions, the project rules and affected decisions even if changed files do not overlap.

1. Inspect the final files, diff, additions, dependencies, locally edited work and unsaved assets. Preserve other owners. Exclude generated output, private settings and unrelated work.
2. Check the latest approval against the actual change. A final message approving two attempts while requesting submission changes the earlier draft of three. A request to submit alone leaves proposals unresolved.
3. Where decision tracking applies, verify directory → topic → scoped entry → detail and return link. Verify open questions in both indexes. Include affected corrections, tests and checkpoint changes with the work. Leave accurate records alone.
4. Inspect [test evidence](Testing.md#record-enough-to-review), including skipped cases and changed expectations. Use focused checks during iteration. At milestones and releases for QA, run full automation and validate the exact package. Report gaps and user acceptance separately. Keep any required naming, formatting and handover checks.
5. Run `python "Agent Kit/Shared/kit.py" check`. Use `--submit` with the exact file list and proposed description as documented in the [manual](../README.md). Confirm all manual checks as well. Repeat affected checks when scope changes.
6. Publish only with authority. Verify the actual submitted revision and pending work. If rejected as stale, refresh safely under local policy and repeat the affected checks.

A local check reports what it inspected. It cannot enforce behaviour on a manual submit or grant approval.
