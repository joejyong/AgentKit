import argparse
import contextlib
import hashlib
import json
import os
import re
import stat
import sys
import tempfile
from pathlib import Path

from policy import EDITION, edition_name, support, load, mode, modules, root_for, shared_files, unique, validate, version_of, upgrade_notice

ENTRY = "AGENTS.md"
STAMP = "Installed.json"


def blob(data):
    return (json.dumps(data, ensure_ascii=False, indent=2, sort_keys=True) + "\n").encode()


def digest(data):
    return hashlib.sha256(data.replace(b"\r\n", b"\n")).hexdigest()


def linked(p):
    return p.is_symlink() or (p.exists() and bool(getattr(p.lstat(), "st_file_attributes", 0) & 0x400))


def safe(base, rel):
    if (
        not isinstance(rel, str)
        or not rel
        or any(x in ("", ".", "..") for x in rel.split("/"))
        or any(x in rel for x in "\\:")
    ):
        raise ValueError(f"Unsafe install path {rel}")
    p = base
    for part in rel.split("/"):
        p = p / part
        if linked(p):
            raise ValueError(f"Refusing link or junction {p}")
    return p


def entry(src, old):
    block = (src / "Installer/Entry.md").read_text(encoding="utf-8")
    text = old.decode("utf-8-sig")
    if any(marker in text for marker in ("<!-- Agent Kit begin -->", "<!-- Agent Kit end -->")):
        if (
            text.count("<!-- Agent Kit begin -->") != 1
            or text.count("<!-- Agent Kit end -->") != 1
            or not re.search(
                r"<!-- Agent Kit begin -->[\s\S]*?Agent(?:%20| )Kit/Shared/Start(?:%20| )Here.md[\s\S]*?<!-- Agent Kit end -->",
                text,
            )
        ):
            raise ValueError(
                "Ambiguous Agent Kit block in AGENTS.md. Preserve one valid Start Here link."
            )
        # Upgrade only the original stock block. Custom pointers still reach Start Here.
        end = "<!-- Agent Kit end -->"
        previous = block.rsplit("\n\n", 1)[0] + "\n" + end
        for newline in (b"\r\n", b"\n"):
            original = previous.encode().replace(b"\n", newline)
            if original in old:
                updated = block.rstrip("\n").encode().replace(b"\n", newline)
                return old.replace(original, updated, 1)
        return old
    if re.search(r"Agent(?:%20| )Kit/Shared/Start(?:%20| )Here\.md", text):
        return old
    if re.search(r"(?m)^#(?!#)", text) is None and not text.strip():
        block = "# Project instructions\n\n" + block
    if b"\r\n" in old:
        block = block.replace("\n", "\r\n")
    return old + ((b"\r\n\r\n" if b"\r\n" in old else b"\n\n") if old else b"") + block.encode()


def write(p, data):
    p.parent.mkdir(parents=True, exist_ok=True)
    fd, temp = tempfile.mkstemp(dir=p.parent)
    try:
        with os.fdopen(fd, "wb") as f:
            f.write(data)
        if p.exists():
            os.chmod(temp, stat.S_IMODE(p.stat().st_mode))
        os.replace(temp, p)
    finally:
        Path(temp).unlink(missing_ok=True)


def parser_for(cmd):
    """Setup handles first installation and repeated use. Update keeps existing policy by default."""
    p = argparse.ArgumentParser(
        allow_abbrev=False, description="Preview first. --apply writes only the listed files. Never syncs or submits."
    )
    if cmd in ("install", "setup", "update"):
        p.add_argument("target", type=Path, help="Existing consumer project root")
    if cmd in ("init", "install", "setup"):
        selection = p.add_mutually_exclusive_group()
        selection.add_argument(
            "--profile", choices=sorted(f.stem for f in Path(__file__).with_name("Profiles").glob("*.json")), default="minimal"
        )
        selection.add_argument("--config", type=Path, help="Reviewed JSON instead of a preset")
        p.add_argument("--name")
        p.add_argument("--prefix")
    p.add_argument("--entry", action="store_true", help="Append the root AGENTS.md pointer if missing")
    p.add_argument("--details", action="store_true", help="List each managed Kit path in the preview")
    from ownership import PURPOSES
    p.add_argument("--purpose", choices=PURPOSES, help="Confirm root purpose once with --project-id")
    p.add_argument("--project-id", help="Stable project identity independent of checkout location")
    if support:
        support.add_arguments(p, cmd)
    action = p.add_mutually_exclusive_group()
    action.add_argument("--apply", action="store_true")
    action.add_argument("--confirm", action="store_true", help="Ask before applying this exact preview")
    return p


