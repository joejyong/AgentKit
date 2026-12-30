"""Check the proposed Git index without changing files, Git settings or remote branches."""
import json
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parent
BRANCHES = ("main", "dev", "ue/5.7", "ue/5.9")
ENGINE_PATHS = (
    "Shared/Modules/Unreal/", "Shared/Skills/unreal-", "Shared/Installer/Profiles/unreal-perforce.json",
    "Shared/Installer/selection.py", "Shared/Installer/skills.py", "Shared/Tools/edition.py",
    "Shared/Validation/architecture", "Shared/Validation/standards.py", "UNREAL.md", "test_unreal",
    "test_bootstrap.py", "test_engine_discovery.py", "test_capabilities.py", "test_paths.py",
    "test_setup.py", "test_upgrade.py",
)
MARKER = "Shared/Tools/edition.json"


def git(*args):
    return subprocess.check_output(["git", *args], cwd=ROOT).decode("utf-8").strip()


def validate(branch, edition, paths, staged):
    if branch not in BRANCHES:
        raise ValueError("Choose the intended branch before publishing: " + ", ".join(BRANCHES))
    expected = "main" if branch in ("main", "dev") else branch
    if edition != expected:
        raise ValueError(f"{branch} expects {expected} files. Found {edition}.")
    for path in paths:
        if path.startswith(("Agent Kit/", ".codex/", ".agents/", "dist/", "Plugins/", "Saved/")):
            raise ValueError("Keep workspace files out of Git: " + path)
        if expected == "main" and path.startswith(ENGINE_PATHS):
            raise ValueError("Engine file on a shared branch: " + path)
    engine = {p for p in staged if p.startswith(ENGINE_PATHS) or (p == MARKER and expected != "main")}
    common = set(staged) - engine
    if engine and common:
        raise ValueError("Split shared and engine files into separate commits.")
    return "engine" if engine else "shared" if common else "clean index"


def main():
    branch = git("branch", "--show-current")
    paths = git("ls-files", "-z").strip("\0").split("\0")
    staged = [p for p in git("diff", "--cached", "--name-only", "--no-renames", "-z").split("\0") if p]
    edition = json.loads(git("show", ":" + MARKER))["name"]
    scope = validate(branch, edition, paths, staged)
    forbidden = {
        "main": r"Unreal|[.]uproject|[.]uplugin|Blueprint|ModelContextProtocol|MCP",
        "ue/5.7": r"ModelContextProtocol|AllToolsets|MCP|ServerPortNumber|UE_5[.]9",
    }.get(edition)
    if forbidden:
        match = subprocess.run(["git", "grep", "--cached", "-I", "-i", "-l", "-E", forbidden,
                                "--", "Shared", "Install Agent Kit.cmd"], cwd=ROOT)
        if match.returncode != 1:
            raise ValueError("Unexpected platform dependency in this edition or an incomplete scan.")
    print(f"{branch} | {scope} | {len(staged)} staged files")
    if branch.startswith("ue/") and scope == "shared":
        print("Keep this fix separate. Bring the shared commit to dev after review.")
    for path in staged:
        print(path)


if __name__ == "__main__":
    try:
        main()
    except (ValueError, OSError, KeyError, subprocess.CalledProcessError) as exc:
        raise SystemExit(f"Branch check failed: {exc}")
