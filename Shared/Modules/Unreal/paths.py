"""Offline structural check for an Unreal experience path plan."""

import argparse
import json
import re
import stat
import sys
from pathlib import Path, PureWindowsPath


class PlanError(ValueError):
    """The JSON document does not describe a supported plan."""


def _fields(value, where, names, optional=()):
    if not isinstance(value, dict):
        raise PlanError(f"{where} must be an object")
    for name in names:
        if name not in value:
            raise PlanError(f"{where}.{name} is missing")
    if extra := sorted(value.keys() - set(names) - set(optional)):
        raise PlanError(f"{where} has an unknown field {json.dumps(extra[0])}")


def _text(value, where):
    if not isinstance(value, str) or not value.strip():
        raise PlanError(f"{where} needs nonblank text")


def _items(value, where):
    if not isinstance(value, list) or not value:
        raise PlanError(f"{where} needs a nonempty list")
    return enumerate(value)


def _unique(value, where, seen):
    if not isinstance(value, str) or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]*", value):
        raise PlanError(f"{where}.id needs a stable identifier (see Paths.md)")
    if value.lower() in seen:
        raise PlanError(f"{where}.id repeats a previous identifier")
    seen.add(value.lower())


def _reference(value, where, ids):
    if not isinstance(value, str) or value.lower() not in ids:
        raise PlanError(f"{where} references an unknown ID")
    return value.lower()


def _reachable(start, graph):
    seen, pending = {start}, [start]
    while pending:
        for target in graph[pending.pop()]:
            if target not in seen:
                seen.add(target)
                pending.append(target)
    return seen


def _navigation(nav):
    _fields(nav, "navigation", ("start", "states", "edges"))
    ids, states = set(), {}
    for i, state in _items(nav["states"], "navigation.states"):
        where = f"navigation.states[{i}]"
        _fields(state, where, ("id", "status"), ("parent", "returnTo"))
        _unique(state["id"], where, ids)
        if state["status"] not in ("required", "optional", "deferred"):
            raise PlanError(f"{where}.status must be required, optional or deferred")
        states[state["id"].lower()] = state
    start = _reference(nav["start"], "navigation.start", states)
    if states[start]["status"] == "deferred":
        raise PlanError("navigation.start exposes a deferred state")

    # Authored parents describe containment only. They never create a route.
    parents, returns = {}, {}
    for key, state in states.items():
        if "parent" in state:
            parents[key] = _reference(state["parent"], f"{key}.parent", states)
        if "returnTo" in state:
            target = _reference(state["returnTo"], f"{key}.returnTo", states)
            if key == target:
                raise PlanError(f"{key}.returnTo needs a different state")
            returns.setdefault(target, []).append(key)
    checked = set()
    for key in parents:
        chain = set()
        while key in parents and key not in checked:
            if key in chain:
                raise PlanError(f"parent cycle at {key}")
            chain.add(key)
            key = parents[key]
        checked.update(chain)

    if not isinstance(nav["edges"], list):
        raise PlanError("navigation.edges needs a list")
    graph = {key: [] for key in states}
    reverse = {key: [] for key in states}
    edge_ids, enabled = set(), set()
    for i, edge in enumerate(nav["edges"]):
        where = f"navigation.edges[{i}]"
        _fields(edge, where, ("id", "source", "action", "destination", "enabled"), ("deferred",))
        _unique(edge["id"], where, edge_ids)
        _text(edge["action"], f"{where}.action")
        source = _reference(edge["source"], f"{where}.source", states)
        dest = _reference(edge["destination"], f"{where}.destination", states)
        if type(edge["enabled"]) is not bool or type(edge.get("deferred", False)) is not bool:
            raise PlanError(f"{where}.enabled and deferred must be booleans")
        if edge["enabled"]:
            if edge.get("deferred") or any(states[k]["status"] == "deferred" for k in (source, dest)):
                raise PlanError(f"{where} exposes a deferred route or state")
            enabled.add(edge["id"].lower())
            graph[source].append(dest)
            reverse[dest].append(source)

    reached = _reachable(start, graph)
    for key, state in states.items():
        if state["status"] == "required" and key not in reached:
            raise PlanError(f"required state {key} is unreachable from {start}")
    # One reverse walk checks all states sharing the same return destination.
    for target, sources in returns.items():
        can_return = _reachable(target, reverse)
        for source in sources:
            if source not in can_return:
                raise PlanError(f"{source}.returnTo has no enabled route to {target}")
    return enabled


