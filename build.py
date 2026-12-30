"""Rebuild the reviewed Agent Kit distribution without reading a consumer workspace."""
import argparse
import hashlib
import io
import json
from pathlib import Path
import stat
import tempfile
import zipfile
import re


ROOT = Path(__file__).resolve().parent
MANIFEST = "agent-kit.json"
DEFAULT_OUTPUT = ROOT / "dist"
LAUNCHER = "Install Agent Kit.cmd"


def digest(data):
    return hashlib.sha256(data).hexdigest()


def members(path):
    info = path.lstat()
    if stat.S_ISLNK(info.st_mode) or getattr(info, "st_file_attributes", 0) & 0x400:
        raise ValueError(f"Linked release path: {path}")
    if stat.S_ISDIR(info.st_mode):
        for child in path.iterdir():
            yield from members(child)
    elif stat.S_ISREG(info.st_mode):
        yield path.relative_to(ROOT).as_posix()
    else:
        raise ValueError(f"Unexpected release path: {path}")


def add_member(archive, name, data, compression=zipfile.ZIP_STORED):
    member = zipfile.ZipInfo(name, (2026, 1, 1, 0, 0, 0))
    member.create_system = 0
    member.external_attr = 0o100644 << 16
    archive.writestr(member, data, compress_type=compression)


def windows_package(manifest, payload):
    template = (ROOT / LAUNCHER).read_text(encoding="utf-8")
    if template.count("@ARCHIVE@") != 1 or template.count("@SHA256@") != 1:
        raise ValueError("Expected one archive name and checksum in the Windows launcher.")
    script = template.replace("@ARCHIVE@", manifest["asset"]).replace("@SHA256@", manifest["sha256"])
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        add_member(archive, LAUNCHER, script.replace("\n", "\r\n").encode())
        add_member(archive, manifest["asset"], payload, zipfile.ZIP_STORED)
    return manifest["asset"][:-4] + "-Windows.zip", buffer.getvalue()


def build():
    """Build from a clean Shared tree. Never embed local state or an outside dependency."""
    shared = ROOT / "Shared"
    files = {}
    names = sorted(members(shared), key=str.casefold)
    if len(set(n.casefold() for n in names)) != len(names):
        raise ValueError("Duplicate case-insensitive paths.")
    version = (shared / "VERSION").read_text(encoding="utf-8").strip()
    edition = json.loads((shared / "Tools/edition.json").read_bytes())["name"]
    if (not re.fullmatch(r"[0-9]+[.][0-9]+[.][0-9]+", version)
            or not re.fullmatch(r"[a-z0-9]+(?:/[0-9]+[.][0-9]+)?", edition)):
        raise ValueError("Invalid version or edition.")
    if ("Shared/Tools/edition.py" in names) != (edition != "main"):
        raise ValueError("Check the edition marker and source branch.")
    if not {"Shared/kit.py", "Shared/Installer/deploy.py", "Shared/Tools/policy.py"} <= set(names):
        raise ValueError("Incomplete Kit source.")
    suffix = edition.replace("/", "-")
    output = io.BytesIO()
    with zipfile.ZipFile(output, "w") as archive:
        for name in names:
            path = ROOT / name
            if ("__pycache__" in path.parts or any(p.startswith(".") for p in Path(name).parts)
                    or (path.name != "VERSION" and path.suffix not in
                        {".md", ".json", ".py", ".base", ".clang-format", ".yaml"})):
                raise ValueError(f"Review unexpected package input: {name}")
            raw = path.read_bytes()
            files[name] = digest(raw)
            add_member(archive, "Agent Kit/" + name, raw)
    payload = output.getvalue()
    manifest = dict(schema=1, version=version, edition=edition,
                    asset=f"Agent-Kit-{version}-{suffix}.zip", files=files, bytes=len(payload),
                    sha256=digest(payload))
    return manifest, payload


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, help="Defaults to dist/<edition>.")
    parser.add_argument("--verify", type=Path, help="Compare with a previously reviewed manifest.")
    args = parser.parse_args()
    try:
        manifest, data = build()
        windows_name, windows_data = windows_package(manifest, data)
        manifest["windows"] = {"asset": windows_name, "sha256": digest(windows_data), "bytes": len(windows_data)}
        if args.verify and manifest != json.loads(args.verify.read_bytes()):
            raise ValueError("Reviewed manifest differs. No output written.")
        output = (args.output or DEFAULT_OUTPUT / manifest["edition"].replace("/", "-")).resolve()
        if output.is_relative_to(ROOT) and not output.is_relative_to(DEFAULT_OUTPUT):
            raise ValueError("Keep built files under dist or outside the checkout.")
        output.mkdir(parents=True, exist_ok=True)
        for name, raw in ((manifest["asset"], data), (windows_name, windows_data),
                          (MANIFEST, (json.dumps(manifest, indent=2) + "\\n").encode())):
            with tempfile.TemporaryDirectory(dir=output) as temp:
                file = Path(temp) / name
                file.write_bytes(raw)
                file.replace(output / name)
            print(name, digest(raw))
        print(f"{len(manifest['files'])} portable files in {output}")
    except (OSError, ValueError, KeyError, TypeError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
