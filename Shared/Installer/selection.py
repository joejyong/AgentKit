"""Select local project data without invoking an editor, provider or plugin."""

import json
import re
import sys

from policy import validate


def selected_project(root, config, *, required=False):
    from deploy import safe

    if config["rules"]["unreal"] == "off":
        if required:
            raise ValueError("Unreal is off. Enable it from the full distribution with setup --unreal on.")
        return None
    if "unrealProject" in config:
        candidate = safe(root, config["unrealProject"])
        if not candidate.is_file():
            raise ValueError(f"Missing {candidate.name}. Rerun setup with --project NAME.uproject.")
        return candidate
    projects = descriptors(root)
    if projects:
        return projects[0]
    if required:
        raise ValueError("No .uproject in the selected folder. Select the folder containing the project.")
    return None


def descriptors(root):
    from deploy import safe

    candidates = [safe(root, p.name) for p in root.iterdir() if p.suffix.lower() == ".uproject"]
    if len(candidates) > 1:
        raise ValueError("Multiple Unreal projects. Select one with --project NAME.uproject or --unreal off.")
    if candidates and not candidates[0].is_file():
        raise ValueError("Expected a regular .uproject file.")
    return candidates


def select(root, config, args, *, fresh, rerun):
    """A fresh automatic install can adopt a project added later. Honour a deliberate off."""
    rules = config["rules"]
    choice = args.unreal
    if args.project:
        if choice == "off":
            raise ValueError("--project conflicts with --unreal off.")
        config["unrealProject"] = args.project
        choice = "on"
    if choice is None and rules["unreal"] == "off":
        if (fresh and not args.config) or (rerun and config.get("detectUnreal")):
            choice = "auto"
    if choice == "off":
        # C++ is independent. An explicit opt-out retires only Unreal-specific policy.
        names = ("unreal", "naming", "architecture")
        if any(rules[name] != "off" for name in names):
            config["pausedUnreal"] = {name: rules[name] for name in names}
        for name in names:
            rules[name] = "off"
        config.pop("detectUnreal", None)
    if choice == "auto":
        config.pop("unrealProject", None)
        if descriptors(root):
            choice = "on"
        elif rules["unreal"] == "off":
            config["detectUnreal"] = True
    if choice == "on" or rules["unreal"] != "off":
        config.pop("detectUnreal", None)
        for name, previous in config.pop("pausedUnreal", {}).items():
            if rules[name] == "off":
                rules[name] = previous
        if rules["unreal"] == "off":
            rules["unreal"] = "required"
            if fresh and not args.config:
                rules["architecture"] = "recommended"
    validate(config)
    if args.skills and rules["unreal"] == "off":
        raise ValueError("--skills requires the Unreal module. Use --unreal on to select it.")
    return matched_project(root, config)


def matched_project(root, config):
    project = selected_project(root, config)
    if project:
        settings = json.loads(project.read_text(encoding="utf-8-sig"))
        if not isinstance(settings, dict):
            raise ValueError("Expected a project descriptor object.")
        version = settings.get("EngineAssociation", "")
        if not isinstance(version, str):
            raise ValueError("Check the engine association before installing.")
        if re.fullmatch(r"\d+[.]\d+(?:[.]\d+)?", version) and version.split(".")[:2] != ["5", "9"]:
            raise ValueError(f"Project targets UE {version}. Choose its matching branch before setup.")
    return project


def capability_data(src, root, project, kit, *, disable=False, planned=None):
    """Return the desired document. Only an intact generated index may be replaced."""
    from deploy import safe

    target = safe(kit, "Capabilities.json")
    if not project:
        if not target.exists():
            return None
        if not disable:
            raise ValueError("Capabilities Index has no selected project. Restore the .uproject or use --unreal off.")
    if target.exists() and (not target.is_file() or target.stat().st_nlink != 1):
        raise ValueError("Expected a single regular Capabilities.json.")
    previous = target.read_bytes() if target.is_file() else None
    module = src / "Modules/Unreal"
    if not (module / "capabilities.py").is_file():
        raise ValueError("Update from the full distribution to manage the Capabilities Index.")
    sys.path.insert(0, str(module))
    from capabilities import generate, is_generated

    if previous is not None and not is_generated(previous):
        raise ValueError("Preserve the unrecognised or edited Agent Kit/Capabilities.json. Resolve before replacing it.")
    return target, previous, generate(root, project, previous, planned=planned) if project else None


def check_capabilities(root, kit, c):
    from deploy import safe

    if c["rules"]["unreal"] == "off":
        return
    project = selected_project(root, c)
    if not project:
        if safe(kit, "Capabilities.json").exists():
            raise ValueError("Capabilities Index has no matching project. Check the project folder.")
        return
    _, previous, expected = capability_data(kit / "Shared", root, project, kit)
    if previous != expected:
        raise ValueError("Missing or stale Capabilities Index. Run kit.py capabilities refresh and check again.")


