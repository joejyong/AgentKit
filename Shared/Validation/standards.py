"""Read scoped architectural guidance and suggest team reviews. Never modify rules or send messages."""
import argparse
from collections import defaultdict
from datetime import date
import json
import re

from architecture import DEPARTURES, SCENE_RULE, developer_decision
from notes import ID, read, sections, state, walk

LEVELS = ("company", "project", "workstream")
BASE = dict(id="ADR-ASL-0023", rule=SCENE_RULE, revision="1", level="company",
            summary="A domain manager observes GameMode and coordinates related actors.",
            path="Shared/Modules/Unreal/Architecture.md", overridable=True)


def norm(text):
    return " ".join(text.casefold().split())


def records(kit, pages=None):
    directory = kit / "Documentation/ADRs"
    candidates = pages if pages is not None else walk(kit / "Documentation")
    seen = set()
    for path in sorted(candidates):
        if directory not in path.parents or not path.name.startswith("ADR-") or path.stat().st_nlink != 1:
            continue
        note = pages[path] if pages is not None else read(path)
        match = ID.match(path.stem)
        if not note or not match:
            continue
        key = match[0]
        if key in seen:
            raise ValueError(f"Duplicate decision ID {key}. Resolve before comparing rules.")
        seen.add(key)
        meta, body = note
        if (meta.get("kind") not in DEPARTURES | {"architecture standard"}
                or meta.get("status") != "accepted" or meta.get("authority") != "canonical"):
            continue
        yield key, meta, body, path.relative_to(kit).as_posix()


def current(key, meta, body):
    if meta.get("expires") and date.fromisoformat(meta["expires"]) < date.today():
        return False
    if (meta.get("type") != "decision" or not re.search(r"^# " + re.escape(key) + r"\b", body, re.M)
            or re.search(r"^(?:<<<<<<<|>>>>>>>|\|\|\|\|\|\|\|)", body, re.M)
            or not all(meta.get(k) for k in ("owner", "scope", "rule", "rule-revision", "summary", "updated"))
            or not re.fullmatch(r"[1-9]\d*", meta["rule-revision"])):
        raise ValueError(f"{key}: incomplete scoped decision. Check the ID, owner, scope and revision.")
    for k in ("owner", "approval-source", "rule", "scope", "feature", "workstream", "choice-key", "reason-key"):
        if k in meta and re.fullmatch(r"(?i)(?:<.*>|\[.*\]|todo\b.*|tbd|pending|unknown|)", meta[k]):
            raise ValueError(f"{key}: complete or remove the placeholder for {k}.")
    if any(state(title, text) not in ("", "accepted") for _, title, _, text in sections(body)):
        raise ValueError(f"{key}: keep unresolved sections separate from an active scoped rule.")
    return True


def resolve(rows, project, workstream):
    """An explicitly linked child can change only the same rule, never a sibling."""
    layers = {level: {} for level in LEVELS}
    for key, meta, body, path in rows:
        if meta["kind"] != "architecture standard":
            continue
        level = meta.get("scope-level")
        if level not in LEVELS:
            raise ValueError(f"{key}: choose company, project or workstream scope.")
        if level != "company" and not meta.get("project"):
            raise ValueError(f"{key}: identify the project.")
        if level != "company" and meta["project"] != project:
            continue
        if level == "workstream":
            if not meta.get("workstream"):
                raise ValueError(f"{key}: identify the workstream.")
            if meta["workstream"] != workstream:
                continue
        if not current(key, meta, body):
            continue
        if ((level == "company" and meta.get("project")) or (level != "workstream" and meta.get("workstream"))
                or meta.get("overridable") not in ("yes", "no") or not meta.get("approval-source")):
            raise ValueError(f"{key}: verify scope, overridable and approval-source.")
        rule = meta["rule"]
        if rule in layers[level]:
            raise ValueError(f"{key}: conflicting {level} standards for {rule}. Ask the decision owner.")
        layers[level][rule] = (key, meta, body, path)

    chains = {SCENE_RULE: [BASE]}
    for level in LEVELS:
        for rule, (key, meta, body, path) in sorted(layers[level].items()):
            chain = chains.setdefault(rule, [])
            if level == "company" and rule == SCENE_RULE:
                if key != BASE["id"] or meta["rule-revision"] != BASE["revision"]:
                    raise ValueError(f"{key}: company standard conflicts with the installed scene-owner revision.")
                chain.clear()
            if chain:
                parent = chain[-1]
                if not parent["overridable"] or (meta.get("parent"), meta.get("parent-revision")) != (
                        parent["id"], parent["revision"]):
                    raise ValueError(f"{key}: fixed, missing or stale parent. Verify {parent['id']} revision {parent['revision']}.")
                developer_decision(key, body)
            elif meta.get("parent") or meta.get("parent-revision"):
                raise ValueError(f"{key}: no applicable parent for {rule}.")
            chain.append(dict(id=key, rule=rule, level=level, revision=meta["rule-revision"],
                              summary=meta["summary"], path=path, overridable=meta["overridable"] == "yes"))
    return [dict(rule=rule, chain=chain, effective=chain[-1]) for rule, chain in sorted(chains.items())]


