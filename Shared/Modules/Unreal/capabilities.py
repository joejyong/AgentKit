"""Build or query the local Unreal Capabilities Index. Never load project code."""

import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import stat
import sys
import tempfile


MARKER = "Agent Kit Capabilities Index"
SCHEMA = 1
INDEX = "Agent Kit/Capabilities.json"
MANIFEST = "Docs/AgentContext/Capabilities.json"
SOURCE = {".h", ".hpp", ".hh", ".hxx", ".inl", ".cpp", ".c", ".cc", ".cxx", ".cs", ".ixx"}
SKIP = {"binaries", "intermediate", "deriveddatacache", "content", "saved", "thirdparty", "node_modules"}
METADATA_LIMIT = 2 * 1024 * 1024
INDEX_LIMIT = 16 * 1024 * 1024


def _encode(value):
    return (json.dumps(value, indent=2, sort_keys=True, allow_nan=False) + "\n").encode()


def _digest(data):
    return hashlib.sha256(data).hexdigest()


def _unique(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("Duplicate JSON field.")
        result[key] = value
    return result


def _invalid_number(value):
    raise ValueError("Invalid JSON number.")


def _object(data, label):
    try:
        obj = json.loads(data.decode("utf-8-sig"), object_pairs_hook=_unique,
                         parse_constant=_invalid_number)
        if isinstance(obj, dict):
            return obj
    except (ValueError, RecursionError):
        pass
    raise ValueError(f"Expected a JSON object with unique fields in {label}.")


def _schema(obj, keys, required):
    if (type(obj.get("schema")) is not int or obj["schema"] != SCHEMA
            or set(obj) - keys or not required <= set(obj)):
        raise ValueError("Unsupported schema or fields.")


def _list(value):
    if not isinstance(value, list):
        raise ValueError("Expected a list.")
    return value


def _name(value):
    if not isinstance(value, str) or not re.fullmatch(r"[\w][\w.:-]{0,127}", value, re.ASCII):
        raise ValueError("Invalid module, plugin or tool name.")
    return value


def _parts(rel):
    if not isinstance(rel, str):
        raise ValueError("Expected a relative path.")
    parts = rel.split("/")
    for part in parts:
        if (not part or part.endswith((" ", ".")) or not part.isprintable()
                or re.search(r'[<>:"\\|?*]', part)
                or re.fullmatch(r"CON|PRN|AUX|NUL|COM[0-9¹²³]|LPT[0-9¹²³]", part.split(".")[0].strip(), re.I)):
            raise ValueError("Unsafe relative path in the Capabilities Index inputs.")
    return parts


def _stat(path):
    info = path.lstat()
    if stat.S_ISLNK(info.st_mode) or getattr(info, "st_file_attributes", 0) & 0x400:
        raise ValueError("The Capabilities Index cannot follow links or junctions.")
    if not (stat.S_ISDIR(info.st_mode) or stat.S_ISREG(info.st_mode)):
        raise ValueError("Expected a regular file or directory.")
    return info


def _locate(base, rel, directory=False):
    """Check each component before descending. Missing optional inputs are normal."""
    parts = _parts(rel)
    path = base
    for i, part in enumerate(parts):
        path = path / part
        try:
            info = _stat(path)
        except FileNotFoundError:
            return None
        if stat.S_ISDIR(info.st_mode) != (directory or i < len(parts) - 1):
            raise ValueError(f"Unexpected file type in {rel}.")
    return path


def _selected(root, project, planned=None):
    if (not root.is_absolute() or not project.is_absolute() or ".." in root.parts
            or not stat.S_ISDIR(_stat(root).st_mode) or not project.is_relative_to(root)
            or project.suffix.casefold() != ".uproject"):
        raise ValueError("Select a .uproject under the project root.")
    rel = project.relative_to(root).as_posix()
    if not _locate(root, rel) and project not in (planned or {}):
        raise ValueError("Missing selected project.")
    return rel


def _read(path, limit=METADATA_LIMIT):
    with path.open("rb") as f:
        size = os.fstat(f.fileno()).st_size
        if size > limit:
            raise ValueError("Capabilities Index input exceeds the size limit.")
        data = f.read(size + 1)
    if len(data) != size:
        raise ValueError("An input changed while reading it. Retry.")
    return data


def _children(folder, additions):
    if additions and folder in additions:
        yield from additions[folder]
    if folder.exists():
        if not stat.S_ISDIR(_stat(folder).st_mode):
            raise ValueError("Expected a project directory.")
        yield from folder.iterdir()


def _walk(folder, plugins=False, additions=None):
    children = []
    skip = SKIP - {"thirdparty"} if plugins else SKIP
    names = set(_children(folder, additions))
    for path in sorted(names, key=lambda p: p.name):
        if path.name.startswith(".") or path.name.casefold() in skip:
            continue
        _parts(path.name)
        try:
            directory = stat.S_ISDIR(_stat(path).st_mode)
        except FileNotFoundError:
            if path not in (additions or {}).get(folder, ()):
                raise
            directory = path in additions
        children.append((path, directory))
    if plugins:
        descriptors = [p for p, directory in children if not directory and p.suffix.lower() == ".uplugin"]
        if len(descriptors) > 1:
            raise ValueError("Ambiguous plugin ownership. Use one descriptor per plugin directory.")
        if descriptors:
            yield from descriptors
            return
    for path, directory in children:
        if directory:
            yield from _walk(path, plugins, additions)
        elif not plugins and path.suffix.lower() in SOURCE:
            yield path


def _named(rows):
    result = {}
    for row in _list(rows):
        if not isinstance(row, dict):
            raise ValueError("Expected a plugin or module descriptor.")
        key = _name(row.get("Name")).casefold()
        if key in result:
            raise ValueError("Ambiguous plugin or module name.")
        result[key] = row
    return result


def _target(kind):
    if kind in ("Editor", "EditorNoCommandlet", "EditorAndProgram"):
        return "editor"
    if kind in ("Runtime", "RuntimeNoCommandlet", "RuntimeAndProgram", "CookedOnly",
                "ClientOnly", "ClientOnlyNoCommandlet", "ServerOnly"):
        return "runtime"
    return "unknown"


def _targets(row):
    allowed = {"Editor", "Game", "Client", "Server"}
    for field in ("TargetAllowList", "WhitelistTargets", "TargetDenyList", "BlacklistTargets"):
        values = _list(row.get(field, []))
        if not all(isinstance(v, str) for v in values):
            raise ValueError("Invalid target filter.")
        if values:
            if field in ("TargetAllowList", "WhitelistTargets"):
                allowed.intersection_update(values)
            else:
                allowed.difference_update(values)
    return ({"editor"} if "Editor" in allowed else set()) | ({"runtime"} if allowed - {"Editor"} else set())


def _tools(values):
    names = [_name(value) for value in _list(values)]
    if len({name.casefold() for name in names}) != len(names):
        raise ValueError("Ambiguous tool names.")
    return sorted(names)


def _version(value):
    if type(value) is int and value >= 0:
        return value
    if isinstance(value, str) and re.fullmatch(r"[\w.+{} -]{1,128}", value):
        return value
    return "unknown"


class _Inventory:
    def __init__(self, root, planned=None):
        self.root = root
        self.inputs = {}
        self.planned = planned or {}
        self.children = {}
        # A preview sees the installer's exact postimages without writing a scratch project.
        for path in self.planned:
            if not path.is_relative_to(root) or ".." in path.parts or path == root:
                raise ValueError("Planned file outside the project.")
            while path != root:
                self.children.setdefault(path.parent, set()).add(path)
                path = path.parent

    def locate(self, folder, rel, directory=False):
        existing = _locate(folder, rel, directory)
        path = folder / rel
        if existing is None and path in (self.children if directory else self.planned):
            return path
        return existing

    def rel(self, path):
        return path.relative_to(self.root).as_posix()

    def read(self, path, limit=METADATA_LIMIT):
        value = self.planned.get(path, path)
        if isinstance(value, Path):
            if value != path:
                _stat(value)
            data = _read(value, limit)
        else:
            data = value
            if not isinstance(data, bytes) or len(data) > limit:
                raise ValueError("Invalid planned index input.")
        self.inputs[self.rel(path)] = _digest(data.replace(b"\r\n", b"\n"))
        return data

    def files(self, folder, values, guides=False):
        paths = []
        for rel in _list(values):
            parts = _parts(rel)
            if (parts[0].casefold() in SKIP | {"agent kit", "plugins"}
                    or any(p.startswith(".") for p in parts)):
                raise ValueError("Use provider-local documentation or schema files.")
            path = self.locate(folder, rel)
            if not path or (guides and path.suffix.lower() not in (".md", ".markdown", ".txt")):
                raise ValueError("Missing input or unsupported guide.")
            self.read(path, INDEX_LIMIT)
            paths.append(self.rel(path))
        return sorted(set(paths))

    def docs(self, folder, provider, targets, modules):
        plugin = provider["state"] != "project"
        locations = ("AgentContext", "Docs/AgentContext") if plugin else ("Docs/AgentContext",)
        manifests = [path for location in locations
                     if (path := self.locate(folder, f"{location}/Capabilities.json"))]
        if len(manifests) > 1:
            raise ValueError("Keep one Capabilities.json per plugin. Check AgentContext and Docs/AgentContext.")
        manifest = manifests[0] if manifests else None
        if not manifest:
            names = ["README.md", "Docs/README.md", "Docs/AgentContext.md",
                     "Documentation/README.md"]
            if plugin:
                names.extend(("AGENTS.md", "Tools/MCP/README.md"))
            for location in locations:
                context = self.locate(folder, location, directory=True)
                if context:
                    names.extend(f"{location}/{p.name}" for p in _children(context, self.children)
                                 if p.suffix.lower() == ".md" and not p.name.startswith("."))
            provider["guides"] = self.files(folder, [n for n in names if self.locate(folder, n)], True)
            return
        provider["manifest"] = self.rel(manifest)
        doc = _object(self.read(manifest), provider["manifest"])
        _schema(doc, {"schema", "version", "guides", "inputs", "toolsets"}, {"schema"})
        if "version" in doc:
            provider["manifestVersion"] = _version(doc["version"])
        provider["guides"] = self.files(folder, doc.get("guides", []), True)
        provider["inputs"] = self.files(folder, doc.get("inputs", []))
        toolsets = {}
        for row in _list(doc.get("toolsets", [])):
            if not isinstance(row, dict) or set(row) - {"target", "name", "tools", "module", "guides"}:
                raise ValueError("Unexpected toolset fields.")
            name, target = _name(row.get("name")), row.get("target")
            if target not in ("editor", "runtime") or (target, name.casefold()) in toolsets:
                raise ValueError("Invalid target or duplicate toolset.")
            entry = {"name": name, "target": target, "tools": _tools(row.get("tools", [])),
                     "guides": self.files(folder, row.get("guides", []), True)}
            applicable = targets
            if "module" in row:
                module = modules.get(_name(row["module"]).casefold())
                if module is None or (target == "runtime" and _target(module.get("Type")) == "editor"):
                    raise ValueError("Unknown module or incompatible target.")
                entry["module"] = module["Name"]
                applicable = targets & _targets(module)
            toolsets[target, name.casefold()] = entry if target in applicable else None
        provider["toolsets"] = [toolsets[k] for k in sorted(toolsets) if toolsets[k]]

    def provider(self, descriptor, reference=None, info=None):
        plugin = reference is not None
        prefix = "plugin:" if plugin else "project:"
        provider = {"id": prefix + descriptor.stem, "descriptor": self.rel(descriptor), "state": "project"}
        targets = {"editor", "runtime"}
        if plugin:
            raw = self.read(descriptor)
            if reference.get("Enabled") is False:
                provider["state"] = "disabled"
                return provider
            info = _object(raw, provider["descriptor"])
            default = "Enabled" not in reference
            enabled = info.get("EnabledByDefault") if default else reference["Enabled"]
            if enabled is not None and type(enabled) is not bool:
                raise ValueError("Invalid plugin enablement.")
            if enabled is False:
                provider["state"] = "disabled"
                return provider
            provider["state"] = "enablement unknown" if enabled is None else (
                "enabled by default" if default else "enabled")
            targets = _targets(reference)
            if len(targets) < 2:
                provider["targets"] = sorted(targets)
        for key in ("Version", "VersionName", "EngineAssociation", "EngineVersion"):
            if key in info:
                provider[key] = _version(info[key])
        modules = _named(info.get("Modules", []))
        rows = {}
        for key, module in modules.items():
            target = _target(module.get("Type"))
            if target == "unknown" or target in targets & _targets(module):
                rows[key] = {"name": module["Name"], "target": target}
        folder = descriptor.parent
        source = self.locate(folder, "Source", directory=True)
        if source:
            for path in _walk(source, additions=self.children):
                data = self.read(path, INDEX_LIMIT)
                if b"AICallable" in data and b"UFUNCTION" in data:
                    key = path.relative_to(source).parts[0].casefold()
                    if key in rows:
                        rows[key].setdefault("sourceHints", []).append(self.rel(path))
                    elif key not in modules:
                        provider.setdefault("unassignedHints", []).append(self.rel(path))
        provider["modules"] = [rows[k] for k in sorted(rows)]
        try:
            self.docs(folder, provider, targets, modules)
        except ValueError as exc:
            raise ValueError(f"{self.rel(descriptor)} documentation: {exc}") from exc
        # The provider digest travels with the plugin even when installed in a different folder.
        prefix = self.rel(folder)
        prefix = "" if prefix == "." else prefix + "/"
        provider["revision"] = _digest(_encode({
            name[len(prefix):]: digest for name, digest in self.inputs.items() if name.startswith(prefix)
        }))
        return provider

    def collect(self, project):
        info = _object(self.read(project), self.rel(project))
        providers = [self.provider(project, info=info)]
        references = _named(info.get("Plugins", []))
        plugins = self.locate(project.parent, "Plugins", directory=True)
        local = {}
        if plugins:
            for descriptor in _walk(plugins, plugins=True, additions=self.children):
                key = _name(descriptor.stem).casefold()
                if key in local:
                    raise ValueError("Ambiguous local plugin descriptors.")
                local[key] = descriptor
        for key in sorted(set(local) | set(references)):
            reference = references.get(key, {})
            if "Enabled" in reference and type(reference["Enabled"]) is not bool:
                raise ValueError("Invalid plugin enablement.")
            if key in local:
                providers.append(self.provider(local[key], reference))
            else:
                state = "disabled" if reference.get("Enabled") is False else "declared only"
                providers.append({"id": "plugin:" + reference["Name"], "state": state})
        return providers


def plugin_documents(descriptor: Path) -> list[str]:
    """List validated guides, manifest and declared inputs relative to a plugin."""
    if (not descriptor.is_absolute() or ".." in descriptor.parts
            or descriptor.suffix.lower() != ".uplugin"):
        raise ValueError("Select a local .uplugin descriptor.")
    folder = descriptor.parent
    for parent in reversed(descriptor.parents):
        _stat(parent)
    path = _locate(folder, descriptor.name)
    if not path:
        raise ValueError("Missing plugin descriptor.")
    info = _object(_read(path), descriptor.name)
    inventory = _Inventory(folder)
    inventory.docs(folder, {"state": "local"}, {"editor", "runtime"}, _named(info.get("Modules", [])))
    return sorted(inventory.inputs)


def _seal(index):
    data = _encode({**index, "checksum": _digest(_encode(index))})
    if len(data) > INDEX_LIMIT:
        raise ValueError("The generated Capabilities Index exceeds the size limit.")
    return data


def _open_index(data):
    index = _object(data, INDEX)
    keys = {"generatedBy", "schema", "revision", "project", "providers", "snapshot", "checksum"}
    _schema(index, keys, keys)
    index.pop("checksum")
    if (index["generatedBy"] != MARKER or not isinstance(index["project"], str)
            or not isinstance(index["revision"], str) or not re.fullmatch("[a-f0-9]{64}", index["revision"])
            or not isinstance(index["providers"], list) or not isinstance(index["snapshot"], list)
            or _seal(index) != data):
        raise ValueError(f"Unrecognised or edited {INDEX}. Preserve it and resolve the conflict first.")
    return index


def is_generated(data: bytes) -> bool:
    """Accept only our complete, byte-identical generated format."""
    try:
        _open_index(data)
        return True
    except (ValueError, RecursionError):
        return False


def generate(root: Path, project: Path, previous: bytes | None = None, *, planned=None) -> bytes:
    """Return a deterministic index, keeping evidence only for unchanged inputs."""
    rel = _selected(root, project, planned)
    old = _open_index(previous) if previous is not None else None
    inventory = _Inventory(root, planned)
    index = {"generatedBy": MARKER, "schema": SCHEMA, "project": rel,
             "providers": inventory.collect(project)}
    index["revision"] = _digest(_encode({"index": index, "inputs": inventory.inputs}))
    index["snapshot"] = old["snapshot"] if old and old["revision"] == index["revision"] else []
    return _seal(index)


def _import_snapshot(root, rel, data):
    path = _locate(root, rel)
    if not path or path.suffix.lower() != ".json":
        raise ValueError("Select a project-relative JSON evidence file.")
    capture = _object(_read(path), rel)
    keys = {"schema", "project", "revision", "toolsets"}
    _schema(capture, keys, keys)
    index = _open_index(data)
    if capture["project"] != index["project"] or capture["revision"] != index["revision"]:
        raise ValueError("Evidence belongs to a different project or source revision.")
    declared = {(p["id"], t["target"], t["name"]) for p in index["providers"]
                if p["state"] in ("project", "enabled", "enabled by default")
                for t in p.get("toolsets", [])}
    snapshot = {}
    for row in _list(capture["toolsets"]):
        if not isinstance(row, dict) or set(row) != {"provider", "name", "target", "tools"}:
            raise ValueError("Unexpected evidence fields.")
        key = row["provider"], row["target"], row["name"]
        if not all(isinstance(v, str) for v in key) or key not in declared or key in snapshot:
            raise ValueError("Duplicate or undeclared evidence toolset.")
        snapshot[key] = {**row, "tools": _tools(row["tools"])}
    if not snapshot:
        raise ValueError("Evidence needs at least one toolset.")
    index["snapshot"] = [snapshot[k] for k in sorted(snapshot)]
    return _seal(index)


def _compare_snapshot(data):
    """Require exact names for each supplied host toolset. An omitted group has no coverage."""
    index = _open_index(data)
    declared = {(p["id"], t["target"], t["name"]): set(t["tools"])
                for p in index["providers"] for t in p.get("toolsets", [])}
    failed = False
    for row in index["snapshot"]:
        key = row["provider"], row["target"], row["name"]
        expected, actual = declared[key], set(row["tools"])
        if not expected:
            print("No declared tool names to compare for", *key)
            failed = True
            continue
        for title, difference in (("Missing", expected - actual), ("Unexpected", actual - expected)):
            if difference:
                print(title, *key, "|", _preview(sorted(difference), "", ""))
                failed = True
    if not failed:
        print(f"Matched {len(index['snapshot'])} supplied toolset(s). Check schemas and host identity separately.")
    return 1 if failed else 0


def _existing(root):
    path = _locate(root, INDEX)
    return _read(path, INDEX_LIMIT) if path else None


def _write(root, previous, data):
    destination = root / INDEX
    if not _locate(root, "Agent Kit", directory=True):
        raise ValueError("Missing Agent Kit directory.")
    fd, temp = tempfile.mkstemp(dir=destination.parent, prefix=".capabilities-")
    try:
        with os.fdopen(fd, "wb") as stream:
            stream.write(data)
            stream.flush()
            os.fsync(stream.fileno())
        if _existing(root) != previous:
            raise ValueError("The Capabilities Index changed during refresh. Retry.")
        if previous is None:
            if os.name == "nt":
                os.rename(temp, destination)
            else:
                os.link(temp, destination)
        else:
            mode = _stat(destination).st_mode
            if not mode & stat.S_IWUSR:
                raise ValueError("The Capabilities Index is read-only.")
            os.chmod(temp, stat.S_IMODE(mode))
            os.replace(temp, destination)
    finally:
        Path(temp).unlink(missing_ok=True)


def _preview(names, query, empty):
    matching = [n for n in names if query and query.casefold() in n.casefold()]
    values = matching or names
    extra = len(names) - len(values[:4])
    suffix = f" (+{extra} more)" if extra else ""
    return ", ".join(values[:4]) + suffix if values else empty


def _rows(provider, snapshot, query):
    label = f"{provider['id']} ({provider['state']})"
    if "targets" in provider:
        label += " targets " + (", ".join(provider["targets"]) or "none")
    version = provider.get("VersionName", provider.get("EngineAssociation", provider.get("Version", "")))
    revision = provider.get("revision", "")[:12]
    yield f"{label} {provider.get('descriptor', '')} {version} {revision}".rstrip()
    for path in provider.get("guides", []):
        yield f"{label} guide {path}"
    for t in provider.get("toolsets", []):
        heading = f"{label} {t['target']} {t['name']}"
        if "module" in t:
            heading += f" [{t['module']}]"
        guides = t["guides"] or provider["guides"] or [provider["manifest"]]
        names = _preview(t["tools"], query, "(see guide)")
        yield f"{heading} declared {names} | {guides[0]}"
        for path in t["guides"]:
            yield f"{heading} guide {path}"
        key = provider["id"], t["target"], t["name"]
        if key in snapshot:
            names = _preview(snapshot[key], query, "(empty)")
            yield f"{heading} previous tools/list {names} | {guides[0]}"
    for m in provider.get("modules", []):
        heading = f"{label} {m['target']} module {m['name']}"
        yield heading
        for path in m.get("sourceHints", []):
            yield f"{heading} AICallable hint {path}"
    for path in provider.get("unassignedHints", []):
        yield f"{label} unknown module AICallable hint {path}"


def _show(index, query, limit):
    print(f"Capabilities Index for {index['project']} (cached, {index['revision'][:12]})")
    print("Run check for freshness. Verify the current server and tools/list before use.")
    snapshot = {(t["provider"], t["target"], t["name"]): t["tools"] for t in index["snapshot"]}
    hits = 0
    for provider in sorted(index["providers"], key=lambda p: not p.get("toolsets")):
        for line in _rows(provider, snapshot, query):
            if query.casefold() not in line.casefold():
                continue
            if hits == limit:
                print(f"More matches in {INDEX}. Narrow the query or raise --limit.")
                return
            print(line)
            hits += 1
    if not hits:
        print("No matching entry.")


def run(root: Path, project: Path, args: list[str]) -> int:
    parser = argparse.ArgumentParser(description=__doc__, prog="kit.py capabilities")
    actions = parser.add_subparsers(dest="action", required=True)
    show = actions.add_parser("show", help="Read the cached index without scanning the project.")
    show.add_argument("query", nargs="?", default="", help="Match a provider, module, tool or path.")
    show.add_argument("--limit", type=int, choices=range(1, 101), metavar="N", default=15)
    check = actions.add_parser("check", help="Check the index against local inputs without writing.")
    check.add_argument("--evidence", metavar="FILE", help="Also compare names in a scoped toolset capture.")
    refresh = actions.add_parser("refresh", help="Rebuild the local Capabilities Index.")
    options = refresh.add_mutually_exclusive_group()
    options.add_argument("--evidence", metavar="FILE", help="Import a project-relative tools/list snapshot.")
    options.add_argument("--clear-evidence", action="store_true", help="Forget the previous snapshot.")
    opt = parser.parse_args(args)
    try:
        rel = _selected(root, project)
        old = _existing(root)
        if opt.action == "show":
            if old is None:
                raise ValueError("Missing Capabilities Index. Run capabilities refresh.")
            index = _open_index(old)
            if index["project"] != rel:
                raise ValueError("The Capabilities Index refers to a different project.")
            _show(index, opt.query, opt.limit)
            return 0
        data = generate(root, project, old)
        if opt.action == "check":
            if old != data:
                print("Missing or stale Capabilities Index. Run capabilities refresh.")
                return 1
            if opt.evidence:
                return _compare_snapshot(_import_snapshot(root, opt.evidence, data))
            print("Capabilities Index matches local inputs. Live tools remain unverified.")
            return 0
        if opt.evidence:
            data = _import_snapshot(root, opt.evidence, data)
        elif opt.clear_evidence:
            data = _seal({**_open_index(data), "snapshot": []})
        if old != data:
            _write(root, old, data)
        print(f"{INDEX} {'updated' if old != data else 'unchanged'}. Revision {_open_index(data)['revision']}")
        return 0
    except (OSError, ValueError, RecursionError) as exc:
        print(f"Capabilities Index: {exc}", file=sys.stderr)
        return 2
