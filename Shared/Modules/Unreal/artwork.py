"""Batch saved artwork exceptions for a UE 5.9 candidate."""
import argparse
from collections import defaultdict
import hashlib
import json
import os
from pathlib import Path
import re
import statistics
import subprocess
import tempfile

from bootstrap import engine_root, local
import notes


MESHES = {"StaticMesh", "SkeletalMesh"}
TEXTURES = {"Texture2D", "TextureCube", "Texture2DArray", "VolumeTexture", "TextureCubeArray"}


def load(path):
    return json.loads(local(path).read_text(encoding="utf-8-sig"))


def scan(project, args, destination):
    maps = sorted(set(args.map))
    roots = sorted(set(args.root or ([] if maps else ["/Game"])))
    for name in maps + roots:
        if not re.fullmatch(r"/[\w-]+(?:/[\w -]+)*", name):
            raise ValueError(f"Use a long package or folder name, without an object suffix: {name}")
    config = dict(project=str(project), maps=maps, roots=roots, file=str(destination),
                  scope=roots + ["map:" + name for name in maps])
    exe = local(engine_root(args.engine) / "Binaries/Win64/UnrealEditor-Cmd.exe")
    script = Path(__file__).with_name("artwork_registry.py")
    command = [exe, project, "-run=pythonscript", "-script=" + script.as_posix(),
               "-EnablePlugins=PythonScriptPlugin", "-unattended", "-nop4", "-NoPipInstall",
               "-nullrhi", "-nosound", "-nosplash", "-NoLiveCoding", "-NoAutoReimport",
               "-NoShaderCompile", "-stdout", "-UTF8Output"]
    log = destination.with_name("registry.log")
    with log.open("xb") as stream:
        run = subprocess.run(command, cwd=project.parent, stdout=stream, stderr=subprocess.STDOUT,
                             env=dict(os.environ, AGENT_KIT_ARTWORK=json.dumps(config)), timeout=900)
    if run.returncode or not destination.is_file():
        raise ValueError(f"UE registry collection failed. Check PythonScriptPlugin and {log}")
    return load(destination)


def approvals(directory):
    accepted = {}
    for path in sorted(notes.walk(directory)):
        page = notes.read(path)
        if not page:
            continue
        meta, body = page
        if meta.get("type") != "decision" or meta.get("status") != "accepted":
            continue
        if not path.stem.startswith("ADR-") or not notes.ID.match(path.stem):
            continue
        for key in re.findall(r"(?m)^Artwork-keep: ([0-9a-f]{24})[ \t]*$", body):
            accepted[key] = path.relative_to(directory).as_posix()
    return accepted


def positive(value):
    return type(value) is int and value > 0


def peers(row):
    size = row.get("size")
    if not isinstance(size, list) or len(size) != 3 or not all(type(n) is int and n >= 0 for n in size):
        return None
    if not max(size):
        return None
    group = row.get("use") or row["path"].rsplit("/", 1)[0]
    return group, row["kind"], max(size).bit_length()


def outliers(groups):
    for (group, kind, band), rows in groups.items():
        # Include adjacent size bands so a 15 cm fork can be compared with a 26 cm plate.
        counts = sorted(r["count"] for i in (band - 1, band, band + 1)
                        for r in groups.get((group, kind, i), ()))
        if len(counts) < 2:
            continue
        # Exclude the candidate itself, including for a fork and just one plate.
        baseline = statistics.median(counts[:-1])
        for row in rows:
            # Above the median, excluding any one such value gives the same peer median.
            if row["count"] >= max(100000, 8 * baseline):
                row["reasons"].append("relative-density")
                row["peerMedian"] = baseline
                row["peers"] = len(counts) - 1


