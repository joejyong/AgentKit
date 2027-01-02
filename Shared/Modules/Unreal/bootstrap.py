"""Opt-in UE 5.9 project and editor setup. Only --apply changes local files."""
from __future__ import annotations

import argparse
import contextlib
from dataclasses import dataclass
import hashlib
import json
import os
from pathlib import Path, PureWindowsPath
import re
import shutil
import socket
import stat
import sys
import tempfile

import engine_discovery

try:
    import tomllib
except ImportError:  # Python 3.10
    tomllib = None


PLUGINS = {"ModelContextProtocol": "ModelContextProtocol", "AllToolsets": "Toolsets/AllToolsets"}
MCP = "/Script/ModelContextProtocol.ModelContextProtocolSettings"
SERVER = "unreal-mcp"
CLIENT = ".codex/config.toml"
SETTINGS = "Config/DefaultEditorPerProjectUserSettings.ini"
INSTALL = "Docs/AgentContext/Install.json"
PLUGIN_INSTALLS = (INSTALL, "AgentContext/Install.json")
PUBLIC_TEXT = {".md", ".markdown", ".txt", ".rst"}
PAYLOAD = {"Source", "Config", "Content", "Resources", "Shaders"}
SKIP = {"binaries", "intermediate", "saved", "deriveddatacache", "__pycache__", "node_modules"}
EXCLUDED = SKIP | {"bin", "obj", "build", "dist", "out", "publish", "published", "private", "config",
                   "cache", "settings", "logs", "temp", "certificates", "packages"}
DOCUMENTS = ("README.md", "AGENTS.md", "Docs/README.md", "Docs/AgentContext.md",
             "Documentation/README.md", "Tools/MCP/README.md")
PRIVATE = re.compile(r"(?i)(?:^|[._/ -])(?:credentials?|secrets?|passwords?|tokens?|api[_-]?keys?)(?:[._/ -]|$)")
PERSONAL = re.compile(r"(?i)(?:^|[._/ -])(?:private|local|config|settings|appsettings|auth|env)(?:[._/ -]|$)")
METADATA = {
    "Agent Kit", "AGENTS.md", ".agents", ".codex", ".git", ".gitignore", ".gitattributes",
    ".p4ignore", "p4ignore", "Install Agent Kit.cmd",
}
RESERVED = set("""
abstract as base bool break byte case catch char checked class const continue decimal default delegate
do double else enum event explicit extern false finally fixed float for foreach goto if implicit in int
interface internal is lock long namespace new null object operator out override params private protected
public readonly ref return sbyte sealed short sizeof stackalloc static string struct switch this throw true
try typeof uint ulong unchecked unsafe ushort using virtual void volatile while
""".split())


def local(path: Path) -> Path:
    """Do not follow junctions, links, device paths or alternate data streams."""
    path = path.absolute()
    if path.drive.startswith("\\\\") or ".." in path.parts:
        raise ValueError(f"Use a local path without traversal: {path}")
    for part in (*reversed(path.parents), path):
        reserved = (os.path.isreserved(part.name) if hasattr(os.path, "isreserved")
                    else PureWindowsPath(part.name).is_reserved())
        if ":" in part.name or part.name.endswith((" ", ".")) or reserved:
            raise ValueError(f"Unsupported path: {part}")
        try:
            info = part.lstat()
        except FileNotFoundError:
            break
        if stat.S_ISLNK(info.st_mode) or getattr(info, "st_file_attributes", 0) & 0x400:
            raise ValueError(f"Refusing a link or junction: {part}")
        if not stat.S_ISDIR(info.st_mode) and (not stat.S_ISREG(info.st_mode) or info.st_nlink != 1):
            raise ValueError(f"Expected a regular unlinked file: {part}")
    return path


def read(path):
    return path.read_bytes() if local(path).exists() else None


def unique(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f"Duplicate JSON key: {key}")
        result[key] = value
    return result


def unpack(raw, path):
    value = json.loads(raw.decode("utf-8-sig"), object_pairs_hook=unique)
    if not isinstance(value, dict):
        raise ValueError(f"Expected a JSON object in {path}")
    return value


def encode(value):
    return (json.dumps(value, ensure_ascii=False, indent=2) + "\n").encode()


@dataclass(frozen=True)
class Engine:
    path: Path
    source: str
    build: str
    fingerprint: str


class EngineChoice(ValueError):
    """Only interactive setup can resolve this without an explicit --engine argument."""

    def __init__(self, matches, reason):
        self.matches = sorted(matches, key=lambda item: str(item.path).casefold())
        options = [f"  {n}. {item.path} ({item.build}, {item.source})"
                   for n, item in enumerate(self.matches, 1)]
        super().__init__("\n".join([reason, *options, "Specify the installed UE 5.9 root with --engine."]))

    def prompt(self):
        print(self)
        if self.matches:
            answer = input("Choose an engine number or press Enter to cancel: ").strip()
            if answer:
                for n, item in enumerate(self.matches, 1):
                    if answer == str(n):
                        return item.path
                raise ValueError("Unknown selection. No project files changed.")
        else:
            answer = input("UE 5.9 folder or press Enter to cancel: ").strip().strip('"')
            if answer:
                return Path(answer)
        print("Cancelled. No project files changed.")
        raise SystemExit(3)


