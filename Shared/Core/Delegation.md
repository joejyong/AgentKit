# Who decides and who checks

## Team size and ownership

Respect the requested team size. For solo work, do not spawn other agents or delegate to them. Local scripts, builds, test runners and bounded parallel processes remain available. Keep any required independent review pending for its reviewer.

Delegate only when authorised. Give each specialist an independent scope, a narrow question, the necessary inputs and an observable outcome. Name one owner per file or output and keep write scopes separate. Ask for a short return covering changes, tests, evidence, risks and blockers. The lead owns integration and verifies the combined result.

## Resolve the choice once

Check the current request, the [decision covering this case](Decisions.md), any later correction and the evidence for this revision. Keep approved behaviour distinct from a proposal or an earlier project’s precedent. Apply the following choices without asking the requester to classify each instruction.

| Situation | Response |
| --- | --- |
| The answer is settled or the choice is routine and within scope. | **Decide and proceed.** Apply it. If someone is waiting, point them to the source. |
| An important, reversible choice falls within the assignment. | **Decide and report.** Test it. Explain what changed, why, the observed effect and what to review next. |
| A choice crosses a boundary, affects another feature outside the brief, changes the intended experience or has a consequential gap in authority. | **Ask first.** Give the decision owner a recommendation, alternatives and their effects. Continue independent work. |

For example, a balance brief can cover a shorter collection time. Making an earned item free changes the progression rule. Check who owns that rule.

Agents can own focused tests, defect reproduction, fixes and behaviour-preserving refactors within scope. A change to a test or its acceptance criteria needs [the user's approval](Testing.md#protect-the-test). Passing checks cannot settle visual decisions or approve the full user experience.

## Involve the right person

If you work directly with the requester, take an unresolved choice straight to them. In a team, use the person already authorised to decide. Pick one contact to return the answer. Passing on a message does not grant approval.

For a choice that remains open, use [one written question](Decisions.md#open-decision-records). Link the original request, exact revision, evidence, disagreement, owner and next comparison. Say which action waits. Send the same link to anyone involved. Confirm the recipient can open the original evidence, especially across devices. Flag a missing original immediately.

Record who decided, when and what it covers. Check that the answer still applies before acting. Confirm receipt when another person is waiting. A queued message, an expired request or the owner being away cannot settle a choice.

## Spend review time where it helps

Name the failure a second person could catch and how they would check it. Prefer an existing qualified peer. If needed and permitted, ask one fresh reviewer to examine just that evidence. A co-author can investigate but cannot provide an independent sign-off. When a required review is unavailable, hold the affected sign-off and continue safe work.

Follow the [agreed review scope](Testing.md#visual-verification-and-presentation). If the owner is away, keep unresolved choices open.
