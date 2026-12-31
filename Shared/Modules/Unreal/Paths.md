# Brief, paths and handoff

Start with the developer's words. Reuse the current application brief and the project's own folders. For a new project, a brief, its path plan and a handoff can live together in the existing task. Keep run evidence in the agreed test location. A small change can use a few lines of Markdown. A separate JSON plan is optional.

One optional layout puts the brief and handoff in `Agent Kit/Documentation/Tasks/Preview.md`, a reusable plan in `QA/Preview.json` and each run's evidence in `Saved/Tests/<run>/`. Keep existing locations when adopting the Kit. The [Capabilities Index](Capabilities.md) points to project and plugin guidance.

## Brief

| Record once | What the developer and reviewer need |
| --- | --- |
| Intent and scope | Who uses it, on which device, what they should accomplish, what this revision covers and what it leaves out. |
| Design and content | Link approved references, revisions, copy and assets. Prefer confirmation against the intended Figma frames when available. A sketch, description or walkthrough can establish intent. Name provisional details. |
| Structure | Sketch a tree of screens, panels, controls and content. Identify shared elements and who owns their state. |
| Navigation | Describe starting conditions, actions, visible changes, branching, returns, interrupted input and reset for the next user. Link the paths below. |
| Decisions | Record what the developer approved, the date and source. Mark each open creative choice with its effect and decision owner. |

Show the proposed experience in plain language. Ask only about material gaps. Preserve older decisions and record what changed. A briefing alone gives no build authority. A separately authorised build can use this brief without repeating the interview.

### Visual direction

When appearance matters, link the approved frames and revision or use the developer's words. Figma is optional. Cover composition and safe areas, camera framing and motion, lighting and exposure, background treatment, reader or panel focus, text contrast and control states where relevant. Keep technical values provisional unless approved.

Give a visible pass condition for each representative state. For example, on entry the subject fits inside the safe area as the camera settles. In the main view, controls stay clear of the subject and the selected option is distinct. In detail, the background softens while panel text stays sharp and readable. Link these outcomes to the corresponding checkpoints.

### Structure and navigation

For a colour preview, the structure might be this small.

```text
Demo
  Welcome
  Palette
    Sample
    Colour buttons
    Apply
  Confirmation
  Shared Home control
```

The navigation is separate. Start opens the palette. Selecting a colour updates the sample. Apply confirms the selection. Home clears it from either screen. Use Mermaid for a tree or a flow if it helps the developer check the design. Plain text works for both.

## Choose paths

The **golden path** is the full intended experience from a fresh start through the user's goal to a clean reset. Include meaningful intermediate decisions, visible responses and the next usable state. Run the whole sequence on one client to expose state carried across steps. Check alternate branches against the inventory separately.

A **focused path** isolates one question, such as replacing a selection. Give it its own reproducible start and reset so it runs independently, in any order. A small brief can contain only focused paths. A short smoke test can reuse one. Record the limits of that coverage.

Give each checkpoint a stable ID, the actual input and a visible expected outcome that another person could verify. Include readiness, time bounds and failure behaviour where relevant. Define the final state before reset and what must be visible after reset. A planned outcome stays separate from the observed result.

## Optional offline check

Save this example at a project-relative location of your choice, such as `QA/Preview.json`.

```json
{
  "schema": 1,
  "brief": "Colour preview revision 2",
  "paths": [
    {
      "id": "visit",
      "kind": "golden",
      "start": "Launch a fresh profile. Welcome shows Start.",
      "checkpoints": [
        {"id": "open", "input": "Tap Start", "visible": "Palette opens with a blank sample."},
        {"id": "choose", "input": "Tap Amber", "visible": "Amber fills the sample and Apply is enabled."},
        {"id": "confirm", "input": "Tap Apply", "visible": "Confirmation reads Amber."}
      ],
      "end": "Amber is confirmed and Home is available.",
      "reset": {"input": "Tap Home", "visible": "Welcome returns with Start enabled."}
    },
    {
      "id": "replace",
      "kind": "focused",
      "start": "Launch a fresh profile, tap Start then Amber. Check the amber sample.",
      "checkpoints": [
        {"id": "switch", "input": "Tap Blue", "visible": "Sample turns blue. Only Blue is selected."}
      ],
      "end": "Blue is ready to apply.",
      "reset": {"input": "Tap Home then Start", "visible": "The sample is blank and Apply is disabled."}
    }
  ]
}
```

