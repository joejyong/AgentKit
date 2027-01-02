"""Read-only UE 5.9 Win64 build selection and reproducible local input inventory."""
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import zipfile

import engine_discovery
from bootstrap import encode, local, read, unpack
from package_profile import files, plugin_descriptor

TOOLS = {"build": "Build/BatchFiles/Build.bat", "uat": "Build/BatchFiles/RunUAT.bat",
         "pak": "Binaries/Win64/UnrealPak.exe", "editor": "Binaries/Win64/UnrealEditor-Cmd.exe"}
INPUTS = ("Config", "Source", "Content", "Plugins", "Build", "Platforms", "Shaders", "Resources",
          "ThirdParty", "QA", "Tests")
TRANSIENT = {".git", ".vs", ".svn", "intermediate", "binaries", "deriveddatacache", "__pycache__", "saved"}
PRIVATE = {".env", ".p4config", ".p4tickets", ".npmrc", "credentials", "credentials.json",
           "defaulteditorperprojectusersettings.ini", "defaultcrypto.ini", "id_rsa", "id_ed25519"}
SECRET = re.compile(rb"""(?i)["']?\b(?:password|passwd|api[_-]?key|(?:security|access|auth|refresh)[_-]?token|"""
                    rb"""private[_-]?key|client[_-]?secret|secret[_-]?key)["']?\s*[:=]\s*["']?[^\s"'},;]+""")


def digest(stream):
    h = hashlib.sha256()
    while block := stream.read(1024 * 1024):
        h.update(block)
    return h.hexdigest()


def sha(path):
    with local(path).open("rb") as stream:
        return digest(stream)


def identity(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(",", ":"),
                                     allow_nan=False).encode()).hexdigest()


def require_file(path):
    if not local(path).is_file() or not path.stat().st_size:
        raise ValueError(f"Missing or empty build input: {path}")
    return path


def toolchain():
    """Inventory installed x64 tools. UBT owns the final compatible selection."""
    if sys.platform != "win32":
        raise ValueError("A Win64 build host with MSVC and Windows SDK is required.")
    roots = {Path(os.environ[k]) for k in ("ProgramFiles", "ProgramFiles(x86)") if k in os.environ}
    compilers, kits = [], []
    for base in roots:
        for cl in base.glob("Microsoft Visual Studio/*/*/VC/Tools/MSVC/*/bin/Hostx64/x64/cl.exe"):
            if cl.with_name("link.exe").is_file():
                compilers.append(str(local(cl)))
        for rc in base.glob("Windows Kits/10/bin/*/x64/rc.exe"):
            version = rc.parents[1].name
            sdk = rc.parents[3]
            if ((sdk/"Include"/version/"um/Windows.h").is_file() and
                    (sdk/"Lib"/version/"um/x64/kernel32.lib").is_file()):
                kits.append(str(local(rc)))
    if not compilers or not kits:
        raise ValueError("Check the Visual Studio C++ x64 toolchain and Windows 10/11 SDK installation.")
    return dict(msvc=sorted(compilers), sdk=sorted(kits))


def engine_for(root, requested):
    # Editor bootstrap also tests automation plugins. A native build does not need them.
    if requested:
        choices = [requested]
    else:
        choices = [path for _, path, _ in engine_discovery.locations(local)]
        choices.append(Path(os.environ.get("ProgramFiles", "C:/Program Files"))/"Epic Games/UE_5.9")
    found = {}
    for hint in choices:
        try:
            engine = local(hint if hint.name.casefold() == "engine" else hint/"Engine")
            version = engine/"Build/Build.version"
            build = unpack(read(require_file(version)), version)
            if (build.get("MajorVersion"), build.get("MinorVersion")) != (5, 9):
                raise ValueError(f"Expected Unreal Engine 5.9 at {engine}")
            for rel in TOOLS.values():
                require_file(engine/rel)
            found[engine] = build
        except (ValueError, OSError):
            if requested:
                raise
    if len(found) != 1:
        raise ValueError(f"Found {len(found)} usable UE 5.9 engines. Specify one installation with --engine.")
    engine, build = next(iter(found.items()))
    if root.is_relative_to(engine) or engine.is_relative_to(root):
        raise ValueError("Engine and project paths overlap.")
    for path in (root, engine):
        if re.search(r'[%!&|<>"^\r\n()]', str(path)):
            raise ValueError(f"Unsafe batch path: {path}. Use a path without command metacharacters.")
    return engine, build