def inspect_engine(path, source):
    engine = local(path if path.name.lower() == "engine" else path / "Engine")
    version = engine / "Build/Build.version"
    raw = read(version)
    if not raw:
        raise ValueError(f"Missing {version}. Check --engine.")
    build = unpack(raw, version)
    if (build.get("MajorVersion"), build.get("MinorVersion")) != (5, 9):
        raise ValueError(f"Expected Unreal Engine 5.9 at {engine}.")
    tag = "5.9"
    if type(build.get("PatchVersion")) is int:
        tag += f".{build['PatchVersion']}"
    if type(build.get("Changelist")) is int:
        tag += f" CL {build['Changelist']}"
    fingerprint = hashlib.sha256(raw)
    for name, folder in PLUGINS.items():
        descriptor = engine / "Plugins/Experimental" / folder / (name + ".uplugin")
        data = read(descriptor)
        if not data or unpack(data, descriptor).get("EnabledByDefault") is not True:
            raise ValueError(f"Expected the default UE 5.9 engine plugin: {descriptor}")
        fingerprint.update(hashlib.sha256(data).digest())
    return Engine(engine.resolve(strict=True), source, tag, fingerprint.hexdigest())


def find_engine(path=None):
    if path is not None:
        # Treat the caller's override as authoritative, including an error at that location.
        return inspect_engine(path, "--engine")
    found = {}
    seen = set()
    for _, hint, source in engine_discovery.locations(local):
        if hint in seen:
            continue
        seen.add(hint)
        try:
            candidate = inspect_engine(hint, source)
        except (OSError, ValueError, RecursionError):
            continue  # A stale registration should not hide a usable installation.
        found.setdefault(candidate.path, candidate)
    if len(found) == 1:
        return next(iter(found.values()))
    if found:
        raise EngineChoice(found.values(), "Multiple usable Unreal Engine 5.9 installations found.")
    default = Path(os.environ.get("ProgramFiles") or "C:/Program Files") / "Epic Games/UE_5.9"
    try:
        return inspect_engine(default, "default folder")
    except (OSError, ValueError, RecursionError) as exc:
        raise EngineChoice((), f"No usable registered UE 5.9 installation. Default folder: {exc}") from None


def engine_root(path=None):
    return find_engine(path).path


def project(root, opt):
    files = [p for p in root.iterdir() if p.suffix.lower() == ".uproject"]
    if opt.create is not None:
        name = opt.create
        if (not re.fullmatch(r"[A-Za-z][A-Za-z0-9_]{0,19}", name)
                or name.lower() in {"core", "engine", "coreuobject", "inputcore", "unreal", "unrealed",
                                    "unrealbuildtool", "modulerules", "targetrules", "coreminimal"}
                or name in RESERVED):
            raise ValueError("Choose a C++ project identifier starting with a letter, up to 20 characters.")
        descriptor = local(root / (name + ".uproject"))
        if files:
            if files != [descriptor] or not local(root / "Source" / (name + ".Target.cs")).is_file():
                raise ValueError("Existing project found. Omit --create to configure it.")
            return descriptor, False
        for child in root.iterdir():
            if child.name not in METADATA and not re.fullmatch(r"Agent-Kit-\d+\.\d+\.\d+(?:-ue-5\.9)?\.zip", child.name):
                raise ValueError(f"Create requires an empty project folder. Found {child.name}.")
        return descriptor, True
    if opt.project is not None:
        if Path(opt.project).name != opt.project or root / opt.project not in files:
            raise ValueError("Use --project with an existing .uproject filename in the target folder.")
        return local(root / opt.project), False
    if len(files) != 1:
        raise ValueError("Select a single .uproject with --project or start an empty folder with --create.")
    return local(files[0]), False


