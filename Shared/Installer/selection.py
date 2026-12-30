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
