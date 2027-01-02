"""The only rule catalogue. Every enabled rule has a trigger and a guide."""

import json
import os
import re
from pathlib import Path

def edition_name(shared):
    # Distribution metadata stays with the installer. Project settings never select executable code.
    path = shared / "Tools/edition.json"
    name = json.loads(path.read_text(encoding="utf-8-sig"))["name"]
    if not isinstance(name, str) or not re.fullmatch(r"[a-z0-9]+(?:/[0-9]+[.][0-9]+)?", name):
        raise ValueError("Invalid Kit edition.")
    return name


EDITION = edition_name(Path(__file__).resolve().parents[1])
if EDITION == "main":
    support = None
else:
    import edition as support


LEVELS = ("required", "recommended", "off")
RULES = {
    "testFirst": (
        "Before implementation",
        "Red-Green-Refactor. Write a focused test and confirm it fails for the intended reason. Reproduce bugs before fixing. "
        "Start refactors from a passing baseline. Never weaken tests. Get user approval before "
        "changing a test or its criteria. Inspect visible changes and record results. Create presentation media "
        "only on request or by agreement. Users approve visuals and the full experience. "
        "Prefer deterministic replay and offscreen tests. Default to Present. Use Away only for one explicit run.",
        "Core/Testing.md",
    ),
    "decisions": (
        "System questions, design and changes",
        "Use the topic index and scoped ADR. Index lasting decisions and unresolved questions.",
        "Core/Decisions.md",
    ),
    "handoff": (
        "When planning test output and at a phase boundary, material pause or completion",
        "Update the existing task and link one current row to its verified state, evidence, open approvals and next authorised action. For test builds with no retention decision, offer one cleanup choice with measured sizes and a baseline option.",
        "Core/Work.md",
    ),
    "search": (
        "When locating a decision or task",
        "Use kit.py search with the ID or feature. Check the matching heading and its authority. Follow topic links if it misses.",
        "Modules/Search/README.md",
    ),
    "writing": (
        "Replies and documentation",
        "Use the shared plain-language guide.",
        "Modules/Writing/README.md",
    ),
    "specifications": (
        "When a task uses a spec",
        "Keep the baseline, current state, dated decisions and evidence distinct.",
        "Modules/Specifications/README.md",
    ),
    "obsidian": (
        "Maintaining note views",
        "Use the curated and review views in the Documentation vault.",
        "Modules/Obsidian/README.md",
    ),
    "cpp": (
        "Changing first-party C++",
        "Review exact task files, ownership, control flow and return paths. Follow the project formatter.",
        "Modules/Cpp/README.md",
    ),
    "handovers": (
        "Before submitting work outside the feed",
        "Include a single shared handover with the change. Exempt feed-only maintenance.",
        "Modules/Handovers/README.md",
    ),
    "inbox": (
        "Work chat start and after a successful sync",
        'Run `python "Agent Kit/Shared/kit.py" feed list`. Mention each new title once. Offer a digest, walkthrough, read, skip or later. Continue the task.',
        "Modules/Inbox/README.md",
    ),
    "description": (
        "Before Perforce submission",
        "Check the project, human requester and bullet format.",
        "Modules/Perforce/README.md",
    ),
    "review": (
        "Before publication",
        "Review scope, final decisions, links, evidence and actual files. Run `check --change N` for a configured Perforce CL or `check --submit` with exact files.",
        "Core/Review.md",
    ),
}
if support:
    RULES.update(support.RULES)

SYNC = {
    "manual": "Stay on the current revision unless the user explicitly requests an update.",
    "ask": "Ask once for permission to update. Respect an answer already given. Until then, continue independent read-only work.",
    "automatic": "Preview and safely sync once without a prompt when the approved workspace mapping matches.",
    "announce": "Announce the update, preview and safely sync once without another prompt when the approved mapping matches.",
}
SCM = {"none": None, "perforce": "Perforce", "git": "Git"}
ROOT_KEYS = {
    "schema",
    "project",
    "prefix",
    "sourceControl",
    "depot",
    "startup",
    "beforeSubmit",
    "rules",
    "localRules",
}


def unique(pairs):
    out = {}
    for key, val in pairs:
        if key in out:
            raise ValueError("Repeated configuration key: " + key)
        out[key] = val
    return out


def plain(s, label):
    if not isinstance(s, str) or not s.strip() or any(ch in s for ch in "\r\n|") or len(s) > 400:
        raise ValueError("Expected one non-empty line for " + label)
    return s


