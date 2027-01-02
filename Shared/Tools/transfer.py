"""Reviewed, offline knowledge transfer. No submission or transport."""
import argparse
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import re

from deploy import safe, blob
from ownership import identifier, read_owner

MAX_BYTES = 512 * 1024
FIELDS = {"schema", "id", "source", "destination", "title", "body", "component", "revision", "kind"}
KINDS = ("proposal", "defect", "decision", "implementation", "continuation")


def validate(packet):
    if (not isinstance(packet, dict) or set(packet) != FIELDS or packet["schema"] != 1
            or packet["kind"] not in KINDS):
        raise ValueError("Unsupported handover packet.")
    for field in ("id", "source", "destination"):
        identifier(packet[field])
    if packet["source"].casefold() == packet["destination"].casefold():
        raise ValueError("Use the existing task for work within one owner.")
    for field in ("title", "body", "revision", "component"):
        text = packet[field]
        if not isinstance(text, str) or not text.strip() or (field != "body" and not text.isprintable()):
            raise ValueError("Invalid handover field: " + field)
        if re.search(r"(?i)file:|codex://|[a-z]:[\\/]|\\\\|(?:^|\s)/(?:Users|home)/|"
                     r"(?:password|token|api.key|secret)\s*[:=]|\]\(\s*(?:\.\./|/|javascript:|data:)", text):
            raise ValueError("Remove private paths, unsafe links or credentials before transfer.")
    if len(blob(packet)) > MAX_BYTES:
        raise ValueError("Keep the handover concise.")


def save(path, data, apply):
    if path.is_symlink() or path.exists():
        raise ValueError(f"Already exists. Preserve the prior record: {path}")
    if apply:
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("xb") as f:
            f.write(data)


def run(kit, args):
    p = argparse.ArgumentParser(prog="kit.py handover", description=__doc__, allow_abbrev=False)
    actions = p.add_subparsers(dest="action", required=True)
    for verb in ("prepare", "receive", "resolve", "list"):
        q = actions.add_parser(verb, allow_abbrev=False)
        if verb != "list":
            q.add_argument("--apply", action="store_true")
        if verb == "prepare":
            for key in ("to", "id", "title"):
                q.add_argument("--"+key, required=True)
            q.add_argument("--component", default="project")
            q.add_argument("--revision", default="unverified")
            q.add_argument("--kind", choices=KINDS, default="proposal")
            body = q.add_mutually_exclusive_group(required=True)
            body.add_argument("--body")
            body.add_argument("--body-file", type=Path)
            q.add_argument("--output", required=True, type=Path)
        if verb == "receive":
            q.add_argument("path", type=Path)
            q.add_argument("--expect", help="SHA-256 of the reviewed packet")
        if verb == "resolve":
            q.add_argument("id")
            q.add_argument("--status", required=True, choices=("accepted","adapted","declined","superseded","deferred"))
            q.add_argument("--reason", required=True)
    a = p.parse_args(args)
    owner = read_owner(kit)["id"]
    folder = safe(kit, "Documentation/Transfers")
    if a.action == "prepare":
        body = a.body if a.body is not None else a.body_file.read_text(encoding="utf-8-sig")
        packet = dict(schema=1, source=owner, destination=a.to, title=a.title, id=a.id, body=body,
                      component=a.component, kind=a.kind, revision=a.revision)
        validate(packet)
        data = blob(packet)
        save(a.output, data, a.apply)
        print(json.dumps(dict(packet, sha256=hashlib.sha256(data).hexdigest(), saved=a.apply), indent=2))
        return
    if a.action == "list":
        for path in sorted(folder.glob("*/Proposal.md")):
            entry = safe(folder, path.relative_to(folder).as_posix())
            status = safe(entry.parent, "Disposition.md")
            print(entry.parent.name, status.read_text(encoding="utf8") if status.is_file() else "pending review")
        return
    if a.action == "receive":
        if a.path.stat().st_size > MAX_BYTES:
            raise ValueError("Oversized handover.")
        data = a.path.read_bytes()
        key = hashlib.sha256(data).hexdigest()
        packet = json.loads(data)
        validate(packet)
        if packet["destination"] != owner:
            raise ValueError("Wrong receiving project.")
        if a.apply and a.expect != key:
            raise ValueError("Use --expect with the reviewed packet SHA-256.")
        target = safe(folder, packet["id"]+"/Proposal.md")
        text = ("---\nstatus: proposed\nauthority: supporting\n---\n\n"
                f"# {packet['title']}\n\n{packet['source']} to {owner} · {packet['component']} · "
                f"{packet['kind']} · {packet['revision']}\n\nPacket SHA-256 \x60{key}\x60\n\n"
                f"{packet['body'].strip()}\n")
        save(target, text.encode(), a.apply)
        print(text, "\n", target, "received" if a.apply else "preview")
        return
    record = safe(folder, identifier(a.id)+"/Proposal.md")
    if not record.is_file() or not a.reason.strip():
        raise ValueError("Select a received proposal and give the maintainer's reason.")
    text = (f"# {a.status}\n\n{datetime.now(timezone.utc).date()} · {owner} · "
            f"[Proposal](Proposal.md)\n\n{a.reason.strip()}\n")
    save(safe(record.parent,"Disposition.md"), text.encode(), a.apply)
    print(text)
