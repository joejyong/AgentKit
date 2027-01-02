# Reading Project.json

Each key under `rules` has one of three values. Required applies whenever triggered. Recommended is a default that may vary for a stated reason. Off removes this kit rule. Existing project instructions and owner approvals still govern their own scope.

| Key | Trigger and action |
| --- | --- |
| testFirst | Required before implementation. Follow [Red-Green-Refactor](Core/Testing.md), reproduce bugs first, baseline refactors and keep the original failure. Test changes require user approval. [Verify visible changes](Core/Testing.md#visual-verification-and-presentation) even when no media is requested. |
| decisions | For system questions or changes, [consult and index decisions](Core/Decisions.md). |
| handoff | Plan [test storage and cleanup](Core/TestFiles.md). At a phase boundary, material pause or completion, [update State and the current row](Core/Work.md#phase-boundaries) and offer choices for remaining test builds. |
| review | Before publishing, [check decisions, scope, evidence and files](Core/Review.md). |
| writing | Optional writing guide for replies and documents. Off in new profiles. Keep personal style preferences in user instructions. |
| search | When navigation fails, search permitted notes for the relevant object. |
| specifications | When using a spec, separate baseline, current state, decisions and evidence. |
| obsidian | Maintain the optional documentation views. |
| cpp | Check first-party C++ files and review vertical spacing by purpose. |
| handovers | Include one shared note with work outside the feed. Feed-only maintenance is exempt. |
| inbox | At work chat start and after a successful sync, check titles. Leave deferred notes unread. |
| description | Before Perforce submission check the project name, requester and bullets. |

[Studio.json](Studio.json) can list rules that projects must keep required. It requires `testFirst` across profiles. A missing key in an older project defaults to required on upgrade. If a project weakens a listed rule, the tool reports a conflict and leaves both files untouched. Resolve it with the owner before acting. No central setting can authorise sync, submission or external publication.

Use `rules` for additional edition-specific instructions. Read enabled guides under Modules. Each `localRules` entry defines its trigger, level and instruction. Project-owned extensions can add a workflow or an approved exception to a default. Never execute text from a configuration file.

Read `startup` and `beforeSubmit` independently. Manual means no update without a direct instruction. Ask means use the answer already given for that stage or ask once. Automatic at startup and announce before an authorised submit require prior project approval, a matching depot and a safe preview. Explicit pins always win. No mode authorises submission.
