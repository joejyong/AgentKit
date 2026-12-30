"""Reversible UE 5.9 opt-ins for projects whose owners have reviewed feature use."""
import base64
import hashlib
import json
import os
from pathlib import Path
import re

from bootstrap import append_plugins, apply, encode, local, read, unique, unpack

RENDERER = "[/Script/Engine.RendererSettings]"
UDP = "[/Script/UdpMessaging.UdpMessagingSettings]"
CANDIDATES = {"NFORDenoise": "Experimental", "NNEDenoiser": "NNE", "UdpMessaging": "Messaging"}


def engine_plugins(engine):
    engine = local(engine)
    if engine.name.lower() != "engine":
        engine /= "Engine"
    version = engine / "Build/Build.version"
    data = unpack(read(version) or b"{}", version)
    if (data.get("MajorVersion"), data.get("MinorVersion")) != (5, 9):
        raise ValueError("Expected UE 5.9. Requalify the profile for other versions.")
    print(f"UE 5.9.{data.get('PatchVersion')} CL {data.get('Changelist')}")
    return engine / "Plugins"


def ini_values(text, section, keys):
    active = False
    for line in text.splitlines():
        line = line.strip()
        if line.startswith("["):
            active = line.casefold() == section.casefold()
        key, eq, value = line.partition("=")
        if active and eq and key.strip().lstrip("+-!.").lower() in keys:
            yield value.partition(";")[0].strip().lower()


def transport_off(raw):
    text = raw.decode("utf-8-sig")
    missing = [key + "=False" for key in ("EnabledByDefault", "EnableTransport", "EnableTunnel")
               if not list(ini_values(text, UDP, {key.lower()}))]
    return insert_settings(raw, UDP, missing) if missing else raw


def insert_settings(raw, section, settings):
    text = raw.decode("utf-8-sig")
    newline = "\r\n" if "\r\n" in text else "\n"
    headings = list(re.finditer(r"(?im)^[ \t]*" + re.escape(section) + r"[ \t]*\r?$", text))
    if len(headings) > 1:
        raise ValueError(f"Review repeated {section} sections.")
    setting = newline.join(settings) + newline
    if headings:
        pos = text.find("\n", headings[0].end())
        if pos < 0:
            text += newline + setting
        else:
            text = text[:pos+1] + setting + text[pos+1:]
    else:
        text += (newline if text else "") + section + newline + setting
    return (b"\xef\xbb\xbf" if raw.startswith(b"\xef\xbb\xbf") else b"") + text.encode()


def files(folder, *, source=False):
    if not local(folder).exists():
        return
    for base, dirs, names in os.walk(folder, onerror=raise_error):
        local(Path(base))
        if source:
            dirs[:] = [d for d in dirs if d.casefold() not in {"intermediate", "binaries", "saved", ".git"}]
        for d in dirs:
            local(Path(base)/d)
        for name in names:
            yield local(Path(base)/name)


def raise_error(error):
    raise error


def plugin_descriptor(raw, path):
    # UE permits trailing commas. Some shipped descriptors repeat unrelated metadata.
    # Keep strict duplicate checks for every field used by this dependency walk.
    def graph_fields(pairs):
        return unique((k, v) for k, v in pairs if k in {"EnabledByDefault", "Plugins", "Name", "Enabled"})

    def parse(source):
        result = json.loads(source.decode("utf-8-sig"), object_pairs_hook=graph_fields)
        if not isinstance(result, dict):
            raise ValueError(f"Invalid engine plugin descriptor: {path}")
        return result

    try:
        return parse(raw)
    except json.JSONDecodeError:
        return parse(re.sub(rb'"(?:[^"\\]|\\.)*"|,(?=\s*[}\]])',
                             lambda m: b"" if m[0] == b"," else m[0], raw))


def check_dependencies(project, data, engine, names, shader_change=False):
    """Conservative precheck. The receipt, cook and feature tests remain necessary."""
    if not names and not shader_change:
        return
    for name in names:
        path = engine / CANDIDATES[name] / name / (name + ".uplugin")
        if unpack(read(path) or b"{}", path).get("EnabledByDefault") is not True:
            raise ValueError(f"Recheck the installed descriptor for {name}: {path}")
    if data.get("AdditionalPluginDirectories"):
        raise ValueError("Review additional plugin directories before excluding plugins.")
    wanted = {n.lower() for n in names}
    references = {n.lower().encode() for n in names}
    if shader_change:
        references.update([b"r.pathtracing", b"gpulightmass"])
    if "udpmessaging" in wanted:
        references.update([b"livelink", b"multiuser", b"messagingcommon", b"messageendpoint"])
    for directory in ("Source", "Plugins", "Content", "Config"):
        for path in files(project.parent/directory, source=True):
            ext = path.suffix.casefold()
            if ext not in (".cs", ".cpp", ".h", ".uplugin", ".uasset", ".umap", ".ini"):
                continue
            if path == project.parent/"Config/DefaultEngine.ini" and ext == ".ini":
                continue  # handled by ini_values
            if ext == ".uplugin" and path.stem.casefold() in wanted:
                raise ValueError(f"Project plugin shadows an engine plugin: {path}")
            # Scan in blocks including the boundary. This is a reference hint, not an asset parser.
            tail = b""
            with path.open("rb") as stream:
                while block := stream.read(1024 * 1024):
                    buf = tail + block.lower()
                    for token in references:
                        if token in buf or token.decode().encode("utf-16-le") in buf:
                            raise ValueError(f"Check {token.decode()} reference in {path} before excluding {', '.join(names)}.")
                    tail = buf[-128:]

    # Follow enabled engine references transitively, including default roots.
    explicit = {p["Name"].lower(): p["Enabled"] for p in data.get("Plugins", [])}
    graph, roots = {}, set()
    for path in engine.rglob("*.uplugin"):
        raw = read(path)
        key = path.stem.lower()
        item = plugin_descriptor(raw, path)
        graph[key] = {p["Name"].lower() for p in item.get("Plugins", []) if p.get("Enabled")}
        default = item.get("EnabledByDefault") and not data.get("DisableEnginePluginsByDefault")
        if explicit.get(key, default) and key not in wanted:
            roots.add(key)
    pending = list(roots)
    while pending:
        key = pending.pop()
        for dep in graph.get(key, ()):
            if dep in wanted:
                raise ValueError(f"{key} requires {dep}. Preserve the dependency and review the profile.")
            if dep not in roots and explicit.get(dep, True):
                roots.add(dep)
                pending.append(dep)


