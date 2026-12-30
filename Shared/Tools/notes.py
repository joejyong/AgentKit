"""Small, deliberately limited reader for the kit's own Markdown convention."""

import os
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


def walk(base, archive=False):
    if not base.is_dir() or linked(base):
        return
    for root, dirs, names in os.walk(base):
        folder = type(base)(root)
        dirs[:] = [
            x
            for x in dirs
            if not x.startswith(".")
            and x.lower() not in SKIP
            and (archive or x.lower() not in ARCHIVE)
            and not linked(folder / x)
        ]
        for name in sorted(names):
            if name.lower().endswith(".md") and not name.startswith(".") and not linked(folder / name):
                yield folder / name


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
