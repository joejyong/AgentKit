# Unreal Engine 5.9

Use `ue/5.9` for daily Unreal 5.9 development. This branch includes the [editor setup command](Shared/Modules/Unreal/Bootstrap.md), [Capabilities Index](Shared/Modules/Unreal/Capabilities.md) and editor and runtime MCP guidance.

For Win64 packages, see the [project feature preset, stable Publish paths and QA preflight](Shared/Modules/Unreal/Publish.md). Run `kit.py publish` from the installed Unreal Kit.

## Set up a project

Run one preview from this checkout. Use the first command for a new blank C++ project in an empty folder. Use the second for an existing 5.9 project that needs editor setup.

```powershell
python -B Shared/kit.py setup "D:\Projects\NewDemo" --create NewDemo --skills --entry
python -B Shared/kit.py setup "D:\Projects\Existing" --mcp --skills --entry
```

Review the engine, descriptor, local port, plugin choices and proposed changes. Repeat with `--apply`. On Windows, setup discovers UE 5.9 through the registry and Epic Launcher records. Use `--engine` for an explicit installation. For an existing project, omit `--mcp` to install the workflows and index without changing editor or client settings. A numbered association for another engine version stops setup.

After changing a tool or its schema, update the owning declaration, version, guide and tests. Run `python -B "Agent Kit/Shared/kit.py" capabilities refresh` and then `python -B "Agent Kit/Shared/kit.py" capabilities check`. Record the revision and verify the actual connected editor and game separately.

## Develop and review

For 3D assets, follow the [artwork guide](Shared/Modules/Unreal/Artwork.md). Run `python -B "Agent Kit/Shared/kit.py" artwork audit` from an installed project before candidate sign-off.

Follow [the shared testing standard](Shared/Core/Testing.md) and [Unreal testing](Shared/Modules/Unreal/Testing.md). Use focused tests during development. Run full automation and validate the exact package at milestones and for QA releases. The user approves test corrections, artistic work and the complete experience.

Use [Unreal Dev](Shared/Skills/unreal-dev/SKILL.md) to start, update or refactor a project and [Unreal QA](Shared/Skills/unreal-qa/SKILL.md) for an independent review. Keep the developer's approved brief and revisions with the project. Use [golden and focused paths](Shared/Modules/Unreal/Paths.md) for repeatable checks. A path plan describes expected outcomes. Run the actual checks with the project's own tools.

Choose `--profile unreal-perforce` for a new team installation using Perforce. The standalone setup command does not change a read-only stream import. An existing import follows its stream owner's update process. Preserve provider settings, project instructions and earlier decisions.

For C++ work use the [architecture guidance](Shared/Modules/Unreal/Architecture.md) and [coding style](Shared/Modules/Unreal/Cpp.md) where adopted. Run the project-approved formatter and inspect owned files only. Keep proprietary guides and data with their own plugins.

## Contribute

Read [AGENTS.md](AGENTS.md) before editing. Put changes that also benefit non-engine projects in their own commit. Move that commit to `dev` for testing and promotion through `main`. Never merge a whole engine branch into the shared Kit.

See [QA suites](Shared/Modules/Unreal/Suites.md) for development, first playable, feature complete and production coverage, with or without Agent QA.
