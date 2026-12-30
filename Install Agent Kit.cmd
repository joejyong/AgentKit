@echo off
rem = """
setlocal EnableExtensions DisableDelayedExpansion
set "NoDefaultCurrentDirectoryInExePath=1"
set "runtime=python"
python -I -B -c "import sys; sys.exit(sys.version_info < (3,10))" >nul 2>&1
if not errorlevel 1 goto launch
set "runtime=py -3"
py -3 -I -B -c "import sys; sys.exit(sys.version_info < (3,10))" >nul 2>&1
if not errorlevel 1 goto launch
echo Agent Kit needs Python 3.10 or newer. Install Python and reopen this installer.
set "result=2"
goto finish
:launch
%runtime% -I -B -X utf8 -x "%~f0" %*
set "result=%errorlevel%"
:finish
if "%~1"=="" pause
exit /b %result%
"""
# Python's -x skips the first line. The remaining batch commands form a string.
import argparse
import hashlib
import io
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import zipfile


# The release builder fills both values from the verified manifest.
ARCHIVE = "@ARCHIVE@"
SHA256 = "@SHA256@"


def run(tool, project, *args):
    subprocess.run(
        [sys.executable, "-I", "-B", "-X", "utf8", tool, *args],
        cwd=Path.cwd(),
        check=True,
    )


def entry_snapshot(project):
    entry = project / "AGENTS.md"
    if entry.is_symlink() or (entry.exists() and entry.lstat().st_file_attributes & 0x400):
        sys.exit("Refusing a linked AGENTS.md.")
    return entry.read_bytes() if entry.exists() else None


def install(tool, project, plan, original):
    # Serialize competing launchers. Windows removes the lock even on process exit.
    key = hashlib.sha256(os.fsencode(os.path.normcase(project))).hexdigest()
    lock = Path(tempfile.gettempdir()) / f"agent-kit-{key}.lock"
    try:
        handle = os.open(lock, os.O_CREAT | os.O_EXCL | os.O_RDWR | os.O_TEMPORARY)
    except FileExistsError:
        sys.exit("Agent Kit setup is already running for this project.")
    try:
        if entry_snapshot(project) != original:
            sys.exit("AGENTS.md changed since the preview. Run the installer again.")
        run(tool, project, *plan)
    finally:
        os.close(handle)


def main():
    parser = argparse.ArgumentParser(
        description="Set up or refresh a standalone Agent Kit and preserve existing project instructions.",
        allow_abbrev=False,
    )
    folder = Path(__file__).resolve().parent
    parser.add_argument("--target", type=Path, default=folder,
                        help="Existing project root (default: folder containing this CMD)")
    parser.add_argument("--profile", help="Profile for a new installation")
    parser.add_argument("--details", action="store_true", help="List managed files")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--preview", action="store_true", help="Show changes and exit without writing")
    mode.add_argument("--apply", action="store_true", help="Install without prompting")
    args, extra = parser.parse_known_args()
    if "--confirm" in extra or "--" in extra:
        parser.error("Use the launcher confirmation, --preview or --apply.")
    checkout = ARCHIVE.startswith("@")
    if checkout and args.target.resolve() == folder:
        if args.preview or args.apply:
            parser.error("Supply --target with an existing folder outside the checkout.")
        entered = input("Existing destination folder (Enter to cancel): ").strip().strip('"')
        if not entered:
            print("Cancelled. No files changed.")
            return
        args.target = Path(entered)
    if not checkout:
        archive = folder / ARCHIVE
        if not archive.is_file():
            parser.error(f"Extract both files from the Windows ZIP. Keep {ARCHIVE} beside this CMD.")
        payload = archive.read_bytes()
        if hashlib.sha256(payload).hexdigest() != SHA256:
            parser.error(f"Checksum mismatch for {ARCHIVE}. Extract both files again from the same release.")

    project = args.target.resolve(strict=True)
    if not project.is_dir() or project == Path(project.anchor):
        parser.error("Choose an existing project folder.")
    print(f"Project: {project}", flush=True)
    original = entry_snapshot(project)
    with tempfile.TemporaryDirectory(prefix="agent-kit-") as scratch:
        if checkout:
            tool = folder / "Shared/kit.py"
        else:
            with zipfile.ZipFile(io.BytesIO(payload)) as bundle:
                bundle.extractall(scratch)
            tool = Path(scratch) / "Agent Kit/Shared/kit.py"
        plan = ["setup", project, "--entry", *extra]
        if args.profile:
            plan += ["--profile", args.profile]
        if args.details:
            plan.append("--details")
        if args.preview:
            run(tool, project, *plan)
            return
        plan.append("--apply" if args.apply else "--confirm")
        try:
            install(tool, project, plan, original)
        except subprocess.CalledProcessError as exc:
            if exc.returncode == 3:
                return  # Operator cancelled.
            raise
    installed = project / "Agent Kit/Shared/kit.py"
    try:
        run(installed, project, "rules", "--verify")
        run(installed, project, "check")
    except subprocess.CalledProcessError:
        sys.exit("Files installed but verification failed. Review the errors above before using Agent Kit.")
    print(f"Agent Kit installed and verified in {project}.")


if __name__ == "__main__":
    try:
        main()
    except subprocess.CalledProcessError as exc:
        sys.exit(exc.returncode)
    except EOFError:
        sys.exit("Confirmation required. Use --preview to inspect or --apply to install.")
    except (OSError, zipfile.BadZipFile) as exc:
        sys.exit(f"Agent Kit setup failed: {exc}")
