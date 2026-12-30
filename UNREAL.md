# Unreal Engine 5.7

Use `ue/5.7` for projects that work through local files and Unreal tools. The branch includes agent workflows, project rules, C++ checks and path validation. It works without a server, client configuration, port reservation or plugin catalogue.

## Set up a project

Create or select the correct 5.7 project in the editor. From this checkout, preview the installation into its folder.

```powershell
python -B Shared/kit.py setup "D:\Projects\Example57" --skills --entry
```

Confirm the folder and review the changes. Repeat with `--apply`. If you want to install the guidance before a project exists, add `--unreal on`. For multiple projects choose the descriptor by filename using `--project Example57.uproject`. A numbered association for another engine version stops setup.

From the installed project, run `python -B "Agent Kit/Shared/kit.py" rules` and `python -B "Agent Kit/Shared/kit.py" check`. See [the local 5.7 workflow](Shared/Modules/Unreal/README.md#local-test-workflow) for builds, commandlets, Automation tests and hands-on verification. Verify both the selected engine and any custom source build before running tools.

## Develop and review

Follow [the shared testing standard](Shared/Core/Testing.md) and [Unreal testing](Shared/Modules/Unreal/Testing.md). Use focused tests during development. Run full automation and validate the exact package at milestones and for QA releases. The user approves test corrections, artistic work and the complete experience.

Use [Unreal Dev](Shared/Skills/unreal-dev/SKILL.md) to start, update or refactor a project and [Unreal QA](Shared/Skills/unreal-qa/SKILL.md) for an independent review. Keep the developer's approved brief and revisions with the project. Use [golden and focused paths](Shared/Modules/Unreal/Paths.md) for repeatable checks. A path plan describes expected outcomes. Run the actual checks with the project's own tools.

Choose `--profile unreal-perforce` for a new team installation using Perforce. The standalone setup command does not change a read-only stream import. An existing import follows its stream owner's update process. Preserve provider settings, project instructions and earlier decisions.

For C++ work use the [architecture guidance](Shared/Modules/Unreal/Architecture.md) and [coding style](Shared/Modules/Unreal/Cpp.md) where adopted. Run the project-approved formatter and inspect owned files only. Keep proprietary guides and data with their own plugins.

## Contribute

Read [AGENTS.md](AGENTS.md) before editing. Put changes that also benefit non-engine projects in their own commit. Move that commit to `dev` for testing and promotion through `main`. Never merge a whole engine branch into the shared Kit.