def relative(root, name, *, declared=False):
    part = Path(name)
    if (part.anchor or not part.parts or ".." in part.parts or ":" in name
            or any(p.casefold() in TRANSIENT - {"binaries"} for p in part.parts) or
            part.parts[0].casefold() == "publish" or
            (not declared and part.parts[0].casefold() in {"agent kit", ".agents"})):
        raise ValueError(f"Use a project-relative input separate from outputs: {name}")
    return local(root/part)


def targets(project):
    if not re.fullmatch("[A-Za-z][A-Za-z0-9_]*", project.stem):
        raise ValueError("Expected a native C++ project identifier.")
    source = local(project.parent/"Source")
    choices = {}
    for path in files(source, source=True):
        if not path.name.lower().endswith(".target.cs"):
            continue
        text = re.sub(r"(?s)/\*.*?\*/|//[^\n]*", "", path.read_text(encoding="utf-8-sig"))
        kinds = re.findall(r"\bType\s*=\s*TargetType\.(\w+)", text)
        if len(kinds) != 1 or kinds[0] in choices:
            raise ValueError(f"Ambiguous native target: {path}. Review target rules.")
        choices[kinds[0]] = path.name[:-len(".Target.cs")]
    if choices.get("Game") != project.stem or choices.get("Editor") != project.stem+"Editor":
        raise ValueError("Require unique native Game and Editor targets named for the selected project.")
    return choices


def maps(project, engine, selected):
    config = project.parent/"Config/DefaultEngine.ini"
    text = (read(config) or b"").decode("utf-8-sig")
    defaults = re.findall(r'(?im)^\s*GameDefaultMap\s*=\s*"?([^";\s]+)', text)
    if len(defaults) > 1:
        raise ValueError(f"Ambiguous GameDefaultMap in {config}")
    settings = (read(project.parent/"Config/DefaultGame.ini") or b"").decode("utf-8-sig")
    additional = re.findall(r'(?im)^\s*\+?MapsToCook\s*=\s*\(FilePath="([^"]+)"', settings)
    paths = {}
    for name in [*defaults, *additional, *selected]:
        name = re.sub(r"/(\w+)\.\1$", r"/\1", name)
        match = re.fullmatch(r"/(Game|Engine)/([a-zA-Z0-9_]+(?:/[a-zA-Z0-9_]+)*)", name)
        if not match:
            raise ValueError(f"Expected /Game/... or /Engine/... map: {name}")
        base, prefix = (project.parent, project.stem) if match[1] == "Game" else (engine, "Engine")
        rel = f"Content/{match[2]}.umap"
        require_file(base/rel)
        paths[name] = prefix+"/"+rel
    if not paths:
        raise ValueError("Declare GameDefaultMap or specify --map /Game/Maps/Start.")
    return paths


