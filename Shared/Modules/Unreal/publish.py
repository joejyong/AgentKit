"""Stage a complete Win64 archive, keep the last build and launch only verified slots."""
import argparse
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import tempfile
import time
import uuid

from bootstrap import encode, local, locked, read, unpack
from package_profile import files, profile
import publish_guard as guard

MANIFEST = "Build.json"
CONFIGS = ("Shipping", "Development", "DebugGame", "Test")


def build_id(value):
    if not isinstance(value, str) or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,79}", value):
        raise ValueError("Invalid build ID. Use a short name without spaces or separators.")
    return value


def inventory(folder):
    result = {}
    for path in files(folder):
        if path == folder/MANIFEST:
            continue
        sha = hashlib.sha256()
        with path.open("rb") as stream:
            while chunk := stream.read(1024 * 1024):
                sha.update(chunk)
        result[path.relative_to(folder).as_posix()] = [path.stat().st_size, sha.hexdigest()]
    return result


def binary(folder, name, config):
    if config not in CONFIGS:
        raise ValueError("Invalid configuration")
    filename = name + ("" if config == "Development" else "-Win64-" + config) + ".exe"
    exe = local(folder/name/"Binaries/Win64"/filename)
    if not exe.is_file() or not exe.stat().st_size:
        raise ValueError(f"Missing packaged Win64 binary: {exe}")
    content = local(folder/name/"Content")
    if not local(folder/(name+".exe")).is_file() or not any(f.stat().st_size for f in files(content)):
        raise ValueError(f"Expected intact Win64 archive with launcher and Content: {folder}")
    return exe


def verified(folder, name):
    raw = read(folder/MANIFEST)
    if not raw:
        raise ValueError(f"Unmanaged package at {folder}. Preserve it separately before use.")
    record = unpack(raw, folder/MANIFEST)
    build_id(record["id"])
    actual = inventory(folder)
    if record["project"] != name or actual != record["files"]:
        extras = sorted(actual.keys() - record["files"].keys())
        changed = sorted(k for k, v in record["files"].items() if actual.get(k) != v)
        raise ValueError(f"Package integrity check failed: {folder}. Unmanaged files: {extras}. "
                         f"Changed or missing: {changed}. Stop the game, preserve extra files with "
                         "their paths and hashes outside Publish, then recheck against the original manifest.")
    binary(folder, name, record["configuration"])
    return record


def ensure_idle(folder, name):
    names = {p.name.casefold() for p in folder.rglob("*.exe")}
    names.add((name + ".exe").casefold())
    guard.idle(folder, guard.snapshot(False), names)


def install(pub, name, opt, *, before_swap=None):
    compare = opt.action == "compare"
    key = build_id(opt.id)
    history = local(pub/"History")
    target = local(pub/"Compare/Windows" if compare else pub/"Windows")
    if compare:
        source = local(history/key/"Windows")
        record = verified(source, name)
        if record["id"] != key:
            raise ValueError("History ID mismatch.")
    else:
        source = local(opt.stage)
        if not source.is_dir() or source.is_relative_to(pub) or pub.is_relative_to(source):
            raise ValueError("Use a separate fresh UAT Windows archive outside Publish.")
        binary(source, name, opt.configuration)
        if local(source/MANIFEST).exists():
            raise ValueError("Refusing to relabel a managed build.")
        record = dict(id=key, project=name, configuration=opt.configuration, changelist=opt.changelist,
                      timestamp=datetime.now(timezone.utc).isoformat(), files=inventory(source))
        if local(history/key).exists():
            raise ValueError("Build ID already archived.")
    old = verified(target, name) if target.exists() else None
    if old and old["id"].casefold() == key.casefold():
        if compare and old == record:
            print("Comparison already selected:", key)
            return
        raise ValueError("Use a new build ID.")
    print(f"{source} -> {target} | {key} | {sum(v[0] for v in record['files'].values())} bytes")
    if not opt.apply:
        return
    if old:
        ensure_idle(target, name)
    # Keep all copies on one volume. An interrupted swap always leaves the previous package intact.
    target.parent.mkdir(parents=True, exist_ok=True)
    if shutil.disk_usage(pub).free < sum(v[0] for v in record["files"].values()):
        raise ValueError("Insufficient free space for the complete package.")
    with tempfile.TemporaryDirectory(dir=pub, prefix=".prepare-") as temp:
        pending = Path(temp)/"Windows"
        shutil.copytree(source, pending, symlinks=True)
        if not compare:
            with (pending/MANIFEST).open("xb") as stream:
                stream.write(encode(record))
        if verified(pending, name) != record:
            raise ValueError("Package changed during copy.")
        if before_swap:
            before_swap(record)
        if old:
            if verified(target, name) != old:
                raise ValueError("Slot changed during copy.")
            if compare:
                # A comparison is a verified disposable copy. Its original must still exist.
                if verified(local(history/old["id"]/"Windows"), name) != old:
                    raise ValueError("Comparison baseline differs from history.")
                previous = Path(temp)/"Previous"
            else:
                previous = local(history/old["id"]/"Windows")
                ensure_idle(target, name)
                previous.parent.mkdir(parents=True, exist_ok=False)
            try:
                if compare:
                    ensure_idle(target, name)
                target.rename(previous)
            except BaseException:
                if not compare:
                    previous.parent.rmdir()  # Only this attempt's new, still empty directory.
                raise
        try:
            pending.rename(target)
        except BaseException:
            if old and not target.exists():
                previous.rename(target)
                if not compare:
                    previous.parent.rmdir()
            raise
    print("Installed", target / MANIFEST)


