# Decisions and open questions

Record a choice that a future change could accidentally undo. Examples include a behaviour, an owner, an approval boundary or a setting for one placed asset. Put measurements and routine fixes in the task.

For [delegated decisions](Delegation.md#resolve-the-choice-once), resolve the question at the first point with sufficient authority and evidence. A reviewer can add contrary evidence to the same record. Agreement between reviewers cannot expand their authority.

## Before changing a system

Use the [directory](../../Documentation/ADRs/README.md) and project rules to find the current decision. Trace who creates, writes, reads and releases state. Check restart, cancellation, travel and cleanup where relevant. Verify current code, assets and observed behaviour. Explain how to extend the existing owner or why another is needed. Identify effects on other users. Use the same process for optimisation and compare measurements under equivalent conditions.

## File once

1. Use the smallest scope covering all affected users. Extend an existing ADR with a named heading when it owns the choice. Otherwise copy the [ADR template](Templates/Decision.md) under `Documentation/ADRs/<Topic>/`. Use the configured prefix and next free four-digit number across topics and pending changes. Keep the ID stable in the filename, title and index.
2. Record the choice, reason, owner, date, approval source, exact scope and limits. Give a section its own status when necessary. Link implementation, editable settings and evidence. Keep long detail there.
3. Link the exact entry from the topic README under searchable names. Point every affected topic and task back to that entry. Add new topics to the directory. Update affected requirements and checkpoints.
4. Hide the current handover. Find the decision by object name and follow it to the details and back. Repair any gap. An approved design can still await implementation, tests and human acceptance.

## Open decision records

Check [open decisions](../../Documentation/ADRs/Open.md) for duplicates. Use an `Open` heading in the owning ADR or a short independent record with `status: open` and `authority: supporting`. Give the question, date, owner if known, source and one next comparison. Link exactly that heading or record from the topic and open list. Keep the question in one place. Preserve adjacent accepted rules. Flag relevant questions when starting related work. Keep working within existing authority.

For example, “Should a retry keep unsaved selections?” can remain open while an approved timeout fix ships. Compare one retry after a disconnect with one after cancellation. The handover can point to that question.

For a separate question, the validator also recognises `ODR-XX-0001-name.md` under a decision topic or `Documentation/ODRs`. Use a matching title, owner, scope, authority, summary, updated date and explicit status. Keep the same topic and open-list links. Preserve existing IDs. When looking up a decision, the precise section controls even when a search returns the parent.

| Status | Effect |
| --- | --- |
| open | A question worth resuming. No answer chosen. |
| proposed | A specific answer for review. Name the decision owner. |
| accepted | The owner agreed within recorded limits. Preserve the approval source and date. |
| superseded | Retain the original reason, link both ways and identify what still applies. |
| closed | Preserve the reason an idea was dropped. |

When an open question changes status, update its heading or local status, topic and references. Remove its row from the open list. Preserve the original question, ID and history. For mixed records the section controls. Keep searchable headings stable or repair anchors. Never infer approval from a submit, a test, a note or working code.

## Company, project and workstream standards

For a shared design decision, choose the narrowest scope that covers its users. A company rule carries across participating projects. A project can override an explicitly overridable parent for its own users. A workstream can narrow that choice within the same project. Other rules and sibling workstreams retain their applicable defaults.

For a machine-readable standard, use the [standard template](Templates/ArchitectureStandard.md) in the project's ADR directory. Keep `scope` readable and set `scope-level` to `company`, `project` or `workstream`. Name the exact project for the latter two and the exact workstream only for the last. Give a stable `rule` and positive integer `rule-revision`. Name the applicable parent ADR and its exact revision when overriding a rule. Include the developer's justification and the decision owner's approval source. An approved child can vary only a parent explicitly marked `overridable: yes`. A workstream can inherit directly from the company when no project override exists.

Use `kit.py standards` for project defaults, or add `--workstream` for one named scope. The command reads eligible local ADRs plus the installed company default for `scene-owner`, revision 1, ADR-ASL-0023. It shows the governing chain. Keep other shared company decisions under version control in the participating handbook. The tool does not synchronise workspaces. A conflict or changed parent requires review. An open proposal never grants authority.

Record a single departure in the [deviation template](Templates/ArchitectureDeviation.md). Give its workstream and, where useful, the narrower feature. When two independent decisions in the same body of work choose the same alternative for the same reason, suggest a team review. Give links, outcomes and a proposed comparison. Preserve each developer's original explanation. A review can leave exceptions local, consolidate a repeated implementation, or lead to a new approved ADR. Until then every existing limit still applies.

## Constraints and exceptions

For adopted architecture standards, recommend the applicable standard first. A developer who chooses a different design must explain why it fits this scope better. Before acting, use the [architecture deviation template](Templates/ArchitectureDeviation.md) to record the named developer's decision, their own explanation and a traceable source. Keep the agent's comparison distinct. An option selection or inferred rationale leaves that choice open. Do not request another decision when an existing approval and justification cover the exact case.

Project constraints bind their users. Vary only explicitly overridable defaults. Record the parent and version, exact scope, reason, permitted approver, date, evidence, limits and expiry or review trigger. Link parent and exception both ways. Siblings keep the default. If rules conflict, ask the owner about that action and continue independent work. A later date alone does not settle authority.