def repeats(rows, project, workstream=None, selected=None):
    groups = defaultdict(list)
    for key, meta, body, path in rows:
        if meta["kind"] not in DEPARTURES or meta.get("project") != project:
            continue
        stream = meta.get("workstream", "")
        feature = meta.get("feature", "")
        if (workstream and stream != workstream) or not (stream or feature):
            continue
        try:
            if not current(key, meta, body) or not meta.get("evidence"):
                continue
            answer = developer_decision(key, body)
        except ValueError:
            # An invalid record is not evidence of a repeat. Normal validation reports it.
            continue
        choice = meta.get("choice-key") or norm(answer["Choice"])
        reason = meta.get("reason-key") or norm(answer["reason"])
        group = (stream, feature, meta["rule"], meta["rule-revision"], choice, reason)
        groups[group].append(dict(id=key, path=path, scope=meta["scope"], developer=answer["Developer"],
                                  source=answer["Source"], choice=answer["Choice"], reason=answer["reason"],
                                  evidence=meta["evidence"]))
    findings = []
    for (stream, feature, rule, revision, _, _), uses in sorted(groups.items()):
        # Multiple files for one decision and re-recording the same target count only once.
        independent, sources, scopes = [], set(), set()
        for item in uses:
            source, scope = norm(item["source"]), norm(item["scope"].replace("\\", "/"))
            if source in sources or scope in scopes:
                continue
            independent.append(item)
            sources.add(source)
            scopes.add(scope)
        if len(independent) < 2 or (selected is not None and not any(i["scope"] in selected for i in uses)):
            continue
        findings.append(dict(workstream=stream, feature=feature, rule=rule, revision=revision,
                             uses=independent, count=len(independent)))
    return findings


def show(reviews):
    for review in reviews:
        cases = review["uses"]
        area = " / ".join(filter(None, (review["workstream"], review["feature"])))
        print(f"TEAM REVIEW | {area} | {review['rule']} v{review['revision']} | {len(cases)} independent decisions")
        print("  Repeated choice:", cases[0]["choice"])
        for item in cases:
            print(f"  {item['id']} | {item['developer']} | {item['scope']} | {item['path']}")
            print(f"    {item['reason']} | Evidence: {item['evidence']}")
        print("  Compare the reasons and results with your lead or team. Keep local, share a function, "
              "or propose a wider standard or a shared framework change? No scope or approval changed.")


def review_notices(kit, c, *, pages=None, selected=None, workstream=None):
    if c["rules"]["decisions"] == "off":
        return
    rows = list(records(kit, pages))
    resolve(rows, c["project"], workstream)
    show(repeats(rows, c["project"], workstream, selected))


def run(kit, c, args):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--workstream", help="Exact project workstream to resolve")
    parser.add_argument("--json", action="store_true")
    options = parser.parse_args(args)
    if c["rules"]["architecture"] == "off" or c["rules"]["decisions"] == "off":
        raise ValueError("Enable architecture and decisions to resolve standards.")
    rows = list(records(kit))
    project = c["project"]
    standards = resolve(rows, project, options.workstream)
    reviews = repeats(rows, project, options.workstream)
    if options.json:
        print(json.dumps(dict(project=project, workstream=options.workstream, standards=standards, reviews=reviews),
                         indent=2))
        return
    print(f"Design guidance for {project} | {options.workstream or 'project defaults'}")
    for entry in standards:
        print(entry["rule"], " / ".join(f"{s['level']} {s['id']} v{s['revision']}" for s in entry["chain"]))
        print(" ", entry["effective"]["summary"], "|", entry["effective"]["path"])
    show(reviews)
