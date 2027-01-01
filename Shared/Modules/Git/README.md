# Git

After staging, run `python "Agent Kit/Shared/kit.py" check --staged` from the project root. This exports the complete index to a temporary directory. Allow space for the checkout. For a project nested in a larger repository, use `check --copy` with its folder in a clean export. Follow [workstation verification](../../Core/Review.md#reproduce-the-project-on-another-workstation).

Check `git rev-parse --show-toplevel`, `git status --short --branch`, remotes, upstream, `git diff` and `git diff --cached`. Inspect untracked files separately. Preserve the user's index, worktree and in-progress operations.

Use the approved branch and integration workflow. Follow the project's update policy. Never discard work to get a clean tree. Separate fetching, integration, staging, committing, pushing, opening a review and merging. Only perform authorised operations. Identify exact paths, check staged content and verify the resulting commit and remaining changes.

If shared handovers are enabled, include the note with the commit. Its stable note ID avoids referring to its own future commit hash. Review manual gaps with `git log`, then link the original revision in a retrospective note. Keep local editor preferences and build products out of version control.