def _action(value, where, edges, ids=None):
    required = ("input", "visible") if ids is None else ("id", "input", "visible")
    _fields(value, where, required, ("edge",))
    if ids is not None:
        _unique(value["id"], where, ids)
    if "edge" in value:
        _reference(value["edge"], f"{where}.edge (enabled routes only)", edges)
    for key in ("input", "visible"):
        _text(value[key], f"{where}.{key}")


def validate(plan):
    _fields(plan, "plan", ("schema", "brief", "paths"), ("navigation",))
    if type(plan["schema"]) is not int or plan["schema"] != 1:
        raise PlanError("plan.schema must be the integer 1")
    _text(plan["brief"], "plan.brief")
    edges = _navigation(plan["navigation"]) if "navigation" in plan else set()
    totals = {"golden": 0, "focused": 0, "checkpoints": 0}
    path_ids = set()
    for i, path in _items(plan["paths"], "plan.paths"):
        where = f"paths[{i}]"
        _fields(path, where, ("id", "kind", "start", "checkpoints", "end", "reset"))
        _unique(path["id"], where, path_ids)
        kind = path["kind"]
        if kind not in ("golden", "focused"):
            raise PlanError(f"{where}.kind must be golden or focused")
        totals[kind] += 1
        if totals["golden"] > 1:
            raise PlanError(f"{where}.kind duplicates the golden path")
        _text(path["start"], f"{where}.start")
        step_ids = set()
        for j, step in _items(path["checkpoints"], f"{where}.checkpoints"):
            _action(step, f"{where}.checkpoints[{j}]", edges, step_ids)
            totals["checkpoints"] += 1
        _text(path["end"], f"{where}.end")
        _action(path["reset"], f"{where}.reset", edges)
    return totals


def _object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f"duplicate JSON field {json.dumps(key)}")
        result[key] = value
    return result


def _invalid_number(value):
    raise ValueError(f"invalid JSON number {value}")


def _read(root, name):
    # Check each component before descending, including junctions on Windows.
    rel = PureWindowsPath(name)
    if rel.anchor or ":" in name or not rel.parts or ".." in rel.parts:
        raise ValueError("use a project-relative plan file")
    path = root
    for part in rel.parts:
        if part.endswith((" ", ".")) or re.fullmatch(
            r"CON|PRN|AUX|NUL|COM[0-9¹²³]|LPT[0-9¹²³]", part.split(".")[0].strip(), re.I
        ):
            raise ValueError("use a portable plan name")
        path /= part
        info = path.lstat()
        if stat.S_ISLNK(info.st_mode) or getattr(info, "st_file_attributes", 0) & 0x400:
            raise ValueError("plan paths cannot cross links or junctions")
    if not stat.S_ISREG(info.st_mode):
        raise ValueError("expected a regular plan file")
    return json.loads(
        path.read_text(encoding="utf-8-sig"), object_pairs_hook=_object, parse_constant=_invalid_number
    )


def run(root: Path, args: list[str]) -> int:
    parser = argparse.ArgumentParser(
        description="Check plan structure offline. No inputs are sent.",
        prog=None if __name__ == "__main__" else "kit.py paths",
        allow_abbrev=False,
    )
    parser.add_argument("plan", help="project-relative JSON file")
    parser.add_argument("--json", action="store_true", help="print one JSON result")
    opt = parser.parse_args(args)
    try:
        counts = validate(_read(root, opt.plan))
    except (OSError, ValueError, RecursionError) as exc:
        code = 1 if isinstance(exc, PlanError) else 2
        error = exc.strerror if isinstance(exc, OSError) else str(exc)
        result = {"valid": False, "executed": False, "error": error}
        message = f"Path plan: {error}"
    else:
        code = 0
        result = {"valid": True, "executed": False, **counts}
        message = ("Plan structure OK | {golden} golden, {focused} focused, "
                   "{checkpoints} checkpoints | No paths run.").format(**counts)
    if opt.json:
        print(json.dumps(result, sort_keys=True))
    else:
        print(message, file=sys.stderr if code else sys.stdout)
    return code


if __name__ == "__main__":
    sys.exit(run(Path.cwd(), sys.argv[1:]))
