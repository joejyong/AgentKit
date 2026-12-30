# Test builds and temporary files

The agent running a test accounts for its files, including failed and interrupted runs. One task owner combines the results and asks the requester once.

## Before writing

- Reuse a suitable build when possible. Before a large copy, cook or test, compare free space on each drive with the expected peak, including parallel work. If space looks tight, reduce the run or pause that write and warn the requester. Leave unrelated files alone.
- Use a separate folder per run. Note the purpose, owner, revision and locations in the task, including external outputs. In a mixed folder, record what existed first. Announce large builds and where they will go.
- Use a managed temporary directory that cleans itself up for disposable scratch such as installer extraction. Put evidence and any build someone might try or compare outside it.

## After testing

Close your own writers and verify scratch cleanup. Each worker reports the builds and copies it created, their paths and measured sizes. If interrupted, leave this information in the [current task](Work.md#record-the-outcome) and revisit it on restart.

**Protect first.** Set aside existing work, tracked or active files, shared caches, deliverables, saved games, backups, designated baselines and their dependencies. Preserve evidence such as captures and failure logs. Check references and scripts. An ignored folder is no proof of ownership.

**Measure this run.** Total eligible files per drive. Count nested outputs once. Skip links, junctions, shared data and uncertain files. Report unknown sizes separately. Use MB or GB and label logical file totals as estimated savings.

**Offer a choice.** If nothing remains to decide, skip the question. Honour existing instructions within their exact scope. Otherwise use one native multiple-choice prompt, or list the choices in chat. Name the builds, show savings for each option and allow a different selection. Omit irrelevant options.

For example, this run produced a 4 GB baseline candidate at `Tests/812` and an independent 8 GB retry at `Tests/813`. Captures and logs are safe outside both.

**Which builds should I keep?**

- Remove both test builds and recover about 12 GB.
- Keep revision 812 and its dependencies. Remove the retry and recover about 8 GB.
- Keep both and recover 0 GB.

No answer means keep the files. Record the pending choice, paths and sizes in the task. Continue unrelated work.

## After the choice

Recheck paths, ownership, contents, references and active users. Leave changed or uncertain files alone. Remove only the authorised selection. Never clear a parent tree by default, force a deletion or bypass a refusal.

Verify what disappeared and check the retained baseline and evidence. Record the decision and report the amount removed, what remains and why. Compare free space per drive where possible. Other writers can affect it. For blocked cleanup give the path, remaining size, actual error and next safe action.