def blank(name):
    shipping_guard = """
        if (Configuration == UnrealTargetConfiguration.Shipping || Configuration == UnrealTargetConfiguration.Test)
        {
            DisablePlugins.AddRange(new[] {
                "ModelContextProtocol", "AllToolsets", "ToolsetRegistry", "EditorScriptingUtilities", "PythonScriptPlugin"
            });
        }"""
    for suffix, kind in (("", "Game"), ("Editor", "Editor")):
        target = name + suffix
        yield f"Source/{target}.Target.cs", f"""using UnrealBuildTool;

public class {target}Target : TargetRules
{{
    public {target}Target(TargetInfo rules) : base(rules)
    {{
        Type = TargetType.{kind};
        IncludeOrderVersion = EngineIncludeOrderVersion.Unreal5_9;
        DefaultBuildSettings = BuildSettingsVersion.V8;
        ExtraModuleNames.Add("{name}");{shipping_guard if kind == "Game" else ""}
    }}
}}
"""
    base = f"Source/{name}/{name}"
    yield base + ".Build.cs", f"""using UnrealBuildTool;

public class {name} : ModuleRules
{{
    public {name}(ReadOnlyTargetRules rules) : base(rules)
    {{
        PCHUsage = PCHUsageMode.UseExplicitOrSharedPCHs;
        PublicDependencyModuleNames.AddRange(new[] {{ "Core", "CoreUObject", "Engine", "InputCore" }});
    }}
}}
"""
    yield base + ".h", '#pragma once\n\n#include "CoreMinimal.h"\n'
    yield base + ".cpp", (
        f'#include "{name}.h"\n#include "Modules/ModuleManager.h"\n\n'
        f'IMPLEMENT_PRIMARY_GAME_MODULE(FDefaultGameModuleImpl, {name}, "{name}");\n'
    )
    yield "Config/DefaultGame.ini", (
        f"[/Script/EngineSettings.GeneralProjectSettings]\nProjectName={name}\n\n"
        "[/Script/UnrealEd.ProjectPackagingSettings]\n"
        "+IniSectionDenylist=HTTPServer.Listeners\n"
        f"+IniSectionDenylist={MCP}\n"
    )
    yield "Config/DefaultPakFileRules.ini", (
        "[ExcludeEditorAutomation]\nTargets=\"Shipping,Test\"\nbExcludeFromPaks=true\n"
        "bOverrideChunkManifest=true\n"
        '+Files=".../Engine/Plugins/Experimental/ModelContextProtocol/..."\n'
        '+Files=".../Engine/Plugins/Experimental/Toolsets/AllToolsets/..."\n'
        '+Files=".../Engine/Plugins/Experimental/ToolsetRegistry/..."\n'
        '+Files=".../Engine/Plugins/Editor/EditorScriptingUtilities/..."\n'
        '+Files=".../Engine/Plugins/Experimental/PythonScriptPlugin/..."\n'
    )
    yield "Config/DefaultEngine.ini", (
        "[/Script/EngineSettings.GameMapsSettings]\n"
        "EditorStartupMap=/Engine/Maps/Entry\nGameDefaultMap=/Engine/Maps/Entry\n"
        "GlobalDefaultGameMode=/Script/Engine.GameModeBase\n"
    )


def editor_only(entry):
    allow = entry.get("TargetAllowList", entry.get("WhitelistTargets"))
    deny = entry.get("TargetDenyList", entry.get("BlacklistTargets", []))
    if allow != ["Editor"] or "Editor" in deny:
        return False
    platform = "Win64" if os.name == "nt" else "Mac" if sys.platform == "darwin" else "Linux"
    for key, value in (("Platform", platform), ("TargetConfiguration", "Development")):
        allow = entry.get(key + "AllowList", entry.get("Whitelist" + key + "s", []))
        deny = entry.get(key + "DenyList", entry.get("Blacklist" + key + "s", []))
        required = allow or (key == "Platform" and entry.get("HasExplicitPlatforms"))
        if (required and value not in allow) or value in deny:
            return False
    return True


def project_settings(raw, path, names):
    data = unpack(raw, path) if raw else {
        "FileVersion": 3, "EngineAssociation": "5.9",
        "Modules": [{"Name": path.stem, "Type": "Runtime", "LoadingPhase": "Default"}],
    }
    if data.get("FileVersion") != 3 or data.get("EngineAssociation", "") not in ("", "5.9"):
        raise ValueError(f"Expected a UE 5.9 project descriptor (FileVersion 3): {path}")
    entries = data.get("Plugins", [])
    if not isinstance(entries, list):
        raise ValueError("Invalid Plugins in project descriptor.")
    known = {}
    for entry in entries:
        if not isinstance(entry, dict) or not isinstance(entry.get("Name"), str):
            raise ValueError("Invalid plugin entry.")
        key = entry["Name"].casefold()
        if key in known:
            raise ValueError(f"Duplicate project plugin: {key}")
        known[key] = entry
    additions = []
    for name in (*PLUGINS, *names):
        prior = known.get(name.casefold())
        if prior is not None:
            if prior.get("Enabled") is not True:
                raise ValueError(f"{name} is explicitly disabled. Review it with the project owner.")
            if name in PLUGINS and not editor_only(prior):
                raise ValueError(f"Review the existing {name} filters. Allow the local Development Editor only.")
            continue
        entry = {"Name": name, "Enabled": True}
        if name == "AgentQA":
            entry["TargetConfigurationAllowList"] = ["Development", "DebugGame", "Debug"]
        if name in PLUGINS:
            entry["TargetAllowList"] = ["Editor"]
        additions.append(entry)
    if not additions:
        return raw
    if not raw:
        return encode({**data, "Plugins": additions})

    return append_plugins(raw, path, data, additions)


def append_plugins(raw, path, data, additions):
    entries = data.get("Plugins", [])
    # Insert at the end of the top-level array. Keep unrelated descriptor bytes intact.
    text = raw.decode("utf-8-sig")
    nl = "\r\n" if "\r\n" in text else "\n"
    if "Plugins" in data:
        decoder = json.JSONDecoder()
        pos = text.index("{") + 1
        for key in data:
            _, pos = decoder.raw_decode(text, re.search(r"\S", text[pos:]).start() + pos)
            pos = text.index(":", pos) + 1
            _, pos = decoder.raw_decode(text, re.search(r"\S", text[pos:]).start() + pos)
            if key == "Plugins":
                break
            pos = text.index(",", pos) + 1
        before = text[:pos - 1].rstrip()
        extra = ("," if entries else "") + nl + "    " + ("," + nl + "    ").join(map(json.dumps, additions))
    else:
        before = text[:text.rindex("}")].rstrip()
        extra = ',' + nl + '  "Plugins": ' + json.dumps(additions)
    updated = raw[:len(raw) - len(text.encode())] + (before + extra + text[len(before):]).encode()
    if unpack(updated, path) != {**data, "Plugins": entries + additions}:
        raise ValueError("Cannot safely update project plugins.")
    return updated


