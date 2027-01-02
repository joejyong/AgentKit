# Agent Kit

Agent Kit gives a project local instructions, a decision log and a repeatable way to brief an agent, check work and hand it over. It works from a checkout with Python 3.10 or newer. Use Python 3.11 or newer for existing TOML settings.

## Where to work

| Branch | Purpose | Changes flow to |
| --- | --- | --- |
| [main](https://github.com/joejyong/AgentKit/tree/main) | Stable, shared Agent Kit | Both engine branches after review |
| [dev](https://github.com/joejyong/AgentKit/tree/dev) | Shared fixes and features | `main` after testing |
| [ue/5.9](https://github.com/joejyong/AgentKit/tree/ue/5.9) | Everyday UE 5.9 work, editor setup and MCP workflows | Shared fixes only, separately into `dev` |
| [ue/5.7](https://github.com/joejyong/AgentKit/tree/ue/5.7) | UE 5.7 work using the editor, project scripts and automation without MCP | Shared fixes only, separately into `dev` |

Choose the branch for the project before installing. `main` and `dev` contain no Unreal module. The engine branches share the same general installer and rules. Each engine branch has its own `UNREAL.md` setup guide. Agent Kit's version and the engine version are independent.

A fix to decision search found during 5.9 work belongs in a separate commit from a change to the editor tooling. Bring only the search commit back to `dev`, test it, then promote through `main`. Bring `main` forward into both Unreal branches when ready. [Agent instructions](AGENTS.md) describe the checks. Nothing propagates automatically.

## Install from a checkout

Choose an existing project folder outside this repository. Preview the installation and review the path and settings. On Windows you can also double-click **Install Agent Kit.cmd** and enter the destination.

```powershell
python -B Shared/kit.py setup "D:\Projects\Example" --entry
python -B Shared/kit.py setup "D:\Projects\Example" --entry --apply
```

The first run uses the minimal profile unless you choose `--profile git`, `--profile perforce` or an edition-specific option. See `python -B Shared/kit.py setup --help`. Rerunning setup preserves project records and existing settings. Keep each workspace on its selected edition. Review a backup and plan a migration before switching editions.

From the destination, run `python -B "Agent Kit/Shared/kit.py" rules` and `python -B "Agent Kit/Shared/kit.py" check`. The [operator guide](Shared/README.md) covers imports, updates, provider settings and local overrides.

## Portable project ownership

Confirm the canonical root and [project purpose](Shared/Core/Ownership.md) with the owner. For a confirmed team installation add `--purpose shared --project-id Example` to both setup commands. Search portable component knowledge independently, prepare reviewed transfers with Agent Kit Handover, and verify the candidate indexes before submission.

## Verify a change

Follow [the testing standard](Shared/Core/Testing.md) from the start. For deterministic behaviour, show a focused failure before implementation and a pass with the same test afterwards. Reproduce defects before fixing them. For a refactor, establish a passing baseline first. Keep test corrections subject to user approval.

Run focused checks during development. Use these repository checks for promotion or release, including validation of the generated package.

```powershell
python -B check_branch.py
python -B -m unittest discover -v
python -B Shared/kit.py doctor
python -B build.py
```

The checks use disposable projects. The optional Perforce fixture needs a trusted local `p4d` executable. The builder writes a portable ZIP, a Windows installer ZIP and a hash manifest under `dist` for this edition. Compare a rebuild with `python -B build.py --verify <reviewed-manifest>`. Verify a package against an independently reviewed manifest before distribution.

This standalone source starts from Agent Kit 1.5.0. Builds from this repository include their edition in the filename. No application source, deployed workspaces or previously published release tags are part of the import.
