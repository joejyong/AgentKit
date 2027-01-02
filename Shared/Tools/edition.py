"""Unreal-specific commands, rules and installation checks for this branch."""
import json
import re
import sys

from notes import ID, sections

COMMANDS = ('skills', 'paths', 'standards', 'lint')
SETTINGS = {"unrealProject", "detectUnreal", "pausedUnreal"}
RULES = {
    "unreal": (
        "Unreal editor access, authoring, builds or tests",
        "Verify the project and map, protect unsaved work and use a domain manager for related actors. Check disk space before large runs. Account for test copies under Saved and elsewhere.",
        "Modules/Unreal/README.md",
    ),
    "architecture": (
        "Before designing, changing or reviewing Unreal C++ or Blueprint behaviour",
        "Run kit.py standards for the workstream. Use the most general verified example from the installed framework when available. Recommend the standard first. A departure requires the named developer's own justification in an ADR. Suggest team review on the second matching use. Verify behaviour and run kit.py lint --files on owned C++.",
        "Modules/Unreal/Architecture.md",
    ),
    "naming": (
        "New, imported, generated, duplicated or deliberately renamed Unreal assets and structs",
        "Check all generated names and prefixes. Preserve existing names on routine reimport.",
        "Modules/Unreal/Naming.md",
    ),
}
PREFIXES = {
    "SkeletalMesh": "SKM_",
    "Skeleton": "SK_",
    "StaticMesh": "SM_",
    "WidgetBlueprint": "WBP_",
    "CppStruct": "F",
    "BlueprintStruct": "S",
}


def validate_settings(c, plain, LEVELS):
    if "detectUnreal" in c and type(c["detectUnreal"]) is not bool:
        raise ValueError("detectUnreal must be a boolean.")
    if "pausedUnreal" in c:
        paused = c["pausedUnreal"]
        if (not isinstance(paused, dict) or set(paused) != {"unreal", "architecture", "naming"}
                or any(level not in LEVELS for level in paused.values())):
            raise ValueError("Invalid paused Unreal rule settings.")
    if "unrealProject" in c:
        name = plain(c["unrealProject"], "unrealProject")
        if (not name.casefold().endswith(".uproject") or len(name) <= len(".uproject")
                or any(s in name for s in ("/", "\\", ":", "\x00"))):
            raise ValueError("unrealProject must name a .uproject directly in the project root.")

    if not isinstance(c["rules"], dict):
        raise TypeError("rules must be an object.")
    for name in RULES:
        c["rules"].setdefault(name, "off")


def include(c, rel, parts):
    if c["rules"]["unreal"] != "off":
        return True
    if rel == "Skills" and parts[0].startswith("unreal-"):
        return False
    if rel == "Modules/Unreal":
        guides = {"Naming.md": "naming", "Architecture.md": "architecture"}
        return parts[-1] in guides and c["rules"][guides[parts[-1]]] != "off"
    return True


def instructions(c, level):
    actions = []
    if level == "required" and c["rules"]["unreal"] != "off":
        actions.append("- UE 5.7: Use Skills/unreal-dev/SKILL.md for development or "
                       "Skills/unreal-qa/SKILL.md for review. Read Modules/Unreal/README.md for setup. Use project scripts, commandlets and local evidence.")
        actions.append("- Use focused Unreal checks during development. Run full automation and validate "
                       "the package at milestones and for QA releases. (Modules/Unreal/Testing.md)")
        actions.append("- Work in place. In Present ask for explicit permission before a separate test project. "
                       "In Away use a minimal fixture only if blocked. Start at Documentation/QA/README.md. "
                       "(Modules/Unreal/Testing.md)")
        actions.append("- Prefer offscreen deterministic replay. Separate foreground QA and human touchscreen "
                       "checks. (Modules/Unreal/Testing.md#unattended-replay)")
    return actions


def verify(shared, c):
    if c["rules"]["unreal"] != "off":
        for path in ("Modules/Unreal/Paths.md", "Modules/Unreal/paths.py",
                     "Modules/Unreal/Testing.md",
                     "Skills/unreal-dev/SKILL.md", "Skills/unreal-qa/SKILL.md"):
            if not (shared / path).is_file():
                raise ValueError(f"Missing {path}. Update from the full distribution.")