def extra_path(folder, rel):
    """Additional files are exact paths in a small set of provider-owned folders."""
    parts = rel.split("/")
    suffix = Path(rel).suffix.casefold()
    vendor_dll = parts[:2] == ["Source", "ThirdParty"] and suffix == ".dll"
    excluded = EXCLUDED - {"bin"} if vendor_dll else EXCLUDED
    if (not rel.isprintable() or re.search(r'[<>:"\\|?*]', rel) or PRIVATE.search(rel) or PERSONAL.search(rel)
            or any(not p or p.startswith(".") or p.endswith((" ", ".")) or p.casefold() in excluded
                   for p in parts)):
        raise ValueError("Unsafe path in selected plugin Install.json.")
    top = parts[0]
    if not (
        vendor_dll
        or (folder.name == "AgentQA" and rel in {
            "Tools/agentqa.py", "Tools/encode.py", "Tools/qa_suite.py", "Tools/schemas.json"
        })
        or (top == "Tools" and suffix in PUBLIC_TEXT | {".cs", ".csproj", ".ps1"})
        or (top in {"Docs", "Documentation"} and suffix in PUBLIC_TEXT | {".png"})
        or (top == "ThirdPartyNotices" and (suffix in PUBLIC_TEXT or parts[-1] == "Version.json"))
        or re.fullmatch(r"(?i)(?:license|notice|copyright|third[._ -]?party[._ -]?notices?)(?:\.(?:md|txt))?", rel)
    ):
        raise ValueError(f"Unsupported file in selected plugin Install.json: {rel}")
    path = local(folder / rel)
    if not path.is_file():
        raise ValueError(f"Missing file listed in selected plugin Install.json: {rel}")
    for part in (path, *path.parents):
        if part == folder:
            break
        if getattr(part.lstat(), "st_file_attributes", 0) & 0x2:
            raise ValueError(f"Hidden file or folder in selected plugin Install.json: {rel}")
    return path


def approved_files(folder, name, pinned):
    manifest = local(folder / pinned)
    if not manifest.is_file() or manifest.stat().st_size > 1024 * 1024:
        raise ValueError(f"Missing or oversized plugin manifest: {manifest}")
    if any(path.name.startswith(".") or getattr(path.lstat(), "st_file_attributes", 0) & 0x2
           for path in (folder, manifest.parent.parent, manifest.parent, manifest)):
        raise ValueError(f"Hidden file or folder in selected {pinned}.")
    raw = manifest.read_bytes()
    doc = unpack(raw, manifest)
    files = doc.get("files")
    if (set(doc) != {"schema", "plugin", "files"} or type(doc["schema"]) is not int or doc["schema"] != 1
            or doc["plugin"] != name or not isinstance(files, dict) or not 1 <= len(files) <= 512
            or len({k.casefold() for k in files}) != len(files)):
        raise ValueError(f"Expected schema 1, plugin {name} and 1 to 512 unique files in {pinned}.")
    verified = {pinned: hashlib.sha256(raw).digest()}
    for rel, value in files.items():
        path = extra_path(folder, rel)
        if not isinstance(value, str) or not re.fullmatch("[a-f0-9]{64}", value) or digest(path).hex() != value:
            raise ValueError(f"SHA-256 mismatch in selected plugin Install.json: {rel}")
        verified[rel] = bytes.fromhex(value)
    return verified


def sensitive_file(rel):
    if not PRIVATE.search(rel):
        return False
    path = Path(rel)
    # Vendor APIs have public types such as password_callback.hpp and token_traits.h.
    return not (path.parts[:2] == ("Source", "ThirdParty")
                and path.suffix.casefold() in {".h", ".hh", ".hpp", ".hxx", ".inl"}
                and not PRIVATE.search(path.parent.as_posix())
                and re.fullmatch(r"(?i)(password|token|credential)_(callback|handler|interface|traits|type)s?", path.stem))


