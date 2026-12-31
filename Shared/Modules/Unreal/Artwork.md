# 3D artwork

Assess new and changed 3D artwork during import and setup. Use the brief, target display, camera limits, object scale and intended interactions you already know. Reuse decisions for a group of similar assets. Do not tour the scene or ask the user about each prop.

## First pass

Enable [Nanite](https://dev.epicgames.com/documentation/en-us/unreal-engine/nanite-virtualized-geometry-in-unreal-engine) by default on compatible meshes. Check the target, mesh behaviour and all material slots. Translucency can prevent its use. Masked materials alone do not rule it out. Preserve deliberate overrides and record why Nanite is off. Do not change the look to force compatibility.

Choose the smallest texture that preserves useful detail at the closest intended view. Estimate how many screen pixels the textured part can cover, including zoom, inspection and cinematic shots. Account for UV coverage, tiling and sharing. Judge colour, normal and packed masks separately.

| Intended use | Start here |
| --- | --- |
| Distant detail | 256 or 512 |
| Small incidental prop | 512 |
| Ordinary prop or furniture | 1K |
| Prominent object or architectural detail | 2K |
| Hero asset, close inspection or a nearby surface that needs it | 4K with review |

Treat these as starting points. A floor or wall can fill the screen at close range. Budget for the visible detail of one tile. A repeated pattern may need far less than a unique mural. A mug behind a barrier seldom needs the resolution of a mug shown full screen. Preserve the highest justified use of a shared asset across maps. Prefer a reversible Maximum Texture Size setting and keep original sources.

**Include every source at least 4096 pixels wide or high in the human review**, even when capped. 4K is a deliberate choice. Use higher resolutions only by explicit agreement. Show the source and cap together. A zero cap uses platform defaults. Neither value measures resident VRAM.

List **every distinct mesh over 1,000,000 triangles**, including Nanite meshes. Exactly one million alone does not trigger the check. Also question disproportionate detail below that threshold. A 750,000-triangle fork beside a 20,000-triangle plate warrants a look. A scanned artefact under inspection may justify millions. Ask before reducing flagged geometry. Never decimate or overwrite sources as part of the audit.

## One report per candidate

After layout, before sign-off or sharing each candidate with 3D art, run one statistics pass on the saved revision. Use the installed Kit from the project root. The default scans saved project content under `/Game`, including unused assets.

```powershell
python -B "Agent Kit/Shared/kit.py" artwork audit
```

For a specific experience, use saved map package names and add folders for runtime selections or plugin content. Repeat either switch as needed. Specifying maps or folders replaces the default scope.

```powershell
python -B "Agent Kit/Shared/kit.py" artwork audit --map /Game/Maps/Gallery --root /Game/Exhibits
```

A fresh run starts the selected trusted project in a Win64 UE 5.9 Python commandlet with rendering disabled. It needs working editor modules and PythonScriptPlugin. Use `--engine` for an explicit installation. Project startup code runs. The collector reads saved Asset Registry tags without loading each asset, changing content or saving settings. It does not see unsaved edits. Map mode follows saved hard and soft package dependencies and external actors, excluding engine and script dependencies. It cannot infer dynamically built paths, camera access or actual visibility. Check the chosen scope against the brief.

The collector covers static and skeletal meshes, Texture2D, cube, array and volume texture assets with registry dimensions. It reads source width and height, Nanite input triangles when enabled and reported LOD 0 triangles otherwise. These counts can differ from the original DCC file and the triangles drawn. Missing Nanite counts are gaps even when LOD 0 supplies a warning. Review unusual asset classes and runtime-generated content separately.

For relative warnings, compare meshes of the same kind in the same folder, by the longest local bound in centimetres. Compare the same and adjacent powers-of-two size bands. As a starting heuristic flag at least 100,000 triangles and at least eight times the median of the other peers. One peer suffices. The report lists the peer count. Missing bounds skip only this comparison. Treat isolated assets, unusual scale and weak peer groups with care.

Optionally supply `--context QA/Artwork.json` with existing usage information. A label replaces the folder for that package. Use the same label for similar props across folders and a distinct label for a hero shot. Update labels when the intended use changes. There is no need to annotate the whole scene.

```json
{
  "/Game/Table/Fork": "table props",
  "/Game/Plates/Dinner": "table props",
  "/Game/Table/Mug": "close inspection"
}
```

## Review and reuse

The summary links to `Saved/Artwork/audit-*/Review.md`. Keep it with the candidate revision, saved inventory and report JSON. A fresh run also writes a registry log. Exit 0 means the selected data was assessed, even if decisions are pending. Exit 1 means incomplete coverage. Exit 2 means invalid input or failed execution. Check pending decisions and gaps separately. Use `--json` for local automation. Keep large inventories out of agent context.

Bring the user one batch of outstanding decisions with a recommendation and reason for each group. Include deliberate 4K use, larger sources, dense meshes and Nanite exceptions. Distinguish capped sources from those still allowed full size. The user judges visual quality. Reuse [candidate QA](Testing.md) and focus any follow-up on material changes. No extra screenshot or walkthrough per asset.

Record human decisions in a scoped, indexed [ADR](../../Core/Decisions.md). For accepted exceptions, include the package, intended use, reason, approver and date. Put one plain line `Artwork-keep: <key>` per retained item in an accepted ADR file under `Documentation/ADRs`. Copy the key from the review. Do not mark a pending reduction as accepted. Supersede or remove obsolete markers when decisions change.

The full report retains approved entries. Reuse depends on scope, asset metadata, use label, findings and saved revision. For /Game the revision uses package size and modification time to avoid reading bulk data. Assets without a revision stay pending. Revisit approvals if usage changes outside the recorded data. A snapshot cannot detect later edits.

To recheck decisions without launching Unreal, pass the saved `inventory.json` to `artwork audit --inventory <file>` with the same context. Replay is labelled and only applies to that snapshot. Refresh after asset changes. Do not use replay alone as proof of the current scene.