def add_arguments(p, cmd):
    p.add_argument("--unreal", choices=("on", "off", "auto"), help="Select Unreal independently of source control")
    p.add_argument("--project", metavar="NAME.uproject", help="Choose a root project when several exist")
    p.add_argument("--skills", action="store_true", help="Also expose the two local Unreal skill selectors")


def add_check_options(p):
    from architecture import add_options

    add_options(p)
    p.add_argument(
        "--asset",
        action="append",
        default=[],
        help="Repeat Type=Name for each new or renamed asset or struct",
    )


def validate_check_options(c, p, a):
    if (a.project_formatter or a.approvals) and (not a.submit or c["rules"]["architecture"] == "off"):
        p.error("Architecture options need the architecture rule and a submission file list.")


def check_project(root, kit, c, flag):
    from deploy import safe
    from selection import matched_project

    try:
        project = matched_project(root, c)
        if project:
            descriptor = json.loads(project.read_text(encoding="utf-8-sig"))
            folders = descriptor.get("AdditionalPluginDirectories", [])
            if not isinstance(folders, list):
                raise ValueError("Expected an array of AdditionalPluginDirectories.")
            for folder in folders:
                if not isinstance(folder, str):
                    raise ValueError("Expected strings in AdditionalPluginDirectories.")
                try:
                    path = safe(project.parent, folder.replace("\\", "/").rstrip("/").removeprefix("./"))
                except ValueError as exc:
                    raise ValueError(f"AdditionalPluginDirectories must be project-relative: {folder}") from exc
                if not path.is_dir():
                    flag(f"Missing AdditionalPluginDirectories folder: {folder}")
    except (OSError, ValueError) as exc:
        flag(str(exc))
        return


def check_decision(c, meta, key, text, flag):
    from architecture import DEPARTURES, developer_decision

    if (c["rules"]["architecture"] != "off" and meta.get("status") == "accepted"
            and meta.get("kind") in DEPARTURES):
        try:
            developer_decision(key, text)
        except ValueError as error:
            flag(f"{key}: invalid developer decision. {error}")


def review(kit, c, a, p, pages, paths, flag, issues):
    from architecture import inspect_files

    if c["rules"]["architecture"] != "off":
        from standards import review_notices

        review_notices(kit, c, pages=pages, workstream=a.workstream)
    for value in a.asset:
        asset_kind, _, name = value.partition("=")
        if asset_kind not in PREFIXES:
            p.error("Choose one of: " + ", ".join(PREFIXES))
        if c["rules"]["naming"] == "off":
            print("Naming is off. No naming validation performed.")
        elif not re.fullmatch(re.escape(PREFIXES[asset_kind]) + r"[A-Za-z][A-Za-z0-9_]*", name):
            flag(f"{asset_kind} needs {PREFIXES[asset_kind]} followed by a base name: {name}", "naming")
    if a.submit:
        if c["rules"]["architecture"] != "off":
            issues.extend(inspect_files(kit, c, paths, a))


def search_hint(c):
    return design_hint if c["rules"]["architecture"] != "off" else None