From the project root, run `python -B "Agent Kit/Shared/kit.py" paths QA/Preview.json`. Add `--json` for a compact result. Use a regular UTF-8 file inside the project without links or junctions.

Use the fields shown, plus the optional navigation fields below. Supply a nonblank brief reference and at least one path, with at most one golden path. Each path needs at least one checkpoint. IDs start with an ASCII letter or digit and can also contain `.`, `_` and `-`. Path IDs are unique across the plan, checkpoint IDs within their path, ignoring case. All descriptions need nonblank text.

Exit 0 means the structure is valid, 1 indicates a plan error and 2 indicates an input or command error. The checker reads one file offline. It never launches Unreal, runs commands from the plan or sends input. The developer and reviewer still check intent, coverage, independence and visible results.

## Optional navigation check

For a route check, add the `navigation` field from this example alongside `paths` in the same plan. Run the same command. Use stable IDs for scenes or visible states. A diagram is optional.

```json
{
  "navigation": {
    "start": "welcome",
    "states": [
      {"id": "welcome", "status": "required"},
      {"id": "palette", "status": "required"},
      {"id": "sample", "parent": "palette", "status": "required"},
      {"id": "confirmation", "status": "required", "returnTo": "welcome"},
      {"id": "share", "status": "deferred"}
    ],
    "edges": [
      {"id": "open", "source": "welcome", "action": "Start", "destination": "palette", "enabled": true},
      {"id": "select", "source": "palette", "action": "Choose a colour", "destination": "sample", "enabled": true},
      {"id": "apply", "source": "sample", "action": "Apply", "destination": "confirmation", "enabled": true},
      {"id": "home", "source": "confirmation", "action": "Home", "destination": "welcome", "enabled": true},
      {"id": "send", "source": "confirmation", "action": "Share", "destination": "share", "enabled": false, "deferred": true}
    ]
  }
}
```

- `parent` records the authoring hierarchy. It must name an existing state and cannot create a cycle. Nesting the sample under the palette leaves the selection action necessary.
- Each edge describes one directed action between known states. Only enabled edges count. Every `required` state must be reachable from `start`. An `optional` state may be unreachable. The start and enabled edges cannot expose a `deferred` state. Mark a postponed action between otherwise active states with `"deferred": true` and keep it disabled.
- `returnTo` requires an enabled route from that state to the named destination. The route can have intermediate steps. Omit it for a one-way experience. A test reset may still relaunch a clean profile.
- State IDs and edge IDs must each be unique, ignoring case. To link `visit/choose` to the selection action, add `"edge": "select"` to that checkpoint. A reset can also name an edge. The checker verifies that the edge exists and is enabled. Reviewers still confirm the sequence, input and actual visible outcome.

As a quick negative check, disable `select` in a copy of the plan. The checker should report `sample` as unreachable. Check the actual build separately for missing buttons, broken destinations and deferred controls that appear on screen.

## Handoff

Developers build and maintain the [executable paths for each suite](Suites.md) as features land.
The optional structural plan above never proves execution. Hand over the working runner and paths,
the checks they perform and a replay command for the exact candidate. QA reuses those definitions
and runs them independently. Keep visual evidence and open review questions with each path.

Use these lines in the [existing task](../../Core/Work.md#phase-boundaries). Omit unused details.

| Handoff | Fill in or link |
| --- | --- |
| Target | Approved brief and plan revisions, parent, package path and hash, matching source, device, resolution and scope |
| Replay | Working directory, verified command or steps to reach each changed state, setup, reset, time limit, input method and first smoke case |
| Evidence | Link the existing report by path or checkpoint. Include who ran it, relevant settings and inputs, expected and observed outcomes, assertions or frames, elapsed time and gaps. |
| Revision | Proposed change, what must survive, developer's decision or open question, owner and smallest useful retest |

Point QA to [the evidence and any checks still needed](Testing.md#review-developer-evidence). Reuse existing records. See [Build Review](../../Skills/unreal-qa/references/build.md) for replay and evidence. Hand only agreed changes to [Update Project](../../Skills/unreal-dev/SKILL.md#update-project).
