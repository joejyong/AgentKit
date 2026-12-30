import json
import subprocess
from pathlib import Path


def query(root, cmd):
    r = subprocess.run(
        cmd,
        check=False,
        cwd=root,
        text=True,
        encoding="utf-8",
        errors="replace",
        capture_output=True,
        timeout=30,
    )
    if r.returncode:
        raise ValueError("Read-only provider check failed. " + (r.stderr or r.stdout).strip()[:400])
    return r.stdout


def p4(root, *args):
    result = []
    for line in query(root, ["p4", "-ztag", "-Mj", *args]).splitlines():
        obj = json.loads(line)
        if int(obj.get("severity", 0)) >= 3:
            raise ValueError(str(obj.get("data", "Perforce query failed")))
        if "severity" not in obj:
            result.append(obj)
    return result


def depot(root, c):
    mapping = p4(root, "where", "AGENTS.md")
    if (
        len(mapping) != 1
        or "unmap" in mapping[0]
        or Path(mapping[0]["path"]).resolve() != root / "AGENTS.md"
    ):
        raise ValueError("Cannot verify the project mapping.")
    name = mapping[0]["depotFile"].removesuffix("/AGENTS.md")
    if c["depot"] and name != c["depot"]:
        raise ValueError("Depot mismatch. Check P4CONFIG, the client and Project.json.")
    return name
