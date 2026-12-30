# Project Review

Review the project as it exists. Agree whether the decision concerns maintainability, onboarding, readiness to adopt a framework, an engine upgrade or an individual feature. A structural assessment does not authorise a refactor.

## Recover the baseline

Record the root, branch or stream, pending changes, revision, engine, platform, targets, plugin pins, ownership, application list and evidence sources. If history is missing, label observed behaviour, inference and unresolved intent separately. Keep a record of what could actually be built and opened. Do not install or upgrade the Kit as an incidental step.

## Trace a real feature across the project

| Area | Evidence to inspect |
| --- | --- |
| Layout and ownership | Compare the structural tree with the navigation paths. Trace a visitor action from input through the UI, its C++ owner, content and visible result. Identify duplicate owners, dead paths, global state and hidden dependencies. Inspect actual assets and placed actors in their owning context where authorised. |
| Domain ownership | Follow the installed framework guide where available. Verify a host caller through the actual scene owner, manager, member, activation, late join and teardown. Inspect narrow cross-domain interfaces, local behaviour and any bypass. Check the [developer's own reason](../../../Modules/Unreal/Architecture.md#developer-justification) for a departure. Flag a second independent matching use for team review. |
| Capabilities Index | Compare local descriptors and source with the [index](../../../Modules/Unreal/Capabilities.md), version changes and current target. Check both additions and removals. Identify what was verified separately in the editor and runtime. Skip missing optional integrations. |
| Integration | Verify game and editor targets, public and private interfaces, optional modules, startup map, cook paths and supported Blueprint dispatch. Check authored transforms, registration, serialized assets, redirects and exposed controls before proposing moves. |
| Input and lifecycle | Inspect focus, input capture, release and cancellation, retained visit state after view recreation, resource ownership, readiness signals, async work, loading failure and session reset. Check stale completions after a change of world or owner. |
| Standards | Resolve Kit rules and the exact workstream where available. Follow the decisions and exceptions in scope. Use scoped lint on owned source when enabled. Classify review prompts and skips. A successful source check cannot establish runtime correctness. |
| Operations | Separate editor configuration, MCP connection and restart evidence. Check build reproducibility, secrets exclusions, test storage, version pinning, device assumptions and rollback. Inspect profiling evidence before recommending optimisation. |

For an upgrade, list incompatible APIs and asset risks separately from architecture changes. Identify what needs a version-specific build, a clean load, a Blueprint recompile, a packaged test or hardware. Respect current authority and preserve pending edits. For an outdated project, prefer a small demonstrable change over a wholesale rewrite.

## Return the map and next decision

Give a short ownership map with source paths and representative callers. Group findings into defects, departures needing a decision, maintenance opportunities and unverified risks. For each significant finding state its impact, evidence, likely affected users, smallest reversible remediation and verification. Explain what to preserve. Hand approved implementation to Unreal Dev through Refactor Project. A Project Review must not be reported as a passing Build Review.
