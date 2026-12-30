"""Run in the doctor's disposable Unreal project, never a real project."""
import json
import re


def exercise(root, call, require):
    kit = root / "Agent Kit"
    settings = kit / "Project.json"
    original = settings.read_bytes()
    cfg = json.loads(original)
    source = root / "Source/Game"
    source.mkdir(parents=True)
    header = source / "Labels.h"
    paths = ("--files", "Source/Game/Labels.h")
    guide = "Modules/Unreal/Architecture.md"
    startup = call(root, "rules")
    require(guide in startup and "most general verified example" in startup
            and "developer's own" in startup, "design guidance missing")
    for term, topic in (("activatable", "Scene activation"), ("Observer", "Scene activation"),
                        ("scene transition without a manager", "Developer justification"),
                        ("OnCompleteSceneTransition", "Scene activation"), ("factory", "Creation"),
                        ("state", "Cancellation"), ("Blueprint", "Blueprint dispatch")):
        hit = json.loads(call(root, "search", term, "--json"))[0]
        require(hit["heading"].startswith(topic) and hit["section"] == "guidance", "bad design route " + term)
    for query, symbol in (
        ("Show the right labels when visitors move between scenes", "domain manager"),
        ("Mediator", "Mediator"),
        ("factory", "factory"),
        ("Group markers in the Outliner", "KeepWorldTransform"),
        ("Cross-domain interfaces", "pawn interface"),
        ("Wait until the next scene is ready to navigate", "input readiness"),
        ("Blueprint override", "BlueprintNativeEvent"),
    ):
        hits = json.loads(call(root, "search", query, "--json"))
        require(any(symbol in hit.get("example", "") and hit["document"] == "supporting"
                    for hit in hits), "missing concrete example for " + query)
    require("domain manager" in call(root, "search", "domain manager"),
            "missing plain-text example")
    require(not json.loads(call(root, "search", "ADR-EG-9999 Observer", "--json")),
            "a design example masked a missing decision")
    header.write_text('#include "Labels.generated.h"\n#include "Late.h"\n', encoding="utf-8")
    require("WARN" in call(root, "lint", *paths), "recommended lint blocked or hidden")
    del cfg["rules"]["architecture"]
    settings.write_text(json.dumps(cfg), encoding="utf-8")
    require(guide not in call(root, "rules"), "implicit adoption")
    call(root, "lint", *paths, code=2)
    cfg["rules"]["architecture"] = "required"
    settings.write_text(json.dumps(cfg), encoding="utf-8")
    require("generated-last" in call(root, "lint", *paths, code=1), "generated order")
    require("generated-last" in call(root, "check", "--submit", *paths, code=1), "submit did not lint")
    call(root, "lint", "--files", "../Outside.h", code=2)
    call(root, "lint", "--files", "Source/Absent.h", code=2)
    excluded = call(root, "lint", "--files", "Source/Vendor/Third.cpp", "Other/External.cpp")
    require(excluded.count("SKIP") == 2 and "inspected 0" in excluded, "vendor coverage")
    good = ('#include "Labels.generated.h"\n// #include "Late.h"\n'
            '/*\n#include "Late.h"\n*/\nconst char* s = R"tag(\n#include "Late.h"\n)tag";\n'
            'Super::Update_Implementation();\n// Widget->Show_Implementation();\n')
    header.write_text(good, encoding="utf-8")
    require("REVIEW" not in call(root, "lint", *paths), "parent or literal false positive")
    header.write_text(good + "Widget->Show_Implementation();\nEvent.AddUniqueDynamic(this, Handler);\n",
                      encoding="utf-8")
    output = call(root, "lint", *paths)
    require("dispatch" in output and "observer" in output, "review signals missing")
    header.write_text(good + "Mode->OnCompleteSceneTransition.AddUniqueDynamic(this, Handler);\n"
                      "Item->AttachToActor(this, Rules);\n", encoding="utf-8")
    output = call(root, "lint", *paths)
    require("REVIEW" in output and "scene-owner" in output and "attachment" in output,
            "missing GameMode or Outliner review")
    require(output.count("REVIEW") == 2, "duplicate review for the same subscription")
    header.write_text(good + '// Mode->OnStartSceneTransition.AddDynamic(this, Handler);\n'
                      'const char* a = "AttachToActor(this, Rules)";\n', encoding="utf-8")
    require("REVIEW" not in call(root, "lint", *paths), "comment or literal triggered ownership review")
    override = kit / "Extensions/Architecture.json"
    override.parent.mkdir(exist_ok=True)
    rule = dict(id="runtime-ui", revision=1, under="Source/Game", header="Editor/Panel.h", overridable=True)
    policy = dict(schema=1, sourceRoots=["Source/Game"], forbiddenIncludes=[rule], formatter="project")
    override.write_text(json.dumps(policy), encoding="utf-8")
    require("Formatter not run" in call(root, "lint", *paths, code=1), "missing formatter passed")
    call(root, "lint", *paths, "--project-formatter", code=2)
    policy.update(formatter="manual")
    override.write_text(json.dumps(policy), encoding="utf-8")
    header.write_text('#include "Editor/Panel.h"\n', encoding="utf-8")
    require("runtime-ui" in call(root, "lint", *paths, code=1), "dependency rule missed")
    key = "ADR-EG-0020"
    policy["exceptions"] = [key]
    override.write_text(json.dumps(policy), encoding="utf-8")
    decisions = kit / "Documentation/ADRs/Project"
    path = decisions / (key + "-trial.md")
    decision = """---
type: decision
kind: architecture exception
status: accepted
authority: canonical
retrieval: normal
project: Example Game
scope: Source/Game/Labels.h
rule: runtime-ui
rule-revision: 1
owner: Alex
approved-by: Morgan
approved: 2000-01-01
approval-source: Design meeting
expires: 2999-01-01
evidence: Tested both hosts
summary: Trial
updated: 2026-01-01
---
# ADR-EG-0020. Temporary trial

## Developer justification

- Developer: Alex Example
- Date: 2000-01-01
- Source: Test review 20, comment 4
- Standard: Isolate the editor header in the adapter.
- Choice: Keep the old include in the transitional header.

> The public header still exports the type for the old host. Moving it now breaks existing builds.
"""
    path.write_text(decision.split("## Developer justification")[0], encoding="utf-8")
    require("Developer justification" in call(root, "lint", *paths, code=2),
            "reviewer approval alone excused a missing developer decision")
    path.write_text(decision, encoding="utf-8")
    unapproved = call(root, "lint", *paths, code=2)
    digest = re.search(r"Digest ([0-9a-f]{64})", unapproved)
    require(digest, "must require an external approval")
    approvals = root.parent / "test-approvals.json"
    approvals.write_text(json.dumps({key: digest[1]}), encoding="utf-8")
    approved = (*paths, "--approvals", approvals)
    require("EXCEPTION" in call(root, "lint", *approved), "verified scoped exemption missed")
    sibling = source / "Other.h"
    sibling.write_bytes(header.read_bytes())
    call(root, "lint", "--files", "Source/Game/Other.h", "--approvals", approvals, code=1)
    for changed in (decision.replace("accepted", "proposed"), decision.replace("2999", "2001"),
                    decision.replace("trial", "new scope"), decision + "\n## Open. Change this?\n"):
        path.write_text(changed, encoding="utf-8")
        call(root, "lint", *approved, code=2)
    path.write_text(decision, encoding="utf-8")
    rule["overridable"] = False
    override.write_text(json.dumps(policy), encoding="utf-8")
    call(root, "lint", *approved, code=2)
    scene_decisions(root, call, require, override, path, cfg, settings)
    path.unlink()
    override.unlink()
    odr = decisions / "ODR-EG-0021-design.md"
    odr.write_text("---\nstatus: open\n---\n# ODR-EG-0021. Which design?\n", encoding="utf-8")
    require("Open question needs" in call(root, "check", code=1), "missed independent question")
    require(odr.name in call(root, "search", "ODR-EG-0021"), "ODR exact lookup")
    odr.unlink()
    settings.write_bytes(original)
    print("PASS design routing, source ownership, formatter coverage, dependency exceptions and open questions")