def design_hint(kit, query):
    """Only suggest an installed, supporting guide. Never outrank an exact decision ID."""
    if ID.search(query):
        return None
    topics = (
        ("scoped standards", r"repeat(?:ed)? (?:deviation|exception)|recurring|workstream|promot(?:e|ion)|standard review"),
        ("developer justification", r"deviat|justif|depart(?:ure|ing)|exception|without (?:a )?manager|bypass (?:the )?manager"),
        ("outliner", r"outliner|attach(?:ment|toactor)?\b|absolute (?:world|location|rotation)|world (?:pose|transform)|keepworldtransform"),
        ("cross-domain", r"cross[- ]domain|interface|composition|inheritance|possess(?:ed|ion)|touchinputcomponent"),
        ("ordered work", r"ordered|sequence|busy|completion|ready to|coordinator|settled|updatetransition"),
        ("scene activation", r"observer|mediator|domain manager|objectmanager|scenemanager|manager base|"
                             r"scene activation|activat(?:able|e)|subscribe|delegate|listener|onscenetransition|"
                             r"oncompletescenetransition|late join|(?:labels?|markers?).*scenes?|scenes?.*(?:labels?|markers?)"),
        ("creation", r"factor(?:y|ies)|spawn|creat(?:e|ion)|registration"),
        ("cancellation", r"cancel|retry|stale callback|state\b|async"),
        ("blueprint dispatch", r"blueprint|override|dispatch|_implementation|strategy|template method"),
        ("programming", r"generated\.h|formatter|dependency|programming standards"),
    )
    for prefix, expression in topics:
        if re.search(expression, query, re.I):
            guide = kit / "Shared/Modules/Unreal/Architecture.md"
            for _, title, line, body in sections(guide.read_text(encoding="utf-8-sig")):
                if title.casefold().startswith(prefix):
                    hint = dict(path="../Shared/Modules/Unreal/Architecture.md", line=line,
                                heading=title, section="guidance", document="supporting", score=0)
                    if body.startswith("For example, "):
                        hint["example"] = body.splitlines()[0]
                    return hint
    return None



def dispatch(shared, cmd, args):
    from policy import load, verify_start, root_for

    kit = shared.parent
    c = load(kit / "Project.json")
    verify_start(shared, c)
    if cmd == "skills":
        from skills import run

        return run(kit, args)
    if cmd == "lint":
        from architecture import lint

        return lint(kit, c, args)
    if cmd == "standards":
        from standards import run

        return run(kit, c, args)
    if c["rules"]["unreal"] == "off":
        raise ValueError("Unreal is off. Enable it from the full distribution.")
    root = root_for(kit)
    sys.path.insert(0, str(shared / "Modules/Unreal"))
    if cmd == "paths":
        from paths import run

        return run(root, args)

    raise ValueError("Unknown command.")


def prepare(src, root, project_root, c, a, previous, *, cmd, kind, rerun, fresh, external):
    from selection import select

    if cmd == "configure" and kind == "standalone" and (a.unreal or a.project):
        raise ValueError("Change the Unreal module with setup from the full distribution.")
    if cmd == "configure" and kind == "standalone":
        has_skills = "Skills/unreal-dev/SKILL.md" in previous.get("files", {})
        if has_skills != (c["rules"]["unreal"] != "off"):
            raise ValueError("Module selection changed. Use setup from the full distribution.")
    if rerun and a.confirm and not any((a.unreal, a.project, a.skills, a.config)):
        print("Enter for current settings or automatic detection on a new installation.")
        option = input("U for Unreal 5.7 with Dev and QA, O to disable, Q to cancel: ").strip().casefold()
        if option not in ("", "u", "o"):
            print("Cancelled. No project files changed.")
            raise SystemExit(3)
        if option:
            a.skills = option == "u"
            a.unreal = "on" if a.skills else "off"
    project = select(project_root, c, a, fresh=fresh, rerun=rerun)
    enabled = c["rules"]["unreal"] != "off"

    class Setup:
        def plan_files(self, kit, entry_files, controls, propose):
            from deploy import safe
            from skills import discovery
            from selection import qa_home

            if enabled:
                qa_home(src, project_root, kit, propose, fresh)

            if external or a.skills:
                for rel, (data, expected) in discovery(
                    root, src, previous, enabled=enabled, requested=a.skills
                ).items():
                    propose(safe(root, rel), data, expected)

        def verify_inputs(self):
            from selection import matched_project

            if matched_project(project_root, c) != project:
                raise ValueError("The selected project changed. Review setup again.")

        def apply(self, apply_kit):
            apply_kit()

    return Setup()


def context_folders(root):
    """Discover component manifests without traversing source, content or linked plugins."""
    from deploy import safe
    base = safe(root, "Plugins")
    if not base.is_dir():
        return
    for child in sorted(base.iterdir()):
        if child.name.startswith(".") or child.is_symlink() or not child.is_dir():
            continue
        if getattr(child.lstat(),"st_file_attributes",0) & 0x400:
            continue
        for location in ("AgentContext","Docs/AgentContext"):
            rel = "Plugins/" + child.name + "/" + location
            if safe(root,rel+"/Component.json").is_file():
                yield rel
