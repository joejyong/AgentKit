"""Plan and run one in-place build. publish.install owns the only package swap."""
import argparse
import contextlib
import csv
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import time
import uuid
import zipfile

from bootstrap import encode, local, locked, read, unpack
import package_inputs as inputs
import package_process
import publish
import publish_guard as guard


def arguments(parser, configurations):
    parser.add_argument("--id", required=True)
    parser.add_argument("--configuration", required=True, choices=configurations)
    parser.add_argument("--engine", type=Path, help="UE 5.9 installation root")
    parser.add_argument("--map", action="append", default=[], help="also cook /Game/... or /Engine/... (repeatable)")
    parser.add_argument("--dependency", action="append", default=[], help="required relative source file or directory")
    parser.add_argument("--cooked", action="append", default=[], help="required cooked project resource")
    parser.add_argument("--loose", action="append", default=[], help="required byte-identical loose project resource")
    parser.add_argument("--revision", help="approved Perforce CL or full Git HEAD")
    parser.add_argument("--snapshot", action="store_true", help="also freeze a verified source ZIP")
    parser.add_argument("--reserve-gib", type=int, default=10, help="minimum project volume headroom")
    parser.add_argument("--timeout", type=int, default=3600, help="combined engine time budget in seconds")
    parser.add_argument("--expect", help="pin the plan SHA-256 from a reviewed preview")
    parser.add_argument("--retry-promote", metavar="SHA256", help="recheck a failed promotion using its receipt hash")
    parser.add_argument("--apply", action="store_true")


def check_idle(root, name):
    state = guard.snapshot(False)
    guard.idle(root, state, {(name+".exe").casefold()})
    for p in state["processes"]:
        if p.get("engineBuild") or (p.get("name") or "").casefold() in {
                "unrealeditor.exe", "unrealeditor-cmd.exe", "automationtool.exe", "unrealbuildtool.exe",
                "livecodingconsole.exe", "unrealpak.exe"}:
            raise ValueError(f"Busy host: {p.get('name')} PID {p['pid']}. Wait for the owner to finish.")


def space(root, engine, reserve, peak):
    volumes = {}
    for path, need in ((root, reserve+peak), (engine, 1024**3),
                       (Path(os.environ.get("TEMP") or root), 1024**3)):
        volume = local(path).anchor
        volumes[volume] = max(volumes.get(volume, 0), need)
    for volume, need in volumes.items():
        free = shutil.disk_usage(volume).free
        if free < need:
            raise ValueError(f"Insufficient free space on {volume}: need {need} bytes, have {free}. "
                             "Review storage before building. No cleanup attempted.")
    return volumes


def prior(pub, name, key):
    history = local(pub/"History")
    slot = local(pub/"Windows")
    if local(history/key).exists():
        raise ValueError("Build ID already in history.")
    if not slot.exists():
        return None
    current = publish.verified(slot, name)
    if current["id"].casefold() == key.casefold():
        raise ValueError("Use a fresh build ID.")
    if local(history/current["id"]).exists():
        raise ValueError("Previous history entry already exists. Preserve both and investigate before building.")
    return dict(id=current["id"], manifest=inputs.sha(slot/publish.MANIFEST))


def commands(engine, project, work, source):
    editor = [str(engine/inputs.TOOLS["build"]), source["targets"]["Editor"], "Win64", "Development",
              f"-Project={project}", "-NoHotReloadFromIDE"]
    uat = [str(engine/inputs.TOOLS["uat"]), "BuildCookRun", f"-project={project}", "-noP4", "-unattended",
           "-platform=Win64", "-clientconfig="+source["configuration"], "-target="+source["targets"]["Game"],
           "-build", "-cook", "-stage", "-pak", "-package", "-archive", "-utf8output",
           "-map="+"+".join(source["maps"]), f"-stagingdirectory={work/'Stage'}", f"-archivedirectory={work/'Archive'}",
           "-AdditionalCookerOptions=-NoP4 -RenderOffscreen -NoSound -NoSplash"]
    return {"editor": editor, "uat": uat}