def prepare_editor(src, root, c, a):
    if not (a.mcp or a.create or a.plugin or a.engine is not None or a.port is not None):
        return None
    if a.unreal == "off" or (a.create and a.project):
        raise ValueError("Choose one Unreal project to create or configure. Remove conflicting flags.")
    module = src / "Modules/Unreal"
    if not (module / "bootstrap.py").is_file():
        raise ValueError("Editor setup needs the full Agent Kit release.")
    sys.path.insert(0, str(module))
    from bootstrap import EngineChoice, preview_plan

    a.unreal = "on"
    args = []
    name = a.project or (None if a.create else c.get("unrealProject"))
    for flag, value in (("--create", a.create), ("--project", name), ("--engine", a.engine),
                        ("--port", a.port), *(("--plugin", item) for item in a.plugin)):
        if value is not None:
            args.append(f"{flag}={value}")
    try:
        plan = preview_plan(root, args)
    except EngineChoice as exc:
        if not getattr(a, "confirm", False):
            raise
        args.append(f"--engine={exc.prompt()}")
        plan = preview_plan(root, args)
    return args, plan


def editor_only(src, args):
    """Run standalone editor provisioning. Keep an installed target's index in the same transaction."""
    from deploy import STAMP, apply_files, safe
    from policy import load, version_of, edition_name

    settings = src.parent / "Project.json"
    if settings.is_file() and load(settings)["rules"]["unreal"] == "off":
        raise ValueError("Unreal is off. Use setup from the full distribution to change module selection.")
    module = src / "Modules/Unreal"
    if not (module / "bootstrap.py").is_file():
        raise ValueError("Use the full distribution or enable the Unreal module.")
    sys.path.insert(0, str(module))
    from bootstrap import arguments, execute, run

    opts = arguments(args)
    root = opts.target.resolve(strict=True)
    kit = safe(root, "Agent Kit")
    if not kit.exists():
        return run(src, args)
    config = safe(kit, "Project.json")
    stamp = safe(kit, STAMP)
    if not config.is_file() or not stamp.is_file() or version_of(kit / "Shared") != version_of(src):
        raise ValueError("Use setup --mcp from the full distribution to review this installation first.")
    if safe(kit, "Shared/Tools/edition.json").exists() and edition_name(kit / "Shared") != edition_name(src):
        raise ValueError("Use the project’s own edition for editor setup.")
    controls = {p: p.read_bytes() for p in (config, stamp)}
    c = load(config)
    if c["rules"]["unreal"] == "off":
        raise ValueError("Unreal is off in the target Kit. Review setup --unreal on first.")
    opts.unreal, opts.mcp = "on", True
    flags, plan = prepare_editor(src, root, c, opts)
    selected = selected_project(root, c)
    if selected and selected != plan.descriptor:
        raise ValueError("Select the same .uproject in the Kit and the editor with setup --project.")
    expected = capability_data(src, root, plan.descriptor, kit, planned=plan.files)
    path, prior, new = expected
    if prior != new:
        print("REFRESH", path.relative_to(root))
    if not opts.apply:
        print("Preview only. Review before using --apply.")
        return

    def update_index():
        if any(p.read_bytes() != before for p, before in controls.items()):
            raise ValueError("Project settings changed during editor setup.")
        if (selected_project(root, c) != plan.descriptor or
                capability_data(src, root, plan.descriptor, kit) != expected):
            raise ValueError("Index inputs changed during editor setup. Review the preview again.")
        if prior != new:
            apply_files(root, {path: (prior, new)})

    execute(root, flags, plan, update_index)
    print(f"Applied {len(plan.files)} project file(s). Capabilities Index is current.")


def qa_home(src, root, kit, propose, fresh):
    """Seed project notes once. Keep restricted history out of automated migrations."""
    from deploy import safe, digest
    page = safe(kit, "Documentation/QA/README.md")
    if not page.exists():
        body = """# Project QA

Start here for acceptance criteria, the test inventory, the latest review and outstanding issues. Update this project-owned page at each review. Keep one authoritative copy of each document.

## Acceptance criteria

Keep the approved visitor and reviewer inputs, expected visible outcomes and acceptance boundaries in Acceptance.md beside this page. Link each requirement to the [owning decision](../ADRs/README.md) and the case that proves it. Record missing coverage explicitly.

## Test inventory

List case IDs, preconditions, expected results, executable paths, the exact command from the project root and how to read its result. Keep existing host bindings in QA/Paths.json, automation code in Tests/ or the project's established runner, and generated reports, traces and recordings in Saved/AgentQA/. Preserve tool paths and run identities. With another runner, record its actual paths here.

## Latest review

No review recorded here yet. Keep the dated review history in Lead-review.md with its original access restrictions. Identify the candidate and source revision, reviewer, suite, observed outcome, first failure and evidence location. Link only material the intended reader may access. Keep restricted reviewer material out of shared search and distribution. Give a permitted summary when necessary.

## Outstanding issues

Record unresolved findings, owner, risk, next check and any missing physical or visual evidence. A missing result is unverified. Keep open design choices in the [decision list](../ADRs/Open.md).

[Current work](../AgentHandover.md)
"""
        propose(page, body.encode())
    checkpoint = safe(kit, "Documentation/AgentHandover.md")
    previous = checkpoint.read_bytes() if checkpoint.exists() else None
    if previous is not None or fresh:
        raw = previous if previous is not None else (src/"Installer/Seed/Documentation/AgentHandover.md").read_bytes()
        if b"](QA/README.md)" not in raw:
            nl = b"\r\n" if b"\r\n" in raw else b"\n"
            link = b"[Project QA](QA/README.md) covers acceptance, tests, reviews and outstanding issues."
            propose(checkpoint, raw + nl + link + nl, digest(previous) if previous is not None else None)
    for name in ("Acceptance.md", "Lead-review.md"):
        if safe(root,"QA/"+name).is_file():
            print(f"Review QA/{name}. Preserve access and history before migrating to Documentation/QA.")
