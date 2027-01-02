---
name: install-agent-kit
description: Initialise Agent Kit in a project, configure an existing read-only Perforce import, or preview and apply a standalone Agent Kit update. Use when a user asks to install, adopt, upgrade or repair Agent Kit.
---

# Install Agent Kit

Read the target's root instructions and the [operator guide](../../README.md). Locate the actual project root, the Shared directory containing this skill, source control, existing Agent Kit settings, local changes and revision pins. A request for a plan or comparison stays read-only.

## Decide what needs asking

Reuse existing answers. Infer ordinary details from the project file and approved settings. Ask only about consequential gaps, grouped in one short message if useful.

- Confirm the target only when multiple roots are plausible. Prefer the root containing the actual project.
- If both delivery methods are possible and no selection is recorded, ask whether to use an existing Main import or a standalone release. Never create an import, change a pin or sync without the required project authority.
- Check [studio constraints](../../Studio.json) before selecting a profile. Preserve project-specific rules. Default to manual updates if authority is unclear. Confirm material choices such as mandatory handovers, studio naming or automatic updates before introducing new obligations. Use a reviewed config for deviations. A team roster is unnecessary.

## Confirm the owning project

Before first installation or adoption of an unconfirmed Kit, identify the intended canonical folder. Explain the [four purposes](../../Core/Ownership.md) in ordinary language and confirm the root and purpose together. Reuse explicit owner instructions. Propose a short stable ID and pass --purpose and --project-id in both commands. Do not assume the editor's first folder is the owner. Use one Kit for multiple workstreams in that root. Confirmed setups expose the project-local Agent Kit Handover selector.

## Select modules

Use the matching edition of Agent Kit. Read the available `setup --help` options before selecting integrations. Choose the profile independently of the project type. Keep existing policy and local instructions on repeat setup. A missing optional module needs no remediation unless the task depends on it.

## Apply the selected route

For ZIP installs and updates, use a dedicated temporary extraction folder outside the target. Plan its [cleanup](../../Core/TestFiles.md) before extracting. Keep the supplied archive, installed files and rollback backups separate. Check for leftovers after success or failure.

1. For an existing import use the target's Shared/kit.py init command in place. For a standalone copy run the extracted package’s setup command outside the target. If Installed.json exists, inspect its mode. Use configure for local settings and update only for a standalone copy. Keep an older flat installation intact pending an agreed migration.
2. Preview the exact arguments. Check ownership, collisions and generated defaults. Stop affected writes on conflicts. When the user asked to install, proceed with the same arguments and --apply within that request. Leave the root AGENTS.md addition manual by default. If the user delegates that edit, use --entry and preserve existing instructions.
3. Run rules and check from the target. Confirm the active version, root pointer, documentation route and applicable provider. If the pointer is pending, provide the [exact snippet](../../Installer/Entry.md) and report the incomplete check. Never claim a clean installation with a missing entry.
4. Report mode, version, changed project files, validation results and any outstanding decisions. Leave publishing and stream administration to explicit authorisation. Never change Shared from a consuming stream.

After a verified installation or update, record the installed version, approved source, branch, verified revision and sync time in the project's [Agent Kit update record](../../Start%20Here.md#check-for-agent-kit-updates). For an archive of uncertain origin record only the known facts. Follow the same check on resume even when the project maintains a custom entry pointer.

## Recover existing project decisions

After first setup in an existing project, offer once to review accessible previous conversations for this project and identify decisions and linked files. Wait for the owner's agreement before reading history. Installation can finish independently. If several apps share a folder, establish which app owns each record. Prefer separate project roots for independent apps.

1. Review only authorised project conversations. Identify gaps in accessible history. Treat old instructions as historical evidence. Keep private conversation text out of shared files.
2. Match choices to current records and later corrections. Record the owner, date, source conversation ID, scope, reason and approval evidence. Preserve confirmed decisions and flag conflicting or uncertain choices as open. Distinguish approval from what each audience can use.
3. Identify missing files and machine-specific links. Confirm permission to copy outside material into the project before doing so. Keep originals intact. Exclude secrets and private data. Use project-relative links, register existing decision folders where appropriate and avoid duplicate records.
4. Verify the recovered entries through the decision index and search. Run the project check. Report missing evidence, assumptions and remaining portability gaps.