def desktop_plan(items, opt):
    """Infer replay from the actual game flags, including older project wrappers."""
    flags = [arg.strip().lower() for item in items for arg in item["args"]]
    paired_test = any(arg.startswith(("-visitrun=", "-automationtests="))
                      or arg in ("-unattended", "-renderoffscreen", "-runautomationtests")
                      or (arg.startswith("-execcmds=") and "automation " in arg)
                      for arg in flags)
    if opt.foreground and opt.desktop != "away":
        raise ValueError("A foreground test requires an explicit Away run. Otherwise defer it.")
    if opt.foreground and "-renderoffscreen" in flags:
        raise ValueError("Foreground and offscreen requests conflict.")
    if opt.timeout is not None and not opt.foreground:
        raise ValueError("--timeout is for supervised foreground tests only.")
    if not (opt.test or opt.desktop or paired_test):
        return  # Preserve ordinary interactive launches.
    if not opt.foreground and any(f in ("-fullscreen", "-windowedfullscreen") for f in flags):
        raise ValueError("Remove fullscreen flags for offscreen testing.")
    for item in items:
        item["desktop"] = opt.desktop or "present"
        item["display"] = "foreground" if opt.foreground else "offscreen"
        if opt.foreground:
            item["timeoutSeconds"] = opt.timeout if opt.timeout is not None else 300
        elif not any(arg.lower() == "-renderoffscreen" for arg in item["args"]):
            item["args"] = [*item["args"], "-RenderOffscreen"]


def last_input():
    """Read only the Windows session input timestamp. Never inspect typed keys."""
    if os.name != "nt":
        guard.blocked("foreground input guard unavailable outside Windows")
    import ctypes
    from ctypes import wintypes

    class LastInputInfo(ctypes.Structure):
        _fields_ = [("cbSize", wintypes.UINT), ("dwTime", wintypes.DWORD)]

    info = LastInputInfo()
    info.cbSize = ctypes.sizeof(info)
    if not ctypes.windll.user32.GetLastInputInfo(ctypes.byref(info)):
        guard.blocked("foreground input guard unavailable")
    return info.dwTime


def check_desktop(stamp, deadline):
    if last_input() != stamp:
        guard.blocked("session input detected, stopping this test and returning to Present")
    if time.monotonic() >= deadline:
        guard.blocked("foreground test timeout")


def wait_foreground(processes, stamp, deadline, seconds, *, startup=False):
    # Keep the launcher attached so returning input also ends a test after preflight.
    for _ in range(seconds * 10):
        check_desktop(stamp, deadline)
        if not startup:
            results = [proc.poll() for proc in processes]
            if any(code not in (None, 0) for code in results):
                guard.blocked("foreground test exited unsuccessfully")
            if None not in results:
                return
        time.sleep(0.1)
    if not startup:
        guard.blocked("foreground test timeout")


