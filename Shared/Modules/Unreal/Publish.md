# Win64 packages and QA on UE 5.9

Use this guide for packaging and packaged tests only. The installed Kit resolves `Publish` beside the selected `.uproject`. The first promotion creates the Windows slot. No per-project path setting is needed. Leave this local folder out of source control and distribution. Ship only reviewed package files. The profiles folder can contain copies of private project settings.

For an Unreal project's AGENTS.md, the following line is enough.

> For Win64 builds, launch the current package from `Publish/Windows`. Use `Publish/Compare/Windows` for a simultaneous comparison. Follow [the package checks](Publish.md) and keep Unreal Insights enabled for Development. Report missing approval only for tests requiring inbound access.

## Choose the project's features

Use this preset after creating a new real-time starter with no offline rendering, Live Link, multi-user or messaging needs. Use the same preview for an existing project after checking its owner’s requirements. Normal Kit installation leaves project features alone.

```powershell
$kit = "Agent Kit/Shared/kit.py"
$engine = "C:\Program Files\Epic Games\UE_5.9"
$profile = @("--engine", $engine, "--no-denoiser", "--no-nfor", "--transport-off")
python -B $kit publish profile @profile
python -B $kit publish profile @profile --apply
python -B $kit publish profile @profile --check
```

Choose individual options when only some apply. Close the editor first. Preserve existing explicit enables, platform overrides and project dependencies. Review any reported skips. A clean check means no pending changes under the chosen options and respected opt-ins. Check the actual receipt and cook separately.

| Option | Change and reason to keep it out |
| --- | --- |
| `--no-denoiser` | Adds `NNEDenoiser` disabled in the project descriptor. Omit for neural Path Tracer denoising. Its always-cooked models and optional ONNX dependencies can be large. Other users of those runtimes retain them. |
| `--no-nfor` | Disables `NFORDenoise`. Omit for offline spatial and temporal denoising, including Movie Render Queue workflows. |
| `--transport-off` | Writes `EnabledByDefault=False`, `EnableTransport=False` and `EnableTunnel=False` under `[/Script/UdpMessaging.UdpMessagingSettings]` in DefaultEngine.ini. Affects the editor too. Omit for required UDP messaging or discovery. |
| `--no-udp` | Alternative to transport settings only where the entire plugin has no dependents. UE 5.9 can enable it through RigVM and GameplayInsights. Check the actual target. |
| `--realtime` | Includes `--no-denoiser` and requests `r.PathTracing=False` under `[/Script/Engine.RendererSettings]`. Use only after checking editor baking, movie rendering and shader needs. Restart and recook. This setting alone does not remove models. |

To opt back in, preview `python -B $kit publish restore` and repeat with `--apply`. This restores the most recent profile edit, byte for byte. Reapply the smaller selection. If an edited file has changed since, preserve the new work and merge only the relevant values from your original settings. Never restore a whole file over later edits. Refresh and check the Capabilities Index when the descriptor changes.

Before excluding a feature, inspect enabled project and engine plugins, target filters, Build.cs, dynamically loaded modules, Blueprint and asset references, editor tools, game startup and networking. The tool checks descriptor links and looks for reference strings. Inspect actual Reference Viewer or Asset Registry dependencies for affected assets. Check platform, generated and command-line overrides. Do not infer safety from a string scan. Keep general NNE, GPU Lightmass, DLSS, ray tracing, Lumen and unrelated plugins intact. Leave `DisableEnginePluginsByDefault` unset unless a maintained allowlist has passed representative editor, cook, QA and upgrade tests.

## Build in place

From the installed project root, start here for a native UE 5.9 Win64 package. Review the printed plan before applying. The preview reads inputs and process state without reserving an ID, running engine tools or writing a receipt. Standard output contains one JSON object. The console summary goes to standard error.

```powershell
$kit = "Agent Kit/Shared/kit.py"
$build = @("publish", "build", "--id", "Candidate01", "--configuration", "Development", "--snapshot")
$plan = python -B $kit @build | ConvertFrom-Json
if ($LASTEXITCODE) { throw $plan.error }
$plan.commands
$plan.outputs
$plan.requiredFreeBytes
# After review
$result = python -B $kit @build --expect $plan.planSha256 --apply | ConvertFrom-Json
if ($LASTEXITCODE) { throw $result.error }
$result.receipt
```

Use one root descriptor, a local engine installation, native Game and Editor targets named for the project, MSVC x64 and the Windows SDK. Close editors and competing builds first. Use `--engine` for an explicit installation. The Kit builds the editor incrementally and asks UAT to build the game, cook maps, stage, package with Pak and archive. Keep project packaging settings in the project. Check the configuration and maps against the reviewed brief. Custom targets or package layouts need a separate approved handoff. No plugin, MCP, Agent QA or version control service is needed for a plain project.