def validate(c):
    if (
        not isinstance(c, dict)
        or set(c) - (support.SETTINGS if support else set()) != ROOT_KEYS
        or type(c.get("schema")) is not int
        or c["schema"] != 1
    ):
        raise ValueError("Use schema 1 with these required keys: " + ", ".join(sorted(ROOT_KEYS)))
    plain(c["project"], "project")
    if not isinstance(c["prefix"], str) or not re.fullmatch(r"(?:[A-Z]{2,8})?", c["prefix"]):
        raise ValueError("Use an empty prefix or two to eight uppercase letters.")
    if not isinstance(c["rules"], dict):
        raise TypeError("rules must be an object keyed by rule name.")
    # Preserve earlier project files and apply the shared testing standard on upgrade.
    c["rules"].setdefault("testFirst", "required")
    if support:
        support.validate_settings(c, plain, LEVELS)
    if set(c["rules"]) != set(RULES):
        raise ValueError("Missing or unknown rule: " + str(sorted(set(c["rules"] or {}) ^ set(RULES))))
    if not isinstance(c["localRules"], list):
        raise TypeError("localRules must be an array.")
    seen = set(RULES)
    if support:
        seen.difference_update(k for k in support.RULES if c["rules"][k] == "off")
    for item in c["localRules"]:
        if not isinstance(item, dict) or set(item) != {"id", "when", "instruction", "level"}:
            raise ValueError("Each local rule needs id, when, instruction and level.")
        key = plain(item["id"], "rule id")
        if not re.fullmatch("[a-z][a-z0-9-]{1,47}", key) or key in seen:
            raise ValueError("Use a unique lower-case rule id: " + key)
        seen.add(key)
        plain(item["when"], key)
        plain(item["instruction"], key)
    for key, level in list(c["rules"].items()) + [(r["id"], r["level"]) for r in c["localRules"]]:
        if level not in LEVELS:
            raise ValueError("Invalid level for " + key + ". Choose required, recommended or off.")
    if (
        c["sourceControl"] not in tuple(SCM)
        or c["startup"] not in ("manual", "ask", "automatic")
        or c["beforeSubmit"] not in ("manual", "ask", "announce")
    ):
        raise ValueError("Unsupported source control or refresh mode. See README.md.")
    if not isinstance(c["depot"], str) or (
        c["depot"]
        and (not re.fullmatch(r"//[^/*#@%\r\n]+(?:/[^/*#@%\r\n]+)+", c["depot"]) or "..." in c["depot"])
    ):
        raise ValueError("depot must be empty or a literal Perforce project path such as //depot/My Game")
    if c["sourceControl"] != "perforce" and (
        c["depot"]
        or c["rules"]["description"] != "off"
        or c["startup"] == "automatic"
        or c["beforeSubmit"] == "announce"
    ):
        raise ValueError("Perforce depot, description and automatic sync options require perforce.")
    if c["sourceControl"] == "none" and (c["startup"], c["beforeSubmit"]) != ("manual", "manual"):
        raise ValueError("Choose manual refresh without a provider.")
    if (c["startup"] == "automatic" or c["beforeSubmit"] == "announce") and not c["depot"]:
        raise ValueError("Automatic sync requires a pinned Perforce depot.")
    if c["rules"]["inbox"] != "off" and c["rules"]["handovers"] == "off":
        raise ValueError("Inbox needs handovers. Set both off for a solo project.")
    # A studio constraint can veto a weaker setting, never grant a permission.
    constraints = Path(__file__).resolve().parents[1] / "Studio.json"
    studio = json.loads(constraints.read_text(encoding="utf-8-sig"), object_pairs_hook=unique)
    if (
        not isinstance(studio, dict)
        or set(studio) != {"required"}
        or not isinstance(studio["required"], list)
    ):
        raise ValueError("Expected a required array in Studio.json.")
    for key in studio["required"]:
        if not isinstance(key, str) or key not in RULES:
            raise ValueError("Unknown studio constraint: " + str(key))
        if c["rules"][key] != "required":
            raise ValueError(
                "Policy conflict: studio requires "
                + key
                + ". Resolve with the project owner. No settings changed."
            )
    return c


def load(path):
    if not path.is_file():
        raise ValueError(f"No project settings at {path}. Run install from the master kit first.")
    return validate(json.loads(path.read_text(encoding="utf-8-sig"), object_pairs_hook=unique))


def modules(c):
    result = set()
    for key, (_, _, path) in RULES.items():
        if c["rules"][key] != "off" and path.startswith("Modules/"):
            result.add(path.split("/")[1])
    if SCM[c["sourceControl"]]:
        result.add(SCM[c["sourceControl"]])
    return result


def version_of(shared):
    value = (shared / "VERSION").read_text(encoding="utf-8-sig").strip()
    if not re.fullmatch(r"(0|[1-9]\d*)\.(0|[1-9]\d*)\.(0|[1-9]\d*)", value):
        raise ValueError("Expected a major.minor.hotfix version.")
    return tuple(map(int, value.split(".")))


def mode(kit):
    record = kit / "Installed.json"
    if not record.is_file():
        raise ValueError("Project is not initialised. Use the installation skill in Shared/Skills.")
    data = json.loads(record.read_text(encoding="utf-8-sig"), object_pairs_hook=unique)
    if data.get("schema") != 2 or data.get("mode") not in ("standalone", "stream", "source"):
        raise ValueError(
            "Unrecognised installation. Leave earlier installations intact and review the migration guide."
        )
    if data["mode"] == "source" and not (kit / "Maintenance/release.py").is_file():
        raise ValueError("Source mode belongs only to the maintainer project.")
    if data["major"] != version_of(kit / "Shared")[0]:
        raise ValueError(
            "A major upgrade needs an explicit project migration. Restore the compatible release or pin."
        )
    return data["mode"]