def contents(archive, engine, source, logs, execute):
    """Require exact entries from this archive's containers, never an old cook log."""
    listings = set()
    def add(name):
        name = name.replace("\\", "/").removeprefix("../../../")
        listings.add(name.casefold())

    folder = archive/Path(source["project"]).stem/"Content/Paks"
    tool = str(engine/inputs.TOOLS["pak"])
    for i, path in enumerate(sorted(local(folder).rglob("*"))):
        if path.suffix.lower() == ".pak":
            log = logs/f"pak-{i}.log"
            execute([tool, str(local(path)), "-List"], log)
            with log.open(encoding="utf-8-sig", errors="replace") as stream:
                for line in stream:
                    if match := re.search(r'Display:\s*"([^"]+)"\s+offset:', line):
                        add(match[1])
        elif path.suffix.lower() == ".utoc":
            data = logs/f"io-{i}.csv"
            execute([tool, "-ListContainer="+str(local(path)), "-Csv="+str(data)], logs/f"io-{i}.log")
            with local(data).open(encoding="utf-8-sig", newline="") as stream:
                for row in csv.reader(stream):
                    for value in row:
                        if "/" in value or "\\" in value:
                            add(value.strip())
    project = Path(source["project"]).stem
    cooked = [*source["maps"].values(), *(project+"/"+rel for rel in source["resources"]["cooked"])]
    for name in cooked:
        if name.casefold() not in listings:
            raise ValueError(f"Missing cooked entry: {name}. Inspect this run's container listings.")
    for name in source["resources"]["loose"]:
        path = inputs.require_file(archive/project/name)
        if inputs.sha(path) != source["files"][name][1]:
            raise ValueError(f"Loose file differs from the selected input: {name}")
    return dict(cooked=cooked, loose=source["resources"]["loose"])