def plans(pub, name, opt):
    slots = ["current", "compare"] if opt.both else ["current"]
    if not opt.both and (opt.compare_require or opt.compare_arg):
        raise ValueError("Use --both for comparison options.")
    run = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ-") + uuid.uuid4().hex[:8]
    result = []
    ports = set()
    for slot in slots:
        current = slot == "current"
        folder = local(pub/"Windows" if current else pub/"Compare/Windows")
        record = verified(folder, name)
        exe = binary(folder, name, record["configuration"])
        req = opt.require if current else opt.compare_require
        args = opt.arg if current else opt.compare_arg
        keys = guard.parse(req)
        if ports.intersection(keys):
            guard.blocked("conflicting comparison ports")
        ports.update(keys)
        if any(re.search(r"(?i)userdir|abslog|(?:^|[-/])log=|cmdline|ini:|[\r\n]", a) for a in args):
            raise ValueError("Do not override isolated launch settings.")
        work = local(pub/"Runs"/run/slot)
        result.append(dict(slot=slot, id=record["id"], configuration=record["configuration"],
                           exe=str(exe), log=str(work/"Game.log"), userDir=str(work/"User"),
                           requirements=req, args=args))
    if opt.both and result[0]["id"] == result[1]["id"]:
        guard.blocked("select different builds for comparison")
    if opt.action == "launch":
        desktop_plan(result, opt)
        if size := getattr(opt, "resolution", None):
            for item in result:
                if any(a.lower().startswith(("-resx=", "-resy=")) for a in item["args"]):
                    raise ValueError("Use either --resolution or raw resolution flags.")
                item["requestedViewport"] = "%dx%d" % size
    return result


def trace_control_port(item, state, pid):
    """UE 5.9 TraceLog/Private/Trace/Control.cpp can move off 1985 during A/B tests."""
    if pid is None or item["configuration"] not in ("Development", "DebugGame", "Test"):
        return None
    proc = next((p for p in state["processes"] if p["pid"] == pid and p["exe"]
                 and Path(p["exe"]) == Path(item["exe"])), None)
    if not proc:
        return None

    # A later preflight --pid has a fresh plan. Only consult the actual process's
    # -abslog, never the most recent log in a shared folder or an unrelated run.
    slot_root = Path(item["exe"]).parents[3]  # Windows
    pub = slot_root.parent if item["slot"] == "current" else slot_root.parent.parent
    log = Path(item["log"] if item.get("pid") == pid else proc.get("log") or "")
    if (log.name == "Game.log" and log.parent.name == item["slot"]
            and log.parent.parent.parent == pub/"Runs"):
        try:
            with local(log).open("rb") as stream:
                for line in stream:
                    match = re.search(rb"LogTrace: Display: Control listening on port (\d{1,5})\s*$", line)
                    if match:
                        port = int(match[1])
                        if 32768 <= port <= 40959:
                            return port
                        break
        except (FileNotFoundError, PermissionError):
            pass  # No fallback without proof. The standard port is still expected.
    return 1985


def check(item, state, pid=None):
    exe = Path(item["exe"])
    if pid is None:
        guard.idle(exe.parents[3], state, {exe.name.lower()})
    evidence = guard.validate(exe, item["requirements"], state, pid,
                              trace_port=trace_control_port(item, state, pid))
    return {"pid": pid, "exe": str(exe), "profile": state.get("profile"), "observed": evidence}


def launch(pub, name, opt):
    items = plans(pub, name, opt)
    if opt.action == "launch" and not opt.apply:
        print(json.dumps(items, indent=2))
        return
    if getattr(opt, "pid", None) is not None and (opt.pid <= 0 or opt.both):
        guard.blocked("specify a single positive current game PID")
    inbound = any(not local_only for item in items for local_only in guard.parse(item["requirements"]).values())
    state = guard.snapshot(inbound=inbound)
    checks = [check(item, state, getattr(opt, "pid", None)) for item in items]
    if opt.action == "preflight":
        print(json.dumps(checks, indent=2))
        return
    processes = []
    if opt.foreground:
        stamp = last_input()
        limit = items[0]["timeoutSeconds"]
        deadline = time.monotonic() + limit
    try:
        for item in items:
            if opt.foreground:
                check_desktop(stamp, deadline)
            work = Path(item["log"]).parent
            Path(item["userDir"]).mkdir(parents=True, exist_ok=False)
            width, height = getattr(opt, "resolution", None) or (960, 540)
            command = [item["exe"], "-UserDir=" + item["userDir"], "-abslog=" + item["log"],
                       "-windowed", f"-ResX={width}", f"-ResY={height}", "-NoSplash", *item["args"]]
            proc = subprocess.Popen(command, cwd=Path(item["exe"]).parent, creationflags=subprocess.CREATE_NO_WINDOW)
            processes.append(proc)
            item["pid"] = proc.pid
            item["checks"] = []
            (work/"Launch.json").write_bytes(encode(item))
        if opt.foreground:
            wait_foreground(processes, stamp, deadline, opt.wait, startup=True)
        else:
            time.sleep(opt.wait)
        for _ in range(2):
            state = guard.snapshot(inbound=inbound)
            for item, proc in zip(items, processes):
                if proc.poll() is not None:
                    guard.blocked(f"process exited before validation: {proc.pid}")
                item["checks"].append(check(item, state, proc.pid))
                (Path(item["log"]).parent/"Launch.json").write_bytes(encode(item))
        if opt.foreground:
            wait_foreground(processes, stamp, deadline, limit - opt.wait)
    except BaseException:
        for proc in processes:
            if proc.poll() is None:
                proc.terminate()
        for item in items:
            if "pid" in item:
                print("Launch aborted:", item["pid"], Path(item["log"]).parent)
        raise
    print(json.dumps(items, indent=2))
    return processes


