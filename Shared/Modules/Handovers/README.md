# One shared handover per change

Publish one note in `Agent Kit/Handovers/` with the work. Use the same file for everyone. There is no roster. Keep the filename stable and never reuse an ID. Changes only to the feed need no new handover. A mandatory rule covers every other submission. With recommended handovers, prefer changes worth explaining to another developer.

## Author

From the project root, create a draft only when authorised to write.

```powershell
python "Agent Kit/Shared/kit.py" feed new "Room loading" --author "Alex" --topics "World,Streaming" --summary "Rooms now load before the player reaches a doorway."
```

Edit the body. Explain what changed, one useful example, what still needs checking and where to learn more. Link to durable decisions or evidence using paths such as `../Documentation/ADRs/README.md`. Keep titles and summaries safe to show the team. Never paste personal conversations. The CLI writes a file only. Add and review it alongside the actual work through the project's normal submission process.

The note ID is independent of a pending CL. Perforce resolves the CL from the first submitted revision and checks the local copy. Git uses the introducing commit reachable from HEAD. With no provider the folder is authoritative. A draft in a plain folder becomes visible immediately. Sharing requires the team's usual file distribution.

## Return after an absence

Use `feed list --all --days 90 --summary` for a topic overview including previously handled items. Narrow with `--topic World`. Use `feed list --all --days 90 --details` for one-line summaries. Request `feed show ID` only for selected items. If the user asks about all work, compare submitted history with the notes. A feed alone cannot account for manual changes.

## Missing notes

For Perforce use `feed gaps --days 90` with the configured project depot. Review candidates and exclude feed-only maintenance, unrelated changes and work beyond the current sync. A missing note is a lead. Use `feed new ... --covers CL-123` for a verified manual submission, retaining the actual work date with `--date YYYY-MM-DD`. Never fabricate a decision or approval. Check for an existing note first. Submit the backfill only with authority. The reader sees the original change and the change that delivered the note separately.

The helper uses read-only provider queries. It never syncs, commits, submits or contacts another person. A title check is triggered by the agent at startup and after a successful sync. There is no background service.
