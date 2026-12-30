"""Scoped Unreal preflight. Project JSON is data, never a command."""
import argparse
from datetime import date
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess

from deploy import safe
from notes import ID, read, sections, state, walk
from policy import root_for, unique

SUFFIXES = {".h", ".hpp", ".cpp", ".cc", ".cxx", ".inl"}
EXCLUDED = {"thirdparty", "external", "vendor", "generated", "intermediate", "binaries", "legacy"}
DEPARTURES = {"architecture deviation", "architecture exception"}
SCENE_RULE = "scene-owner"
# Preserve physical lines. Treat raw and escaped literals as opaque, even if they contain directives.
TOKENS = re.compile(
    r'(?P<comment>//(?:\\\r?\n|[^\n])*|/\*[\s\S]*?\*/)'
    r'|R"(?P<delimiter>[^ ()\\\t\r\n]{0,16})\([\s\S]*?\)(?P=delimiter)"'
    r'|"(?:\\[\s\S]|[^"\\\r\n])*"|\'(?:\\[\s\S]|[^\'\\\r\n])*\''
)
INCLUDE = re.compile(r'^\s*#\s*include\s*(?:"([^"]+)"|<([^>]+)>)')
SIGNALS = (
    ("dispatch", r"(?:->|\.)\s*\w+_Implementation\s*\(",
     "Check Blueprint dispatch. Use the public event or Execute_ unless a native call is intentional."),
    ("scene-owner", r"\bOn(?:Start|Complete)SceneTransition\s*\.\s*Add(?:UniqueDynamic|Dynamic|UObject|Lambda|WeakLambda|Raw)\s*\(",
     "Check the active framework for a manager binding. Make the manager the observer and test teardown."),
    ("observer", r"\.\s*Add(?:UniqueDynamic|Dynamic|UObject|Lambda|WeakLambda|Raw)\s*\(",
     "Check who owns the binding. For a managed group, subscribe once on the manager. Test late join, rebinding and teardown."),
    ("attachment", r"\bAttachToActor\s*\(",
     "Check registry ownership and Outliner placement. For grouping only, move the manager and verify the member keeps its world pose."),
    ("notification", r"\.\s*Broadcast\s*\(",
     "State what is true inside the callback. Test with listeners in the opposite order."),
    ("state", r"\b(?:SetTimerForNextTick|SetTimer|AsyncTask|Async)\s*\(",
     "Cancel A, start B and deliver A late. Verify owner, world and request identity."),
    ("factory", r"\b(?:SpawnActorDeferred|SpawnActor|Spawn\w*Object)\s*[<(]",
     "Test failed creation and invalid types before publishing or registering a member."),
)


def add_options(parser):
    parser.add_argument("--workstream", help="Exact workstream for scoped architecture decisions")
    parser.add_argument("--project-formatter", action="store_true",
                        help="Run the trusted project Scripts/Formatting/Invoke-Formatter.ps1 in Check mode")
    parser.add_argument("--approvals", type=Path, help="Independent, trusted exception approvals outside this project")


def load_json(path):
    data = json.loads(path.read_text(encoding="utf-8-sig"), object_pairs_hook=unique)
    if not isinstance(data, dict):
        raise ValueError(f"Expected a JSON object in {path.name}")
    return data


def policy(kit, root):
    local = safe(kit, "Extensions/Architecture.json")
    cfg = load_json(local) if local.exists() else {}
    if local.exists() and (type(cfg.get("schema")) is not int or cfg.get("schema") != 1 or set(cfg) - {
        "schema", "sourceRoots", "formatter", "forbiddenIncludes", "exceptions", "sceneMemberFiles"
    }):
        raise ValueError("Invalid Extensions/Architecture.json. See the architecture guide.")
    roots = cfg.get("sourceRoots")
    settings = safe(root, "Scripts/Formatting/FormatterSettings.json")
    if roots is None:
        roots = load_json(settings)["SourceRoots"] if settings.exists() else ["Source"]
    if not isinstance(roots, list) or not roots:
        raise ValueError("Specify at least one owned source root.")
    folders = [safe(root, folder) for folder in roots]
    members = cfg.get("sceneMemberFiles", [])
    if not isinstance(members, list):
        raise ValueError("sceneMemberFiles must list exact, owned C++ paths.")
    scene_members = set()
    for rel in members:
        file = safe(root, rel)
        if (file.suffix.lower() not in SUFFIXES or not any(folder in file.parents for folder in folders)
                or any(part.lower() in EXCLUDED for part in rel.split("/"))
                or file.name.lower().endswith((".generated.h", ".gen.cpp"))):
            raise ValueError(f"{rel}: sceneMemberFiles must name owned C++ files.")
        scene_members.add(file)
    formatter = cfg.get("formatter", "manual")
    if formatter not in ("manual", "project"):
        raise ValueError("Choose manual or project formatter.")
    rules = cfg.get("forbiddenIncludes", [])
    if not isinstance(rules, list):
        raise ValueError("Expected an array of forbiddenIncludes.")
    by_id = {SCENE_RULE: {"id": SCENE_RULE, "revision": 1, "overridable": True}}
    for rule in rules:
        if (not isinstance(rule, dict) or set(rule) != {"id", "revision", "under", "header", "overridable"}
                or not re.fullmatch(r"[a-z][a-z0-9-]{1,47}", rule["id"]) or rule["id"] in by_id
                or type(rule["revision"]) is not int or rule["revision"] < 1
                or type(rule["overridable"]) is not bool):
            raise ValueError("Invalid or duplicate dependency rule.")
        area = safe(root, rule["under"])
        if not any(area.is_relative_to(folder) for folder in folders):
            raise ValueError(f"{rule['id']} lies outside the owned source roots.")
        if not re.fullmatch(r"[\w.+-]+(?:/[\w.+-]+)*", rule["header"]) or ".." in rule["header"]:
            raise ValueError("Specify a literal include path.")
        by_id[rule["id"]] = rule
    exceptions = cfg.get("exceptions", [])
    if not isinstance(exceptions, list) or not all(isinstance(i, str) for i in exceptions):
        raise ValueError("Expected an array of exception ADR IDs.")
    return folders, formatter, by_id, exceptions, scene_members


