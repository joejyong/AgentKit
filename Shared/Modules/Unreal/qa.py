"""Preview a review stage or run an explicitly installed local Agent QA adapter."""
import argparse
import contextlib
import io
import json
import re
from pathlib import Path
import subprocess
import sys
import tempfile
import time
import uuid

from bootstrap import approved_files, engine_root, local, read, unpack

LEVELS = ("development", "first-playable", "feature-complete", "production")
TOOLS = {"Tools/agentqa.py", "Tools/qa_suite.py", "Tools/encode.py", "Tools/schemas.json"}
FLAGS = ["-AgentQA", "-RenderOffscreen", "-nosound", "-unattended", "-nop4", "-NoHMD",
         "-NoLiveCoding", "-NoPipInstall", "-NoRestoreOpenAssetTabs", "-NoAutoReimport",
         "-NoThrottle", "-nosplash", "-NoJourneyPipelineApi", "-ngxdisable", "-slno"]


def resolution(text):
    if not re.fullmatch(r"[1-9][0-9]{1,3}x[1-9][0-9]{1,3}", text):
        raise ValueError("Use WIDTHxHEIGHT, for example 1920x1080.")
    dimensions = tuple(map(int, text.split("x")))
    if not all(64 <= n <= 8192 for n in dimensions):
        raise ValueError("Use viewport dimensions from 64 through 8192.")
    return dimensions


def dimensions(requested, result):
    wanted = "%dx%d" % requested if requested else None
    actual = re.fullmatch(r"X=(\d+) Y=(\d+)", str(result.get("identity", {}).get("size", "")))
    viewport = f"{actual[1]}x{actual[2]}" if actual else None
    films = [p["recording"] for p in result.get("paths", []) if p.get("recording")]
    sizes = sorted({f"{f['width']}x{f['height']}" for f in films if f.get("width") and f.get("height")})
    mismatch = len({s for s in (wanted, viewport, *sizes) if s}) > 1
    return dict(requested=wanted, viewport=viewport, recordings=sizes, mismatch=mismatch,
                unknownRecordings=sum(not (f.get("width") and f.get("height")) for f in films))


def review_result(root, pid, requested, raw):
    result = json.loads(raw)
    if result.get("pid") not in (None, pid):
        raise ValueError("Agent QA returned a result from a different process.")
    proof = result
    if result.get("report"):
        report = local(Path(result["report"]))
        if (report.name != "report.json" or not report.is_relative_to(root/"Saved/AgentQA")
                or report.stat().st_size > 64*1024**2):
            raise ValueError("Review the unexpected Agent QA report location or size.")
        proof = unpack(read(report), report)
        if (proof.get("pid") != pid or proof.get("identity") != result.get("identity")
                or proof.get("id") != result.get("id")):
            raise ValueError("Agent QA report identity differs from this run.")
    review = dimensions(requested, proof)
    result["kitReview"] = review
    print(json.dumps(result))
    if review["mismatch"] or not review["viewport"]:
        print("Check viewport and recording evidence: " + json.dumps(review), file=sys.stderr)


def provider(root, project):
    descriptor = unpack(read(project), project)
    selected = [p for p in descriptor.get("Plugins", []) if p.get("Name") == "AgentQA"]
    folder = local(root / "Plugins/AgentQA")
    entry = local(folder / "AgentQA.uplugin")
    if not selected or selected[0].get("Enabled") is not True or not entry.is_file():
        return None
    if unpack(read(entry), entry).get("VersionName") != "1.1.0":
        return None
    manifest = "AgentContext/Install.json"
    if not local(folder / manifest).is_file():
        return None
    pins = approved_files(folder, "AgentQA", manifest)
    if not TOOLS.issubset(pins):
        raise ValueError("Missing Agent QA helper pins. Reinstall the reviewed provider.")
    return folder / "Tools/agentqa.py"


def active_session(proc):
    pid = proc.pid
    root = local(Path(tempfile.gettempdir()).resolve() / "AgentQA" / str(pid))
    limit = time.monotonic() + 120
    while time.monotonic() < limit:
        if proc.poll() is not None:
            raise ValueError("Agent QA host exited before readiness.")
        files = list(root.glob("*/ready.json"))
        if files:
            if len(files) != 1:
                raise ValueError("Ambiguous PID. Use a fresh process.")
            return local(files[0]).parent
        time.sleep(0.2)
    raise ValueError("No offscreen Agent QA session. Check the host binding and startup map.")