def scene_decisions(root, call, require, override, path, cfg, settings):
    """One member class can have 100 instances. Use a declared role, never a class-name guess."""
    member, other, manager = ("Source/Game/Label.cpp", "Source/Game/Badge.cpp", "Source/Game/Group.cpp")
    binding = "Mode->OnCompleteSceneTransition.AddUniqueDynamic(this, Handler);\n"
    for rel in (member, other, manager):
        (root / rel).write_text(binding, encoding="utf-8")
    cfg["rules"]["architecture"] = "recommended"
    settings.write_text(json.dumps(cfg), encoding="utf-8")
    policy = dict(schema=1, sceneMemberFiles=[member, other])
    override.write_text(json.dumps(policy), encoding="utf-8")
    args = ("--files", member)
    require("REVIEW" in call(root, "lint", "--files", manager), "ordinary manager binding blocked")
    require("developer's own justification" in call(root, "lint", *args, code=1), "unexplained bypass")
    require("scene-owner" in call(root, "check", "--submit", *args, code=1), "preflight skipped decision")
    (root / member).write_text("Manager->Register(this);\n", encoding="utf-8")
    call(root, "lint", *args)
    (root / member).write_text(binding, encoding="utf-8")
    policy["exceptions"] = ["ADR-EG-0020"]
    override.write_text(json.dumps(policy), encoding="utf-8")
    reason = "This fixture must measure the cost of 100 independent bindings. A single manager would remove the condition being measured."
    record = """---
type: decision
kind: architecture deviation
status: accepted
authority: canonical
retrieval: normal
owner: Domain lead
project: Example Game
rule: scene-owner
rule-revision: 1
scope: Source/Game/Label.cpp
expires: 2999-01-01
updated: 2026-01-01
evidence: Synthetic streaming fixture
summary: Trial for 100 actors
---
# ADR-EG-0020. Streaming trial

## Developer justification

- Developer: Jules Example
- Date: 2026-01-01
- Source: Test review 43, comment 5
- Standard: The manager observes the scene transition.
- Choice: Each marker listens directly.

> """ + reason + "\n"
    topic = path.parent / "README.md"
    original = topic.read_bytes()
    with topic.open("a", encoding="utf-8") as f:
        f.write(f"\n[Decision]({path.name})\n")
    for missing in ("", "B", "I choose option B", "approved", "faster", "It's faster",
                    "Each marker listens directly.", "<developer's reason>"):
        path.write_text(record.replace(reason, missing), encoding="utf-8")
        call(root, "lint", *args, code=2)
        require("developer decision" in call(root, "check", code=1), "incomplete decision passed")
    for bad in (record.replace("Jules Example", "Agent"), record.replace("Source: Test review 43, comment 5", "Source: TBD"),
                record.replace("status: accepted", "status: proposed"), record.replace("2999", "2001"),
                record.replace("revision: 1", "revision: 2"), record.replace("Example Game", "Another Game")):
        path.write_text(bad, encoding="utf-8")
        call(root, "lint", *args, code=2)
    path.write_text(record, encoding="utf-8")
    call(root, "check")
    note = root / "Agent Kit/Handovers/20261228-000000000004.md"
    note.write_text("# Review actor trial\nAuthor: Jules Example\nDate: 2026-12-28\nTopics: Test\n"
                    "Summary: Test fixture\nCovers: self\n\nSynthetic trial only.\n", encoding="utf-8")
    description = root.parent / "scene-description.txt"
    description.write_text("**Example Game**\nJules Example\n\n* Exercise the synthetic actor trial.\n", encoding="utf-8")
    call(root, "check", "--submit", *args, path.relative_to(root).as_posix(),
         topic.relative_to(root).as_posix(), note.relative_to(root).as_posix(),
         override.relative_to(root).as_posix(), "--description", description)
    note.unlink()
    result = call(root, "lint", *args)
    require("ADR-EG-0020" in result and "Jules Example" in result, "lost attribution")
    require("ADR-EG-0020" in call(root, "search", "Jules Example"), "developer not searchable")
    call(root, "lint", "--files", other, code=1)
    scoped_reviews(root, call, require, path, record, reason, args)
    topic.write_bytes(original)
    print("PASS 100-actor decision, developer attribution, choice-only rejection and sibling isolation")


