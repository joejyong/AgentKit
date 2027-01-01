# Perforce

From the project root use the team's P4CONFIG in the current shell. Check `p4 info -s`, `p4 login -s`, `p4 where AGENTS.md`, `p4 opened ...` and pending changes for this client. Confirm the requested human, project, depot and client root. Stop affected writes on mismatch. Preserve unrelated edits and unsaved packages. Never change global settings.

## Refresh policy

Follow the active startup and pre-submit modes independently. A pin wins. With permission, preview `p4 sync -n ...` in the project root. Compare incoming work to local changes, scoped `p4 reconcile -n` results and unsaved work. If safe, run `p4 sync -s ...` once, then `p4 resolve -n ...`. Never force. Ask the owner about ambiguous merges. On failure stop dependent work and report it. Reread changed guidance and check the enabled inbox after successful sync.

An automatic mode requires an approved depot and exact mapping. Before submission in announce mode say “Syncing <project> to the latest changes before submitting.” The installer and tools never run a sync or a submit for you.

## Publish

Check project dependencies with `kit.py check --change N`. Review new, ignored and locally edited inputs against the depot and this change. For a clean build, use a separate authorised client at the target revision with the proposed files applied, then follow [workstation verification](../../Core/Review.md#reproduce-the-project-on-another-workstation).

Use a numbered change with explicit paths. Review `p4 opened -c N`, new files, required inputs, the diff, generated exclusions and the final description. When enabled, place the shared handover in the same change. Verify the actual submitted ID and remaining pending work using Perforce. A change can be renumbered.

## Description

Use the exact project name between literal double asterisks. On the second line give the human requester. A shared login cannot identify a person. Leave a blank line. Start each change with a literal `* `.

```text
**Example Game**
Alex

* Restore the selected room after a cancelled transition.
* Cover cancellation in the travel test.
```

A manual submit can be reviewed later. Use the original submitted number when recording a retrospective handover. Never infer the design owner's approval from a changelist.