def plugin_inputs(root, engine, descriptor, inputs):
    entries = {}
    for path in sorted(inputs):
        if path.suffix.lower() == ".uplugin":
            key = path.stem.casefold()
            if key in entries:
                raise ValueError(f"Ambiguous plugin: {path.stem}")
            entries[key] = path
    engine_plugins = None
    queue = list(descriptor.get("Plugins", []))
    queue.extend({"Name": p.stem, "Enabled": True} for p in entries.values()
                 if unpack(read(p), p).get("EnabledByDefault") is True)
    seen = {}
    while queue:
        spec = queue.pop()
        if not spec.get("Enabled") or spec.get("Optional"):
            continue
        if ("Win64" not in (spec.get("PlatformAllowList") or ["Win64"])
                or "Win64" in spec.get("PlatformDenyList", [])):
            continue
        name = spec["Name"].casefold()
        if name in seen:
            continue
        path = entries.get(name)
        if not path:
            if engine_plugins is None:
                engine_plugins = {}
                for candidate in (engine/"Plugins").rglob("*.uplugin"):
                    engine_plugins.setdefault(candidate.stem.casefold(), []).append(candidate)
            matches = engine_plugins.get(name, [])
            if len(matches) != 1:
                raise ValueError(f"Missing or ambiguous required plugin: {spec['Name']}")
            path = matches[0]
        info = plugin_descriptor(read(path), path)
        seen[name] = sha(path)
        queue.extend(info.get("Plugins", []))
    return seen


def provider_state(root, provider, revision, directories):
    if provider == "git":
        def git(*args):
            return subprocess.check_output(["git", "--no-optional-locks", "-C", str(root), *args],
                                           timeout=20, stderr=subprocess.STDOUT)
        head = git("rev-parse", "--verify", "HEAD").decode().strip()
        if revision and revision.lower() != head.lower():
            raise ValueError("Git HEAD changed. Review the current full revision.")
        delta = git("status", "-z", "--porcelain=v1", "--untracked-files=all", "--", *directories)
        return dict(name="git", revision=head, dirty=bool(delta), statusSha256=hashlib.sha256(delta).hexdigest())
    if provider == "perforce":
        if not revision or not re.fullmatch(r"[1-9][0-9]*", revision):
            raise ValueError("Supply --revision with the approved Perforce changelist. Verify the workspace separately.")
        return dict(name=provider, revision=revision, verification="operator supplied, local files hashed")
    if provider != "none" or revision:
        raise ValueError("Check the installed source control selection before specifying --revision.")
    return dict(name="none", revision=None)


def safe_input(path):
    if (path.name.casefold() in PRIVATE or path.name.lower().startswith(".env.") or
            path.suffix.lower() in {".pfx", ".pem", ".key", ".p12", ".keystore", ".jks"}):
        raise ValueError(f"Private credential or user file in source inputs: {path}. Isolate it before freezing.")
    if path.suffix.lower() in {".ini", ".json", ".cfg", ".xml", ".uproject", ".uplugin", ".yaml", ".toml", ".txt", ".yml", ".env"}:
        if SECRET.search(read(path).replace(b"\0", b"")):
            raise ValueError(f"Possible credential in {path}. Resolve before freezing.")


# UE writes these order files during cook. Preserve user-provided order files as source.
GENERATED_ORDERS = tuple(f"{base}/FileOpenOrder/{kind}OpenOrder.log"
                         for base in ("Build/Windows", "Platforms/Windows/Build")
                         for kind in ("Cooker", "Editor"))


def generated_orders(root):
    return {rel: sha(root/rel) for rel in GENERATED_ORDERS if local(root/rel).is_file()}