def scoped_reviews(root, call, require, path, record, reason, args):
    def report(stream=None, code=0):
        options = ("--workstream", stream) if stream else ()
        result = call(root, "standards", "--json", *options, code=code)
        return json.loads(result) if not code else result

    def write(dest, text):
        dest.write_text(text, encoding="utf-8")

    # Matching explanations in different uses warrant discussion, never an automatic exemption.
    first = record.replace("rule: scene-owner", "workstream: Scenes\nfeature: Markers\nrule: scene-owner")
    write(path, first)
    call(root, "lint", *args, code=1)
    call(root, "lint", *args, "--workstream", "Audio", code=1)
    call(root, "lint", *args, "--workstream", "Scenes")
    second_path = path.with_name("ADR-EG-0022-second.md")
    second = first.replace("0020", "0022").replace("Label.cpp", "Badge.cpp").replace("comment 5", "comment 6")
    for before, after in (("Scenes", "Audio"), ("Markers", "Routes"), ("Example Game", "Another Game"),
                          ("comment 6", "comment 5"), ("Badge.cpp", "Label.cpp"),
                          ("Each marker listens directly.", "Use one batch per cell."),
                          (reason, "These actors outlive their previous manager during travel."),
                          ("status: accepted", "status: proposed"), ("2999", "2001"),
                          ("rule-revision: 1", "rule-revision: 2"), ("retrieval: normal", "retrieval: exclude")):
        write(second_path, second.replace(before, after))
        require(not report()["reviews"], f"unrelated decisions grouped by {before}")
    write(second_path, second)
    review = report("Scenes")["reviews"][0]
    require(review["count"] == 2 and review["uses"][0]["reason"] == reason, "lost repeated evidence")
    require(not report("Audio")["reviews"], "review leaked to sibling")
    require("TEAM REVIEW" in call(root, "lint", *args, "--workstream", "Scenes"), "no repeat prompt")
    topic = path.parent / "README.md"
    with topic.open("a", encoding="utf-8") as f:
        f.write(f"\n[Second decision]({second_path.name})\n")
    require("TEAM REVIEW" in call(root, "check"), "a repeat should prompt review without blocking")
    require("TEAM REVIEW" not in call(root, "lint", "--files", "Source/Game/Group.cpp"), "unrelated review")
    require("Synthetic streaming fixture" in call(root, "standards", "--workstream", "Scenes"), "lost evidence")
    call(root, "lint", "--files", "Source/Game/Badge.cpp", "--workstream", "Scenes", code=1)
    third_path = path.with_name("ADR-EG-0023-third.md")
    write(third_path, second.replace("0022", "0023").replace("Badge.cpp", "Pin.cpp").replace("comment 6", "comment 7"))
    require(report()["reviews"][0]["count"] == 3, "third case did not extend the same review")
    third_path.unlink()
    write(path, first.replace("feature:", "choice-key: direct\nreason-key: measure\nfeature:"))
    write(second_path, second.replace("feature:", "choice-key: direct\nreason-key: measure\nfeature:")
          .replace(reason, "Measuring per-object callbacks needs individual listeners."))
    require(report()["reviews"][0]["count"] == 2, "explicit match keys ignored")
    second_path.unlink()
    write(path, record)

    def effective(stream=None):
        return report(stream)["standards"][0]["effective"]["id"]

    require(effective() == "ADR-ASL-0023", "missing company guidance")
    project = record.replace("architecture deviation", "architecture standard").replace("ADR-EG-0020", "ADR-EG-0022")
    project = project.replace("scope: Source/Game/Label.cpp",
                              "scope-level: project\nscope: Example Game\nparent: ADR-ASL-0023\n"
                              "parent-revision: 1\noverridable: yes\napproval-source: Trial review")
    stream = project.replace("ADR-EG-0022", "ADR-EG-0023").replace("ADR-ASL-0023", "ADR-EG-0022")
    stream = stream.replace("scope-level: project", "scope-level: workstream\nworkstream: Scenes")
    write(second_path, project)
    write(third_path, stream)
    require(effective("Scenes") == "ADR-EG-0023" and effective("Audio") == "ADR-EG-0022"
            and effective() == "ADR-EG-0022", "scope order or sibling isolation")
    write(third_path, stream.replace("status: accepted", "status: proposed"))
    require(effective("Scenes") == "ADR-EG-0022", "proposal overrode project")
    write(third_path, stream.replace("parent-revision: 1", "parent-revision: 2"))
    report("Scenes", code=2)
    require(effective("Audio") == "ADR-EG-0022", "one conflict affected a sibling")
    write(third_path, stream)
    write(second_path, project.replace("overridable: yes", "overridable: no"))
    report("Scenes", code=2)
    write(second_path, project)
    write(third_path, project.replace("ADR-EG-0022", "ADR-EG-0023"))
    report(code=2)
    third_path.unlink()
    second_path.unlink()
    print("PASS scoped standards, fixed and stale parents, repeated reasons, duplicates and sibling isolation")