def run(root, project, args, *, owned=None, provider="none"):
    cli = argparse.ArgumentParser(prog="kit.py publish", description=__doc__)
    actions = cli.add_subparsers(dest="action", required=True)
    import package_build
    package_build.arguments(actions.add_parser("build", allow_abbrev=False,
                            help="Preview or build and promote a native Win64 candidate"), CONFIGS)
    for name in ("profile", "restore", "promote", "compare", "preflight", "launch"):
        sub = actions.add_parser(name, allow_abbrev=False)
        mode = sub.add_mutually_exclusive_group()
        if name != "preflight":
            mode.add_argument("--apply", action="store_true")
        if name == "profile":
            mode.add_argument("--check", action="store_true")
            sub.add_argument("--engine", required=True, type=Path)
            sub.add_argument("--realtime", action="store_true", help="Exclude NNEDenoiser and turn off path tracing")
            sub.add_argument("--no-denoiser", action="store_true", help="Exclude only NNEDenoiser")
            sub.add_argument("--no-nfor", action="store_true", help="Exclude NFORDenoise if unused")
            udp = sub.add_mutually_exclusive_group()
            udp.add_argument("--no-udp", action="store_true", help="Exclude UdpMessaging only without dependents")
            udp.add_argument("--transport-off", action="store_true", help="Keep dependencies. Disable UDP messaging transport.")
        elif name == "promote":
            sub.add_argument("stage", type=Path)
            sub.add_argument("--id", required=True)
            sub.add_argument("--changelist", required=True)
            sub.add_argument("--configuration", choices=CONFIGS, required=True)
        elif name == "compare":
            sub.add_argument("id")
        elif name in ("launch", "preflight"):
            sub.add_argument("--both", action="store_true")
            for key in ("--require", "--compare-require", "--arg", "--compare-arg"):
                sub.add_argument(key, action="append", default=[])
            if name == "launch":
                from qa import resolution
                sub.add_argument("--resolution", type=resolution, metavar="WIDTHxHEIGHT")
                sub.add_argument("--wait", type=int, choices=range(1, 121), default=5, metavar="SECONDS")
                sub.add_argument("--test", action="store_true", help="Run an automated test offscreen")
                sub.add_argument("--desktop", choices=("present", "away"),
                                 help="Test on a shared desktop (default) or one explicitly assigned to this run")
                sub.add_argument("--foreground", action="store_true",
                                 help="Supervise a visible test in Away mode until exit, input or timeout")
                sub.add_argument("--timeout", type=int, choices=range(1, 86401), metavar="SECONDS",
                                 help="Foreground test deadline including startup (default 300 seconds)")
            else:
                sub.add_argument("--pid", type=int)
    opt = cli.parse_args(args)
    if opt.action == "build":
        return package_build.run(root, project, opt, provider)
    if opt.action == "launch" and opt.foreground and opt.timeout is not None and opt.timeout <= opt.wait:
        cli.error("foreground --timeout must exceed the startup --wait")
    descriptor = unpack(read(project), project)
    if descriptor.get("FileVersion") != 3 or descriptor.get("EngineAssociation") != "5.9":
        raise ValueError("This workflow expects a UE 5.9 project.")
    pub = local(root/"Publish")

    def execute():
        if opt.action in ("profile", "restore"):
            profile(project, descriptor, opt)
        elif opt.action in ("promote", "compare"):
            install(pub, project.stem, opt)
        else:
            processes = launch(pub, project.stem, opt)
            if owned is not None and processes:
                owned.extend(processes)

    if getattr(opt, "apply", False):
        with locked(pub/".publish.json"):
            execute()
    else:
        execute()
