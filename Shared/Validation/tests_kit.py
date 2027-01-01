"""Exercise only disposable projects. Never run a live provider command against the caller's project."""

import argparse
import json
import os
import re
import secrets
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path


def suite(src, args):
    parser = argparse.ArgumentParser(
        description="Disposable local projects. Use optional --p4d PATH for a private rsh server."
    )
    parser.add_argument("--p4d", type=Path)
    opts = parser.parse_args(args)
    if not (src / "Modules/Git").is_dir():
        raise ValueError("Run doctor from the complete master. Run check inside a project.")
    with tempfile.TemporaryDirectory(prefix="AgentKit-") as path:
        tmp = Path(path).resolve()
        env = {k: v for k, v in os.environ.items() if not k.startswith(("P4", "GIT_"))}
        env.update(
            PYTHONUTF8="1",
            PYTHONDONTWRITEBYTECODE="1",
            LOCALAPPDATA=str(tmp / "reader"),
            GIT_CONFIG_NOSYSTEM="1",
            GIT_CONFIG_GLOBAL=os.devnull,
            GIT_CEILING_DIRECTORIES=str(tmp),
        )

        def run(cwd, *cmd, code=0, data=None):
            proc = subprocess.run(
                cmd,
                check=False,
                cwd=cwd,
                env=env,
                text=True,
                capture_output=True,
                input=data,
                encoding="utf-8",
                errors="replace",
                timeout=50,
            )
            if proc.returncode != code:
                raise ValueError(
                    f"{cmd} returned {proc.returncode} instead of {code}\n{proc.stdout}\n{proc.stderr}"
                )
            return proc.stdout + proc.stderr

        def require(test, reason):
            if not test:
                raise ValueError("Failed: " + reason)

        def install(root, *args, **kw):
            return run(tmp, sys.executable, src / "kit.py", "install", root, "--entry", *args, **kw)

        def call(root, *args, **kw):
            return run(root, sys.executable, "Agent Kit/Shared/kit.py", *args, **kw)

        def update(root, *args, **kw):
            return run(tmp, sys.executable, src / "kit.py", "update", root, *args, **kw)

        def settings(root):
            return root / "Agent Kit/Project.json"

        def config(root):
            return json.loads(settings(root).read_text(encoding="utf-8"))

        def replace(root, c):
            settings(root).write_text(json.dumps(c, indent=2), encoding="utf-8")

        def draft(root, topic="World"):
            output = call(
                root,
                "feed",
                "new",
                "Gate timing",
                "--author",
                "Alex",
                "--topics",
                topic,
                "--summary",
                "Doors react sooner.",
                "--body",
                "Test the west gate.",
            )
            return Path(output.strip())

        def adr(root):
            kit = root / "Agent Kit"
            base = kit / "Documentation/ADRs"
            link = "ADR-EG-0001-clock.md"
            record = base / "Project" / link
            record.write_text(
                """---
type: decision
status: accepted
kind: constraint
owner: Alex
scope: demonstration
updated: 2026-01-01
summary: Gate clock
authority: canonical
retrieval: normal
---
# ADR-EG-0001. Gate clock

## Open. Should retries reset the timer?

Compare one retry with one cancellation.
""",
                encoding="utf-8",
            )
            anchor = link + "#open-should-retries-reset-the-timer"
            with (base / "Project/README.md").open("a", encoding="utf-8") as f:
                f.write(f"\n[ADR-EG-0001]({anchor})\n")
            call(root, "check", code=1)
            with (base / "Open.md").open("a", encoding="utf-8") as f:
                f.write(f"\n[Retry](Project/{anchor})\n")
            call(root, "check")
            rows = json.loads(call(root, "search", "retries reset", "--json"))
            require(
                record.read_text(encoding="utf-8")
                .splitlines()[rows[0]["line"] - 1]
                .startswith("## Open."),
                "search line number",
            )
            require(
                rows[0]["section"] == "open" and rows[0]["document"] == "accepted",
                "section overrides parent",
            )
            require("Gate clock" in call(root, "search", "ADR-EG-0001"), "exact ID search")
            cache = kit / ".cache/search.sqlite3"
            require(cache.is_file(), "persistent SQLite search index")
            original = record.read_text(encoding="utf-8")
            record.write_text(original.replace("Gate clock", "Museum opening"), encoding="utf-8")
            require("Museum opening" in call(root, "search", "ADR-EG-0001"), "refresh edited record")
            record.write_text(original.replace("retrieval: normal", "sensitivity: private"), encoding="utf-8")
            require(not json.loads(call(root, "search", "ADR-EG-0001", "--json")), "withdraw private record")
            record.write_text(original, encoding="utf-8")
            cache.unlink()
            require("Gate clock" in call(root, "search", "ADR-EG-0001"), "rebuild missing cache")
            extra = root / "App/Decisions"
            extra.mkdir(parents=True)
            external = extra / "ADR-EG-0021-home.md"
            external.write_text(original.split("## Open")[0].replace("0001", "0021"), encoding="utf-8")
            config = kit / "DecisionRoots.json"
            config.write_text('["App/Decisions"]', encoding="utf-8")
            index = base / "Project/README.md"
            previous = index.read_text(encoding="utf-8")
            link = "[Home](../../../../App/Decisions/ADR-EG-0021-home.md)"
            index.write_text(previous + "\n" + link, encoding="utf-8")
            require("Gate clock" in call(root, "search", "ADR-EG-0021"), "registered decision")
            duplicate = extra / "ADR-EG-0001-copy.md"
            duplicate.write_text(original, encoding="utf-8")
            require("Duplicate decision ID" in call(root, "search", "ADR-EG-0001", code=2), "duplicate ID")
            duplicate.unlink()
            call(root, "check")
            index.write_text(previous + "\n" + link[:-1] + "#missing)", encoding="utf-8")
            require("Missing heading" in call(root, "check", code=1), "registered heading")
            index.write_text(previous, encoding="utf-8")
            config.unlink()
            require(not json.loads(call(root, "search", "ADR-EG-0021", "--json")), "remove root")
            config.write_text('["../Outside"]', encoding="utf-8")
            call(root, "search", "Gate", code=2)
            config.unlink()
            task = kit / "Documentation/Tasks/Launch.md"
            task.write_text("---\naliases: OpeningDay\n---\n# Launch\n", encoding="utf-8")
            require("Launch" in call(root, "search", "ningDay"), "partial alias")
            task.unlink()
            require(not json.loads(call(root, "search", "ningDay", "--json")), "deleted task")
            history = kit / "Documentation/Archive"
            history.mkdir(exist_ok=True)
            (history / "Old.md").write_text("# ArchivedEntry\n", encoding="utf-8")
            require("ArchivedEntry" in call(root, "search", "ArchivedEntry", "--archive"), "archive")
            require(not json.loads(call(root, "search", "ArchivedEntry", "--json")), "archive isolation")
            for name, meta in (
                ("Private", "sensitivity: private"),
                ("Excluded", "retrieval: exclude"),
                ("Bad", "retrieval: uncertain"),
            ):
                (base / (name + ".md")).write_text(
                    f"---\n{meta}\n---\n# Syntheticterm\n", encoding="utf-8"
                )
            require("[]" in call(root, "search", "syntheticterm", "--json"), "excluded material leaked")
            (base / "Bad.md").write_text("[Broken](absent.md)", encoding="utf-8")
            call(root, "check", code=1)
            (base / "Bad.md").unlink()

        # Exercise stream mode locally, even when doctor runs without a p4d.
        imported = tmp / "Imported baseline"
        shutil.copytree(src, imported / "Agent Kit/Shared", copy_function=shutil.copyfile)
        init_args = ("init", "--profile", "perforce", "--name", "Shared Example", "--entry")
        call(imported, *init_args)
        call(imported, *init_args, "--apply")
        proposed = tmp / "description.txt"
        proposed.write_text("**Shared Example**\nAlex\n\n* Check a new note.\n", encoding="utf-8")
        handover = draft(imported).relative_to(imported).as_posix()
        options = (handover, "--description", proposed)
        message = call(imported, "check", "--submit", "--files", "Agent Kit/Shared/VERSION",
                       *options, code=1)
        require("Never submit read-only imported files" in message, "missing stream protection")
        call(imported, "check", "--submit", "--files", "Agent Kit/Project.md", *options)
        print("PASS imported paths remain protected")

        for profile in ("minimal", "git", "perforce"):
            root = tmp / ("Example " + profile)
            kit = root / "Agent Kit"
            root.mkdir()
            custom = b"# Team rules\r\n\r\nPreserve this line.\r\n"
            agent = root / "AGENTS.md"
            agent.write_bytes(custom)
            profile_args = ("--profile", profile, "--prefix", "EG", "--name", "Example Game")
            install(root, *profile_args)
            require(not kit.exists() and agent.read_bytes() == custom, "preview wrote files")
            installed = install(root, *profile_args, "--apply")
            require("previous conversations" in installed, "offer existing project recovery")
            require("previous conversations" not in update(root, "--apply"), "avoid repeated recovery prompts")
            call(root, "rules", "--verify")
            active = call(root, "rules")
            work = (kit / "Shared/Core/Work.md").read_text(encoding="utf-8")
            require(
                "Core/Work.md" in active
                and "cleanup" in active
                and "TestFiles.md" in work
                and (kit / "Shared/Core/TestFiles.md").is_file(),
                f"{profile} cannot find the test cleanup guidance",
            )
            require(agent.read_bytes().startswith(custom), "existing instructions changed")
            call(root, "check")
            require("0 file(s)" in update(root), "non-idempotent update")
            require(not (root / "Local").exists(), "root pollution")
            expose = root / ".agents/skills"
            require(not expose.exists(), "skill discovery must be opt-in")
            print(
                "PASS",
                profile,
                "preview, apply, preserve instructions, structural check and repeat update",
            )
            if profile == "minimal":
                inputs = kit / "RequiredFiles.json"
                inputs.write_text('["Dependencies/tool.txt"]', encoding="utf-8")
                require("Dependencies/tool.txt" in call(root, "check", code=1), "missing local dependency")
                fresh_copy = tmp / "Second workstation"
                shutil.copytree(root, fresh_copy)
                (root / "Dependencies").mkdir()
                (root / "Dependencies/tool.txt").write_text("portable", encoding="utf-8")
                call(root, "check")
                require("Dependencies/tool.txt" in call(root, "check", "--copy", fresh_copy, code=1),
                        "missing dependency on second machine")
                shutil.copytree(root / "Dependencies", fresh_copy / "Dependencies")
                call(root, "check", "--copy", fresh_copy)
                inputs.unlink()
                local_link = kit / "Documentation/Tasks/Local.md"
                local_link.write_text("[Machine](file:///C:/Local/report.txt)", encoding="utf-8")
                require("Local.md" in call(root, "check", code=1), "machine-local link")
                local_link.unlink()
                require(not (kit / "Shared/Modules/Cpp").exists(), "unselected module installed")
                rulefile = kit / "Shared/Studio.json"
                original = rulefile.read_bytes()
                rulefile.write_text('{"required":["cpp"]}', encoding="utf-8")
                require(
                    "studio requires cpp" in call(root, "rules", code=2), "studio conflict not surfaced"
                )
                rulefile.write_bytes(original)
                adr(root)
                print(
                    "PASS open questions, section-aware search, metadata filtering, broken-link detection"
                )
                c = config(root)
                c["localRules"] = [
                    {
                        "id": "shared-tests",
                        "when": "Editing a shared example",
                        "instruction": "Run the project check.",
                        "level": "required",
                    }
                ]
                replace(root, c)
                call(root, "check")
                require("Run the project check." in call(root, "rules"), "config not evaluated at runtime")
                c["rules"]["cpp"] = "required"
                replace(root, c)
                call(root, "configure", code=2)
                update(root, "--apply")
                require((kit / "Shared/Modules/Cpp/README.md").exists(), "enable C++ from master")
                c["rules"]["cpp"] = "off"
                replace(root, c)
                call(root, "configure", "--apply")
                require("Modules/Cpp" not in call(root, "rules"), "off rule still active")
                require(
                    (kit / "Documentation/ADRs/Project/ADR-EG-0001-clock.md").exists(), "upgrade lost ADR"
                )
                (kit / "Shared/Core/Work.md").write_text("Local edit", encoding="utf-8")
                update(root, "--apply", code=2)
                require((kit / "Shared/Core/Work.md").read_text() == "Local edit", "conflict discarded")
                print(
                    "PASS runtime policy, custom rule, module enable/disable, required/off, ownership conflicts"
                )
            if profile == "perforce":
                call(root, "check", "--submit", "--files", "source.cpp", code=1)
                c = config(root)
                c["startup"] = "automatic"
                replace(root, c)
                call(root, "configure", code=2)
                c.update(depot="//depot/Example", beforeSubmit="announce")
                replace(root, c)
                call(root, "configure", "--apply")
                call(root, "check")
                print(
                    "PASS invalid submission rejected, unpinned automatic policy refused, exact depot accepted"
                )
            if profile == "git" and shutil.which("git"):

                def git(*args, root=root):
                    return run(
                        root,
                        "git",
                        "-c",
                        "core.hooksPath=" + str(tmp / "no-hooks"),
                        "-c",
                        "user.email=kit@example.invalid",
                        "-c",
                        "user.name=Kit Fixture",
                        *args,
                    )

                git("init", "-q")
                note = draft(root)
                require(note.stem not in call(root, "feed", "list"), "Git draft shown")
                git("add", "--", str(note))
                git("commit", "-qm", "Initial local fixture")
                require(note.stem in call(root, "feed", "list"), "Git commit missed")
                print("PASS Git pending versus committed notes in an isolated repository")
                report = root / "Output/report.md"
                report.parent.mkdir()
                report.write_text("Local evidence", encoding="utf-8")
                (root / ".gitignore").write_text("Output/\n", encoding="utf-8")
                task = kit / "Documentation/Tasks/Delivery.md"
                task.write_text("[Report](../../../Output/report.md)", encoding="utf-8")
                call(root, "check")
                git("add", "--", "Agent Kit", "AGENTS.md", ".gitignore")
                before = git("ls-files", "--stage")
                task.write_text("Unstaged fix", encoding="utf-8")
                missing = call(root, "check", "--staged", code=1)
                require("Delivery.md" in missing and "Output/report.md" in missing, "missing staged evidence")
                require(before == git("ls-files", "--stage"), "staged check changed the index")
                task.write_text("[Report](Evidence.md)", encoding="utf-8")
                (task.parent / "Evidence.md").write_text("# Reviewed summary", encoding="utf-8")
                git("add", "--", "Agent Kit/Documentation/Tasks")
                call(root, "check", "--staged")
                require("Output/report.md" not in git("ls-files"), "ignored report was staged")
                print("PASS staged links, unstaged edits and ignored evidence")
        plain = tmp / "two readers"
        plain.mkdir()
        install(plain, "--apply")
        c = config(plain)
        c["rules"].update(inbox="required", handovers="required")
        replace(plain, c)
        update(plain, "--apply")
        one = draft(plain)
        require(
            (plain / "AGENTS.md").read_text(encoding="utf-8").count("<!-- Agent Kit begin -->") == 1,
            "duplicated bootstrap",
        )
        two = draft(plain, "Travel")
        require("Gate timing" not in call(plain, "search", "Gate timing"), "feed body searchable")
        call(plain, "feed", "show", one.stem)
        call(plain, "feed", "mark", "skipped", two.stem)
        call(plain, "feed", "mark", "read", one.stem, "unknown", code=2)
        output = call(plain, "feed", "list")
        require(one.stem in output and two.stem not in output, "out-of-order or failed acknowledgement")
        call(plain, "feed", "mark", "read", one.stem)
        require(not call(plain, "feed", "list").strip(), "handled notes still unread")
        require(
            "2 handovers" in call(plain, "feed", "list", "--summary", "--all", "--days", "90"),
            "digest incomplete",
        )
        require("skipped" in call(plain, "feed", "list", "--all", "--topic", "Travel"), "skip lost")
        env["LOCALAPPDATA"] = str(tmp / "second")
        require("2 handovers" in call(plain, "feed", "list", "--summary"), "state leaked across readers")
        require(one.exists() and two.exists(), "shared history moved")
        print(
            "PASS isolated readers, skipped vs read, partial batch protection, shared history, digest and topic filtering"
        )
        if opts.p4d:
            server = opts.p4d.resolve(strict=True)
            if '"' in str(server) or not server.is_file():
                raise ValueError("Use the path to a trusted p4d binary.")
            db = tmp / "server"
            db.mkdir()
            fixture_id = "agent-kit-" + secrets.token_hex(16)
            (db / "server.id").write_text(fixture_id + "\n", encoding="ascii")
            project = tmp / "p4 project"
            project.mkdir()
            port = f'rsh:"{server.as_posix()}" -r "{db.as_posix()}" -L log -J journal -i'
            env.update(
                P4PORT=port,
                P4USER="kit_reader",
                P4CLIENT="kit_fixture",
                P4CONFIG="agent-kit-isolated-config",
                P4ENVIRO=str(tmp / "enviro"),
                P4TICKETS=str(tmp / "tickets"),
                P4TRUST=str(tmp / "trust"),
            )

            def perforce(*args, data=None):
                return run(
                    project, "p4", "-p", port, "-c", "kit_fixture", "-u", "kit_reader", *args, data=data
                )

            # Some versions hide the server root until login. Bind both clients to this
            # one-use database before provisioning its first local account.
            identity = json.loads(perforce("-ztag", "-Mj", "info", "-s"))
            require(identity.get("ServerID") == fixture_id, "temporary server ID")
            default_info = json.loads(run(project, "p4", "-ztag", "-Mj", "info", "-s"))
            require(default_info.get("ServerID") == fixture_id, "temporary client connection")
            if not identity.get("serverRoot"):
                credential = "Kit-A9!" + secrets.token_hex(24)
                perforce("passwd", data=(credential + "\n") * 2)
                perforce("login", data=credential + "\n")
            for info in (
                perforce("-ztag", "-Mj", "info", "-s"),
                run(project, "p4", "-ztag", "-Mj", "info", "-s"),
            ):
                require(Path(json.loads(info).get("serverRoot", "")).resolve() == db, "temporary server identity")
            spec = (
                "Client: kit_fixture\nOwner: kit_reader\nRoot: "
                + str(project)
                + "\nView:\n\t//depot/Example/... //kit_fixture/...\n"
            )
            perforce("client", "-i", data=spec)
            install(project, "--profile", "perforce", "--name", "Example Game", "--apply")
            cfg = config(project)
            cfg.update(depot="//depot/Example")
            replace(project, cfg)
            call(project, "configure", "--apply")
            change = perforce(
                "change",
                "-i",
                data="Change: new\nDescription:\n\t**Example Game**\n\tAlex\n\t\n\t* Example update.\n",
            )
            number = re.search(r"Change (\d+)", change)[1]
            perforce("add", "-c", number, "AGENTS.md", "Agent Kit/Handovers/README.md")
            call(project, "check", "--change", number, code=1)
            demo = draft(project)
            perforce("add", "-c", number, str(demo))
            call(project, "check", "--change", number)
            manifest = project / "Agent Kit/RequiredFiles.json"
            manifest.write_text('["Plugins/Example.txt"]', encoding="utf-8")
            dependency = project / "Plugins/Example.txt"
            dependency.parent.mkdir()
            dependency.write_text("Project dependency", encoding="utf-8")
            perforce("add", "-c", number, str(manifest))
            missing = call(project, "check", "--change", number, code=1)
            require("Plugins/Example.txt" in missing, "local dependency absent from changelist")
            perforce("add", "-c", number, str(dependency))
            call(project, "check", "--change", number)
            drafts = call(project, "feed", "list")
            require(not drafts.strip(), "pending Perforce handover announced: " + drafts)
            newer = perforce("change", "-i", data="Change: new\nDescription:\n\tUnrelated.\n")
            other = re.search(r"Change (\d+)", newer)[1]
            perforce("add", "-c", other, "Agent Kit/Project.md")
            perforce("submit", "-c", other)
            perforce("submit", "-c", number)
            actual = json.loads(perforce("-ztag", "-Mj", "files", str(demo) + "#1"))["change"]
            require(
                actual != number and "CL-" + actual in call(project, "feed", "list"),
                "renumbered CL identity",
            )
            gaps = call(project, "feed", "gaps")
            require("CL-" + other in gaps and "CL-" + actual not in gaps, "manual submission audit")
            call(project, "feed", "mark", "skipped", demo.stem)
            require(not call(project, "feed", "list").strip(), "skipped note still present")
            print(
                "PASS isolated Perforce pending checks, required handover, renumbered submit, manual gap, local skip"
            )
        else:
            print("SKIP Perforce integration. Supply --p4d PATH to test with an isolated server.")
    print("All selected checks passed.")
