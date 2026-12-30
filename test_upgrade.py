"""Exercise the real previous portable ZIP against the local candidate. No network or live workspaces."""
import argparse
import hashlib
import io
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import zipfile

import build

PREVIOUS = "94ec8530fc88b2ae17bc22b7552230fe6f98d3e32ef11b6f4d82a7d39692c205"


def check(condition, detail):
    if not condition:
        raise ValueError(detail)


def run(script, *args, code=0):
    result = subprocess.run([sys.executable, "-I", "-B", "-X", "utf8", script, *args],
                            cwd=script.parent, capture_output=True, encoding="utf-8", timeout=45)
    check(result.returncode == code, result.stdout + result.stderr)
    return result.stdout


def snapshot(root):
    return {p.relative_to(root): p.read_bytes() for p in root.rglob("*") if p.is_file()}


def verify_edited_dev_files(current, previous, base):
    for name in ("SKILL.md", "agents/openai.yaml"):
        root = base / ("Custom-" + Path(name).stem)
        root.mkdir()
        run(previous, "install", root, "--profile", "unreal-perforce", "--entry", "--apply")
        run(root / "Agent Kit/Shared/kit.py", "skills", "--apply")
        rel = Path(".agents/skills/unreal-dev") / name
        path = root / rel
        path.write_bytes(path.read_bytes() + b"\n# Site-owned instructions\n")
        before = snapshot(root)
        run(current, "setup", root, "--entry", "--skills", "--apply", code=2)
        check(snapshot(root) == before, f"Explicit selector conflict changed files: {rel}")
        run(current, "setup", root, "--entry", "--apply")
        after = snapshot(root)
        for item, data in before.items():
            if item.parts[0] == ".agents":
                check(after.get(item) == data, f"Implicit upgrade overwrote local skill: {item}")
    print("PASS edited developer selector and metadata preserved across 1.4.0 upgrades")


def verify(current, previous, root, profile):
    root.mkdir()
    (root / "AGENTS.md").write_bytes(b"# Local instructions\r\nKeep earlier work.\r\n")
    if profile != "minimal":
        (root / "Example.uproject").write_text('{"FileVersion":3,"EngineAssociation":"5.9"}')
    run(previous, "install", root, "--profile", profile, "--entry", "--apply")
    kit = root / "Agent Kit"
    tool = kit / "Shared/kit.py"
    if profile == "unreal-perforce":
        run(tool, "skills", "--apply")
    local = kit / "Project.json"
    c = json.loads(local.read_bytes())
    c["localRules"].append({"id": "custom-check", "level": "required",
                            "when": "Before work", "instruction": "Check the local policy."})
    local.write_bytes(json.dumps(c, indent=4).encode())
    (kit / "Documentation/Tasks/Notes.md").write_text("# Original record\n")
    (kit / "Project.md").write_text("# Project settings\n\nKeep this decision.\n")
    run(tool, "check")
    before = snapshot(root)
    opts = ["setup", root, "--entry"]
    run(current, *opts)
    check(snapshot(root) == before, "Preview changed the older installation.")
    run(current, *opts, "--apply")
    run(tool, "rules", "--verify")
    run(tool, "check")
    check(run(tool, "version").strip() == "1.5.0", "Incorrect candidate version.")
    after = snapshot(root)
    check("Preview only. 0 file(s)" in run(current, *opts), "Unexpected second preview.")
    run(current, *opts, "--apply")
    check(snapshot(root) == after, "Rerun changed the workspace.")
    generated = {}
    if profile == "unreal-perforce":
        fresh = root.parent / "Clean"
        fresh.mkdir()
        run(current, "setup", fresh, "--profile", profile, "--entry", "--skills", "--apply")
        for name in ("unreal-dev/SKILL.md", "unreal-dev/agents/openai.yaml", "unreal-qa/SKILL.md"):
            rel = Path(".agents/skills") / name
            check(rel in before, f"Missing original generated selector: {rel}")
            generated[rel] = (fresh / rel).read_bytes()
            check(after.get(rel) == generated[rel], f"Selector differs from a clean install: {rel}")
    for rel, data in before.items():
        if "Shared" in rel.parts or rel.name == "Installed.json" or rel in generated:
            continue
        check(after.get(rel) == data, f"Changed user data: {rel}")
    if profile == "unreal-perforce":
        check((kit / "Capabilities.json").exists(), "Missing index.")
        check("0 file(s)" in run(tool, "skills"), "Selector migration failed.")
    else:
        check(not (kit / "Capabilities.json").exists(), "Old opt-out was ignored.")
        if profile == "git":
            run(current, *opts, "--unreal", "auto", "--apply")
            check((kit / "Capabilities.json").exists(), "Explicit detection failed.")
            run(tool, "check")
    print(f"PASS 1.4.0 to 1.5.0 for {profile}, including policy, records and repeat setup")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("previous", type=Path, help="Original Agent-Kit-1.4.0.zip")
    data = parser.parse_args().previous.read_bytes()
    check(hashlib.sha256(data).hexdigest() == PREVIOUS, "Expected the original 1.4.0 ZIP.")
    _, current = build.build()
    with tempfile.TemporaryDirectory(prefix="Kit versions ") as temp:
        base = Path(temp).resolve()
        for raw, name in ((data, "Prior"), (current, "Candidate")):
            with zipfile.ZipFile(io.BytesIO(raw)) as archive:
                archive.extractall(base / name)
        path = "Agent Kit/Shared/kit.py"
        for profile in ("minimal", "git", "unreal-perforce"):
            verify(base / "Candidate" / path, base / "Prior" / path, base / profile, profile)
        verify_edited_dev_files(base / "Candidate" / path, base / "Prior" / path, base)
    check(not base.exists(), "Temporary project cleanup failed.")


if __name__ == "__main__":
    main()
