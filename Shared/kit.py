"""Agent Kit. No third-party imports or repository writes on startup."""

import argparse
import subprocess
import sys
from pathlib import Path

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE / "Tools"))


def main():
    from policy import load, render, verify_start, support

    parser = argparse.ArgumentParser(description="Agent Kit · use COMMAND --help for options")
    parser.add_argument(
        "command",
        choices=["init", "install", "setup", "update", "configure", "rules", "check", "search",
                 "feed", "doctor", "version", "context", "handover", *(support.COMMANDS if support else ())],
    )
    if len(sys.argv) < 2:
        parser.print_help()
        return
    cmd = parser.parse_args(sys.argv[1:2]).command
    args = sys.argv[2:]
    if cmd == "version":
        print((HERE / "VERSION").read_text().strip())
        return
    if cmd in ("init", "install", "setup", "update", "configure"):
        sys.path.insert(0, str(HERE / "Installer"))
        from deploy import deploy

        return deploy(HERE, cmd, args)
    if support and cmd in support.COMMANDS:
        sys.path.insert(0, str(HERE / "Installer"))
        sys.path.insert(0, str(HERE / "Validation"))
        return support.dispatch(HERE, cmd, args)
    if cmd == "doctor":
        sys.path.insert(0, str(HERE / "Validation"))
        from tests_kit import suite

        return suite(HERE, args)
    kit = HERE.parent
    c = load(kit / "Project.json")
    if cmd == "rules":
        p = argparse.ArgumentParser(description="Show active instructions for the project")
        p.add_argument(
            "--verify", action="store_true", help="Check the startup page without printing it again"
        )
        opt = p.parse_args(args)
        verify_start(HERE, c)
        if not opt.verify:
            print(render(c, kit))
        return
    if cmd == "check":
        sys.path.insert(0, str(HERE / "Validation"))
        sys.path.insert(0, str(HERE / "Installer"))
        from audit import check

        return check(kit, c, args)
    verify_start(HERE, c)
    if cmd in ("context", "handover", "search"):
        sys.path.insert(0, str(HERE / "Installer"))
        sys.path.insert(0, str(HERE / "Validation"))
    if cmd == "context":
        from contexts import run
        return run(kit, c, args)
    if cmd == "handover":
        from transfer import run
        return run(kit, args)
    if cmd == "search":
        if c["rules"]["search"] == "off":
            raise ValueError("Search is off. Use the documentation indexes.")
        sys.path.insert(0, str(HERE / "Modules/Search"))
        from find_context import run

        return run(kit, args, hint_for=support.search_hint(c) if support else None)
    if cmd == "feed":
        if c["rules"]["handovers"] == "off":
            raise ValueError("Handovers are off.")
        sys.path.insert(0, str(HERE / "Modules/Handovers"))
        from feed import run

        return run(kit, c, args)


if __name__ == "__main__":
    try:
        sys.exit(main())
    except EOFError:
        print("Confirmation required. Preview first, then use --apply for unattended setup.", file=sys.stderr)
        sys.exit(2)
    except (OSError, ValueError, TypeError, KeyError, subprocess.SubprocessError) as exc:
        print(f"Agent Kit: {exc}", file=sys.stderr)
        sys.exit(2)