def collect(project, engine, opt, provider):
    root = project.parent
    descriptor = unpack(read(project), project)
    if descriptor.get("FileVersion") != 3 or descriptor.get("EngineAssociation") != "5.9":
        raise ValueError("This workflow expects a UE 5.9 project.")
    if list(root.glob("*.uproject")) != [project]:
        raise ValueError("Require one authoritative root .uproject.")
    selected = targets(project)
    for module in descriptor.get("Modules", []):
        name = module["Name"]
        if not re.fullmatch(r"\w+", name) or not list((root/"Source").rglob(name+".Build.cs")):
            raise ValueError(f"Check required native module {name}.Build.cs")
    paths = maps(project, engine, opt.map)
    inputs = {project}
    roots = list(INPUTS)
    for folder in descriptor.get("AdditionalPluginDirectories", []):
        if not relative(root, folder).is_dir():
            raise ValueError(f"Missing additional plugin directory: {folder}")
        roots.append(folder)
    for name in roots:
        folder = relative(root, name)
        for path in files(folder, source=True):
            parts = path.relative_to(folder).parts
            if (any(s.casefold() in TRANSIENT for s in parts[:-1])
                    or path.name.lower().endswith((".pyc", ".pyo", ".tmp"))
                    or path.name.casefold() == "defaulteditorperprojectusersettings.ini"):
                continue
            inputs.add(path)
    inputs.difference_update(root/rel for rel in GENERATED_ORDERS)
    required = root/"Agent Kit/RequiredFiles.json"
    declared = []
    if (raw := read(required)) is not None:
        declared = json.loads(raw.decode("utf-8-sig"))
        if not isinstance(declared, list) or not all(isinstance(p, str) for p in declared):
            raise ValueError("RequiredFiles.json must list project-relative files.")
        inputs.add(required)
        for name in declared:
            inputs.add(require_file(relative(root, name, declared=True)))
    resources = {"required": declared}
    for group in ("dependency", "loose", "cooked"):
        members = set()
        for name in getattr(opt, group):
            path = relative(root, name)
            items = list(files(path, source=True)) if path.is_dir() else [require_file(path)]
            if not items:
                raise ValueError(f"Empty required input: {name}")
            members.update(items)
        inputs.update(members)
        resources[group] = sorted(p.relative_to(root).as_posix() for p in members)
    pins = plugin_inputs(root, engine, descriptor, inputs)
    status_paths = [project.name, *roots, *declared, *resources["dependency"], *opt.loose, *opt.cooked]
    status_paths.extend(":(exclude)"+name for name in GENERATED_ORDERS)
    source = provider_state(root, provider, opt.revision, status_paths)
    inventory = {}
    for path in sorted(inputs):
        safe_input(path)
        inventory[path.relative_to(root).as_posix()] = [path.stat().st_size, sha(path)]
    version = engine/"Build/Build.version"
    control = {key: sha(engine/path) for key, path in TOOLS.items()}
    kit = Path(__file__).parent
    helpers = {p.name: sha(p) for p in sorted(kit.glob("*.py"))}
    helpers["VERSION"] = (read(kit.parents[1]/"VERSION") or b"unknown").decode().strip()
    if local(root/"Agent Kit/Project.json").is_file():
        helpers["projectSettingsSha256"] = sha(root/"Agent Kit/Project.json")
    engine_maps = {rel: sha(engine.parent/rel) for rel in paths.values() if rel.startswith("Engine/")}
    return dict(schema=1, project=project.name, provider=source, targets=selected,
                configuration=opt.configuration, maps=paths, resources=resources, files=inventory,
                engine=unpack(read(version), version), tools=control, toolchain=toolchain(), plugins=pins,
                engineMaps=engine_maps, kit=helpers, python=sys.version.split()[0])


def freeze(work, root, source, snapshot):
    receipt = work/"Source.json"
    with receipt.open("xb") as stream:
        stream.write(encode(source))
    if snapshot:
        archive = work/"Source.zip"
        with zipfile.ZipFile(archive, "x", zipfile.ZIP_DEFLATED, compresslevel=1) as z:
            z.write(receipt, "Source.json")
            for name in source["files"]:
                z.write(local(root/name), "Project/"+name)
        with zipfile.ZipFile(archive) as z:
            if z.read("Source.json") != encode(source) or len(z.namelist()) != len(source["files"])+1:
                raise ValueError("Snapshot inventory changed during freeze.")
            for name, (_, checksum) in source["files"].items():
                with z.open("Project/"+name) as member:
                    if digest(member) != checksum:
                        raise ValueError(f"Input changed during freeze: {name}")
        return sha(archive)