def root_for(kit):
    return kit if mode(kit) == "source" else kit.parent


def shared_files(shared, c=None):
    from notes import linked

    roots = ["Core", "Installer", "Skills", "Tools", "Validation"]
    roots += ["Modules/" + m for m in sorted(modules(c))] if c else ["Modules"]
    paths = ["VERSION", "kit.py", "Start Here.md", "README.md", "Rules.md", "Studio.json"]
    for rel in roots:
        base = shared / rel
        if not base.is_dir() or linked(base):
            raise ValueError(f"Missing or linked {rel}. Use a complete release.")
        for p in sorted(base.rglob("*")):
            parts = p.relative_to(base).parts
            if any(x.startswith(".") or x == "__pycache__" for x in parts):
                continue
            if linked(p):
                raise ValueError("Refusing linked release file: " + str(p))
            if c and support and not support.include(c, rel, parts):
                continue
            if p.is_file() and p.suffix in (".md", ".json", ".py", ".base", ".clang-format", ".yaml"):
                paths.append(p.relative_to(shared).as_posix())
    return paths


def upgrade_notice(installed, available):
    if available <= installed:
        return ""
    current = ".".join(map(str, installed))
    latest = ".".join(map(str, available))
    if installed[0] != available[0]:
        return f"Major version {latest} available. Review migration from {current} with the owner."
    return f"Upgrade recommended: {current} -> {latest} ({EDITION}). Respect project pins and review the preview first."


def source_notice(shared):
    source = os.environ.get("AGENT_KIT_SOURCE")
    if not source:
        return ""
    candidate = Path(source) / "Shared"
    if not candidate.is_absolute():
        return "Update check skipped. AGENT_KIT_SOURCE needs an absolute folder path."
    try:
        if edition_name(candidate) != EDITION:
            return "Update check skipped. AGENT_KIT_SOURCE points to a different edition."
        return upgrade_notice(version_of(shared), version_of(candidate))
    except (OSError, ValueError, TypeError, KeyError):
        return "Update check unavailable. Check AGENT_KIT_SOURCE and its version metadata."


def render(c, kit):
    shared = kit / "Shared"
    base = shared.relative_to(root_for(kit)).as_posix()
    cmd = f'python "{base}/kit.py"'
    provider = SCM[c["sourceControl"]]
    lines = [
        f"# {c['project']} · Agent Kit {'.'.join(map(str, version_of(shared)))} ({EDITION}, {mode(kit)})",
        "Apply the scope, permission and conflict rules in Shared/Start Here.md.",
        "Guide paths below are relative to Shared. Local instructions use project-root paths.",
        "Keep project dependencies and required evidence inside the project. Include them in source control when present. "
        "Verify a clean copy under Core/Review.md.",
        "New ADRs use ADR-" + (c["prefix"] + "-" if c["prefix"] else "") + "NNNN. Preserve existing IDs.",
    ]
    from ownership import read_owner
    identity = read_owner(kit,False)
    if identity:
        lines.append(f"Canonical project {identity['id']} ({identity['purpose']}) at {root_for(kit)}. "
                     "Use Core/Ownership.md. Offer Agent Kit Handover for upstream work. "
                     "Prepare and verify indexes before delivery.")
    notice = source_notice(shared)
    if notice:
        lines.append(notice)
    if provider:
        lines.extend(
            [
                f"Provider: {provider}. Before editing or publishing see Modules/{provider}/README.md.",
                "Editing session: " + SYNC[c["startup"]],
                "Authorised submission: " + SYNC[c["beforeSubmit"]],
            ]
        )
        if c["depot"]:
            lines.append("Expected depot: " + c["depot"])
    else:
        lines.append(
            "No source control provider. Only perform explicitly requested repository operations."
        )
    for level in LEVELS[:2]:
        actions = []
        if support:
            actions.extend(support.instructions(c, level))
        for key, (trigger, action, guide) in RULES.items():
            if c["rules"][key] == level:
                actions.append(f"- {trigger}: {action} ({guide})")
        for rule in c["localRules"]:
            if rule["level"] == level:
                actions.append("- " + rule["when"] + ": " + rule["instruction"])
        if actions:
            lines.extend(["", level.upper(), *actions])
    return "\n".join(lines).replace('python "Agent Kit/Shared/kit.py"', cmd)


def verify_start(shared, c):
    kit = shared.parent
    mode(kit)
    if not (shared / "Start Here.md").is_file():
        raise ValueError("Missing startup guide. Review the release.")
    for key, (_, _, guide) in RULES.items():
        if c["rules"][key] != "off" and not (shared / guide).is_file():
            raise ValueError("Missing " + guide + ". Refresh the release before using this feature.")
    if support:
        support.verify(shared, c)
    if c["rules"]["handovers"] != "off" and not (kit / "Handovers").is_dir():
        raise ValueError("Run configure to initialise the local feed.")
