"""Read-only, local checks. Live Perforce metadata only when --change is specified."""

import argparse
import json
import re
import sys
from pathlib import Path
from urllib.parse import unquote

from notes import ID, STATES, decision_roots, linked, read, sections, slug, state, walk
from policy import support, RULES, mode, root_for, shared_files
from providers import depot, p4

def pending(root, c, number):
    if c["sourceControl"] != "perforce" or number <= 0 or not c["depot"]:
        raise ValueError("Set a verified depot and specify a numbered pending Perforce change.")
    prefix = depot(root, c) + "/"
    info = p4(root, "info", "-s")[0]
    record = p4(root, "change", "-o", str(number))[0]
    if (record["Status"], record["User"], record["Client"]) != (
        "pending",
        info["userName"],
        info["clientName"],
    ):
        raise ValueError("Expected your pending change in this workspace.")
    opened = p4(root, "opened", "-c", str(number))
    if not opened or {item["depotFile"] for item in opened} != {
        value for key, value in record.items() if re.fullmatch(r"Files\d+", key)
    }:
        raise ValueError("Empty or partial changelist. Verify all files.")
    if any(not row["depotFile"].startswith(prefix) for row in opened):
        raise ValueError("Changelist spans projects. Inspect ownership and scope.")
    paths = [(row["depotFile"][len(prefix) :], row["action"]) for row in opened]
    return paths, record["Description"]