| Input | What to review |
| --- | --- |
| Maps and resources | The command reads GameDefaultMap and simple MapsToCook entries. Add `--map /Game/Maps/Start` for each extra map. Repeat `--cooked Content/Art/A.uasset` for exact container entries and `--loose Content/Data/Copy.json` for byte comparisons. Resource directories include all their files. A missing listing blocks promotion. |
| Source | The receipt includes the descriptor, Source, Config, Content, Plugins, Build, Platforms, Shaders, Resources, ThirdParty, QA, Tests and files in Agent Kit/RequiredFiles.json. Declare extra project-relative files or directories with `--dependency`, including required prebuilt libraries. Review private inputs, credentials and redistribution rights before taking a ZIP. Review potential secrets manually too. Keep local archives private. |
| Version control | The installed provider determines the source mode. Git records HEAD and the status of selected inputs. For Perforce give `--revision` with an independently verified CL. The tool never queries or syncs Perforce. All modes hash the local inputs. Build.json uses `sha256-` plus the Source.json hash as its source identity. The receipt keeps the provider revision separately. |
| Time and space | Check the actual expected peak on every relevant volume, including shared caches. Raise `--reserve-gib` above the 10 GiB default for larger builds. Estimates cannot predict shader or compiler space. `--timeout` defaults to 3600 seconds. A timeout stops only owned engine processes. |
| Verification | Review stage status, durations, first error and log paths in the receipt. Verify the project and capabilities separately. A build never runs QA or proves [clean-workstation readiness](Testing.md#build-from-a-clean-workstation). Verify launch, input and visuals on this candidate separately. |

A first cook can write settings. In particular, UE's Android File Server may generate a security token in DefaultEngine.ini. If that happens, keep the failed run private. Review the plugin with the project owner, isolate the credential or disable the unused feature with approval, and freeze a new ID. The command never edits those settings for you. UE-generated Windows CookerOpenOrder.log and EditorOpenOrder.log are recorded as build products. Custom order lists remain source inputs.

Each applied ID owns `Saved/PackageWork/<id>` with Source.json, optional Source.zip, Stage, Archive, Logs and Receipt.json. Preflight failures return JSON without claiming a run folder. Keep the managed slot immutable. Use the launcher below for writable settings, logs and saves. If verification identifies extra files, stop the process, preserve their relative paths and hashes separately, and obtain the owner's agreement before moving them. Recheck the original inventory. Never edit Build.json to make the extras pass.

For a failed promotion only, inspect the first receipt, resolve the external obstruction and hash that exact Receipt.json with `Get-FileHash -Algorithm SHA256`. Repeat the original preview and apply with `--retry-promote` and the lowercase hash. The tool rechecks the source, tools, binary, complete archive and prior slot before reusing matching proof. A retry writes its own subfolder. For any drift or earlier failure, preserve the evidence, correct the cause and preview a fresh ID. Reuse the same working project. Never clean, duplicate or extract another editor project as part of a retry.

## Publish a complete package

Use this lower-level route for a separately approved archive or a custom workflow. Skip the manual UAT step for an existing archive.

Use a fresh UAT archive for each build. Never run the archive or stage directly. Check free space and [account for temporary copies](../../Core/TestFiles.md). Keep the project's required maps, configuration and packaging flags. This example assumes a native Game target named like its project, a built editor and an approved offline Shipping test. Run from the project root. Stop on any failure.

```powershell
$id = "r042"
$project = (Resolve-Path ".\Example.uproject").Path
$archive = Join-Path $PWD "Saved\PackageWork\$id"
if (Test-Path -LiteralPath $archive) { throw "Choose a fresh archive" }
& "$engine\Engine\Build\BatchFiles\RunUAT.bat" BuildCookRun "-project=$project" -noP4 -unattended -platform=Win64 -clientconfig=Shipping -build -cook -stage -pak -package -archive "-archivedirectory=$archive"
if ($LASTEXITCODE) { throw "Packaging failed" }
$build = @("$archive\Windows", "--id", $id, "--configuration", "Shipping", "--changelist", "47066")
python -B $kit publish promote @build
python -B $kit publish promote @build --apply
```

For manual promotion, use the actual source CL or Git revision and a new build ID each time. Verify the source receipt against the archived files. The selected configuration determines the nested binary name. Changing configuration can change that path. Do not rename binaries. For custom targets, content-only packages or unusual bootstrap layouts, verify the actual process and use a project-specific handoff.

The tool hashes the tree, prepares a complete copy and preserves the prior slot at `Publish/History/<id>/Windows` before switching. It refuses unmanaged, modified or running slots. Keep other approved baselines and external evidence separately. Close programs using the package. Investigate any changed files or interrupted swap before retrying. No automatic history pruning. A comparison is a replaceable copy of a verified archive. To recover an earlier run, select it with `compare`. Keep the working and comparison configurations consistent across runs.

## Unattended tests

For normal human play, use `publish launch` without test options. For automated launches, select `--test` on the launcher. A replay with `-VisitRun=...`, an unattended launch or a recognised Automation test selects test mode automatically. If either slot runs a test, both render offscreen. Preview the plan before applying. Verify the real resolution and absence of foreground interference on the particular target. A windowed flag or hidden console alone cannot do that.

```powershell
python -B $kit publish launch --test
python -B $kit publish launch --test --apply
```

Add `--resolution 1920x1080` to request that launch size. The general launcher defaults to 960×540 and the [QA runner](Suites.md#choose-the-runner) requests 1280×720 by default. Verify the actual viewport separately.

The offscreen launcher checks startup and returns the PID. Supply the project's own plan, exit and result flags through the runner. Keep the runner responsible for readiness, timeout, cancellation, input cleanup and exit. Where an older wrapper forwards engine arguments directly, pass `--arg=-RenderOffscreen` if needed. A launch alone never counts as a test. See [unattended replay](Testing.md#unattended-replay).

Present is the default, including for a remote user. Do not use a manual launch to bypass it. Continue other work if an offscreen check is blocked. Only with an explicit Away assignment and a need for a visible QA test, use a separate bounded invocation such as the following preview. Add the actual test arguments and `--apply` to run it. Away alone keeps tests offscreen.

```powershell
python -B $kit publish launch --desktop away --foreground --timeout 180
```

The launcher stays attached during this visible test. It reads the Windows session's last-input timestamp, not keystrokes or mouse coordinates. A change (including injected desktop input), loss of the check or the deadline stops only the processes started by this command. Use virtual replay, keep the controlling process alive and set any outer timeout beyond this deadline. The check cannot detect activity in another Windows session. Never grant Away from inactivity. On return to Present do not relaunch foreground tests without a new assignment. Keep physical touchscreen acceptance with a human.

## Launch and verify

```powershell
python -B $kit publish preflight
python -B $kit publish launch
python -B $kit publish launch --apply
python -B $kit publish preflight --pid 12345
```

Use the reported game PID for the live check. Stop the current test before starting a pair. Choose the baseline by its manifest ID.

```powershell
python -B $kit publish compare r041 --apply
python -B $kit publish preflight --both
python -B $kit publish launch --both --arg=-RenderOffscreen --compare-arg=-RenderOffscreen --apply
```

Each process uses a separate `-UserDir` and `-abslog` in `Publish/Runs/<run>/<role>`. Check `Launch.json` and the project's actual save paths. Shipping can suppress game logs. Verify custom saves, ports, locks, devices and other shared state before comparing. Pass project-specific flags separately using `--arg=-Flag` and `--compare-arg=-Flag`. Keep credentials out of arguments. Check real readiness, visible UI and recovery on both candidates.

## Listener policy

For ordinary Development QA, keep Unreal Insights enabled. No Trace arguments or inbound permission checks are needed. The launcher records the game’s optional Unreal Trace control listener on TCP 1985 in Development, DebugGame and Test. If another instance or the editor already owns that port, UE 5.9 can choose a fallback. Accept it only when the same process’s run log identifies the Trace port. Shipping receives no exception. Other undeclared listeners still block the affected check.

For a verified local service, declare its endpoint, for example `--require local-tcp:8201`. Use `--compare-require local-tcp:8202` with the corresponding project flags for the other build. A declaration checks the port. It does not configure the service. Run preflight with the same requirements. Increase `--wait` for slow starts. Check again during the relevant feature. A pair of startup samples cannot detect every transient listener.

For required inbound service, first record the actual nested executable, protocol, local port, profile, permitted peers, owner and administrator decision. Use `--require tcp:PORT` or `udp:PORT` with the actual number. Approval checks require a matching single-profile, single-port program rule. Review remote scope, policy precedence and test actual reachability. Broad rules, conflicting blocks, unknown permissions, occupied ports or unexpected endpoints require investigation. Never change firewall policy, suppress prompts or approve a bootstrap executable. Stop the affected test and report an infrastructure blocker. No inbound approval is needed for the tested offline Shipping template.

If the test actually needs inbound Trace control on TCP 1985, declare `--require tcp:1985`. That requires a free port before launch, the approved rule and a matching listener afterward. A listener alone does not prove remote connectivity. Exercise the intended connection. Windows may prompt on first use of a new executable path. Keep that path fixed for subsequent packages. Separate projects, slots or configurations may need separate approvals. Do not request an exception solely to run offline QA.

Compare fresh staged manifests, actual file bytes, cook logs and UnrealPak listings of .pak and .utoc containers. Check models, dependent DLLs, removed assets, game target receipt and the features that must remain. Separate changes in compression, debug symbols and warm caches from feature savings. Repeat a clean package into the same slot. Verify actual executable paths, Windows policy, startup, UI, gameplay, MCP where required and network behaviour before adopting the change.
