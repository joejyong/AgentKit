---
type: guide
authority: supporting
retrieval: normal
summary: Domain managers observe GameMode and coordinate members. Verify examples against the host. The developer owns the reason for a departure.
---

# Unreal architecture and programming standards

## First pass before editing

For a family of related world actors, use one domain manager. Prefer the existing manager. It owns registration or creation, membership, shared decisions and release. Each member owns its data and local response, then reports up one level. Route requests for other domains through their owners. Keep members independent of concrete widgets and other managers.

1. Resolve the [applicable decisions](#scoped-standards-and-repeat-reviews) and check the exact section status. Identify the owner and lifetime. GameInstance can hold cross-world state. Where GameMode owns scene transitions, the manager observes GameMode and coordinates its members. Check the actual publisher on each target, including clients.
2. Where enabled, use the Capabilities Index (`Modules/Unreal/Capabilities.md`) to find the installed framework or plugin guide. Open only the relevant contract, its caller and a working example in the current host. Check module versions, Blueprint hooks and placed actors. When an optional plugin is absent, use the host's existing implementation or record the gap. Do not add a dependency or retry discovery to get an example.
3. Prefer the most general verified example that shows the behaviour. Cite the base class for a shared contract and a narrower implementation for work the base leaves open. An empty hook proves only the extension point. If no verified implementation fits, label the suggested design as a recommendation. The examples below are recommendations to test locally.
4. For a clear fit, briefly name the class or function and the behaviour to reuse. Verify the public outcome and one failure. Record the result in the task. Routine use of the default needs no new ADR.

## Scoped standards and repeat reviews

Run `kit.py standards --workstream "<name>"` for the actual scope when enabled. Follow the [scope rules](../../Core/Decisions.md#company-project-and-workstream-standards). An accepted override changes only the matching rule within the approved scope.

On the second independent departure from the same rule revision using the same alternative for the same reason in one feature or workstream, suggest a review with the team or lead. One decision applied to 100 actors counts once. A third case adds evidence to the same discussion.

Link the decisions, developers' reasons, outcomes and open tests. Discuss whether to keep the cases local, extract a shared function or propose a wider rule. A repeated choice grants no wider authority. Any new standard needs a separate decision from its owner with scope, evidence and review conditions. Obtain permission before sending a message, publishing a decision or moving code into a shared dependency.

## When the default might not fit

For a genuine edge case or departure, pause only the affected design choice. Show the user the closest verified implementation, what differs and the viable options. Present and recommend the standard first unless a genuinely new problem has no suitable precedent. Explain who owns the state and what each option costs in dependencies, lifetime or performance. Do not invent a precedent or pad the list. Check an existing approved exception before asking again.

For example, a marker might belong to a scene or follow a possessed pawn. Establish the lifetime first. Recommend a manager for world markers. For a marker that follows a player, check whether the existing controller component and pawn interface handle possession changes. Ask which object should keep the marker when the player changes pawn.

If the answer selects an established pattern that fits its intended scope, proceed. If it departs from the applicable standard, use the following decision process. Existing direct subscribers are evidence of current behaviour. Check their contract before extending or migrating them.

## Developer justification

The developer making the decision must supply the reason. A recommendation from an agent, a selected option, a thumbs-up or “it's faster” alone leaves the departure unresolved. Never fill in the reason for the developer, turn an agent's comparison into their words or infer an identity from a shared login. If the developer already supplied a clear choice and reason, use those. Ask only for the missing facts.

For a group of 100 actors, check the caller and manager before asking the developer.

> I recommend one subscription on the manager. With 100 actors listening directly, each actor would manage a binding and might repeat the selection work. If you want direct subscriptions, what constraint makes the manager unsuitable here, and what would the direct approach improve?

If the developer selects direct subscriptions without explaining why, leave the decision open. Ask for the concrete constraint and the benefit over the manager. If they claim a speedup, distinguish a prediction from a measurement. Compare the same scene transitions with the same actors and record how to test the claim. A lifecycle or portability reason can also justify the design. Do not demand a benchmark for a different kind of benefit.

Before implementing a departure, record the developer's name, date, traceable decision source, standard, choice and their own explanation in the [deviation ADR](../../Core/Templates/ArchitectureDeviation.md). Preserve their words or have them confirm a faithful summary. Keep the agent's analysis and the verification result separate. Use a safe reference to the source, without copying a private conversation into shared files. If the developer lacks authority over the affected scope, retain their reasoning and obtain the project owner's decision. An unrelated change can continue.

## Scene activation and independent reactions

For example, a domain manager can observe GameMode and act as a Mediator by updating only the labels affected by a scene change.

Use Observer upstream and Mediator inside the domain. Bind once per manager and relevant event. Keep activation and selection in the manager, with targeted calls down and requests or reports up one level. A managed actor with its own display rules still belongs under that manager. Directly subscribing every member to GameMode, polling it each frame or reaching into a widget to synchronise peers needs a different design. A single private component can use a direct call. Avoid creating a second manager for a private operation.

Give a late subscriber the current state. Make repeat binding safe. Release or invalidate the old subscription on removal, publisher replacement and world teardown. A unique binding to the new owner does not detach the old one. Preserve intentional repeat notifications.

For a new label group, test scene A with labels 1 and 2, then B with 2 and 3. Expect 1 off, 3 on and no second animation on 2. Add label 4 late in B. Bind again, remove 3, then return to A. Check exact effects and replay an old callback after travel.

## Outliner and world transforms

For example, `KeepWorldTransform` can preserve a label's pose when attaching it under a manager. Verify what happens when that manager moves.

Where scene actors are organised by domain, attach them under their manager in the Outliner. Preserve world position and rotation when the hierarchy is organisational. `KeepWorldTransform` preserves the pose at attachment. Absolute location and rotation prevent subsequent manager movement from moving the member. Choose scale separately. Leave intentional moving assemblies relative.

Keep explicit membership and release logic. Attachment alone cannot establish the manager's registry or cleanup contract. Verify the hierarchy, move and rotate the manager, reload and remove a member. Check the world pose, lookup and local settings. Inspect a valid root component before relying on its flags.

## Cross-domain interfaces and composition

For example, an input component recognises a gesture and passes it to a narrow pawn interface. The active pawn chooses its response. Cancel the old gesture when the controller changes pawn.

Prefer a component for reusable behaviour and a narrow interface for communication across domains. Use inheritance for a genuine subtype with the same contract. Keep concrete UI and optional plugins outside the member. Route cross-domain actions through the manager or the existing owner. Verify the feature with the optional receiver absent and after replacing it.

## Ordered work and completion

For example, a transition can finish layout before input readiness. Confirm the intended destination and the first accepted input before declaring arrival.

Distinguish transition start, loading readiness, scene notification and input readiness. Subscribe to the precise fact required. Check which phases the host exposes.

A multicast delegate cannot promise listener order. When a step can reject, must finish or depends on another effect, keep the sequence with the coordinator. Await its result before advancing. Describe what the event guarantees inside its callback. A scene notification may be valid for layout while input remains locked.

Test with reversed listener order, a delay and a rejected first step. Verify target and readiness before making the next request. Keep that sequence in its existing owner so UI and remote clients share one result.

## Creation and factory hooks

For example, a manager can use a factory to select the label class by type and register only a successful spawn.

Use a factory method when the class varies inside a shared lifecycle. A manager owns registration, lookup, identity and release. Preserve the order in which initialization, attachment and registration become visible. Validate the class and spawn result before dereferencing or publishing it. A fixed construction can stay direct.

Exercise the native default and an override. Reject a null or wrong-type result without publishing a partial entry. Find, rename, reload and clear the successful object. Test a duplicate ID and a failed batch.

## Cancellation, state and asynchronous work

For example, compare a callback's request ID and world with the active selection before displaying a delayed image.

Identify who can admit a request and who finishes it. Define rejection, busy, cancellation, failure and success. Use an enum or an existing guard for simple transitions. Use State objects when behaviour varies by phase enough to justify them. Keep UObject work on its owning thread. Check the world, owner and request before applying delayed work.

Cancel A, start B and deliver A's callback. B must stay intact. Check a retry after failure and a callback after destruction.

## Blueprint dispatch and shared procedures

For example, a shared procedure can call a public `BlueprintNativeEvent` so a Blueprint subclass can override one step while keeping the native default available.

Put reusable domain logic in C++. Use placed actors and Blueprint classes for editor visibility, editable instance properties and deliberate behaviour overrides. A Blueprint subclass can override a function. For different behaviour on two instances of the same class, expose a setting or compose a component. Preserve existing Blueprint work and test the native default and any supported override before changing it.

Use the public event or interface `Execute_` entry point to reach overrides. A deliberate `Super::Name_Implementation` inside an override can be correct. Preserve reflected names, pins, call order and supported parent omission. Use a narrow overridable step in a shared procedure (Template Method), or Strategy for algorithms that vary independently.

Test default, override and supported parent-call variants through the public caller. Verify equivalent behaviour from UI and remote adapters. A native-only test cannot prove Blueprint dispatch.

## Programming and dependency boundaries

Use the host formatter and owned roots. Keep the generated header last. Use the existing C++ style guide where enabled. Keep runtime code independent of editor-only modules. Check the actual build target and guards before concluding a dependency is invalid. Where a supported test target omits an optional plugin, check the fallback there. Check saved assets in their owning context, then the relevant runtime or packaged target.

Run `kit.py lint --files <paths>` from the installed Kit on the exact project-relative source paths. Use the project’s reviewed formatter. For the optional PowerShell check, inspect the project’s `Scripts/Formatting/Invoke-Formatter.ps1` and dependencies before adding `--project-formatter`. The command runs in check mode on the listed files. An advisory match identifies a review site. It cannot establish object lifetime, event order or behaviour of a Blueprint graph.

## Decisions and exceptions

Use the host's decision directory, scope and version. A documented alternative within the standard needs no waiver. An accepted departure applies only within the recorded scope. A proposed heading in an accepted document cannot change the contract. Hold the affected change if the decision is missing or conflicting. Continue unaffected work.

### Example project policy

The project owns `Agent Kit/Extensions/Architecture.json`. Omit this file to use the installed defaults. This example forbids one literal editor include inside one runtime tree. It does not evaluate build conditions, indirect includes or module graphs. Limit rules to paths where every target agrees.

```json
{
  "schema": 1,
  "sourceRoots": ["Source/Game"],
  "sceneMemberFiles": ["Source/Game/Label.cpp"],
  "formatter": "manual",
  "forbiddenIncludes": [
    {"id": "runtime-ui", "revision": 1, "under": "Source/Game", "header": "Editor/Panel.h", "overridable": true}
  ],
  "exceptions": []
}
```

Use `"formatter": "project"` to require the reviewed project formatter option on owned C++ when architecture is required. The tool checks literal include order after `.generated.h`. It reports potential event, creation, delayed work and dispatch issues for review. It does not infer architectural correctness from a spelling match.

### Direct subscriptions on managed members

List only files implementing managed members in `sceneMemberFiles`. Keep managers and mixed-role files out of that list. With architecture enabled, a direct start or completion binding detected in a listed file requires a decision even in advisory mode. The check cannot infer roles from class names, read Blueprint graphs or count runtime instances. Unclassified bindings remain review prompts. The human decision rule still applies when lint cannot see the departure.

For the direct subscription, use the [template](../../Core/Templates/ArchitectureDeviation.md) with `kind: architecture deviation`, `rule: scene-owner`, `rule-revision: 1` and `scope` set to the exact project-relative file. Link the accepted ADR from its topic and add its ID to `exceptions`. Only that file is covered. An authorised developer can make this choice. No separate dependency waiver is needed. Check the source of the decision during review. A validator checks the record's structure. The reviewer verifies authorship and the reasoning.

### Protected dependency exceptions

Only an explicitly overridable dependency rule can be waived. Keep the same developer justification section and use `kind: architecture exception`. List its ID in `exceptions`. In addition to the developer decision, retain the protected dependency approval. The following example header fields confer no approval.

```yaml
project: Example Game
rule: runtime-ui
rule-revision: 1
scope: Source/Game/Labels.h
approved-by: Project owner
approved: 2026-12-28
approval-source: Review 123
evidence: Host compatibility test 24
expires: 2027-01-15
```

Keep a single-line value per field and link the decision from its topic. A missing, expired, mixed-status or ambiguous exception stops checking. The first lint attempt without a matching approval reports a digest. An authorised reviewer checks the exact rule, project, ADR and evidence. Only that reviewer should add `{"ADR-EG-0020": "<reviewed digest>"}` to a protected file outside the checkout. Pass it with `--approvals <file>` to lint and submission checks. Do not approve a change by copying its digest into your own file.

The digest detects edits. It cannot establish who supplied the file. A mandatory build must control the approval file, the policy, the checker version and its arguments independently of the change under review. Without that control, use this as local feedback only. Changing the rule, revision, project, scope or ADR requires a new approval. Siblings keep the default.
