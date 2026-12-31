"""Run inside the UE 5.9 Python commandlet. Only read saved registry data."""
import json
import os
from pathlib import Path
import re

import unreal as ue


def number(value):
    return int(value) if value and value.isdecimal() else None


def describe(asset, content):
    kind = str(asset.asset_class_path.asset_name)
    package = str(asset.package_name)

    def tag(name):
        return ue.AssetRegistryHelpers.get_tag_value(asset, name) or ""

    item = dict(path=package, kind=kind)
    if kind in ("StaticMesh", "SkeletalMesh"):
        item.update(nanite={"true": True, "false": False}.get(tag("NaniteEnabled").lower()),
                    triangles=number(tag("Triangles")), naniteTriangles=number(tag("NaniteTriangles")),
                    size=[int(n) for n in re.findall(r"\d+", tag("ApproxSize"))])
    elif kind in ("Texture2D", "TextureCube", "Texture2DArray", "VolumeTexture", "TextureCubeArray"):
        dims = re.findall(r"\d+", tag("Dimensions"))
        w, h = (dims + ["", ""])[:2]
        item.update(width=number(w), height=number(h), cap=number(tag("MaxTextureSize")))
    else:
        return None

    # Invalidate prior decisions on resave without reading bulk geometry or texture payloads.
    if package.startswith("/Game/"):
        path = (content / package[6:]).with_suffix(".uasset")
        if path.is_file():
            info = path.stat()
            item["revision"] = f"{info.st_size}-{info.st_mtime_ns}"
    return item


def collect(registry, maps, roots):
    packages = {}
    gaps = []

    def folder(name):
        return registry.get_assets_by_path(name, recursive=True, include_only_on_disk_assets=True) or []

    for root in roots:
        assets = folder(root)
        if not assets:
            gaps.append("No saved assets under " + root)
        for asset in assets:
            packages[str(asset.package_name)] = asset

    options = ue.AssetRegistryDependencyOptions(include_soft_package_references=True,
                                                include_hard_package_references=True)
    queue = list(maps)
    visited = set()
    while queue:
        name = queue.pop()
        if name in visited or name.startswith(("/Engine/", "/Script/", "/Memory/")):
            continue
        visited.add(name)
        assets = registry.get_assets_by_package_name(name, include_only_on_disk_assets=True) or []
        world = any(str(a.asset_class_path.asset_name) == "World" for a in assets)
        if name in maps and not world:
            raise ValueError("Expected a saved map package at " + name)
        if not assets and name.startswith("/Game/"):
            gaps.append("Unresolved saved dependency " + name)
        for asset in assets:
            packages[str(asset.package_name)] = asset
        if world:
            mount, rel = name[1:].split("/", 1)
            for prefix in ("__ExternalActors__", "__ExternalObjects__"):
                queue.extend(str(a.package_name) for a in folder(f"/{mount}/{prefix}/{rel}"))
        queue.extend(str(n) for n in registry.get_dependencies(name, options) or [])

    content = Path(ue.Paths.convert_relative_path_to_full(ue.Paths.project_content_dir()))
    return [row for name in sorted(packages) if (row := describe(packages[name], content))], gaps


def main():
    config = json.loads(os.environ["AGENT_KIT_ARTWORK"])
    project = Path(ue.Paths.convert_relative_path_to_full(ue.Paths.get_project_file_path()))
    if not project.samefile(config["project"]):
        raise ValueError("Unexpected Unreal project for artwork audit")
    registry = ue.AssetRegistryHelpers.get_asset_registry()
    registry.search_all_assets(True)
    registry.wait_for_completion()
    assets, gaps = collect(registry, config["maps"], config["roots"])
    inventory = dict(schema=1, project=project.name, scope=config["scope"],
                     assets=assets, gaps=sorted(gaps))
    with open(config["file"], "x", encoding="utf-8") as out:
        json.dump(inventory, out, sort_keys=True, indent=2)


main()
