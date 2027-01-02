"""Read-only Windows checks for the packaged process, independent of its bootstrap."""
import ipaddress
import json
import os
from pathlib import Path
import re
import subprocess


def blocked(reason):
    raise ValueError("QA infrastructure blocker: " + reason)


def snapshot(network=True, *, inbound=False):
    if os.name != "nt":
        blocked("Win64 process and endpoint inspection requires Windows")
    script = r"""
$ErrorActionPreference = 'Stop'
[Console]::OutputEncoding = [System.Text.UTF8Encoding]::new($false)
$state = @{
  processes = @(Get-CimInstance Win32_Process | ForEach-Object {
    $proc = @{ pid=[int]$_.ProcessId; exe=$_.ExecutablePath; name=$_.Name }
    if ($_.Name -match '^(dotnet|cmd|UnrealBuildTool|AutomationTool)\.exe$' -and
        $_.CommandLine -match '(?:^|[\\/\s"])(?:UnrealBuildTool|AutomationTool|RunUAT|BuildCookRun)(?:\.dll|\.bat|\.exe|[\s"]|$)') {
      $proc.engineBuild = $true
    }
    if ($_.CommandLine -match '(?:^|[\s"])-abslog="?([^"]+?\\Publish\\Runs\\[^"\\]+\\(?:current|compare)\\Game\.log)(?:["\s]|$)') {
      $proc.log = $Matches[1]
    }
    $proc
  })
}
"""
    if network:
        script += r"""
$state.sockets = @(
  Get-NetTCPConnection -State Listen | ForEach-Object {
    @{ protocol='tcp'; pid=[int]$_.OwningProcess; address=$_.LocalAddress; port=[int]$_.LocalPort }
  }
  Get-NetUDPEndpoint | ForEach-Object {
    @{ protocol='udp'; pid=[int]$_.OwningProcess; address=$_.LocalAddress; port=[int]$_.LocalPort }
  }
)
try {
  $policy = New-Object -ComObject HNetCfg.FwPolicy2
  $state.profile = [int]$policy.CurrentProfileTypes
} catch {
  $state.profile = $null
}
"""
    if inbound:
        script += r"""
if (-not $state.profile) { throw "Cannot verify the active firewall profile" }
$state.enabled = @(@(1,2,4) | Where-Object { $policy.FirewallEnabled($_) })
$state.rules = @($policy.Rules | Where-Object {
    $_.Direction -eq 1 -and $_.Enabled -and $_.ApplicationName -and ($_.Profiles -band $state.profile)
  } | ForEach-Object {
    @{ exe=$_.ApplicationName; profile=$_.Profiles; action=$_.Action; protocol=$_.Protocol;
       ports=$_.LocalPorts; remote=$_.RemoteAddresses; name=$_.Name }
  })
"""
    script += "\nConvertTo-Json -InputObject $state -Depth 5 -Compress"
    try:
        command = [os.path.join(os.environ["SystemRoot"], "System32", "WindowsPowerShell", "v1.0",
                                "powershell.exe"), "-NoProfile", "-NonInteractive", "-Command", script]
        result = subprocess.run(command, capture_output=True, timeout=30, creationflags=subprocess.CREATE_NO_WINDOW)
        if result.returncode:
            blocked("cannot inspect Windows policy or endpoints: " + result.stderr.decode(errors="replace")[:300])
        return json.loads(result.stdout.decode("utf-8-sig"))
    except (OSError, UnicodeError, json.JSONDecodeError, subprocess.SubprocessError) as error:
        blocked(f"Windows inspection failed: {error}")


def idle(folder, state, names=()):
    for proc in state["processes"]:
        if proc["exe"] and Path(proc["exe"]).is_relative_to(folder):
            blocked(f"running package PID {proc['pid']} at {proc['exe']}")
        if not proc["exe"] and (proc.get("name") or "").casefold() in names:
            blocked(f"cannot verify path of PID {proc['pid']}")


def parse(items):
    expected = {}
    for item in items:
        match = re.fullmatch(r"(local-)?(tcp|udp):([1-9]\d{0,4})", item)
        if not match or int(match[3]) > 65535:
            blocked(f"invalid endpoint {item}")
        key = match[2], int(match[3])
        if key in expected:
            blocked(f"duplicate endpoint {item}")
        expected[key] = bool(match[1])
    return expected


def validate(exe, requirements, state, pid, *, trace_port=None):
    expected = parse(requirements)
    if pid is not None and (pid <= 0 or not any(
            p["pid"] == pid and p["exe"] and Path(p["exe"]) == exe for p in state["processes"])):
        blocked(f"PID {pid} does not own {exe}")
    seen, evidence = set(), []
    for sock in state["sockets"]:
        key = sock["protocol"], sock["port"]
        if pid is None:
            if key in expected:
                blocked(f"occupied {key} by PID {sock['pid']}")
        elif sock["pid"] == pid:
            if key not in expected:
                if trace_port and key == ("tcp", trace_port) and sock["address"] == "0.0.0.0":
                    evidence.append(dict(sock, service="Unreal Trace"))
                    trace_port = None  # A game instance has at most one Trace control listener.
                    continue
                blocked(f"unexpected endpoint on {exe}: {sock}")
            if expected[key] and not ipaddress.ip_address(sock["address"]).is_loopback:
                blocked(f"expected loopback on {exe}: {sock}")
            if not expected[key] and ipaddress.ip_address(sock["address"]).is_loopback:
                blocked(f"required inbound endpoint is loopback only: {sock}")
            seen.add(key)
            evidence.append(sock)
    if pid is not None and set(expected) != seen:
        blocked(f"missing listeners on {exe}: {set(expected) - seen}")
    for (protocol, port), local_only in expected.items():
        if local_only:
            continue
        profile = state.get("profile")
        rules = [r for r in state.get("rules", []) if Path(r["exe"]) == exe
                 and r["protocol"] in (256, {"tcp":6, "udp":17}[protocol])]
        matches = [r for r in rules if r["profile"] == profile and r["action"] == 1
                   and r["protocol"] != 256 and r["ports"] == str(port)]
        if (profile not in (1, 2, 4) or profile not in state.get("enabled", []) or not matches
                or any(r["action"] == 0 for r in rules)):
            blocked(f"missing or ambiguous approval for {exe}, active profile {profile}, {protocol}:{port}")
        evidence.extend(matches)
    return evidence