def run(root, project, args):
    cli = argparse.ArgumentParser(prog="kit.py qa", description=__doc__, allow_abbrev=False)
    cli.add_argument("suite", choices=LEVELS)
    cli.add_argument("--focus", help="one development path ID")
    cli.add_argument("--role", choices=("developer", "qa"), default="developer")
    cli.add_argument("--mode", choices=("Game", "PIE"), default="Game")
    cli.add_argument("--pid", type=int, help="use an existing opted-in process")
    cli.add_argument("--engine", type=Path, help="UE 5.9 root for PIE")
    cli.add_argument("--handover", type=Path, help="developer report to match before independent replay")
    cli.add_argument("--capture", action=argparse.BooleanOptionalAction)
    cli.add_argument("--apply", action="store_true", help="run the reviewed plugin adapter and selected suite")
    cli.add_argument("--resolution", type=resolution, metavar="WIDTHxHEIGHT",
                     help="requested launch viewport only (default 1280x720)")
    opt = cli.parse_args(args)
    if opt.resolution and opt.pid is not None:
        raise ValueError("Cannot request a launch viewport for an existing --pid.")
    requested = (opt.resolution or (1280, 720)) if opt.pid is None else None
    size = "%dx%d" % requested if requested else "existing process"
    adapter = provider(root, project)
    plan = local(root / "QA/Paths.json")
    if not adapter or not plan.is_file():
        print("Agent QA unavailable or no QA/Paths.json. Use the existing runner or manual paths "
              "in the handoff. No visits ran.")
        return 2 if opt.apply else 0
    if (opt.suite == "development") != bool(opt.focus):
        raise ValueError("Use --focus only for development and specify a path ID.")
    if opt.handover and opt.role != "qa":
        raise ValueError("Use --role qa to match a handover.")
    if not opt.apply:
        print(f"Preview only. {project.stem} {opt.mode} {opt.suite} ({opt.role}) | {plan} | {adapter} | viewport: {size}")
        return 0
    options = ["--suite", opt.suite, "--role", opt.role]
    if opt.focus:
        options.extend(["--focus", opt.focus])
    if opt.capture is not None:
        options.append("--capture" if opt.capture else "--no-capture")
    if opt.handover:
        options.extend(["--handover", str(local(opt.handover.resolve(strict=True)))])
    def invoke(pid, check=False):
        command = [sys.executable, "-I", "-B", str(adapter), str(pid), project.stem, opt.mode, *options]
        if check:
            command.append("--check")
        if provider(root, project) != adapter:
            raise ValueError("Agent QA provider changed before invocation.")
        result = subprocess.run(command, cwd=root, timeout=60 if check else 3700,
                                stdout=subprocess.PIPE, check=False)
        if not check and result.stdout:
            review_result(root, pid, requested, result.stdout)
        elif not check and result.returncode == 0:
            raise ValueError("Missing Agent QA result.")
        return result.returncode
    if invoke(0, True):
        raise ValueError("Check the selected suite and provider before launching.")
    if opt.pid is not None:
        return invoke(opt.pid)
    if sys.platform != "win32":
        raise ValueError("The installed Agent QA launcher requires Win64.")
    owned = []
    session = None
    try:
        if opt.mode == "Game":
            import publish
            active = local(root / "Publish/Windows/Build.json")
            if not active.is_file() or unpack(read(active), active).get("configuration") != "Development":
                raise ValueError("Select the approved Development build in Publish/Windows.")
            flags = FLAGS + ["-ForceRes", f"-ExecCmds=r.SetRes {size}w"]
            # Reuse the same package verification, offscreen launcher and listener checks.
            with contextlib.redirect_stdout(io.StringIO()):
                publish.run(root, project, ["launch", "--test", "--resolution", size, "--apply",
                                            *("--arg=" + f for f in flags)], owned=owned)
        else:
            exe = engine_root(opt.engine) / "Binaries/Win64/UnrealEditor.exe"
            work = local(root / "Saved/AgentQA")
            work.mkdir(parents=True, exist_ok=True)
            log = work / ("editor-" + uuid.uuid4().hex + ".log")
            editor = subprocess.Popen([exe, project, *FLAGS, "-windowed", "-ForceRes",
                                       f"-ResX={requested[0]}", f"-ResY={requested[1]}",
                                       "-abslog=" + str(log)], cwd=root, creationflags=subprocess.CREATE_NO_WINDOW)
            owned.append(editor)
        session = active_session(owned[0])
        return invoke(owned[0].pid)
    finally:
        if session is not None:
            local(session / "exit").touch()
        for child in owned:
            try:
                child.wait(timeout=20)
            except subprocess.TimeoutExpired:
                child.terminate()
                child.wait(timeout=15)
                raise ValueError("Offscreen host did not exit cleanly.") from None
