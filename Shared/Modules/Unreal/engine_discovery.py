"""Read Windows Unreal registrations. These are location hints, never commands or proof of a build."""
from __future__ import annotations

import json
import os
from pathlib import Path
import re

try:
    import winreg
except ImportError:
    winreg = None


BUILDS = r"SOFTWARE\Epic Games\Unreal Engine\Builds"
MACHINE = r"SOFTWARE\EpicGames\Unreal Engine\5.9"
MAX_METADATA = 16 * 1024 * 1024


def registry_entries():
    """Read only registered engine directories, including named source builds."""
    if winreg is None:
        return
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, BUILDS, 0, winreg.KEY_READ) as key:
            for index in range(winreg.QueryInfoKey(key)[1]):
                identifier, path, kind = winreg.EnumValue(key, index)
                if not identifier or re.fullmatch(r"\d+\.\d+", identifier) and identifier != "5.9":
                    continue
                if kind == winreg.REG_EXPAND_SZ:
                    path = winreg.ExpandEnvironmentStrings(path)
                if kind in (winreg.REG_SZ, winreg.REG_EXPAND_SZ):
                    yield identifier, path
    except OSError:
        pass
    for view in (winreg.KEY_WOW64_64KEY, winreg.KEY_WOW64_32KEY):
        try:
            with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, MACHINE, 0, winreg.KEY_READ | view) as key:
                path, kind = winreg.QueryValueEx(key, "InstalledDirectory")
                if kind == winreg.REG_EXPAND_SZ:
                    path = winreg.ExpandEnvironmentStrings(path)
                if kind in (winreg.REG_SZ, winreg.REG_EXPAND_SZ):
                    yield "5.9", path
        except OSError:
            continue


def _metadata(path, local):
    try:
        if not path.is_absolute() or not local(path).is_file():
            return None
        with path.open("rb") as stream:
            raw = stream.read(MAX_METADATA + 1)
        if len(raw) <= MAX_METADATA:
            return raw
    except (OSError, ValueError):
        pass
    return None


def _object(raw):
    try:
        item = json.loads(raw)
        if isinstance(item, dict):
            return item
    except (ValueError, RecursionError):
        pass
    return {}


def launcher_log(raw):
    """Return None for a missing/unsupported log. A valid empty log supersedes its backup."""
    lines = iter((raw or b"").splitlines())
    header = _object(next(lines, b""))
    if type(header.get("version")) is not int or header["version"] != 1:
        return None
    active = {}
    for line in lines:
        item = _object(line)
        key = item.get("installationId")
        if not isinstance(key, str) or not key:
            continue
        # The last record replaces any earlier state, including removals and partial updates.
        if (item.get("deleted", False) is False and item.get("complete") is True
                and item.get("namespace") == "ue" and item.get("artifactId") == "UE_5.9"
                and not item.get("parentInstallationId") and isinstance(item.get("dir"), str)):
            active[key] = item["dir"]
        else:
            active.pop(key, None)
    return tuple(active.values())


def launcher_entries(local):
    user = os.environ.get("LOCALAPPDATA")
    if user:
        file = Path(user) / "com.epicgames.eglv2/installations.jsonl"
        result = launcher_log(_metadata(file, local))
        if result is None:
            result = launcher_log(_metadata(file.with_name(file.name + ".prev"), local))
        yield from result or ()
    machine = os.environ.get("PROGRAMDATA")
    if machine:
        file = Path(machine) / "Epic/UnrealEngineLauncher/LauncherInstalled.dat"
        records = _object(_metadata(file, local) or b"").get("InstallationList", [])
        if isinstance(records, list):
            for entry in records:
                if (isinstance(entry, dict) and entry.get("AppName") == "UE_5.9"
                        and not entry.get("bIsIncompleteInstall")):
                    yield entry.get("InstallLocation")


def locations(local):
    """Only inspect absolute local paths. Ignore relative, device and network names."""
    for identifier, path in registry_entries():
        if _absolute(path):
            yield identifier, Path(path), "Windows registry"
    for path in launcher_entries(local):
        if _absolute(path):
            yield "5.9", Path(path), "Epic Games Launcher"


def _absolute(value):
    if not isinstance(value, str) or not value.isprintable() or value.startswith(("\\\\", "//")):
        return False
    path = Path(value)
    return path.is_absolute() and ".." not in path.parts and not path.drive.startswith("\\\\")
