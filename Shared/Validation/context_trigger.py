"""Trusted server-side change-content entry point. Deploy outside the writable depot."""
import argparse
from pathlib import Path
import re
import sqlite3
import subprocess
import sys
import tempfile

SHARED = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(SHARED / rel) for rel in ("Tools", "Installer", "Validation")]

import delivery_context as delivery


def validate(cwd, depot, change, *, owner=None):
    if not re.fullmatch(r"//[\w.-]+(?:/[\w. -]+)+",depot) or change<=0 or ".." in depot:
        raise ValueError("Provide a trusted project depot prefix and positive change number.")
    prefix=depot+"/"
    incoming=delivery.p4(cwd,"files",prefix+"...@="+str(change))
    if not incoming or any(not item["depotFile"].startswith(prefix) for item in incoming):
        raise ValueError("Cannot identify incoming files.")
    actions={row["depotFile"][len(prefix):]:row["action"] for row in incoming}
    if any("delete" in action and path in ("Agent Kit/Components.json","Agent Kit/Ownership.json")
           for path,action in actions.items()):
        raise ValueError("Review ownership changes with the maintainer first.")
    with tempfile.TemporaryDirectory(prefix="Kit-trigger-") as tmp:
        view=delivery.materialize(cwd,Path(tmp).resolve(),depot,actions,change)
        if owner and delivery.read_owner(view)["id"]!=owner:
            raise ValueError("Wrong project identity.")
        delivery.verify_tree(view,list(actions),partial=True)


if __name__=="__main__":
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--depot",required=True)
    cli.add_argument("--owner",required=True)
    cli.add_argument("change",type=int)
    a=cli.parse_args()
    try:
        validate(Path.cwd(),a.depot,a.change,owner=a.owner)
    except (OSError,ValueError,KeyError,TypeError,sqlite3.Error,subprocess.SubprocessError) as exc:
        print("Submission blocked:",exc)
        sys.exit(1)