def selected_files(folder, pinned):
    from capabilities import plugin_documents

    descriptors = [p for p in folder.iterdir() if p.suffix.lower() == ".uplugin"]
    if len(descriptors) != 1:
        raise ValueError(f"Select a folder with exactly one .uplugin: {folder}")
    descriptor = local(descriptors[0])
    info = unpack(descriptor.read_bytes(), descriptor)
    name = descriptor.stem
    if (not re.fullmatch(r"[A-Za-z][A-Za-z0-9_]*", name) or info.get("FileVersion") != 3
            or name.casefold() in {item.casefold() for item in PLUGINS}):
        raise ValueError(f"Unsupported local plugin: {descriptor}")
    payload = {descriptor.name: descriptor}
    verified = approved_files(folder, name, pinned) if pinned else {}
    payload.update({rel: folder / rel for rel in verified})

    def collect(directory):
        for child in sorted(directory.iterdir()):
            if child.name.startswith(".") or child.name.casefold() in SKIP:
                continue
            if child.relative_to(folder).as_posix() in verified:
                continue
            if local(child).is_dir():
                collect(child)
            elif (child.suffix.casefold() in {".uplugin", ".uproject", ".pem", ".key", ".pfx", ".p12", ".env",
                                              ".pyc", ".obj", ".pdb", ".exe", ".dll", ".bat", ".cmd", ".ps1"}
                    or sensitive_file(child.relative_to(folder).as_posix())):
                raise ValueError(f"Unexpected file in plugin payload: {child}")
            else:
                payload[child.relative_to(folder).as_posix()] = child

    for part in sorted(PAYLOAD):
        src = local(folder / part)
        if src.exists():
            collect(src)
    documents = set(plugin_documents(descriptor))
    for location in ("AgentContext", "Docs/AgentContext"):
        context = local(folder/location)
        if not local(context/"Component.json").is_file():
            continue
        from contexts import Scope, manifest, valid
        info_context = manifest(context)
        if info_context["name"] != name:
            raise ValueError(f"Component identity differs from plugin: {name}")
        scope = Scope(context, name, info_context["owner"], False)
        records = scope.documents()
        if not valid(scope,records):
            raise ValueError(f"Missing or stale component index in {context}. Refresh at the source.")
        payload[location+"/Context.sqlite"] = scope.output
        documents.add(location+"/Component.json")
        documents.update(location+"/"+key for key in records)
    documents.update(name for name in DOCUMENTS if local(folder / name).is_file())
    for rel in sorted(documents):
        if rel in payload:
            continue
        path = local(folder / rel)
        if (rel.casefold() in {item.casefold() for item in PLUGIN_INSTALLS}
                or path.suffix.casefold() not in {".md", ".markdown", ".txt", ".json", ".yaml", ".yml", ".xml", ".csv"}
                or PRIVATE.search(rel) or PERSONAL.search(rel)
                or any(p.casefold() in EXCLUDED for p in Path(rel).parts)):
            raise ValueError(f"Review the requested plugin documentation or input file: {rel}")
        payload[rel] = path
    for module in info.get("Modules", []):
        if not isinstance(module, dict) or not module.get("Name") or not any(
            f.startswith("Source/") and Path(f).name == module["Name"] + ".Build.cs" for f in payload
        ):
            raise ValueError(f"Expected complete source modules. Binary-only plugins are unsupported: {name}")
    if len({k.casefold() for k in payload}) != len(payload):
        raise ValueError("Plugin paths differ only in case. Keep one spelling for each file.")
    return name, payload, verified


def installed_plugins(folder):
    if not local(folder).is_dir():
        return
    entries = sorted(folder.iterdir())
    files = [f for f in entries if f.suffix.casefold() == ".uplugin"]
    if files:
        for f in files:
            yield local(f)
        return
    for sub in entries:
        if not sub.name.startswith(".") and sub.name.casefold() not in SKIP and local(sub).is_dir():
            yield from installed_plugins(sub)


def digest(path):
    h = hashlib.sha256()
    with local(path).open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            h.update(block)
    return h.digest()


def plugins(root, sources, changes):
    names = []
    installed = list(installed_plugins(root / "Plugins"))
    if any(p.stem.casefold() in {name.casefold() for name in PLUGINS} for p in installed):
        raise ValueError("Project plugin shadows a required engine plugin. Review it before setup.")
    for src in sources:
        src = local(src)
        pinned = next((rel for rel in PLUGIN_INSTALLS
                       if src.is_file() and src.parts[-len(Path(rel).parts):] == Path(rel).parts), None)
        if not src.is_dir() and (not src.is_file() or (not pinned and src.suffix.casefold() != ".uplugin")):
            raise ValueError(f"Use --plugin with a folder, its .uplugin descriptor or its AgentContext/Install.json (also supports {INSTALL}).")
        folder = src.parents[len(Path(pinned).parts) - 1] if pinned else src if src.is_dir() else src.parent
        name, payload, verified = selected_files(folder, pinned)
        if name.casefold() in {x.casefold() for x in names}:
            raise ValueError(f"Duplicate --plugin selection: {name}")
        names.append(name)
        target = local(root / "Plugins" / name)
        matches = [p for p in installed if p.stem.casefold() == name.casefold()]
        if len(matches) > 1 or (matches and matches[0].parent not in (target, folder)):
            raise ValueError(f"Duplicate installed plugin: {name}")
        if matches and matches[0].parent == folder:
            continue
        if target.exists():
            if pinned and read(target / pinned) != read(folder / pinned):
                raise ValueError(f"Existing plugin manifest differs. Preserve and review {target}.")
            _, current, _ = selected_files(target, pinned)
            if current.keys() != payload.keys() or any(digest(f) != digest(current[k]) for k, f in payload.items()):
                raise ValueError(f"Existing plugin differs. Resolve it before setup: {target}")
            continue
        if folder in target.parents or target in folder.parents:
            raise ValueError("Choose a plugin folder separate from its installation destination.")
        for rel, source in payload.items():
            changes[local(target / rel)] = (None, source, verified.get(rel) or digest(source))
    return names