def developer_decision(key, body):
    """Check a recorded decision's shape. The human source establishes authorship and merit."""
    blocks = [text for depth, title, _, text in sections(body)
              if depth == 2 and title == "Developer justification"]
    if len(blocks) != 1:
        raise ValueError(f"{key}: record one Developer justification section before accepting a deviation.")
    fields, quotes = {}, []
    required = {"Developer", "Date", "Source", "Standard", "Choice"}
    for line in blocks[0].splitlines():
        if not line.strip():
            continue
        if line.startswith(">"):
            quotes.append(line[1:].strip())
            continue
        name, sep, value = line.removeprefix("- ").partition(":")
        if not sep or name not in required or name in fields:
            raise ValueError(f"{key}: use the fields in the architecture deviation template exactly once.")
        fields[name] = value.strip()
    reason = " ".join(quotes).strip()
    placeholder = re.compile(r"(?i)^(?:[-.?\s]*|<.*>|\[.*\]|todo\b.*|tbd\b.*|unknown|n/?a|pending)$")
    if fields.keys() != required or any(placeholder.fullmatch(x) for x in fields.values()):
        raise ValueError(f"{key}: supply the developer's name, date, decision source, standard and choice.")
    developer = fields["Developer"]
    if (not any(c.isalpha() for c in developer)
            or developer.casefold() in {"agent", "assistant", "codex", "ai", "user", "developer", "team", "me", "the user"}):
        raise ValueError(f"{key}: name the developer who made the decision.")
    if date.fromisoformat(fields["Date"]) > date.today():
        raise ValueError(f"{key}: a future decision cannot authorise a departure.")

    def plain(text):
        return " ".join(re.findall(r"\w+", text.casefold()))

    choice = plain(fields["Choice"])
    words = plain(reason)
    # Reject missing responses and bare selections. Do not try to score a technical argument.
    bare = (r"(?:(?:i )?(?:choose|chose|prefer|select|use|go with) )?(?:option |choice )?"
            r"(?:[a-z]|\d+|one|two|yes|no|ok|okay|approved|agreed|direct subscriptions?|no manager|"
            r"(?:(?:because )?(?:it s |it is |this is |seems )?)?(?:faster|better|more efficient))")
    if (not choice or not plain(fields["Standard"]) or choice == plain(fields["Standard"])
            or not words or placeholder.fullmatch(reason)
            or words in {choice, plain(fields["Standard"]), plain(developer)}
            or re.fullmatch(bare, words)):
        raise ValueError(f"{key}: ask {developer} why this choice fits better than the standard. A selection alone is insufficient.")
    return {**fields, "reason": reason}


