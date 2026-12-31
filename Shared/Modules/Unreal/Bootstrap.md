# Set up a UE 5.9 project and editor MCP

Use the full distribution or an installed Kit that includes the Unreal module. Setup reads the installed engine and writes only on `--apply`. It never starts a build, launches an editor, changes Codex trust or edits a global config. Close the target editor first. Review existing work and keep a backup before updating a project.

For a new real-time game or an offline exhibit, review the [optional Win64 package settings](Publish.md) after setup and before the first cook.

## Preview and apply

Choose an existing folder. For a blank C++ project, supply a module name starting with a letter and containing up to 20 letters, digits or underscores. Use a name distinct from engine modules and language keywords. The folder can already contain the Kit, its launcher and archive, project instructions, local agent settings and source control metadata.

```powershell
$kit = "Agent Kit/Shared/kit.py"
$target = "D:\Projects\Example"
python -B $kit unreal $target --create Example
python -B $kit unreal $target --create Example --apply
```

The preview identifies the verified engine folder, build, discovery source, changed files and proposed port. To require that exact port, add `--port` with the reviewed number to the apply command. If another program claims it, setup stops.

## Choosing UE 5.9 on Windows

1. Supply `--engine "D:\Engines\UE_5.9"` or its `Engine` subfolder to select an installation explicitly. If validation fails, setup stops at that path.
2. Otherwise setup reads the current user's Unreal Engine Builds registry entries, machine-wide UE 5.9 registrations and Epic Games Launcher records. It supports the current per-user `installations.jsonl` log, its backup during replacement and the older `LauncherInstalled.dat` list. It ignores removed, incomplete and add-on log entries. Registrations that resolve to the same location count once.
3. If no registered candidate passes validation, try `%ProgramFiles%\Epic Games\UE_5.9`. Each candidate needs a matching `Engine/Build/Build.version` and the two default MCP plugin descriptors. No registry values or Launcher records are changed.

Double-click setup or `kit.py setup --confirm` asks once for a choice when there are multiple usable installations, or for a path if none is usable. Press Enter to cancel. Unattended setup, preview and `kit.py unreal` report the problem and exit before changing the project. Repeat with the appropriate `--engine` value. An engine or plugin metadata change during confirmation invalidates the preview.

This selects the engine for setup. It does not change Windows file associations or rewrite an existing project's engine version. Plain Kit installation and plugin indexing need no engine lookup.

For an existing project, omit `--create`. Setup looks for one descriptor directly inside the chosen folder. Use `--project Example.uproject` when several are present. These descriptors share the folder's config files, so give each active project a separate folder. Setup preserves source and content. Repeating `--create` on the same generated project also preserves subsequent code changes.

```powershell
python -B $kit unreal $target --project Example.uproject --plugin "D:\Approved\ExampleTools\ExampleTools.uplugin"
```

## What changes

- A new project gets a runtime module, game and editor targets, an empty Content folder and startup settings for `/Engine/Maps/Entry` and `/Script/Engine.GameModeBase`. The blank project has no application behaviour or custom level.
- Setup checks the installed 5.9 version and the default engine descriptors for `ModelContextProtocol` and `AllToolsets`. It adds missing editor-only references to the project. Review explicit disables, incompatible target filters or conflicting local copies with the project owner.
- `Config/DefaultEditorPerProjectUserSettings.ini` gets the section `[/Script/ModelContextProtocol.ModelContextProtocolSettings]` with `bAutoStartServer=True`, the assigned `ServerPortNumber` and `ServerUrlPath=/mcp`. `Config/DefaultEngine.ini` gets a loopback listener override for this port only.
- `.codex/config.toml` gets `[mcp_servers.unreal-mcp]` with `url = "http://127.0.0.1:PORT/mcp"`, using the same port. Python 3.11 or newer can validate existing TOML and append the missing section. Python 3.10 handles empty files and the standalone entry it creates. Review other existing TOML with a newer interpreter.

Matching entries stay intact. Setup stops on conflicting settings, malformed files or a required read-only change. It checks the current platform's saved editor settings as well as project defaults. Treat the chosen port and local Codex settings as workstation-specific. Review the diff before sharing project files.

## Select local plugins

Repeat `--plugin` for each approved folder or descriptor. Review the plugin source, build scripts, instructions and dependencies first. Setup copies files without running the plugin. A later build or editor launch can run its code. Include required dependencies explicitly.

Each selection must contain one top-level descriptor and source build rules for each declared module. Setup adds a project reference and copies the descriptor, Source, Content, Config, Resources and Shaders into `Plugins/<name>`. It also retains public entry guides, the optional `AgentContext/Capabilities.json` (or the older `Docs/AgentContext/Capabilities.json`) and its declared guides and inputs. Additional inputs must be supported documentation or data files, or already included source files. Missing or unsafe declared paths stop setup.

