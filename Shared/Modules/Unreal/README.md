# Unreal Engine 5.7 authoring and checks

Start with [unattended replay](Testing.md#unattended-replay) for automated tests. Keep the interactive desktop available.

## Find the installed tools

Read the selected `.uproject`, the relevant plugin descriptors and the project's instructions. Confirm the engine version, editor and game targets, owned source, startup map and unsaved packages. Follow the installed plugin's guide and verify its current implementation. Skip missing optional integrations. The project works from local files and standard Unreal tools.

Use the project's own build scripts, commandlets or Automation tests when available. Verify the executable, absolute project path, test filter and output directory. Close only processes you started. Avoid writing assets in a shared editor. An offline source review cannot prove what an editor or packaged build did.

## Local test workflow

- For a first launch, use a developer-approved UE 5.7 C++ template or an existing project. Confirm `Engine/Build/Build.version` and the real target names before invoking a build. The Kit installs instructions and tests into the selected project. It leaves local engine installations and client settings alone.
- For a build, use the 5.7 installation's `Engine/Build/BatchFiles/Build.bat` with the actual editor target, platform, configuration and `-Project=<absolute .uproject>`. Record the compiler output and build receipt. Check out only approved files.
- For scripted validation, prefer an existing project command or a known Automation filter. Run a single smoke case first, use a bounded wait, retain logs and inspect the final test result. A clean process exit alone does not prove a test ran. Share a compact result and the first failure.
- For editor and playback checks, use an approved commandlet, a disposable test map, Play In Editor or a separate packaged build. Use the editor or a guided manual check for gaps. State exactly which steps were observed and which remain open. Do not install services or provision a client connection as a prerequisite.

## Brief and verification

Follow [Unreal testing](Testing.md) before implementation. Use focused checks during development. Run full automation and validate the candidate at milestones and for QA releases.

Keep the [brief, paths and handoff](Paths.md) with the project. Choose the smallest useful smoke test before a full replay. Reuse the project's verified runner or agreed manual steps. `kit.py paths <plan>` checks an optional JSON plan offline.

## Builds and test copies

Check free space before copying a project, cooking, staging or packaging. Use a run-specific destination and [account for the output](../../Core/TestFiles.md). Include copies in `Saved/Automation`, `Saved/Tests`, staged builds and external build folders. A copy with a `.uproject` can have its own `Intermediate`, `Binaries` and `Saved` folders. Count the copy once.

Distinguish a packaged build from an editor test copy and generated caches. Check launch scripts, open editors, test processes and linked evidence before offering cleanup. Keep the files needed to launch a retained baseline. Preserve saves, autosaves, shared caches, crash reports, logs and review captures unless separately authorised. Never treat an entire `Saved` folder as disposable.

## Code and naming checks

Use the [Unreal C++ guidance](Cpp.md) and [formatter profile](style.clang-format) when adopted. The project’s own style and source roots govern. When naming is enabled, repeat `--asset Type=Name` on `kit.py check` for newly created or deliberately renamed assets and structs. Preserve existing names on ordinary reimports. See the [naming guide](Naming.md) for prefixes.

## Authoring and validation

For a family of related world actors, use a domain manager. It observes the world owner, coordinates the group and keeps members independent of UI and other domains. Members keep local behaviour. Before changing the design, compare the most general [verified example](Architecture.md#first-pass-before-editing) with the current caller and project decision. Follow a clear fit. Recommend the standard first. Before departing, obtain the named developer's own explanation of why the alternative fits better and [record the decision](Architecture.md#developer-justification). A choice alone cannot authorise a deviation.

Before changing ownership, identify the native class, Blueprint and placed actor. Explain what the designer can edit, where the actor lives, how its state starts and ends and what other maps or players use it. Agree any unresolved split with the owner. Reuse decisions already given for the feature.

Follow active naming rules when creating assets and structs. Keep imports reproducible. Preserve existing names, references and package ownership. Check generated assets as well as the intended output. Confirm map and plugin dependencies before submitting.

Use the project's actual targets and approved validation scope. Start with focused checks. Validate saved assets in the owning level and integration map where applicable. Separate editor previews, runtime checks and performance measurements. Record configuration, resolution, build, input and limitations. Null rendering cannot establish visual quality. Only an explicit human review establishes acceptance.

## Portable plugin decisions

Use `kit.py context list` and `kit.py search --component <name> <query>` for a maintained plugin's own AgentContext or Docs/AgentContext. Register the folder in the source project for publication. Keep the manifest, reviewed Markdown and Context.sqlite together when distributing it. Search by component name only when needed. Verify integration on the actual host. Treat production imports as read-only. Offer [Agent Kit Handover](../../Skills/agent-kit-handover/SKILL.md) to propose a reusable change with a concrete host example. A deliberate independent legacy fork needs separate ownership. See [delivery checks](../../Core/Ownership.md#submission).