def exceptions(kit, root, project, rules, ids, approvals, scene_members, workstream):
    """Check developer decisions. Protected include rules additionally require an external pin."""
    pins = {}
    if approvals:
        path = approvals.resolve(strict=True)
        if path.is_relative_to(root.resolve()) or not path.is_file():
            raise ValueError("Supply the owner's trusted approvals file outside the checkout.")
        pins = load_json(path)
    if not ids:
        return {}
    docs = kit / "Documentation"
    records = {}
    for p in walk(docs):
        match = ID.match(p.stem)
        if not match or match[0] not in ids or (docs / "ADRs") not in p.parents:
            continue
        if match[0] in records:
            raise ValueError("Duplicate exception ID: " + match[0])
        records[match[0]] = p
    allowed = {}
    for key in ids:
        path = records.get(key)
        if not path or not key.startswith("ADR-") or path.stat().st_nlink != 1:
            raise ValueError("Missing exception ADR: " + key)
        result = read(path)
        if not result:
            raise ValueError("Unavailable exception ADR: " + key)
        meta, body = result
        # A waiver must have one unambiguous front matter block, unlike an ordinary note.
        raw = path.read_bytes().replace(b"\r\n", b"\n")
        header = raw.decode("utf-8-sig").splitlines()
        fields = set()
        for line in header[1:]:
            if line.strip() in ("---", "..."):
                break
            if not line.strip() or line.lstrip().startswith("#"):
                continue
            name, sep, _ = line.partition(":")
            if not sep or not re.fullmatch(r"[a-z][a-z0-9-]*", name) or name in fields:
                raise ValueError(f"{key}: use one lower-case value for each exception field.")
            fields.add(name)
        if not header or header[0].strip() != "---" or re.search(r"^(?:<<<<<<<|>>>>>>>|\|\|\|\|\|\|\|)", body, re.M):
            raise ValueError(f"{key}: invalid header or unresolved conflict.")
        if "workstream" in meta and (not workstream or meta["workstream"] != workstream):
            continue  # A workstream exception never applies to its parent or siblings.
        rule = rules.get(meta.get("rule"))
        if not rule or not rule["overridable"] or meta.get("rule-revision") != str(rule["revision"]):
            raise ValueError(f"{key}: missing, fixed or changed parent rule.")
        scene = rule["id"] == SCENE_RULE
        kind = "architecture deviation" if scene else "architecture exception"
        if (meta.get("type") != "decision" or meta.get("kind") != kind or meta.get("authority") != "canonical"
                or meta.get("status") != "accepted" or meta.get("project") != project
                or not all(meta.get(k) for k in ("owner", "scope", "evidence", "expires", "updated", "summary"))
                or not re.search(r"^# " + re.escape(key) + r"\b", body, re.M)
                or any(state(title, text) not in ("", "accepted") for _, title, _, text in sections(body))):
            raise ValueError(f"{key}: use a complete, dedicated accepted exception for this project.")
        developer = developer_decision(key, body)["Developer"]
        if date.fromisoformat(meta["expires"]) < date.today():
            raise ValueError(f"{key}: approval expired or not yet effective.")
        file = safe(root, meta["scope"])
        in_scope = file in scene_members if scene else file.is_relative_to(safe(root, rule["under"]))
        if not file.is_file() or not in_scope:
            raise ValueError(f"{key}: expected one file within the parent scope.")
        pair = (rule["id"], file)
        if pair in allowed:
            raise ValueError(f"{key}: conflicting exceptions for the same rule and file.")
        if scene:
            allowed[pair] = (key, developer)
            continue
        if not meta.get("approved-by") or not meta.get("approval-source") or not meta.get("approved"):
            raise ValueError(f"{key}: protected dependencies need approval as well as a developer decision.")
        if date.fromisoformat(meta["approved"]) > date.today():
            raise ValueError(f"{key}: approval is not yet effective.")
        payload = json.dumps([project, rule, key, meta["scope"]], sort_keys=True, separators=(",", ":"))
        digest = hashlib.sha256(payload.encode() + b"\n" + raw).hexdigest()
        if pins.get(key) != digest:
            raise ValueError(f"{key}: missing or stale independent approval. Review the ADR and rule. Digest {digest}")
        allowed[pair] = (key, developer)
    return allowed


def scan(text, path, root, rules, allowed, scene_members):
    rel = path.relative_to(root).as_posix()
    def mask(match):
        return re.sub(r"[^\n]", " ", match[0])
    directives = TOKENS.sub(lambda m: m[0] if m[0].startswith('"') and "\n" not in m[0] else mask(m), text)
    code = TOKENS.sub(mask, text)
    generated = None
    for line, raw in enumerate(directives.splitlines(), 1):
        hit = INCLUDE.match(raw)
        if not hit:
            continue
        header = (hit[1] or hit[2]).replace("\\", "/")
        if generated:
            yield "violation", f"{rel}:{line} generated-last: move {generated} after all includes."
        if header.endswith(".generated.h") and path.suffix.lower() in (".h", ".hpp"):
            generated = header
        for key, rule in rules.items():
            if key == SCENE_RULE:
                continue
            if (header.casefold() == rule["header"].casefold()
                    and path.is_relative_to(safe(root, rule["under"]))):
                exception = allowed.get((key, path))
                if exception:
                    yield "exception", f"{rel}:{line} {key} under {exception[0]}, decided by {exception[1]}."
                else:
                    yield "violation", f"{rel}:{line} {key}: {header} is excluded here. Move the dependency to its owner."
    scene_binding = None
    for name, pattern, message in SIGNALS:
        hit = re.search(pattern, code)
        if hit:
            if name == SCENE_RULE:
                scene_binding = hit.end()
                if path in scene_members:
                    site = f"{rel}:{code.count(chr(10), 0, hit.start()) + 1} {name}"
                    decision = allowed.get((name, path))
                    if decision:
                        yield "exception", f"{site} under {decision[0]}, decided by {decision[1]}."
                    else:
                        yield "decision", (f"{site}: bind the manager to scene transitions once. "
                                           "Direct subscription needs a scoped ADR with the developer's own justification.")
                    continue
            if name == "observer" and hit.end() == scene_binding:
                continue  # The same registration already has a more specific review prompt.
            yield "review", f"{rel}:{code.count(chr(10), 0, hit.start()) + 1} {name}: {message}"


