"""Section-aware local project search."""

import argparse
import json
import re
from pathlib import Path

from notes import ID, decision_roots
from policy import root_for
from search_index import lookup


def find(base, query, archive=False, roots=(), component=None):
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

    def score(records):
        best = {}
        for path, depth, title, line, effective, folded, body, status, keywords, decision in records:
            weight = 0
            for token in words:
                weight += 20 * (token in folded) + min(4, body.count(token))
                if depth == 1:
                    weight += 6 * (token in Path(path).stem.casefold()) + 4 * (token in keywords)
            weight += 40 * (q in folded) + 10 * (q in body)
            if exact and not words and depth == 1:
                weight += 100
            if not weight:
                continue
            if decision:
                weight += 5
            if path not in best or best[path]["score"] < weight:
                best[path] = {
                    "path": path,
                    "line": line,
                    "heading": title,
                    "section": effective or "check section",
                    "document": status or "unspecified",
                    "score": weight,
                }
        return sorted(best.values(), key=lambda x: (-x["score"], x["path"]))

    if component is not None:
        from contexts import lookup as direct
        return direct(component, exact[0] if exact else None, words, score)
    return lookup(base, roots, archive, exact[0] if exact else None, words, score)


def run(kit, args, *, hint_for=None):
    p = argparse.ArgumentParser(description="Find the most useful heading in each permitted note.")
    p.add_argument("query")
    p.add_argument("--component", help="Search only the named registered component")
    p.add_argument("--archive", action="store_true")
    p.add_argument("--limit", type=int, default=3, choices=range(1, 21))
    p.add_argument("--json", action="store_true")
    a = p.parse_args(args)
    root = root_for(kit)
    scope = None
    base = kit / "Documentation"
    if a.component:
        from contexts import scopes
        scope = scopes(kit).get(a.component.casefold())
        if scope is None or a.archive:
            raise ValueError("Choose a registered component without --archive.")
        base = scope.base
        hint_for = None
    elif not a.archive and (kit/"Ownership.json").is_file() and (kit/"Context.sqlite").is_file():
        from contexts import scopes
        scope = scopes(kit)["project"]
    roots = [] if scope else decision_roots(kit, root)
    matches = find(base, a.query, a.archive, roots, component=scope)
    if ID.fullmatch(a.query.strip()) and len(matches) > 1:
        raise ValueError("Duplicate decision ID: " + ", ".join(row["path"] for row in matches))
    rows = matches[:a.limit]
    hint = hint_for(kit, a.query) if hint_for else None
    if hint:
        # Preserve a first project hit even for --limit 1.
        rows.insert(min(1, len(rows)), hint)
        rows = rows[:a.limit]
    if a.json:
        print(json.dumps(rows, indent=2))
    else:
        print("Searched:", ", ".join(str(folder.relative_to(root)) for folder in [base, *roots]))
        for r in rows:
            print("{path}:{line} | {heading} | {section} (document: {document})".format(**r))
            if r.get("example"):
                print("  " + r["example"])
        if not rows:
            print("No matching heading in scope. Follow Documentation/ADRs/README.md and its topic links.")