def apply_files(root, changes):
    created, applied = [], []
    try:
        for path, (before, data) in changes.items():
            safe(root, path.relative_to(root).as_posix())
            if (path.read_bytes() if path.exists() else None) != before:
                raise ValueError("File changed during install: " + str(path))
            if data is None:
                path.unlink()
            else:
                for folder in reversed(path.parents):
                    if root in folder.parents and not folder.exists():
                        folder.mkdir()
                        created.append(folder)
                write(path, data)
            applied.append(path)
    except BaseException:
        for path in reversed(applied):
            before, data = changes[path]
            if (path.read_bytes() if path.exists() else None) != data:
                continue
            if before is None:
                path.unlink(missing_ok=True)
            else:
                write(path, before)
        for folder in reversed(created):
            with contextlib.suppress(OSError):
                folder.rmdir()
        raise
    return len(applied)


def deploy(src, cmd, args, *, inspect_root=None):
    """Install into the target. A staging caller can supply a separate read-only discovery root."""
    rerun = cmd == "setup"
    external = cmd in ("install", "setup", "update")
    a = parser_for(cmd).parse_args(args)
    root = a.target.resolve(strict=True) if external else src.parent.parent
    if cmd == "configure":
        root = root_for(src.parent)
    project_root = root
    if inspect_root is not None:
        project_root = Path(inspect_root).resolve(strict=True)
        if (cmd not in ("install", "update") or not project_root.is_dir()
                or project_root.is_relative_to(root) or root.is_relative_to(project_root)):
            raise ValueError("Use a distinct read-only project root for staged installation.")
    if not root.is_dir() or root == Path(root.anchor):
        raise ValueError("Specify an existing project directory.")
    kit = safe(root, "Agent Kit") if cmd != "configure" else src.parent
    if external and (
        src == kit
        or src in kit.parents
        or kit in src.parents
        or root == src.parent
        or src in root.parents
    ):
        raise ValueError("Choose a separate destination project.")
    if cmd == "init" and safe(kit, "Shared").resolve() != src:
        raise ValueError("Run init from the imported Agent Kit/Shared/kit.py.")
    if rerun:
        cmd = "update" if kit.exists() else "install"
        if cmd == "update" and (a.config or a.name or a.prefix):
            raise ValueError("Existing Kit. Preserve the current settings and omit --config, --name and --prefix.")
    fresh = cmd in ("init", "install")
    existing_work = fresh and any(
        item.name not in ("Agent Kit", ".git", "Install Agent Kit.cmd")
        for item in project_root.iterdir()
    )
    if cmd == "install" and kit.exists():
        raise ValueError(
            "Agent Kit already exists. For an import run init in place. Use update only for a standalone installation."
        )
    config = safe(kit, "Project.json")
    stamp = safe(kit, STAMP)
    controls = {path: path.read_bytes() if path.exists() else None for path in (config, stamp)}
    if a.entry:
        agents = safe(root, ENTRY)
        controls[agents] = agents.read_bytes() if agents.is_file() else None

    def unchanged():
        for path, seen in controls.items():
            safe(root, path.relative_to(root).as_posix())
            if (path.read_bytes() if path.exists() else None) != seen:
                raise ValueError(f"File changed during preview. Review setup again: {path}")

    previous = {}
    original = None
    if fresh:
        if config.exists() or stamp.exists():
            raise ValueError("Existing project settings. Use configure and preserve the existing files.")
        c = load(a.config or src / "Installer/Profiles" / (a.profile + ".json"))
        if a.name or not a.config:
            c["project"] = a.name or root.name
        if a.prefix is not None:
            c["prefix"] = a.prefix
        validate(c)
        kind = "standalone" if cmd == "install" else "stream"
    else:
        kind = mode(kit)
        if cmd == "update" and kind != "standalone":
            raise ValueError(
                "Only a standalone copy supports update. Use a stream sync or a deliberate pin for imports."
            )
        if controls[config] is None:
            raise ValueError("Missing project settings. Review the installed Kit before continuing.")
        c = validate(json.loads(controls[config].decode("utf-8-sig"), object_pairs_hook=unique))
        original = blob(c)
        previous = json.loads(controls[stamp].decode("utf-8-sig"), object_pairs_hook=unique)
        marker = safe(kit, "Shared/Tools/edition.json")
        if marker.exists() and edition_name(kit / "Shared") != EDITION:
            raise ValueError("Different Kit edition. Use the matching branch to preserve project settings.")
        if rerun:
            print("Existing standalone Kit. Keeping the current project and provider settings.")
    if kind == "source" and a.entry:
        raise ValueError("The maintainer project owns its own AGENTS.md.")
    version = version_of(src)
    if previous and version[0] != previous["major"]:
        raise ValueError("Major upgrades require an explicit migration.")
    if cmd == "update":
        installed = version_of(kit / "Shared")
        if version < installed:
            raise ValueError("Refusing a downgrade.")
        if version > installed and not a.apply:
            print(upgrade_notice(installed, version))
    extension = None
    if support:
        extension = support.prepare(src, root, project_root, c, a, previous, cmd=cmd, kind=kind,
                                    rerun=rerun, fresh=fresh, external=external)
    unchanged()
    for key in modules(c):
        if not (src / "Modules" / key).is_dir():
            raise ValueError(f"Missing module {key}. Update from the full distribution.")
    changes = {}
    problems = []

    def propose(path, new, expected=None):
        prior = path.read_bytes() if path.exists() else None
        if prior == new or (prior is not None and new is not None and digest(prior) == digest(new)):
            return
        if expected and (prior is None or digest(prior) != expected):
            problems.append("Modified managed file: " + str(path))
        elif prior is not None and expected is None and path not in (root / ENTRY, stamp):
            problems.append("Unmanaged destination: " + str(path))
        elif prior is not None and not (path.stat().st_mode & stat.S_IWUSR):
            problems.append("Read-only. Check out before applying: " + str(path))
        if kind != "standalone" and (kit / "Shared") in path.parents:
            raise ValueError("Attempted to modify shared content.")
        changes[path] = (prior, new)

    def seed(rel, data):
        path = safe(kit, rel)
        if not path.exists():
            propose(path, data)

    if kind != "source":
        from ownership import plan as ownership_plan
        ownership_plan(src, kit, root, a, controls, propose)
    if a.entry:
        propose(agents, entry(src, controls[agents] or b""))
    if original is not None and blob(c) != original:
        propose(config, blob(c), digest(controls[config]))
    if fresh:
        propose(config, blob(c))
        seed_dir = src / "Installer/Seed"
        for f in sorted(seed_dir.rglob("*.md")):
            rel = f.relative_to(seed_dir).as_posix()
            seed(rel, safe(seed_dir, rel).read_bytes())
    if c["rules"]["handovers"] != "off":
        seed(
            "Handovers/README.md",
            b"# Shared handovers\n\nKeep one note per change here. Preserve this history when the feed is disabled.\n",
        )
    if c["rules"]["obsidian"] != "off":
        for view in (src / "Modules/Obsidian").glob("*.base"):
            seed("Documentation/Views/" + view.name, view.read_bytes())
    record = {"schema": 2, "mode": kind, "major": version[0]}
    if external:
        shared = safe(kit, "Shared")
        files = {name: safe(src, name).read_bytes() for name in shared_files(src, c)}
        old = previous.get("files", {})
        for rel, data in files.items():
            propose(safe(shared, rel), data, old.get(rel))
        for rel in sorted(old.keys() - files.keys()):
            if not rel.startswith(
                ("Modules/", "Core/", "Installer/", "Validation/", "Tools/", "Skills/")
            ):
                raise ValueError("Unrecognised managed path " + rel)
            propose(safe(shared, rel), None, old[rel])
        record["files"] = {k: digest(v) for k, v in files.items()}
        record["version"] = ".".join(map(str, version))
    if fresh or cmd == "update":
        propose(stamp, blob(record))

    if extension:
        entry_files = {project_root / ENTRY: changes[agents][1]} if a.entry and agents in changes else {}
        extension.plan_files(kit, entry_files, controls, propose)
    unchanged()
    print(c["project"], "|", EDITION, "|", kind, "|", c["sourceControl"], "|", ", ".join(sorted(modules(c))))
    print(
        "Startup:", c["startup"], "| Before submit:", c["beforeSubmit"], "| Depot:", c["depot"] or "unset"
    )
    print("Required:", ", ".join(k for k, v in c["rules"].items() if v == "required"))
    for rule in c["localRules"]:
        print(rule["level"].upper(), rule["when"], "|", rule["instruction"])
    grouped = {}
    for path, (prior, new) in changes.items():
        action = "ADD" if prior is None else "REMOVE" if new is None else "UPDATE"
        if not a.details and (kit / "Shared") in path.parents:
            grouped[action] = grouped.get(action, 0) + 1
        else:
            print(action, path.relative_to(root))
    for action, count in grouped.items():
        print(f"{action} {count} managed file(s) in Agent Kit/Shared. Use --details for paths.")
    if problems:
        raise ValueError("\n".join(problems) + "\nNo files written. Resolve before retrying.")
    if not a.entry and kind != "source":
        print("Preserve AGENTS.md. Check or manually add the pointer in Shared/Installer/Entry.md.")
    if a.confirm:
        if input("Apply this setup [y/N]? ").strip().casefold() not in ("y", "yes"):
            print("Cancelled. No project files changed.")
            return 3
    elif not a.apply:
        print(f"Preview only. {len(changes)} file(s) in Kit plan. Review before using --apply.")
        return

    def apply_kit():
        unchanged()
        if extension:
            extension.verify_inputs()
        apply_files(root, changes)

    if extension:
        extension.apply(apply_kit)
    else:
        apply_kit()
    print(f"Applied {len(changes)} Kit file(s). Verify project entry and run the installed check.")
    if existing_work:
        print("May I review this project's accessible previous conversations for decisions and linked files? "
              "This is optional. See Shared/Skills/install-agent-kit/SKILL.md for recovery steps.")
    if fresh and c["sourceControl"] == "git":
        print("After staging, use kit.py check --staged to check the files available to a teammate.")