def format_project(root, files):
    script = safe(root, "Scripts/Formatting/Invoke-Formatter.ps1")
    shell = shutil.which("pwsh") or shutil.which("powershell.exe")
    if not shell or not script.is_file():
        raise ValueError("Project formatter unavailable. Verify PowerShell and Scripts/Formatting/Invoke-Formatter.ps1.")
    # No caller-controlled strings become PowerShell source. Run only on an explicit CLI opt-in.
    command = (
        "$ErrorActionPreference='Stop'; "
        "$files = [string[]](ConvertFrom-Json -InputObject $env:AGENT_KIT_FILES); "
        "& $env:AGENT_KIT_FORMATTER -Mode Check -Files $files; exit $LASTEXITCODE"
    )
    env = dict(os.environ, AGENT_KIT_FORMATTER=str(script), AGENT_KIT_FILES=json.dumps(files))
    result = subprocess.run([shell, "-NoProfile", "-NonInteractive", "-Command", command],
                            env=env, cwd=root, stdin=subprocess.DEVNULL, timeout=300)
    return result.returncode


def inspect_files(kit, c, paths, args):
    root = root_for(kit)
    level = c["rules"]["architecture"]
    folders, formatter, rules, ids, scene_members = policy(kit, root)
    allowed = exceptions(kit, root, c["project"], rules, ids, args.approvals, scene_members, args.workstream)
    issues, files = [], []
    seen = set()
    for rel, action in paths:
        path = safe(root, rel)
        if path in seen:
            continue
        seen.add(path)
        if path.suffix.lower() in (".uasset", ".umap"):
            print("REVIEW", rel, "Run Unreal asset validation and exercise the affected Blueprint or map.")
        if path.suffix.lower() not in SUFFIXES:
            continue
        if (action in ("delete", "move/delete") or any(part.lower() in EXCLUDED for part in rel.split("/"))
                or path.name.lower().endswith((".generated.h", ".gen.cpp"))
                or not any(folder in path.parents for folder in folders)):
            print("SKIP", rel, "Deleted, generated, excluded or outside adopted source roots.")
            continue
        if not path.is_file() or path.stat().st_nlink != 1:
            raise ValueError("Missing or non-ordinary source: " + rel)
        files.append(rel)
        for kind, message in scan(path.read_text(encoding="utf-8-sig"), path, root, rules, allowed, scene_members):
            if kind == "decision":
                issues.append(("required", message))
            elif kind == "violation":
                issues.append((level, message))
            else:
                print(kind.upper(), message)
    print(f"Architecture: inspected {len(files)} owned C++ file(s). No engine tests run.", flush=True)
    if not files:
        return issues
    if args.project_formatter:
        if c["rules"]["cpp"] == "off":
            raise ValueError("The project C++ rule is off.")
        status = format_project(root, files)
        if status == 1:
            issues.append((c["rules"]["cpp"], "Project formatter requires changes. Check the selected files."))
        elif status:
            raise ValueError(f"Project formatter failed with exit {status}.")
    else:
        message = "Formatter not run. Use --project-formatter only after reviewing the project script."
        if formatter == "project":
            issues.append((level, message))
        else:
            print("SKIP", message)
    return issues


def lint(kit, c, args):
    p = argparse.ArgumentParser(description="Inspect the selected Unreal files without publishing.")
    p.add_argument("--files", nargs="+", required=True, help="Project-relative paths")
    add_options(p)
    a = p.parse_args(args)
    if c["rules"]["architecture"] == "off":
        raise ValueError("Architecture is off. Enable it in the project first.")
    paths = [(rel.replace("\\", "/"), "selected") for rel in a.files]
    issues = inspect_files(kit, c, paths, a)
    from standards import review_notices

    review_notices(kit, c, workstream=a.workstream, selected={path for path, _ in paths})
    for level, message in issues:
        print("ERROR" if level == "required" else "WARN", message)
    return int(any(level == "required" for level, _ in issues))