Setup skips hidden items, generated folders and caches. It refuses links, nested descriptors, binary-only plugins, duplicate selections and differing installed copies. A matching installed copy is reused. Select an existing project's own descriptor to enable an already installed source plugin in place.

Each new plugin gets one preview line with its descriptor, source, file count and SHA-256. Compare this digest between previews. It covers every copied file in sorted project-relative path order. Each entry contains the UTF-8 path with forward slashes, a zero byte and the raw 32-byte SHA-256 of the file.

### Include reviewed extras

For the optional [Agent QA suites](Suites.md), select the reviewed plugin’s AgentContext/Install.json.
Only the AgentQA provider can additionally pin Tools/agentqa.py, Tools/qa_suite.py, Tools/encode.py
and Tools/schemas.json. They are copied without execution. A normal project does not need this
plugin. An explicit QA run executes the installed adapter, so review its origin and contents first.

When a source plugin needs a specific vendor DLL, host source or extra documentation, review the provider's `AgentContext/Install.json` (older plugins may use `Docs/AgentContext/Install.json`) and the listed files. Pass that exact manifest in place of the folder or descriptor. Selecting a folder never opts into its manifest.

```powershell
python -B $kit unreal $target --plugin "D:\Approved\ExampleTools\AgentContext\Install.json"
```

Use schema 1 and the descriptor name without `.uplugin`. Replace each example value with the actual lowercase SHA-256 of the file's raw bytes. On Windows, use `(Get-FileHash -Algorithm SHA256 -LiteralPath $file).Hash.ToLowerInvariant()`. Review the origin of each file independently. The digest only checks that the file still matches the reviewed copy.

```json
{
  "schema": 1,
  "plugin": "ExampleTools",
  "files": {
    "Source/ThirdParty/Library/Library.dll": "<64 lowercase hex digits>",
    "Tools/MCP/Program.cs": "<64 lowercase hex digits>"
  }
}
```

Use 1 to 512 exact paths relative to the plugin, with forward slashes. The manifest has a 1 MiB limit. Each folder allows specific file types.

- `Source/ThirdParty/` accepts named DLLs, including a vendor SDK's `bin` subfolder.
- `Tools/` accepts C# source, C# project files, PowerShell source and public text guides.
- `Docs/` and `Documentation/` accept PNG illustrations and public text guides.
- `ThirdPartyNotices/` accepts public text notices and `Version.json`, including per-library subfolders. Root license, copyright and notice text files are also supported.

Public text files use `.md`, `.markdown`, `.txt` or `.rst`. No patterns, private settings, hidden files or build folders are accepted. Setup verifies every declared file, copies the manifest and selected extras, and checks the copied bytes. It never runs a host project, script or DLL. A missing file or changed hash stops installation. The plugin's capabilities manifest can refer to these approved files as inputs.

## Port ownership and recovery

On Windows the per-user reservation file is `%LOCALAPPDATA%\AgentKit\unreal-ports.json`. Other systems use the AgentKit folder under XDG state. `AGENT_KIT_STATE_DIR` can select an isolated absolute directory for tests. Use one stable directory per user and machine. The file maps the hash of each resolved descriptor path to its assigned port.

Setup reuses the project reservation or a consistent existing endpoint. New assignments probe loopback ports 19100 through 19999. An explicit free port can be 1024 through 65535. Apply locks the reservation file using a separate lock handle and holds a bound socket during writes. Once setup returns, another process can still claim the port. A busy endpoint always needs an ownership check. Setup never contacts a listener or takes a reservation from another project.

A project move or copy changes its identity. If an old reservation conflicts, verify the original project, listener and other users of the state file before reconciling the stale entry and both local configs. Keep a copy of the reservation file first. Repeat the preview after any change. A failed apply attempts to restore files it wrote and leaves new external edits alone. Inspect any rollback warning and review the diff after an interruption.

## Packaging scope

A newly generated game target disables the editor MCP and supporting editor plugins in Shipping and Test. The generated `Config/DefaultPakFileRules.ini` excludes their directories from those packages. New projects also exclude the local HTTP listener and editor MCP settings sections from staged INI files. Review those packaging settings if the application later needs its own HTTP server. Existing targets and packaging rules remain project-owned. Check a new stage, its receipt, loose files, pak and IoStore entries and running process before delivery. Check custom plugin companions, client configuration and test controls separately.

## Verify after setup

Build the approved editor target separately. On Windows, launch the editor with the full absolute `.uproject` path printed in the preview. A shortened 8.3 folder name can cause the editor to crash on startup.

Check that the loopback listener belongs to the intended editor process and descriptor. From the project directory, check `codex mcp get unreal-mcp` against the reviewed endpoint. Verify the project, world and tools with read-only checks before any editor change. Restart without a command-line port override and repeat these checks. Record configuration, connection and restart evidence separately in the project.

[Unreal authoring and checks](README.md) · [Project startup workflow](../../Skills/unreal-dev/references/start.md)