def section(raw, heading):
    text = (raw or b"").decode("utf-8-sig")
    body = None
    start = None
    for match in re.finditer(r"(?m)^[ \t]*\[([^\]\r\n]+)\][^\r\n]*(?:\r?\n|$)", text):
        if start is not None:
            body, end = text[start:match.start()], match.start()
            start = None
        if match[1].strip().casefold() == heading.casefold():
            if body is not None:
                raise ValueError(f"Duplicate INI section [{heading}].")
            start = match.end()
    if start is not None:
        body, end = text[start:], len(text)
    if body is None:
        end = len(text)

    def insert(lines):
        if not lines:
            return raw
        before = text[:end]
        nl = "\r\n" if "\r\n" in text else "\n"
        addition = nl if before and not before.endswith("\n") else ""
        if body is None:
            addition += (nl if before else "") + f"[{heading}]" + nl
        addition += nl.join(lines) + nl
        suffix = text[end:].encode()
        return (raw or b"")[:len(raw or b"") - len(suffix)] + addition.encode() + suffix

    return (body or "").splitlines(), insert


def settings(raw):
    if re.search(rb"(?im)^\s*\[/Script/ModelContextProtocolEngine\.ModelContextProtocolSettings\]", raw or b""):
        raise ValueError("Legacy MCP section found. Reconcile the project settings with UE 5.9 first.")
    lines, insert = section(raw, MCP)
    values = {}
    for line in lines:
        key, eq, value = line.partition("=")
        key = key.strip().casefold().lstrip("+-!.")
        if eq and key in {"serverportnumber", "bautostartserver", "serverurlpath",
                          "bautostartserverexternallymanaged", "additionalallowedorigins"}:
            value = value.strip().strip('"')
            if key in values or (key == "bautostartserver" and value.lower() != "true") or (
                key == "serverurlpath" and value != "/mcp"
                or key == "serverportnumber" and not re.fullmatch("[1-9][0-9]{0,4}", value)
                or key == "bautostartserverexternallymanaged" and value.lower() != "false"
                or key == "additionalallowedorigins" and value
            ):
                raise ValueError(f"Conflicting Unreal MCP setting: {key}. Preserve and review the existing INI.")
            values[key] = value

    def populate(port):
        wanted = {"bAutoStartServer": "True", "ServerPortNumber": str(port), "ServerUrlPath": "/mcp"}
        return insert([f"{k}={v}" for k, v in wanted.items() if k.lower() not in values])

    return int(values["serverportnumber"]) if "serverportnumber" in values else None, populate


def listener(raw, port):
    lines, insert = section(raw, "HTTPServer.Listeners")
    found = False
    for line in lines:
        if re.match(r"(?i)^\s*[+.]?ListenerOverrides\s*=", line) and re.search(
            rf"(?i)\bPort\s*=\s*{port}\b", line
        ):
            if (found or not re.search(r"(?i)\bBindAddress=(?:127\.0\.0\.1|localhost)[,)]", line)
                    or re.search(r"(?i)\bReuseAddressAndPort\s*=\s*(?:True|1)", line)):
                raise ValueError(f"Check the existing HTTP listener for port {port}.")
            found = True
    if found:
        return raw
    return insert([f"+ListenerOverrides=(Port={port},BindAddress=127.0.0.1,ReuseAddressAndPort=false)"])


def client(raw):
    text = (raw or b"").decode("utf-8-sig")
    entry = None
    if tomllib:
        try:
            servers = tomllib.loads(text).get("mcp_servers", {})
        except ValueError:
            raise ValueError(f"Cannot parse {CLIENT}. Preserve and review the existing TOML.") from None
        if not isinstance(servers, dict):
            raise ValueError(f"Invalid mcp_servers in {CLIENT}.")
        if SERVER in servers:
            entry = servers[SERVER]
    elif text.strip():
        # Python 3.10 has no general TOML reader. Only accept our own standalone entry.
        match = re.fullmatch(r'\s*\[mcp_servers\.unreal-mcp\]\r?\nurl = "([^"]+)"\s*', text)
        if not match:
            raise ValueError(f"Use Python 3.11+ to preserve and validate the existing {CLIENT}.")
        entry = {"url": match[1]}
    if entry is not None:
        if (not isinstance(entry, dict) or entry.get("enabled", True) is not True
                or "command" in entry or not isinstance(entry.get("url"), str)):
            raise ValueError(f"Conflicting or disabled {SERVER} entry in {CLIENT}.")
        url = re.fullmatch(r"http://127\.0\.0\.1:(\d{1,5})/mcp", entry["url"])
        if not url:
            raise ValueError(f"Unexpected {SERVER} endpoint. Review {CLIENT}.")
        return int(url[1]), lambda port: raw

    def append(port):
        nl = "\r\n" if "\r\n" in text else "\n"
        addition = (nl * 2 if text else "") + f'[mcp_servers.{SERVER}]{nl}url = "{endpoint(port)}"{nl}'
        if tomllib:
            try:
                tomllib.loads(text + addition)
            except ValueError:
                raise ValueError(f"Cannot safely extend {CLIENT}. Review existing mcp_servers.") from None
        return (raw or b"") + addition.encode()

    return None, append


def endpoint(port):
    return f"http://127.0.0.1:{port}/mcp"


def state_path():
    if "AGENT_KIT_STATE_DIR" in os.environ:
        folder = Path(os.environ["AGENT_KIT_STATE_DIR"])
    elif os.name == "nt":
        folder = Path(os.environ.get("LOCALAPPDATA", Path.home() / "AppData/Local")) / "AgentKit"
    else:
        folder = Path(os.environ.get("XDG_STATE_HOME", Path.home() / ".local/state")) / "AgentKit"
    if not folder.is_absolute():
        raise ValueError("Use an absolute per-user Agent Kit state directory.")
    return local(folder / "unreal-ports.json")


