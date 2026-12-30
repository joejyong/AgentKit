# Refactor Project

Identify the requested boundary. A feature-level change does not require a whole-project rewrite.

## Establish the baseline

Run the [focused feature checks](../../../Modules/Unreal/Testing.md) before editing. Capture current behaviour with a passing test if needed. Compare with the same checks after each step. Identify any pre-existing failure separately.

- Read current instructions, outstanding changes and constraints. Inventory the descriptor, actual targets, engine, plugin pins, assets, public interfaces, content dependencies, startup owners, save formats, input routes and packaging steps. Trace a caller, state change and teardown.
- When records are absent, separate verified current behaviour from evidence-backed inference and unresolved intent. Never invent the original developer's reasoning. Add a dated baseline to the agreed record when authorised. If Kit adoption is requested, preserve project-owned instructions and settings. Preview changes through the supported installer. Do not assume a source-control provider.
- Preserve a recoverable revision or approved private copy and identify everything needed to run it. Record the agreed experience, fragile edge cases, performance, save compatibility and a failure. If a target cannot run, show why and decide what evidence is sufficient for the affected step.

Use the [Capabilities Index](../../../Modules/Unreal/Capabilities.md) for the current revision. Check the matching provider guide and one real caller before planning a move. Skip an absent optional integration. Reuse the [path plan](../../../Modules/Unreal/Paths.md) for the baseline and each comparison. Record any authorised change to an expected result.

## Make each step reversible

| Change | What to prove |
| --- | --- |
| Engine or plugin upgrade | Resolve the version matrix first. Build the actual targets. Check reflected names, redirects, public dependencies, Blueprint compilation, placed actors, load, cook, restart and previous save data on a working copy. |
| Adopting a framework | Compare each existing responsibility with the installed API and caller. Use existing owners, explicit lifetimes and stable keys. Verify which changes are scene transitions, which remain local and what happens on travel. |
| Refactoring one feature | Keep the behaviour contract and editing surfaces intact. Move one responsibility at a time. Test overrides, late joins, duplicate bindings, missing receivers and teardown in the owning level. |
| Adding Kit to an inherited project | Keep tooling adoption separate from runtime changes. Record the current state, recover decisions, preview the installation and verify the active version, scope, rules and checkpoint. |

Return a short sequence ordered by dependencies. Give each step an affected scope, expected benefit, risk, comparison, recovery point and stop condition. Separate creative changes from equivalence checks. Flag any incompatible asset rewrite or shared dependency change for its owner before acting. Never overwrite the only working copy.

When commissioned, preserve the baseline, perform the authorised steps and retest after each. Stop the affected path on an unexpected regression and use only the approved recovery method. Report what can still be rolled back. Capture durable decisions and unresolved questions using the host Kit.