def check(kit, c, args, *, delivery=False, changed=None):
    p = argparse.ArgumentParser(description="Validate the installed kit and selected publication inputs.")
    p.add_argument("--submit", action="store_true")
    options = p.add_mutually_exclusive_group()
    options.add_argument("--copy", type=Path, help="Validate a separate project export or clean sync")
    options.add_argument("--staged", action="store_true", help="Validate a temporary export of the Git index")
    p.add_argument(
        "--files", nargs="+", help="Exact project-relative proposed files, including the new note"
    )
    p.add_argument("--description", type=Path, help="UTF-8 file with proposed description")
    p.add_argument("--change", type=int, help="Inspect this actual pending Perforce CL, implies --submit")
    if support:
        support.add_check_options(p)
    a = p.parse_args(args)
    from portability import check_copy, check_inputs, check_pending, check_staged

    if a.copy or a.staged:
        if len(args) != (1 if a.staged or args[0].startswith("--copy=") else 2):
            p.error("Run the delivery check separately from other checks.")
        if a.staged:
            return check_staged(kit, check)
        return check_copy(kit, a.copy, check)
    root = root_for(kit)
    kind = mode(kit)
    shared = kit / "Shared"
    feed_prefix = (kit / "Handovers").relative_to(root).as_posix() + "/"
    if a.change is not None:
        if a.files or a.description:
            p.error("Use --change alone or --submit --files ... --description ...")
        paths, description = pending(root, c, a.change)
        a.submit = True
    elif a.submit:
        if not a.files:
            p.error("Provide the exact --files or use --change N.")
        paths = [(s.replace("\\", "/"), "candidate") for s in a.files]
        description = a.description.read_text(encoding="utf-8-sig") if a.description else ""
    elif a.files or a.description:
        p.error("Add --submit to check publication inputs.")
    if support:
        support.validate_check_options(c, p, a)
    issues = []

    def flag(message, rule=None):
        level = c["rules"][rule] if rule else "required"
        if level != "off":
            issues.append((level, message))

    from deploy import STAMP, digest, safe

    check_inputs(kit, root, flag)
    stamp = json.loads((kit / STAMP).read_text(encoding="utf-8-sig"))
    if kind == "standalone":
        for rel, expected in stamp["files"].items():
            file = safe(shared, rel)
            if not file.is_file() or digest(file.read_bytes()) != expected:
                flag("Missing or changed managed file: " + rel)
    elif "files" in stamp:
        flag("Import and source installations cannot pin individual files.")
    if support:
        support.check_project(root, kit, c, flag)
    marker = r"Shared/Start(?:%20| )Here\.md"
    if kind != "source":
        marker = r"Agent(?:%20| )Kit/" + marker
    entry = root / "AGENTS.md"
    if not entry.is_file() or not re.search(marker, entry.read_text(encoding="utf-8-sig")):
        flag(
            "Missing AGENTS.md pointer. See Shared/Installer/Entry.md and preserve project instructions."
        )
    start = shared / "Start Here.md"
    if not start.is_file():
        flag("Missing shared Start Here.md")
    if kind == "source":
        for name in ("AGENTS.md", "README.md", "CHANGELOG.md", "Maintenance/release.py"):
            if not (root / name).is_file():
                flag("Missing maintainer file " + name)
    for rel in shared_files(shared, c):
        if not safe(shared, rel).is_file():
            flag("Missing required distribution file: " + rel)
    docs = kit / "Documentation"
    routes = [
        kit / "Project.md",
        docs / "Home.md",
        docs / "Retrieval.md",
        docs / "AgentHandover.md",
        docs / "ADRs/README.md",
        docs / "ADRs/Open.md",
        docs / "ADRs/Project/README.md",
        docs / "Tasks/README.md",
    ]
    for f in routes:
        if not f.is_file():
            flag("Missing entry point: " + str(f.relative_to(kit)))
    for key, (_, _, guide) in RULES.items():
        if c["rules"][key] != "off" and not (shared / guide).is_file():
            flag("Missing active guide: " + guide)
    roots = decision_roots(kit, root)
    from ownership import read_owner
    identity = read_owner(kit,False)
    private = identity and identity["purpose"] in ("research","coordination","local") and not (delivery or a.submit)
    if identity and (delivery or a.submit) and c["rules"]["search"] != "off":
        from contexts import plan
        if a.change is not None:
            from delivery_context import verify_pending
            verify_pending(kit,c,a.change,paths,flag)
        else:
            from delivery_context import affected
            selected = changed if delivery else [name for name,_ in paths]
            for output in plan(kit,affected(kit,selected) if selected is not None else None):
                flag(f"Missing or stale {output.relative_to(root)}. Run context prepare and include the result.")
    pages = {}
    allowed = (
        list(walk(docs))
        + [page for folder in roots for page in walk(folder)]
        + [start, kit / "Project.md"]
        + [
            shared / r
            for r in shared_files(shared, c)
            if r.endswith(".md") and r.startswith(("Core/", "Modules/", "Skills/"))
        ]
        + list(walk(kit / "Extensions"))
        + [shared / "README.md"]
        + (
            [root / name for name in ("README.md", "AGENTS.md", "CHANGELOG.md")]
            if kind == "source"
            else []
        )
    )
    if c["rules"]["handovers"] != "off":
        if not (kit / "Handovers").is_dir() or linked(kit / "Handovers"):
            flag("Missing or linked handover directory.")
        else:
            allowed.extend(walk(kit / "Handovers"))
    for f in set(allowed):
        if not f.is_file() or linked(f):
            continue
        pair = read(f)
        if pair:
            pages[f] = pair
    edges = {}
    for f, (_, text) in pages.items():
        edges[f] = set()
        for ref in re.findall(r"\[[^\]\n]*\]\(([^)\n]+)\)", text):
            decoded = unquote(ref)
            if re.match(r"^(?:file:|[a-z]:|[/\\])", decoded, re.IGNORECASE):
                if private and f.is_relative_to(docs) and not f.is_relative_to(shared):
                    issues.append(("recommended",f"External reference (local only): {f.name} -> {ref}"))
                else:
                    flag(f"Use a project-relative link: {f.name} -> {ref}")
                continue
            if re.match(r"^[\w+.-]+:", ref):
                continue
            file, _, frag = decoded.partition("#")
            target = (f.parent / file).resolve() if file else f
            edges[f].add((target, frag))
            if not target.is_relative_to(root):
                flag(f"Link outside project: {f.name} → {ref}")
            elif not target.exists():
                flag(f"Broken link: {f.name} → {ref}")
            elif (
                frag and target in pages and frag not in {slug(s[1]) for s in sections(pages[target][1])}
            ):
                flag(f"Missing heading: {f.name} → {ref}")
    if a.change is not None:
        check_pending(kit, root, paths, edges, flag)
    adrs = docs / "ADRs"
    index = adrs / "README.md"
    topics = {f for f in pages if f.parent.parent == adrs and f.name == "README.md"}
    for t in topics:
        if not any(link[0] == t for link in edges.get(index, set())):
            flag("Unlisted topic " + t.parent.name, "decisions")
    indexed = set().union(*(edges[t] for t in topics))
    record_dirs = [adrs, docs / "ODRs", *roots]
    entries = {f for f in pages if any(folder in f.parents for folder in record_dirs)
               and f.name.startswith(("ADR-", "ODR-"))}
    listed = {(f, h) for f, h in edges.get(adrs / "Open.md", set()) if f in entries}
    declared = set()
    ids = {}
    for f in entries:
        meta, text = pages[f]
        ident = ID.match(f.stem)
        if not ident or not re.match(r"^(?:ADR|ODR)-(?:[A-Z]{2,8}-)?\d{4}-.+", f.stem):
            flag("Bad decision name: " + f.name, "decisions")
            continue
        key = ident[0]
        if key in ids:
            flag("Duplicate ID " + key, "decisions")
        ids[key] = f
        if not any(t == f for t, _ in indexed):
            flag("Missing topic entry for " + key, "decisions")
        if not re.search(r"^# " + re.escape(key) + r"\b", text, re.MULTILINE):
            flag("ADR heading mismatch: " + key, "decisions")
        fields = ("owner", "scope", "authority", "updated", "summary")
        if not key.startswith("ODR-"):
            fields += ("kind",)
        if meta.get("status") not in STATES or not all(meta.get(k) for k in fields):
            flag("Incomplete decision metadata: " + key, "decisions")
        if meta.get("status") == "open":
            declared.add((f, ""))
        if support:
            support.check_decision(c, meta, key, text, flag)
        for depth, title, _, body in sections(text):
            if depth > 1 and state(title, body) == "open":
                declared.add((f, slug(title)))
    for f, h in declared:
        if (f, h) not in listed or (f, h) not in indexed:
            flag(f"Open question needs the same topic and Open.md link: {f.name}#{h}", "decisions")
    for f, h in listed - declared:
        flag(f"Open list links to an entry without open status: {f.name}#{h}", "decisions")
    if support:
        support.review(kit, c, a, p, pages, paths if a.submit else [], flag, issues)
    if a.submit:
        incoming = []
        for rel, action in paths:
            target = safe(root, rel)
            if kind == "stream" and shared in target.parents:
                flag("Never submit read-only imported files from a consumer stream: " + rel)
            if (
                rel.startswith(feed_prefix)
                and rel.endswith(".md")
                and target.name != "README.md"
                and action in ("add", "candidate", "branch")
            ):
                incoming.append(target)
        if c["rules"]["handovers"] != "off":
            sys.path.insert(0, str(shared / "Modules/Handovers"))
            from feed import parse

            if any(not r.startswith(feed_prefix) for r, _ in paths) and len(incoming) != 1:
                flag("Include one new shared handover with the change.", "handovers")
            for file in incoming:
                try:
                    note = parse(file, True)
                    if file.parent != kit / "Handovers" or not note["body"] or "TODO:" in note["body"]:
                        flag("Complete the handover before publication: " + file.name, "handovers")
                except (ValueError, OSError) as e:
                    flag(str(e), "handovers")
        lines = description.strip().splitlines()
        if (
            len(lines) < 4
            or lines[0] != "**" + c["project"] + "**"
            or not lines[1].strip()
            or lines[2]
            or not all(re.match(r"^\* \S", line) for line in lines[3:])
        ):
            flag(
                "Expected **project**, requester name, blank line and one * bullet per change.",
                "description",
            )
        print(
            "Publication inputs:",
            len(paths),
            "files. Confirm actual scope, authority, refresh, manual reviews and evidence.",
        )
        print(
            "Test evidence needs review. Inspect the initial failure or baseline, rerun and any user "
            "approval for test changes. This check does not verify test order or grant acceptance."
        )
    for level, msg in sorted(issues):
        print("ERROR" if level == "required" else "WARN", msg)
    print("Decision folders:", ", ".join(str(folder.relative_to(root)) for folder in record_dirs))
    outside = {target for target, _ in indexed if target not in entries and ID.match(target.stem)}
    if outside:
        print(f"WARN {len(outside)} linked decision files outside validation. Check DecisionRoots.json.")
    print(f"Checked {len(pages)} pages, {len(entries)} decisions and {len(declared)} open entries.")
    if any(level == "required" for level, _ in issues):
        return 1
    print("Automated checks passed.")