@contextlib.contextmanager
def locked(registry):
    path = local(registry.with_suffix(".lock"))
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a+b") as handle:
        handle.seek(0)
        if os.name == "nt":
            import msvcrt
            msvcrt.locking(handle.fileno(), msvcrt.LK_LOCK, 1)
        else:
            import fcntl
            fcntl.flock(handle, fcntl.LOCK_EX)
        yield  # Closing the handle releases the lock, including on process exit.


def valid_port(n):
    return type(n) is int and 1024 <= n <= 65535


def reserve(registry, descriptor, requested):
    raw = read(registry)
    saved = unpack(raw, registry) if raw is not None else {}
    if (any(not re.fullmatch("[0-9a-f]{64}", k) or not valid_port(v) for k, v in saved.items())
            or len(set(saved.values())) != len(saved)):
        raise ValueError(f"Invalid or duplicate port assignments in {registry}.")
    key = hashlib.sha256(os.path.normcase(str(descriptor.resolve())).encode()).hexdigest()
    specified = {n for n in (*requested, saved.get(key)) if n is not None}
    if len(specified) > 1:
        raise ValueError("Port conflict between reservation, --port, Unreal settings or Codex config.")
    if specified and not valid_port(next(iter(specified))):
        raise ValueError("Use a port between 1024 and 65535.")
    used = {v for k, v in saved.items() if k != key}
    first = int(key[:8], 16) % 900
    for port in specified or (19100 + (first + i) % 900 for i in range(900)):
        if port in used:
            if specified:
                raise ValueError(f"Port {port} is reserved by another project.")
            continue
        sock = socket.socket()
        try:
            if os.name == "nt":
                sock.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
            sock.bind(("127.0.0.1", port))
        except OSError as exc:
            sock.close()
            if specified:
                raise ValueError(f"Port {port} is busy or unavailable. Check its owner before retrying.") from exc
            continue
        if key in saved:
            return sock, port, raw, raw
        return sock, port, raw, encode({**saved, key: port})
    raise ValueError("No free port in 19100 through 19999. Select a different --port.")


def replace(path, before, data, expected):
    fd, tmp = tempfile.mkstemp(dir=local(path.parent))
    try:
        with os.fdopen(fd, "wb") as stream:
            if isinstance(data, Path):
                with local(data).open("rb") as source:
                    shutil.copyfileobj(source, stream)
            else:
                stream.write(data)
        tmp = Path(tmp)
        if expected and digest(tmp) != expected:
            raise ValueError(f"Source changed during setup: {data}")
        if read(path) != before:
            raise ValueError(f"File changed during setup: {path}")
        if before is None:
            # Neither operation replaces a file created by another process.
            if os.name == "nt":
                os.rename(tmp, path)
            else:
                os.link(tmp, path)
        else:
            os.chmod(tmp, stat.S_IMODE(path.stat().st_mode))
            os.replace(tmp, path)
    finally:
        Path(tmp).unlink(missing_ok=True)


def apply(changes, content, after_write):
    created, completed = [], []
    try:
        for folder in dict.fromkeys(([content] if content else []) + [p.parent for p in changes]):
            for part in (*reversed(folder.parents), folder):
                if not part.exists():
                    local(part).mkdir()
                    created.append(part)
        for path, (before, data, expected) in changes.items():
            replace(path, before, data, expected)
            completed.append(path)
        if after_write:
            after_write()
    except BaseException:
        for path in reversed(completed):
            before, data, expected = changes[path]
            try:
                unchanged = digest(path) == expected if expected else read(path) == data
                if not unchanged:
                    print("Rollback preserved a changed file:", path, file=sys.stderr)
                elif before is None:
                    path.unlink()
                else:
                    replace(path, data, before, None)
            except (ValueError, OSError) as exc:
                print("Review after incomplete rollback:", path, exc, file=sys.stderr)
        for part in reversed(created):
            with contextlib.suppress(OSError):
                part.rmdir()
        raise


@dataclass
class Plan:
    descriptor: Path
    port: int
    files: dict[Path, bytes | Path]
    fingerprints: dict[Path, tuple[bytes | None, bytes]]
    fresh: bool
    engine: Engine


def arguments(args):
    parser = argparse.ArgumentParser(description="Preview UE 5.9 editor setup and approved local plugins.",
                                     allow_abbrev=False)
    selection = parser.add_mutually_exclusive_group()
    selection.add_argument("--create", metavar="NAME", help="Create a blank C++ project in an existing folder")
    selection.add_argument("--project", help="Choose one .uproject filename in the target")
    parser.add_argument("--engine", type=Path, help="UE 5.9 installation root or Engine directory")
    parser.add_argument("--plugin", type=Path, action="append", default=[],
                        help=f"Approved folder, .uplugin or explicit AgentContext/Install.json (also supports {INSTALL})")
    parser.add_argument("--port", type=int, help="Pin a free local port, 1024 to 65535")
    parser.add_argument("--apply", action="store_true")
    parser.add_argument("target", type=Path)
    return parser.parse_args(args)


