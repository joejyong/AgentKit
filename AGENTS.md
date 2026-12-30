# Working on Agent Kit

Follow [Red-Green-Refactor](Shared/Core/Testing.md) for deterministic changes to the Kit itself. Reproduce bugs first and keep a passing baseline for behaviour-preserving refactors. Never weaken tests. Get user approval before changing a test or its criteria.

Read the [branch map](README.md#where-to-work). Run `git status --short --branch` and confirm the remote and requested scope before editing. Keep the current developer's unrelated work intact.

- For a normal Unreal 5.9 assignment, use `ue/5.9`. For 5.7 use `ue/5.7`. Keep 5.7 free of MCP requirements, ports and tool discovery.
- Start shared changes on `dev`. A shared fix discovered on an engine branch can be committed separately there. Use `git cherry-pick -x <shared-commit>` on `dev` after inspecting its paths and dependencies. Never merge an engine branch into `dev` or `main`.
- Use `main` for reviewed shared updates from `dev`. Promote with a fast-forward when possible. Merge the verified `main` into each engine branch separately. Test each merge and keep edition files on their own branch.
- Engine code belongs under `Shared/Modules/Unreal/`, its workflow files, supporting installer and validation files. The edition marker is `Shared/Tools/edition.json`. Run `python -B check_branch.py` after staging. It lists which paths belong to each scope and rejects mixed changes on an engine branch. Keep a shared fix separate even when the same person owns both changes.
- Run the [branch checks](README.md#verify-a-change). Confirm the right branch and review `git diff --cached` before committing. Push the named branch only when authorised. Do not force push, remove another branch or publish a release as part of an ordinary source update.

Keep this repository limited to the portable Kit. Leave project records, plugin implementations, credentials, local settings and private conversations in their owning workspaces. Use synthetic test projects. A source change does not authorise an update to installed consumer projects.
