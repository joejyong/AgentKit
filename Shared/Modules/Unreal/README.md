# Unreal authoring and checks

Verify the project file, editor connection, active map, asset paths and unsaved packages before writes. Respect an active user's windows and playback. For unattended work prefer offscreen checks. Restore temporary settings and stop your own playback or captures even after failures.

For project creation, port reservation and local editor configuration see [UE 5.9 setup](Bootstrap.md).

## Reuse installed frameworks

Before recommending an architecture or implementing a capability, check relevant enabled local plugins and read their Agent Context guidance where provided. Start with `kit.py capabilities show plugin:Name`. Look beside the plugin descriptor in `Plugins/<PluginName>/AgentContext/` or the older `Docs/AgentContext/`. Skip missing guidance. Trace a real caller and prefer existing functionality where it fits. Explain the specific gap before proposing a replacement.

For UI, follow the plugin's UI guide through the configured GameMode, controller, HUD, root and actual input routes. Identify what a project can customise. Check viewport routing, focus, capture and release. Test the cold first click or tap without a warm-up, drag over a selectable object, release, use Back and immediately reselect. Keep physical mouse, simulated touch and touchscreen results separate. A dependency or a passing simulation alone cannot prove device behaviour.

## Find the installed tools

Start with `kit.py capabilities show` for the project's [Capabilities Index](Capabilities.md) in `Agent Kit/Capabilities.json`. Narrow the query to the feature, provider or target. Follow the linked plugin or project guide to the relevant caller. An optional plugin may supply `AgentContext/Capabilities.json` and guides under its own root. Reuse the index and the last evidence for that revision. Avoid broad rescans. If an optional plugin is absent or disabled, skip it without retries. Use the host's supported route or record the gap.

For any Unreal MCP addition, change, rename, removal or schema change, update the owning declaration, version, guidance and tests in the same change. Include schema sources among the provider's tracked inputs. Run `kit.py capabilities refresh`, then `kit.py capabilities check` and record the resulting index revision alongside the change. Review additions and removals against the intended tools. If the index is missing or stale during a read-only review, report that gap and leave the refresh to an authorised change.

A project reference can name a plugin that is missing locally. Check its descriptor, enablement and target. Treat source hints and previous discovery as historical evidence. For live use, verify the endpoint owner and project identity before connecting. Confirm the world and relevant `tools/list` schema in the editor. Verify runtime tools independently on the actual target. Test behaviour through a bounded, authorised check. A successful index check establishes freshness against local inputs only.

## Brief and verification

Follow [Unreal testing](Testing.md) before implementation. Use focused checks during development. At milestones and QA releases, run full automation for the [selected stage](Suites.md) and validate the candidate. Only use the optional Agent QA adapter when the project has it installed and configured.

Keep the [brief, paths and handoff](Paths.md) with the project. Choose the smallest useful smoke test before a full replay. Reuse the project's verified runner or agreed manual steps. `kit.py paths <plan>` checks an optional JSON plan offline.

## Builds and test copies

For [Win64 packaging and QA](Publish.md), use a fresh stage and promote the complete package to `Publish/Windows`. Select a verified baseline in `Publish/Compare/Windows` only for simultaneous tests. Check listeners before and during launch. Keep Insights enabled. Missing inbound approval blocks only checks that require that access.

Check free space before copying a project, cooking, staging or packaging. Use a run-specific destination and [account for the output](../../Core/TestFiles.md). Include copies in `Saved/Automation`, `Saved/Tests`, staged builds and external build folders. A copy with a `.uproject` can have its own `Intermediate`, `Binaries` and `Saved` folders. Count the copy once.

Distinguish a packaged build from an editor test copy and generated caches. Check launch scripts, open editors, test processes and linked evidence before offering cleanup. Keep the files needed to launch a retained baseline. Preserve saves, autosaves, shared caches, crash reports, logs and review captures unless separately authorised. Never treat an entire `Saved` folder as disposable.

## Code and naming checks

Use the [Unreal C++ guidance](Cpp.md) and [formatter profile](style.clang-format) when adopted. The project’s own style and source roots govern. When naming is enabled, repeat `--asset Type=Name` on `kit.py check` for newly created or deliberately renamed assets and structs. Preserve existing names on ordinary reimports. See the [naming guide](Naming.md) for prefixes.

## Authoring and validation

For 3D content follow [Artwork](Artwork.md) at import and setup. Prefer Nanite on compatible meshes. Before sharing a candidate, run `kit.py artwork audit` once and review the exceptions together.

For a family of related world actors, use a domain manager. It observes the world owner, coordinates the group and keeps members independent of UI and other domains. Members keep local behaviour. Before changing the design, compare the most general [verified example](Architecture.md#first-pass-before-editing) with the current caller and project decision. Follow a clear fit. Recommend the standard first. Before departing, obtain the named developer's own explanation of why the alternative fits better and [record the decision](Architecture.md#developer-justification). A choice alone cannot authorise a deviation.

Before changing ownership, identify the native class, Blueprint and placed actor. Explain what the designer can edit, where the actor lives, how its state starts and ends and what other maps or players use it. Agree any unresolved split with the owner. Reuse decisions already given for the feature.

Follow active naming rules when creating assets and structs. Keep imports reproducible. Preserve existing names, references and package ownership. Check generated assets as well as the intended output. Confirm map and plugin dependencies before submitting.

Use the project's actual targets and approved validation scope. Start with focused checks. Validate saved assets in the owning level and integration map where applicable. Separate editor previews, runtime checks and performance measurements. Record configuration, resolution, build, input and limitations. Null rendering cannot establish visual quality. Only an explicit human review establishes acceptance.

## Portable plugin decisions

Use `kit.py context list` and `kit.py search --component <name> <query>` for a maintained plugin's own AgentContext or Docs/AgentContext. Register the folder in the source project for publication. Keep the manifest, reviewed Markdown and Context.sqlite together when distributing it. Search by component name only when needed. Verify integration on the actual host. Treat production imports as read-only. Offer [Agent Kit Handover](../../Skills/agent-kit-handover/SKILL.md) to propose a reusable change with a concrete host example. A deliberate independent legacy fork needs separate ownership. See [delivery checks](../../Core/Ownership.md#submission).
