"""Section-aware local project search."""

import argparse
import json
import re

from notes import ID, read, sections, state, walk


def find(base, query, archive=False):
    q = query.strip().casefold()
    words = set(re.findall(r"[\w+#]+", q)) - {
        "a",
        "how",
        "is",
        "the",
        "to",
        "where",
        "and",
        "in",
        "or",
        "for",
        "of",
    }
    if not words:
        return []
    exact = ID.search(q)
    if exact:
        words.discard(exact[0])
    rows = []
    for p in walk(base, archive):
        if exact and (not ID.match(p.stem) or ID.match(p.stem)[0].lower() != exact[0]):
            continue
        source = read(p, archive)
        if source is None:
            continue
        meta, text = source
        path = p.relative_to(base).as_posix()
        status = meta.get("status", "")
        best = None
        stack = {}
        for depth, title, line, body in sections(text):
            stack = {k: v for k, v in stack.items() if k < depth}
            explicit = state(title, body)
            if explicit:
                stack[depth] = explicit
            local = stack[max(stack)] if stack else ""
            effective = local or (status if depth == 1 else "")
            weight = 0
            a, b = title.casefold(), body.casefold()
            for token in words:
                weight += 20 * (token in a) + min(4, b.count(token))
                if depth == 1:
                    weight += 6 * (token in p.stem.casefold()) + 4 * (
                        token in (meta.get("aliases", "") + " " + meta.get("summary", "")).casefold()
                    )
            weight += 40 * (q in a) + 10 * (q in b)
            if exact and not words:
                weight += 100 if depth == 1 else 0
            if weight and (not best or best["score"] < weight):
                best = {
                    "path": path,
                    "line": line,
                    "heading": title,
                    "section": effective or "check section",
                    "document": status or "unspecified",
                    "score": weight,
                }
        if best:
            if ID.match(p.stem):
                best["score"] += 5
            rows.append(best)
    return sorted(rows, key=lambda x: (-x["score"], x["path"]))


def run(kit, args, *, hint_for=None):
    p = argparse.ArgumentParser(description="Find the most useful heading in each permitted note.")
    p.add_argument("query")
    p.add_argument("--archive", action="store_true")
    p.add_argument("--limit", type=int, default=3, choices=range(1, 21))
    p.add_argument("--json", action="store_true")
    a = p.parse_args(args)
    rows = find(kit / "Documentation", a.query, a.archive)[: a.limit]
    hint = hint_for(kit, a.query) if hint_for else None
    if hint:
        # Preserve a first project hit even for --limit 1.
        rows.insert(min(1, len(rows)), hint)
        rows = rows[:a.limit]
    if a.json:
        print(json.dumps(rows, indent=2))
    else:
        for r in rows:
            print("{path}:{line} | {heading} | {section} (document: {document})".format(**r))
            if r.get("example"):
                print("  " + r["example"])
        if not rows:
            print("No matching heading in scope. Try a topic or alias.")
