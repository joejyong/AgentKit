---
type: decision
kind: architecture deviation
status: proposed
authority: supporting
retrieval: normal
project: <project name from Project.json>
workstream: <exact workstream, omit if project-wide>
feature: <shared feature or body of work, omit if unnecessary>
owner: <person responsible for this scope>
scope: <exact affected object or file>
rule: <standard rule ID>
rule-revision: <revision>
updated: YYYY-MM-DD
expires: YYYY-MM-DD
evidence: <link or reference to the comparison or planned test>
summary: <decision and scope>
---

# ADR-XX-0000. <Name the scoped departure>

## Developer justification

- Developer: <name of the developer who made the decision>
- Date: YYYY-MM-DD
- Source: <review or other traceable decision reference>
- Standard: <the applicable standard and comparable implementation>
- Choice: <the specific departure the developer chose>

> <The developer's explanation of the constraint and why the alternative fits better than the standard>

## Analysis and verification

Separate the agent's recommendation from the explanation above. Record the trade-off, test, evidence and limits. Label predictions as untested. Link the parent decision and topic. State when to reconsider the departure.

Identify each independent decision with a distinct source reference and affected scope. If wording varies across cases, add short, reviewed `choice-key` and `reason-key` values to the header only when the alternative and rationale genuinely match. Never replace the original explanation with those keys. Delete any unused placeholders.

Keep this proposed while the developer's reason or any required approval is missing. Once the decision is confirmed, remove these instructions, set status to accepted and authority to canonical, and update the indexes.