@contextlib.contextmanager
def prepare(target, opt, registry):
    root = local(target).resolve(strict=True)
    if not root.is_dir() or root == Path(root.anchor) or root in registry.resolve().parents:
        raise ValueError("Choose an existing project directory separate from local state.")
    selected_engine = find_engine(opt.engine)
    engine = selected_engine.path
    if root == engine or engine in root.parents or root == engine.parent:
        raise ValueError("Choose a project folder outside the engine installation.")
    descriptor, fresh = project(root, opt)
    changes, fingerprints = {}, {}

    def propose(path, before, data):
        fingerprints[path] = (hashlib.sha256(before).digest() if before is not None else None,
                              hashlib.sha256(data).digest())
        if before != data:
            if before is not None and not path.stat().st_mode & stat.S_IWUSR:
                raise ValueError(f"Read-only file. Check out before applying: {path}")
            changes[path] = (before, data, None)

    names = plugins(root, opt.plugin, changes)
    for path, (_, _, expected) in changes.items():
        fingerprints[path] = (None, expected)
    raw = read(descriptor)
    if raw == b"":
        raise ValueError(f"Empty project descriptor: {descriptor}")
    updated = project_settings(raw, descriptor, names)
    ini_path = root / SETTINGS
    ini = read(ini_path)
    ini_port, fill = settings(ini)
    client_path = root / CLIENT
    toml = read(client_path)
    client_port, append = client(toml)
    platform = "Windows" if os.name == "nt" else "Mac" if sys.platform == "darwin" else "Linux"
    saved = root / f"Saved/Config/{platform}Editor"
    saved_port, _ = settings(read(saved / "EditorPerProjectUserSettings.ini"))
    platform_config = root / "Config" / platform
    specific_port, _ = settings(read(platform_config / f"{platform}EditorPerProjectUserSettings.ini"))
    requested = (opt.port, ini_port, client_port, saved_port, specific_port)
    sock, port, old_state, state = reserve(registry, descriptor, requested)
    with sock:
        engine_path = root / "Config/DefaultEngine.ini"
        old_engine = new_engine = read(engine_path)
        if fresh:
            for rel, value in blank(descriptor.stem):
                path = local(root / rel)
                if path.exists():
                    raise ValueError(f"File already exists: {path}")
                if path == engine_path:
                    new_engine = value.encode()
                else:
                    propose(path, None, value.encode())
        # Check known engine, platform and local overrides without editing them.
        for override in (engine / "Config/BaseEngine.ini", platform_config / f"{platform}Engine.ini",
                         saved / "Engine.ini"):
            listener(read(override), port)
        propose(engine_path, old_engine, listener(new_engine, port))
        propose(ini_path, ini, fill(port))
        propose(client_path, toml, append(port))
        propose(descriptor, raw, updated)
        plan = Plan(descriptor, port, {p: data for p, (_, data, _) in changes.items()}, fingerprints, fresh, selected_engine)
        if state != old_state:
            changes[registry] = (old_state, state, None)
        yield plan, changes


def report(plan, changes, registry):
    root = plan.descriptor.parent
    print(f"Unreal Engine {plan.engine.build} | {plan.engine.path} | {plan.engine.source}")
    print("Project:", plan.descriptor, "|", endpoint(plan.port))
    if plan.fresh:
        print("ADD Content/")
    groups = {}
    for path in plan.files:
        rel = path.relative_to(root)
        if rel.parts[0] == "Plugins":
            groups.setdefault(rel.parts[1], []).append(rel.as_posix())
        else:
            print("ADD" if changes[path][0] is None else "UPDATE", rel)
    for name, paths in sorted(groups.items()):
        combined = hashlib.sha256()
        for rel in sorted(paths):
            combined.update(rel.encode("utf-8") + b"\0" + plan.fingerprints[root / rel][1])
        descriptor = next(rel for rel in paths if rel.lower().endswith(".uplugin"))
        manifests = (f"Plugins/{name}/{rel}" for rel in PLUGIN_INSTALLS)
        selected = next((rel for rel in manifests if rel in paths), descriptor)
        source = plan.files[root / selected]
        count = "1 file" if len(paths) == 1 else f"{len(paths)} files"
        print("ADD", descriptor, "|", count, "| SHA-256", combined.hexdigest(), "| from", source)
    print("RESERVE" if registry in changes else "REUSE", plan.port, "in", registry)


def preview_plan(target: Path, args: list[str]) -> Plan:
    opt = arguments([str(target), *args])
    registry = state_path()
    with prepare(target, opt, registry) as (plan, changes):
        report(plan, changes, registry)
        return plan


def execute(target: Path, args: list[str], plan: Plan, after_write=None):
    _execute(arguments([str(target), *args]), plan, after_write)


def _execute(opt, plan, after_write):
    registry = state_path()
    with locked(registry), prepare(opt.target, opt, registry) as (current, changes):
        if plan != current:
            raise ValueError("Setup changed since preview. Review the updated preview before retrying.")
        apply(changes, current.descriptor.parent / "Content" if current.fresh else None, after_write)


def run(root: Path, args: list[str]):
    opt = arguments(args)
    registry = state_path()
    with prepare(opt.target, opt, registry) as (plan, changes):
        report(plan, changes, registry)
    if not opt.apply:
        print(f"Preview only. {len(plan.files)} project file(s). Review before using --apply.")
        return
    _execute(opt, plan, None)
    print(f"Applied {len(plan.files)} project file(s). Verify the editor and listener before using MCP.")
