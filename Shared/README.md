# Agent Kit operator guide

Use Python 3.10 or newer. The kit uses the standard library. Git and Perforce operations need the configured command line client. No background service is required. Start with the [installation skill](Skills/install-agent-kit/SKILL.md). An existing project keeps its root instructions, access limits, decisions and local tools.

## Start with one person

The default `minimal` profile works with one person and one agent. It keeps project decisions, a short checkpoint when work stops and a review before publication. You can [resolve routine choices yourself](Core/Delegation.md) within the assignment. Existing approvals still apply.

The `handoff` rule keeps enough context for your next session. The separate `handovers` and `inbox` rules manage shared notes. Both are off in `minimal`, recommended in `git` and required in `perforce`.

## Upgrade notices

For a first comparison with older installations, run `python -B Shared/kit.py setup "D:\Projects\Example"` from the approved matching checkout or extracted distribution. The preview reports the installed and available versions before any update.

From 1.6.0, set the optional environment variable `AGENT_KIT_SOURCE` to the absolute folder containing the approved distribution's `Shared` directory. Keep it outside version control. The installed `rules` command reads the version and edition from that folder. Notices reflect the copy available there. Refresh it through the authorised workflow. A different edition, unavailable source or major migration requires review.

## Optional setup

Use the distribution that matches the project. `python -B Shared/kit.py setup "D:\Projects\Example" --entry` previews a first installation or an update to a standalone copy. Pick a profile at first install with `--profile`. Review the policy, folder and proposed files. Add `--apply` to run without prompting or `--confirm` for interactive setup. Use `--details` to see each managed path. Run the installed `rules` and `check` commands afterwards.

The Kit keeps project settings, decisions and extensions on a rerun. Switching between different editions in place is blocked. Use `setup --help` from the matching source for its additional options. The active rules point to the installed guides. Do not request absent integrations.

## Test-driven development

All profiles require [Red-Green-Refactor](Core/Testing.md) for deterministic changes. Agent Kit applies `testFirst` on upgrades even when the existing settings file predates this key. The rule takes effect when this Kit is installed. The user must approve any change to a test or its acceptance criteria. The user also makes the final decision on artistic work and the complete experience.

Use [the task evidence section](Core/Templates/Task.md#evidence) for the initial failure or baseline and rerun. The Kit checks that the rule and its guide are present. A passing `check` cannot establish test order, validate the human decision or replace the project's own tests.

## Test builds and disk space

When agents create test builds, they [track the files from this run](Core/TestFiles.md) and offer a measured cleanup choice. You can keep a particular baseline or defer the decision. This guidance does not install a background cleaner or grant deletion rights.

## Install from a ZIP

Download the versioned Agent Kit distribution ZIP from the release assets. Extract it outside the target. Run these commands from the extracted folder containing Shared. Replace the example path with an existing project root.

```powershell
python -B Shared/kit.py install "D:\Projects\Example" --profile minimal --entry
```

Review the preview. The optional `--entry` flag adds the [startup link](Installer/Entry.md) once and preserves existing instructions. If the owner prefers a manual edit, omit the flag in both commands and add the link before checking the installation. Apply only the reviewed changes.

```powershell
python -B Shared/kit.py install "D:\Projects\Example" --profile minimal --entry --apply
```

From the target project root, check the version, active rules and project files.

```powershell
python -B "Agent Kit/Shared/kit.py" version
python -B "Agent Kit/Shared/kit.py" rules
python -B "Agent Kit/Shared/kit.py" check
```

## Update a standalone copy

Take a backup and finish active work first. From the extracted release, run `python -B Shared/kit.py update "D:\Projects\Example"`. Check that the preview preserves project-owned files. Repeat with `--apply` after review and run the three checks above. A local edit to a managed file needs reconciliation. A different major version or a legacy flat installation needs a migration plan. A stream import follows the approved stream revision.

## Install from an import

A stream owner maps the released Shared folder to `Agent Kit/Shared/`. After the approved sync, run these commands from the consumer project. Preview first. The second command writes only the new local files.

```powershell
python "Agent Kit/Shared/kit.py" init --profile perforce --name "Example Project" --prefix EG
python "Agent Kit/Shared/kit.py" init --profile perforce --name "Example Project" --prefix EG --apply
```

Add the [entry snippet](Installer/Entry.md) to the root AGENTS.md manually. To delegate that edit include `--entry` in both commands. It preserves existing text. Never import AGENTS.md from another stream. Verify the actual depot before enabling an automated update.

## Project configuration

Choose [minimal](Installer/Profiles/minimal.json), [git](Installer/Profiles/git.json) or [perforce](Installer/Profiles/perforce.json). Alternatively supply a reviewed JSON copy using `--config` instead of a preset. See [the rule catalogue](Rules.md). The Perforce profile asks before an editing-session sync and leaves pre-submit updates manual. These defaults are conservative. Change them only within the project owner's authority.

The studio can require existing rule keys centrally in [Studio.json](Studio.json). Resolve conflicts explicitly. The supplied list requires `testFirst`. A project may strengthen a default or turn an optional module off. New constraints need a deliberate rollout.

Keep custom triggers under `localRules`. For example, a project can add the following object and explain the test in Extensions.

```json
{
  "id": "shared-map",
  "level": "required",
  "when": "Changing a shared room",
  "instruction": "Run the map check described in Agent Kit/Extensions/Rooms.md."
}
```

`rules` reads the live config. No generated project guide needs refreshing. After enabling the inbox or vault views, run `configure` and inspect the preview. Apply only to create missing local support files. To add a missing standalone module, run update from the full distribution. Existing records survive disabling a module.

## Check the result

Run these at the consumer root. In the maintainer tree substitute `Shared/kit.py` for `Agent Kit/Shared/kit.py` throughout the guides.

```powershell
python "Agent Kit/Shared/kit.py" version
python "Agent Kit/Shared/kit.py" rules
python "Agent Kit/Shared/kit.py" check
python "Agent Kit/Shared/kit.py" search "ADR-EG-0001"
python "Agent Kit/Shared/kit.py" feed list --all --days 90 --summary
```

Use the last two commands only when enabled. The inbox is optional. A feed can work without it. The personal state file belongs to the current OS profile and checkout. Shared Perforce logins never decide who can read a note.

Before an authorised submission use `check --change 123` for an owned pending CL with a configured depot, or `check --submit --files ... --description proposed.txt` for exact project-relative paths and a UTF-8 description. Validation returns 0 for success or warnings, 1 for a failed check and 2 for invalid input or operational failures. Check real human approvals, code grouping and actual assets separately. A local check cannot enforce a manual submission.

These tools never sync, stage, submit or edit a stream spec in a user's workspace. The optional doctor uses disposable fixtures. Only run its Perforce tests with a trusted local p4d executable.
