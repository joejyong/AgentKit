"""Select local project data without invoking an editor, provider or plugin."""

import json
import re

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
        if re.fullmatch(r"\d+[.]\d+(?:[.]\d+)?", version) and version.split(".")[:2] != ["5", "7"]:
            raise ValueError(f"Project targets UE {version}. Choose its matching branch before setup.")
    return project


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