class Candidate:
    def __init__(self, root, project, opt, provider):
        self.root, self.project, self.opt, self.provider = root, project, opt, provider
        self.name = project.stem
        self.start = time.monotonic()
        self.doc = dict(schema=1, id=opt.id, configuration=opt.configuration, project=str(project),
                        status="running", stages=[], receipt=None, error=None, cleanWorkstation="pending",
                        qa="not run", missingProof=["clean workstation", "runtime launch", "QA", "human review"])
        self.retry = None
        self.dest = None

    @contextlib.contextmanager
    def stage(self, name):
        started = time.monotonic()
        step = dict(name=name, status="failed")
        self.doc["stages"].append(step)
        try:
            yield
            step["status"] = "passed"
        finally:
            step["seconds"] = round(time.monotonic()-started, 3)

    def remaining(self):
        seconds = self.opt.timeout - (time.monotonic()-self.start)
        if seconds <= 0:
            raise ValueError("Build timeout. Inspect completed stages and logs.")
        return seconds

    def execute(self, command, log):
        package_process.execute(command, self.root, log, self.remaining())

    def preflight(self):
        opt = self.opt
        key = publish.build_id(opt.id)
        if key.endswith(".") or re.match(r"(?i)^(con|aux|prn|nul|com[0-9]|lpt[0-9])(\.|$)", key):
            raise ValueError("Choose a portable build ID without trailing dots or device names.")
        if not 1 <= opt.timeout <= 86400 or opt.reserve_gib < 1:
            raise ValueError("Use a timeout of 1..86400 seconds and at least 1 GiB reserve.")
        if local(self.project).parent != local(self.root):
            raise ValueError("Build only from the selected project root.")
        self.pub = local(self.root/"Publish")
        self.work = local(self.root/"Saved/PackageWork"/key)
        self.archive = local(self.work/"Archive/Windows")
        if opt.retry_promote:
            receipt = self.work/"Receipt.json"
            if inputs.sha(receipt) != opt.retry_promote:
                raise ValueError("Review the exact failed Receipt.json hash before retrying.")
            self.retry = unpack(read(receipt), receipt)
            if (self.retry.get("status") != "failed" or self.retry["stages"][-1]["name"] != "promote"
                    or not self.retry.get("package")):
                raise ValueError("Only a verified archive with a failed promotion is eligible.")
        elif self.work.exists():
            raise ValueError(f"Build ID already used at {self.work}. Preserve it and choose a new ID.")
        for folder in ("Binaries", "Intermediate", "Saved/Cooked", "Saved/StagedBuilds", "Content", "Plugins"):
            local(self.root/folder)
        check_idle(self.root, self.name)
        self.old = prior(self.pub, self.name, key)
        self.engine, version = inputs.engine_for(self.root, opt.engine)
        self.source = inputs.collect(self.project, self.engine, opt, self.provider)
        self.source_hash = hashlib.sha256(encode(self.source)).hexdigest()
        self.reserve = opt.reserve_gib*1024**3
        source_bytes = sum(size for size, _ in self.source["files"].values())
        peak = 0 if self.retry else source_bytes*(3+int(opt.snapshot))
        volumes = space(self.root, self.engine, self.reserve, peak)
        self.commands = commands(self.engine, self.project, self.work, self.source)
        outputs = dict(stage=str(self.work/"Stage"), archive=str(self.archive), current=str(self.pub/"Windows"),
                       source=str(self.work/"Source.json"), runs=str(self.pub/"Runs"),
                       history=str(self.pub/"History"/self.old["id"]/"Windows") if self.old else None)
        self.doc.update(engine=str(self.engine), engineVersion=version, tools=self.source["toolchain"],
                        provider=self.source["provider"], sourceSha256=self.source_hash, files=len(self.source["files"]),
                        commands=self.commands, outputs=outputs, previous=self.old, snapshot=opt.snapshot,
                        resources=self.source["resources"], maps=self.source["maps"], timeout=opt.timeout,
                        reserveGiB=opt.reserve_gib)
        pin = inputs.identity({k: v for k, v in self.doc.items() if k != "stages"})
        self.doc.update(planSha256=pin, requiredFreeBytes=volumes, promotionOnly=bool(self.retry))
        if (opt.expect and opt.expect != pin) or (self.retry and self.retry["planSha256"] != pin):
            raise ValueError("Reviewed inputs, options or previous slot changed. Review a new preview and ID.")
        if self.retry:
            self.doc["retryOf"] = opt.retry_promote
            self.check_freeze()
            if inputs.identity(publish.inventory(self.archive)) != self.retry["package"]["inventorySha256"]:
                raise ValueError("Archive changed after verification. Use a new ID.")

    def check_freeze(self):
        if inputs.sha(self.work/"Source.json") != self.source_hash:
            raise ValueError("Source receipt changed. Use a fresh build ID.")
        if self.opt.snapshot:
            expected = (self.retry or self.doc)["snapshotSha256"]
            if inputs.sha(self.work/"Source.zip") != expected:
                raise ValueError("Source archive changed. Use a fresh build ID.")
            self.doc["snapshotSha256"] = expected

    def stable(self):
        self.check_freeze()
        now = inputs.collect(self.project, self.engine, self.opt, self.provider)
        if now != self.source:
            changed = sorted(k for k in now.keys() | self.source.keys() if now.get(k) != self.source.get(k))
            paths = sorted(k for k in now["files"].keys() | self.source["files"].keys()
                           if now["files"].get(k) != self.source["files"].get(k))
            raise ValueError(f"Inputs changed during build: {changed} {paths[:5]}. Use a new ID.")

    def build(self):
        with self.stage("freeze"):
            self.doc["snapshotSha256"] = inputs.freeze(self.work, self.root, self.source, self.opt.snapshot)
        for key, command in self.commands.items():
            with self.stage(key):
                check_idle(self.root, self.name)
                space(self.root, self.engine, self.reserve, 0)
                self.stable()
                if any(local(self.work/d).exists() for d in ("Archive", "Stage")):
                    raise ValueError("Stage or archive is no longer fresh.")
                log = self.logs/(key+".log")
                self.execute(command, log)
                with log.open(encoding="utf-8-sig", errors="replace") as lines:
                    self.doc["stages"][-1]["toolchain"] = sorted({
                        line.strip() for line in lines if "Using Visual Studio" in line or "Using bundled DotNet" in line
                    })[:5]

    def verify(self):
        self.stable()
        local(self.archive)
        exe = publish.binary(self.archive, self.name, self.opt.configuration)
        built = inputs.require_file(self.root/"Binaries/Win64"/exe.name)
        if inputs.sha(built) != inputs.sha(exe):
            raise ValueError(f"Packaged binary differs from the build output: {exe}")
        inputs.require_file(self.archive/(self.name+".exe"))
        self.inventory = publish.inventory(self.archive)
        if self.retry:
            # Only reuse membership proof after matching the reviewed receipt, inputs, tools,
            # archive inventory and binary. No engine process runs on this recovery path.
            if inputs.identity(self.inventory) != self.retry["package"]["inventorySha256"]:
                raise ValueError("Archive changed before promotion retry.")
            checks = {key: self.retry["package"][key] for key in ("cooked", "loose")}
        else:
            checks = contents(self.archive, self.engine, self.source, self.logs, self.execute)
        package = dict(binarySha256=inputs.sha(exe), inventorySha256=inputs.identity(self.inventory),
                       generatedOrderHashes=inputs.generated_orders(self.root),
                       files=len(self.inventory), bytes=sum(n for n, _ in self.inventory.values()), **checks)
        if self.retry and package != self.retry["package"]:
            raise ValueError("Verified package changed before retry. Preserve it and use a new ID.")
        self.doc["package"] = package

    def promote(self):
        space(self.root, self.engine, self.reserve, self.doc["package"]["bytes"])
        opt = argparse.Namespace(action="promote", stage=self.archive, id=self.opt.id,
                                 configuration=self.opt.configuration, changelist="sha256-"+self.source_hash,
                                 apply=True)

        def validate(record):
            if (record["id"] != opt.id or record["configuration"] != opt.configuration
                    or record["changelist"] != opt.changelist or record["files"] != self.inventory):
                raise ValueError("Archive identity changed while promoting.")
            self.stable()
            if self.doc["package"]["generatedOrderHashes"] != inputs.generated_orders(self.root):
                raise ValueError("Cook order logs changed before promotion.")
            check_idle(self.root, self.name)
            if prior(self.pub, self.name, opt.id) != self.old:
                raise ValueError("Previous package changed during build. Preserve both and investigate.")
            self.remaining()

        with (self.logs/"promote.log").open("x", encoding="utf8") as log, contextlib.redirect_stdout(log):
            publish.install(self.pub, self.name, opt, before_swap=validate)
        manifest = self.pub/"Windows"/publish.MANIFEST
        self.doc["manifestSha256"] = inputs.sha(manifest)

    def apply(self):
        with self.stage("reserve"):
            folder = self.work if not self.retry else self.work/("Retry-"+uuid.uuid4().hex[:10])
            local(folder).mkdir(parents=True, exist_ok=False)
            self.dest = folder/"Receipt.json"
            self.logs = folder/"Logs"
            self.logs.mkdir()
            self.doc.update(receipt=str(self.dest), logs=str(self.logs))
        if not self.retry:
            self.build()
        with self.stage("verify"):
            self.verify()
        with self.stage("promote"):
            self.promote()


def run(root, project, opt, provider):
    candidate = Candidate(root, project, opt, provider)
    doc = candidate.doc
    try:
        with candidate.stage("preflight"):
            candidate.preflight()
        if opt.apply:
            with locked(candidate.pub/".publish.json"):
                candidate.apply()
        doc["status"] = "complete" if opt.apply else "preview"
    except (OSError, ValueError, TypeError, KeyError, IndexError, AttributeError, subprocess.SubprocessError,
            zipfile.BadZipFile, KeyboardInterrupt) as error:
        doc.update(status="failed", error=str(error) or "Interrupted. Inspect the run and use a fresh ID.")
    doc["seconds"] = round(time.monotonic()-candidate.start, 3)
    if candidate.dest:
        try:
            with candidate.dest.open("xb") as output:
                output.write(encode(doc))
        except OSError as error:
            doc.update(status="failed", receipt=None, error=f"{doc['error'] or ''} Cannot save receipt: {error}")
    print(json.dumps(doc, ensure_ascii=True))
    print(f"{opt.id} {doc['status']} | {doc['seconds']}s | "
          f"{doc['error'] or doc['receipt'] or doc.get('planSha256', '')}", file=sys.stderr)
    return 2 if doc["status"] == "failed" else 0
