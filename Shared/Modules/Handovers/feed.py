"""Shared Markdown feed. Provider access never modifies a workspace."""

import argparse
import datetime as dt
import hashlib
import json
import os
import re
import secrets
import sys
import tempfile
from collections import Counter
from pathlib import Path

from notes import linked
from policy import plain, root_for
from providers import depot, p4, query

NAME = re.compile(r"\d{8}-[0-9a-f]{12}")
HEADER = ("author", "date", "topics", "summary", "covers")


def parse(path, body=False):
    if not NAME.fullmatch(path.stem) or linked(path):
        raise ValueError("Invalid note name or linked note: " + path.name)
    with path.open(encoding="utf-8-sig") as f:
        headline = f.readline().strip()
        if not headline.startswith("# "):
            raise ValueError("Missing title in " + path.name)
        row = {"id": path.stem, "title": plain(headline[2:], "title")}
        for key in HEADER:
            label, sep, value = f.readline().strip().partition(": ")
            if label.lower() != key or not sep:
                raise ValueError(f"{path.name}: expected {key}")
            row[key] = plain(value, key)
        if body:
            row["body"] = f.read().strip()
    dt.date.fromisoformat(row["date"])
    if row["covers"] != "self" and not re.fullmatch(r"(?:CL-[1-9]\d*|[a-f0-9]{7,64})", row["covers"]):
        raise ValueError("Use self, CL-N or an exact Git revision for covers.")
    if not any(t.strip() for t in row["topics"].split(",")):
        raise ValueError("A note needs at least one topic.")
    return row


def state_path(kit):
    base = Path(os.getenv("LOCALAPPDATA") or os.getenv("XDG_STATE_HOME") or Path.home() / ".local/state")
    key = hashlib.sha256(os.path.normcase(str(kit.resolve())).encode()).hexdigest()[:24]
    path = base.resolve() / "Agent Kit" / "Inbox" / (key + ".json")
    if path.resolve().is_relative_to(root_for(kit).resolve()):
        raise ValueError("Inbox state must be outside the project.")
    return path


def mark(path, ids, choice):
    path.parent.mkdir(parents=True, exist_ok=True)
    lock = path.with_suffix(".lock")
    with lock.open("x") as stream:
        try:
            current = load_state(path)
            for ident in ids:
                if choice == "unread":
                    current.pop(ident, None)
                else:
                    current[ident] = choice
            with tempfile.NamedTemporaryFile(
                dir=path.parent, delete=False, mode="w", encoding="utf-8"
            ) as tmp:
                json.dump(current, tmp, indent=2, sort_keys=True)
                tmp.write("\n")
            try:
                os.replace(tmp.name, path)
            finally:
                Path(tmp.name).unlink(missing_ok=True)
        finally:
            stream.close()
            lock.unlink(missing_ok=True)


def load_state(path):
    data = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}
    if not isinstance(data, dict) or any(
        not NAME.fullmatch(k) or v not in ("read", "skipped") for k, v in data.items()
    ):
        raise ValueError("Invalid inbox state. Preserve and review " + str(path))
    return data


def revisions(kit, c, paths):
    root = root_for(kit)
    mode = c["sourceControl"]
    if mode == "none":
        return {p.stem: "local" for p in paths}
    revs = {}
    if mode == "perforce":
        folder = depot(root, c) + "/" + (kit / "Handovers").relative_to(root).as_posix() + "/"
        spec = folder + "*.md"
        stats = p4(root, "fstat", "-T", "depotFile,haveRev,headRev,headAction,action", spec)
        originals = {r["depotFile"]: "CL-" + r["change"] for r in p4(root, "files", spec + "#1")}
        valid = {p.name for p in paths}
        drafts = set()
        for s in stats:
            loc = s["depotFile"]
            filename = loc.split("/")[-1]
            # A newly opened file has no submitted handover to announce.
            if s.get("action") in ("add", "branch", "move/add") and not s.get("haveRev"):
                drafts.add(filename)
                continue
            if (
                filename == "README.md"
                or s.get("headAction", "").endswith("delete")
                or not loc.startswith(folder)
            ):
                continue
            if (
                s.get("action")
                or s.get("haveRev") != s.get("headRev")
                or filename not in valid
                or loc not in originals
            ):
                print("Skipped pending or unsynced note " + filename, file=sys.stderr)
                continue
            revs[Path(filename).stem] = originals[loc]
        if valid - drafts and not revs:
            print(
                "No verified submitted notes for this mapping. Check pending files and sync.",
                file=sys.stderr,
            )
    else:
        if not paths:
            return {}
        folder = (kit / "Handovers").relative_to(root).as_posix()
        if not query(root, ["git", "rev-parse", "--show-toplevel"]).strip():
            raise ValueError("No Git workspace.")
        if (
            not query(root, ["git", "branch", "--list"]).strip()
            and not query(root, ["git", "rev-parse", "--revs-only", "HEAD"]).strip()
        ):
            return {}
        history = query(
            root,
            [
                "git",
                "log",
                "--no-renames",
                "--diff-filter=A",
                "--format=commit:%H",
                "--name-only",
                "--",
                folder,
            ],
        )
        commit = ""
        for line in history.splitlines():
            if line.startswith("commit:"):
                commit = line[7:]
            elif line.endswith(".md"):
                revs[Path(line).stem] = commit
        dirty = query(root, ["git", "diff", "HEAD", "--name-only", "--", folder])
        for line in dirty.splitlines():
            revs.pop(Path(line).stem, None)
    return revs