def assess(data, project, context, approved):
    if (not isinstance(data, dict) or data.get("schema") != 1 or data.get("project") != project
            or not isinstance(data.get("assets"), list) or not isinstance(data.get("scope"), list)
            or not data["scope"] or not all(isinstance(s, str) and s for s in data["scope"])):
        raise ValueError("Expected a schema 1 artwork inventory for " + project)
    if not isinstance(context, dict) or not all(isinstance(v, str) and v.strip() for v in context.values()):
        raise ValueError("Expected context mapping package paths to use groups")
    gaps = data.get("gaps", [])
    if not isinstance(gaps, list) or not all(isinstance(g, str) for g in gaps):
        raise ValueError("Invalid inventory gaps")
    gaps = list(gaps)
    if not data["assets"]:
        gaps.append("No saved meshes or textures in scope")
    groups = defaultdict(list)
    rows = {}
    meshes = 0
    ungrouped = 0
    for item in data["assets"]:
        if not isinstance(item, dict) or not isinstance(item.get("path"), str):
            raise ValueError("Missing inventory path")
        path, kind = item["path"], item.get("kind")
        if (not path.startswith("/") or path.casefold() in rows or not isinstance(kind, str)
                or kind not in MESHES | TEXTURES):
            raise ValueError(f"Invalid or duplicate inventory asset: {path}")
        row = dict(path=path, kind=kind, use=context.get(path), reasons=[])
        rows[path.casefold()] = (row, item)
        if kind in MESHES:
            meshes += 1
            enabled = item.get("nanite")
            if type(enabled) is not bool:
                gaps.append(path + " missing Nanite state")
            if enabled is False:
                row["reasons"].append("nanite-off")
            source = "naniteTriangles" if enabled is not False else "triangles"
            count = item.get(source)
            if not positive(count):
                gaps.append(path + " missing " + source)
                if source == "triangles" or not positive(item.get("triangles")):
                    continue
                source, count = "triangles", item["triangles"]
            row.update(count=count, basis=source)
            if count > 1000000:
                row["reasons"].append("over-million")
            if group := peers(item | row):
                groups[group].append(row)
            else:
                ungrouped += 1
        else:
            width, height, cap = (item.get(k) for k in ("width", "height", "cap"))
            if type(cap) is not int or cap < 0:
                gaps.append(path + " missing texture cap")
                cap = None
            if not positive(width) or not positive(height):
                gaps.append(path + " missing texture dimensions")
                continue
            row.update(width=width, height=height, cap=cap)
            if max(width, height) >= 4096:
                row["reasons"].append("4k-or-larger")
    outliers(groups)
    findings = []
    for name in sorted(rows):
        row, item = rows[name]
        if not row["reasons"]:
            continue
        key = None
        if item.get("revision"):
            raw = json.dumps([project, data["scope"], item, row], sort_keys=True).encode()
            key = hashlib.sha256(raw).hexdigest()[:24]
        findings.append(dict(row, key=key, approved=approved.get(key)))
    return dict(project=project, scope=data["scope"], meshes=meshes, textures=len(rows) - meshes,
                withoutSize=ungrouped, gaps=sorted(gaps), findings=findings,
                pending=sum(not r["approved"] for r in findings))


def review(report, offline):
    lines = ["# Artwork review", "", "Saved inventory replay" if offline else "Fresh saved registry scan",
             "Scope " + ", ".join(report["scope"]), "",
             f"{report['meshes']} meshes, {report['textures']} textures, {report['pending']} pending. "
             f"{report['withoutSize']} meshes lack bounds for relative comparison.", ""]
    if report["gaps"]:
        lines += ["## Incomplete coverage", ""] + ["- " + gap for gap in report["gaps"]] + [""]
    for accepted, title in ((False, "Needs review"), (True, "Already accepted")):
        lines += ["## " + title, ""]
        for row in report["findings"]:
            if bool(row["approved"]) != accepted:
                continue
            if "width" in row:
                cap = "default" if row["cap"] == 0 else str(row["cap"])
                info = f"{row['width']} x {row['height']} source, cap {cap}"
            elif "count" in row:
                info = f"{row['count']:,} {row['basis']}"
            else:
                info = "unknown triangle count"
            if "peerMedian" in row:
                info += f", median {row['peerMedian']:,} across {row['peers']} peers"
            if row["use"]:
                info += ", " + row["use"]
            decision = row["approved"] or row["key"] or "no reusable revision"
            lines.append(f"- {row['path']} | {info} | {', '.join(row['reasons'])} | {decision}")
        lines.append("")
    return "\n".join(lines)


def run(root, project, argv):
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(required=True)
    p = sub.add_parser("audit", help="Collect saved art once or replay a local inventory")
    p.add_argument("--inventory", type=Path, help="Replay an inventory JSON without launching UE")
    p.add_argument("--engine", type=Path, help="UE 5.9 installation for a fresh Win64 scan")
    p.add_argument("--map", action="append", default=[], help="Saved map package, repeatable")
    p.add_argument("--root", action="append", default=[], help="Content folder, repeatable. Default /Game without maps")
    p.add_argument("--context", type=Path, help="JSON mapping packages to comparable uses")
    p.add_argument("--json", action="store_true", help="Print the full assessment instead of a summary")
    args = parser.parse_args(argv)
    if args.inventory and (args.root or args.map or args.engine):
        p.error("A saved inventory already specifies its scope. Omit --engine, --root and --map.")
    context = load(root / args.context) if args.context else {}
    folder = local(root / "Saved/Artwork")
    folder.mkdir(parents=True, exist_ok=True)
    output = Path(tempfile.mkdtemp(prefix="audit-", dir=folder))
    snapshot = output / "inventory.json"
    if args.inventory:
        data = load(root / args.inventory)
    else:
        data = scan(project, args, snapshot)
    adrs = Path(__file__).resolve().parents[3] / "Documentation/ADRs"
    report = assess(data, project.name, context, approvals(adrs))
    report["replay"] = bool(args.inventory)
    if args.inventory:
        snapshot.write_text(json.dumps(data, indent=2), encoding="utf-8")
    result = json.dumps(report, indent=2, sort_keys=True)
    (output / "report.json").write_text(result, encoding="utf-8")
    path = output / "Review.md"
    path.write_text(review(report, bool(args.inventory)), encoding="utf-8")
    if args.json:
        print(result)
    else:
        print("Inventory replay" if args.inventory else "Fresh saved registry scan")
        print(f"{report['meshes']} meshes, {report['textures']} textures, "
              f"{report['pending']} pending, {len(report['gaps'])} coverage gaps. {path}")
    return int(bool(report["gaps"]))