def profile(project, data, opt):
    ini = project.parent / "Config/DefaultEngine.ini"
    state = project.parent / "Publish/Profiles" / (project.stem + ".json")
    targets = [project, ini]
    backup = read(state)
    history = json.loads(backup) if backup else []
    if opt.action == "restore":
        if not history:
            print("No applied profile.")
            return
        changes = {}
        for target in targets:
            record = history[-1].get(target.name)
            if record:
                current = read(target)
                if current is None or hashlib.sha256(current).hexdigest() != record["after"]:
                    raise ValueError(f"Changed since profile. Preserve edits and merge manually: {target}")
                changes[target] = (current, base64.b64decode(record["before"]), None)
        history.pop()
    else:
        if not (opt.no_udp or opt.realtime or opt.no_denoiser or opt.no_nfor or opt.transport_off):
            raise ValueError("Specify exclusions after dependency review. See profile --help.")
        engine = engine_plugins(opt.engine)
        raw = read(project)
        if unpack(raw, project) != data:
            raise ValueError("Descriptor changed. Retry.")
        old_ini = read(ini)
        if old_ini is None:
            raise ValueError("Expected Config/DefaultEngine.ini. Review the project layout.")
        configs = [old_ini.decode("utf-8-sig")]
        for folder in ("Config", "Platforms"):
            for path in files(project.parent/folder, source=True):
                if path != ini and path.suffix.lower() == ".ini":
                    configs.append(read(path).decode("utf-8-sig"))

        def values_for(section, keys):
            return [value for text in configs for value in ini_values(text, section, keys)]

        entries = data.get("Plugins", [])
        explicit = {p["Name"].lower(): p["Enabled"] for p in entries}
        if len(explicit) != len(entries) or any(type(b) is not bool for b in explicit.values()):
            raise ValueError("Review duplicate or ambiguous project plugins.")
        names, new_ini, shader_change = [], old_ini, False
        if opt.realtime or opt.no_denoiser or opt.no_nfor:
            values = values_for(RENDERER, {"r.pathtracing"}) + values_for("[SystemSettings]", {"r.pathtracing"})
            if (explicit.get("nnedenoiser") or explicit.get("nfordenoise") or explicit.get("openimagedenoise")
                    or explicit.get("optixdenoise") or any(v not in ("0", "false") for v in values)):
                print("Preserving project path tracing / denoiser opt-in.")
            else:
                shader_change = opt.realtime and not values and not explicit.get("gpulightmass")
                if opt.realtime and explicit.get("gpulightmass"):
                    print("Preserving renderer settings for GPU Lightmass.")
                if shader_change:
                    new_ini = insert_settings(old_ini, RENDERER, ["r.PathTracing=False"])
                if opt.realtime or opt.no_denoiser:
                    names.append("NNEDenoiser")
                if opt.no_nfor:
                    names.append("NFORDenoise")
        before_udp = new_ini
        if opt.no_udp or opt.transport_off:
            values = values_for(UDP, {"enabledbydefault", "enabletransport", "enabletunnel"})
            uses_bus = any(explicit.get(n) for n in ("udpmessaging", "livelink", "livelinkhub",
                                                        "multiuserclient", "concertsyncclient"))
            if uses_bus or any(v not in ("0", "false") for v in values):
                print("Preserving project UDP opt-in.")
            elif opt.transport_off:
                new_ini = transport_off(new_ini)
            else:
                names.append("UdpMessaging")
        check_dependencies(project, data, engine, names, shader_change)
        names = [n for n in names if n.lower() not in explicit]
        additions = [dict(Name=n, Enabled=False) for n in names]
        updated = append_plugins(raw, project, data, additions) if additions else raw
        changes = {p: (a, b, None) for p, a, b in [(project, raw, updated), (ini, old_ini, new_ini)] if a != b}
        if not changes:
            print("No pending profile changes.")
            return
        print("Exclude:", names, "| Set r.PathTracing=False:", shader_change,
              "| Update UDP transport:", new_ini != before_udp)
        if opt.check:
            raise ValueError("Profile has unapplied changes.")
        history.append({p.name: {"before": base64.b64encode(a).decode(), "after": hashlib.sha256(b).hexdigest()}
                        for p, (a, b, _) in changes.items()})
    changes[state] = (backup, encode(history), None)
    for path in changes:
        print("Apply" if opt.apply else "Preview", path)
    if opt.apply:
        apply(changes, None, None)
        print("Recheck the Capabilities Index and recook from a fresh stage.")