def create(kit, a):
    date = dt.date.fromisoformat(a.date)
    name = date.strftime("%Y%m%d") + "-" + secrets.token_hex(6)
    p = kit / "Handovers" / (name + ".md")
    lines = ["# " + plain(a.title, "title")] + [
        k.title() + ": " + plain(getattr(a, k), k) for k in HEADER
    ]
    if not re.fullmatch(r"(self|CL-[1-9]\d*|[a-f0-9]{7,64})", a.covers) or not a.topics.strip(" ,"):
        raise ValueError("Use valid topics and self, CL-N or a commit ID.")
    with p.open("x", encoding="utf-8", newline="\n") as f:
        f.write(
            "\n".join(lines)
            + "\n\n"
            + (a.body.strip() or "TODO: add one useful example, the limit and a link to evidence.")
            + "\n"
        )
    print(p)


def run(kit, c, args):
    p = argparse.ArgumentParser(description="Shared handovers and local inbox")
    sub = p.add_subparsers(dest="cmd", required=True)
    new = sub.add_parser("new", help="Write a new shared note. Does not submit.")
    new.add_argument("title")
    for k in ("author", "topics", "summary"):
        new.add_argument("--" + k, required=True)
    new.add_argument("--date", default=dt.date.today().isoformat())
    new.add_argument("--covers", default="self")
    new.add_argument("--body", default="")
    ls = sub.add_parser("list")
    ls.add_argument("--all", action="store_true")
    ls.add_argument("--details", action="store_true")
    ls.add_argument("--summary", action="store_true")
    ls.add_argument("--topic")
    ls.add_argument("--days", type=int)
    show = sub.add_parser("show")
    show.add_argument("id")
    done = sub.add_parser("mark")
    done.add_argument("choice", choices=["read", "skipped", "unread"])
    done.add_argument("ids", nargs="+")
    sub.add_parser("state")
    gaps = sub.add_parser("gaps")
    gaps.add_argument("--days", type=int, default=90)
    a = p.parse_args(args)
    if getattr(a, "days", None) is not None and a.days < 1:
        raise ValueError("Use a positive number of days.")
    inbox = c["rules"]["inbox"] != "off"
    if not inbox and a.cmd in ("mark", "state"):
        raise ValueError("Personal inbox is off. Shared handovers remain available.")
    if a.cmd == "state":
        print(state_path(kit))
        return
    folder = kit / "Handovers"
    if not folder.is_dir() or linked(folder):
        raise ValueError("Missing or linked Handovers directory.")
    if a.cmd == "new":
        return create(kit, a)
    paths = [f for f in folder.glob("*.md") if f.name != "README.md"]
    revisions_by_id = revisions(kit, c, paths)
    notes = {}
    for path in paths:
        if path.stem in revisions_by_id:
            try:
                rec = parse(path)
            except (OSError, ValueError) as error:
                if a.cmd != "list":
                    raise
                print(
                    "Skipped malformed handover: " + path.name + " (" + str(error) + ")", file=sys.stderr
                )
                continue
            rec["revision"] = revisions_by_id[path.stem]
            notes[path.stem] = rec
    if a.cmd == "gaps":
        if c["sourceControl"] != "perforce" or not c["depot"]:
            raise ValueError("Gap preview needs the configured project depot.")
        start = (dt.date.today() - dt.timedelta(days=a.days - 1)).strftime("%Y/%m/%d")
        history = p4(root_for(kit), "changes", "-s", "submitted", c["depot"] + "/...@" + start + ",@now")
        covered = {row[k] for row in notes.values() for k in ("revision", "covers")}
        print("Candidates only. Check sync status, maintenance and scope before backfill.")
        for item in history:
            if "CL-" + item["change"] not in covered:
                print("CL-" + item["change"], item["desc"].splitlines()[0])
        return
    if a.cmd == "show":
        if a.id not in notes:
            raise ValueError("No published local note for this ID.")
        print(notes[a.id]["revision"], (folder / (a.id + ".md")).read_text(encoding="utf-8-sig"))
        return
    if a.cmd == "mark":
        if any(key not in notes for key in a.ids):
            raise ValueError("Unknown or unavailable selection. Nothing marked.")
        mark(state_path(kit), a.ids, a.choice)
        print(a.choice, *a.ids)
        return
    statuses = load_state(state_path(kit)) if inbox else {}
    dates = dt.date.today() - dt.timedelta(days=a.days - 1) if a.days else None
    counts = Counter()
    total = 0
    for item in sorted(notes.values(), key=lambda v: (v["date"], v["id"])):
        key = item["id"]
        status = statuses.get(key, "unread") if inbox else "shared"
        topics = [x.strip() for x in item["topics"].split(",") if x.strip()]
        if (not a.all and key in statuses) or (dates and dt.date.fromisoformat(item["date"]) < dates):
            continue
        if a.topic and a.topic.casefold() not in [x.casefold() for x in topics]:
            continue
        counts.update(set(topics))
        total += 1
        if not a.summary:
            original = "" if item["covers"] == "self" else " about " + item["covers"]
            print(
                key,
                item["revision"] + original,
                item["date"],
                status,
                item["author"],
                "|",
                item["title"],
                "|",
                item["topics"],
            )
            if a.details:
                print("  " + item["summary"])
    if a.summary:
        print(f"{total} handovers")
        for topic, count in sorted(counts.items()):
            print(topic, count)
