"""Small, deliberately limited reader for the kit's own Markdown convention."""

import json
import os
from pathlib import Path
import re

SKIP = {
    "templates",
    "raw",
    "private",
    "exclude",
    "excluded",
    "inbox",
    "handovers",
    "sources",
    "vendor",
    "node_modules",
}
ARCHIVE = {"archive", "archives", "history"}
STATES = ("open", "proposed", "accepted", "superseded", "closed")
ID = re.compile(r"\b(?:ADR|ODR)-(?:[A-Z]{2,8}-)?\d{4}\b", re.IGNORECASE)


def linked(p):
    return p.is_symlink() or bool(getattr(p.lstat(), "st_file_attributes", 0) & 0x400)


def decision_roots(kit, root):
    """Only explicitly registered project directories can extend the default scope."""
    config = kit / "DecisionRoots.json"
    if config.is_symlink() or (config.exists() and linked(config)):
        raise ValueError("Linked DecisionRoots.json is not allowed.")
    if not config.exists():
        return []
    names = json.loads(config.read_text(encoding="utf-8-sig"))
    if not isinstance(names, list):
        raise ValueError("DecisionRoots.json must be a list of project-relative folders.")
    roots = []
    for name in names:
        if not isinstance(name, str) or not Path(name).parts or Path(name).anchor:
            raise ValueError("Expected a project-relative decision directory.")
        folder = root
        for part in Path(name).parts:
            folder /= part
            if (part.startswith(".") or part.lower() in SKIP | ARCHIVE
                    or not folder.is_dir() or linked(folder)):
                raise ValueError(f"Missing, linked or excluded decision directory: {name}")
        if folder.is_relative_to(kit / "Shared") or kit.is_relative_to(folder):
            raise ValueError(f"Invalid decision directory: {name}")
        for other in [kit / "Documentation", kit / "Extensions", *roots]:
            if folder.is_relative_to(other) or other.is_relative_to(folder):
                raise ValueError(f"Overlapping decision directory: {name}")
        roots.append(folder)
    return roots


def inventory(base, archive=False, decision=None):
    if not base.is_dir() or linked(base):
        return
    pending = [base]
    while pending:
        with os.scandir(pending.pop()) as entries:
            for entry in entries:
                name = entry.name.lower()
                if name.startswith(".") or entry.is_symlink():
                    continue
                if entry.is_dir(follow_symlinks=False):
                    if name not in SKIP and (archive or name not in ARCHIVE) and not linked(Path(entry.path)):
                        pending.append(Path(entry.path))
                elif name.endswith(".md") and entry.is_file(follow_symlinks=False):
                    if decision and not name.startswith(decision):
                        continue
                    info = entry.stat(follow_symlinks=False)
                    if not getattr(info, "st_file_attributes", 0) & 0x400:
                        yield entry.path, info


def walk(base, archive=False):
    for path, _ in inventory(base, archive):
        yield Path(path)


def read(p, archive=False):
    if linked(p):
        return None
    meta = {}
    with p.open(encoding="utf-8-sig") as f:
        first = f.readline()
        if first.strip() != "---":
            return meta, first + f.read()
        for i, line in enumerate(f):
            if i > 150:
                return None
            if line.strip() in ("---", "..."):
                return meta, "\n" * (i + 2) + f.read()
            key, sep, value = line.partition(":")
            key = key.strip().strip("'\"").lower()
            if not sep:
                continue
            value = re.split(r"\s+#", value, maxsplit=1)[0].strip().strip("'\"")
            if key in ("sensitivity", "retrieval"):
                level = value.casefold()
                if key in meta or (key == "retrieval" and level not in ("core", "normal", "archive")):
                    return None
                if key == "sensitivity" and level not in ("public", "normal", "internal"):
                    return None
                if not archive and level == "archive":
                    return None
            meta[key] = value
    return None


def slug(title):
    return re.sub(r"[^\w\s-]", "", title.lower().strip()).replace(" ", "-")


def sections(text):
    fenced = False
    rows = []
    for i, line in enumerate(text.splitlines(), 1):
        if line.lstrip().startswith(("```", "~~~")):
            fenced = not fenced
        if fenced:
            continue
        h = re.match(r"^(#{1,6})\s+(.+)", line)
        if h:
            rows.append((len(h[1]), h[2], i, []))
        elif rows:
            rows[-1][3].append(line)
    for depth, title, line, body in rows:
        yield depth, title, line, "\n".join(body).strip()


def state(title, body):
    first = (body.splitlines() or [""])[0].lstrip("- *")
    # An instruction such as "Open the map" does not declare a question.
    if re.match(r"^open\s+(?:a|the|this|that|your)\b", first, re.IGNORECASE):
        first = ""
    for part in (first, re.sub(r"^(?:ADR|ODR)-(?:[A-Z]+-)?\d+[.:]?\s*", "", title, flags=re.IGNORECASE)):
        found = re.match(r"^(?:status:\s*)?(" + "|".join(STATES) + r")\b", part, re.IGNORECASE)
        if found:
            return found[1].lower()
    return ""
