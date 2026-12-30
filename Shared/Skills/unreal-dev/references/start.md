# From first conversation to candidate

Recover the developer's intent from their notes, approved design, assets and existing decisions. Ask only for what changes the next step. A useful question might be “The preview lets people try two colours. Should Home clear the selection for the next person?”

## Write the application brief

Use the [short brief and example](../../../Modules/Unreal/Paths.md). Reuse the project's application document and decision records. Offer a structure for new work, then follow the developer's choice of locations. Keep one source for each decision.

- Name the audience, device, input, primary goal and delivery. For a prototype, state the question it answers and any agreed stand-ins. For a full candidate, list the complete inventory and recovery cases. Resolve unclear scope before building.
- Confirm design intent against the intended Figma frames and revision when available. Figma is optional. When using it, record file and node IDs, frame revision or retrieval time, relevant measurements and behaviour. Recheck changed frames and mark any unverified differences. Use approved wireframes, copy, assets or a walkthrough when they describe the experience. Separate functional feedback from visual approval. Flag missing variants and conflicts.
- Where appearance matters, record [visual direction](../../../Modules/Unreal/Paths.md#visual-direction) in the brief. Link the visible pass conditions to the path checkpoints.
- Sketch a structural tree of scenes, screens, content, controls and shared parts. Describe navigation separately, including returns, switching, idle, staff recovery and the next visit. Use plain text or Mermaid where useful.
- Trace the golden path through the full intended experience. Add smaller, independent focused paths for specific questions or regressions. Give each a reproducible start, ordered inputs and visible checkpoints, an end state and a reset. Include retained state, timing, first accepted input and failure behaviour where they matter.
- Record platform constraints that affect acceptance, including native size, performance, accessibility, languages, connectivity, audio, content rights, packaging and physical checks. Link the reference inventory and identify the reviewer.

Record accepted revisions and deferred items. For material creative gaps, explain the effect and recommend a choice to the developer. Obtain their decision before relying on it. Continue independent work while a choice is open. A brief or design sign-off alone does not authorise construction.

## When authorised to create the project

Start from the [current task and brief](../../../Core/Work.md#phase-boundaries). Reuse settled answers. Follow [Unreal testing](../../../Modules/Unreal/Testing.md) through the first packaged candidate.

Verify the destination, existing work, project rules, free space, tools, engine and approved plugin revisions. Agree who owns integration, editor access and packaging. For a timed trial, start before setup and record the first command, first extraction, QA completion, interventions, elapsed time and any known token costs. Keep prior implementations and reviewer answers outside a clean trial. Disclose any exposure.

Use the [project setup instructions](../../../README.md#optional-setup) and [UE 5.9 editor setup](../../../Modules/Unreal/Bootstrap.md) where supported. Preview the chosen descriptor, target folder, approved plugins and local settings before applying them. Let setup discover UE 5.9. Use a known `--engine` override if supplied. If discovery is ambiguous, confirm the build with the developer before retrying. Avoid scanning drives. Check the game and editor targets, dependencies and content roots. Verify the actual startup map, GameMode, input and focus in the host. A blank project still needs its application content.

### Editor MCP when specified

Read the [Capabilities Index](../../../Modules/Unreal/Capabilities.md) and the relevant provider guidance for the chosen engine. Apply the [version and refresh checks](../../../Modules/Unreal/README.md#find-the-installed-tools) for changes to tools or schemas. Skip optional integrations that are absent.

Use the assigned loopback endpoint. Check for conflicts before launch. Preserve existing client settings and leave another editor alone. Confirm the listener, process ID, project command line and client endpoint before connecting. Start with read-only discovery. Confirm the content root and active world before a write. Check input and focus in Play In Editor. For restart verification, relaunch only the test editor you own without temporary overrides.

Record configuration, discovery, live editor, restart and runtime results separately. Keep editor tooling and private client settings out of Shipping. A verified editor connection cannot establish which tools a packaged target exposes.
