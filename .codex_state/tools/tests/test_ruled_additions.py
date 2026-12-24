"""The ruled addition (HQ 2026-12-17 ruling 1): a class change Salatiel or HQ rules on its merits, opt-in. Its row in
rules/ruled_additions.md cites the ruling by date, the off-proof (the compiled catalog identical with it off, by digest
compare) and the check that shows it on; the tracker marker lists its numbers; the header names it."""
import json
import sys

import pytest

from conftest import TOOLS

sys.path.insert(0, str(TOOLS))
sys.path.insert(0, str(TOOLS.parent))
import gen_migration_order as generator  # noqa: E402
import records  # noqa: E402
import review_class as rc  # noqa: E402
import ruled_addition as ra  # noqa: E402

HEADER = "# Puppet 8 migration: release-0.9.10 manifest, plus ruled addition #1 (rules/ruled_additions.md): opt-in x."


def test_the_marker_parses_and_round_trips():
    e = generator.parse_tracker_line("p8cls Done [from: release-0.9.10; local changes: #3; ruled additions: #1, #2]")
    assert e.local_change == "#3" and e.ruled_addition == "#1, #2"
    text = "p8cls Done [from: release-0.9.10]\n"
    out = records.tracker_text(text, "p8cls", "release-0.9.10", "", "", "#3", "#1")
    assert out == "p8cls Done [from: release-0.9.10; local changes: #3; ruled additions: #1]\n"


def test_the_marker_is_generated_and_never_loses_a_number():
    assert records.ruled_marker("p8cls", "", [1, 2]) == "#1, #2"
    assert records.ruled_marker("p8cls", "#1", [1, 2]) == "#1, #2"
    with pytest.raises(SystemExit, match="no longer gives the class"):
        records.ruled_marker("p8cls", "#1, #2", [1])


def fixture(tmp_path, ruling="HQ 2026-12-17 ruling 1", off=None, on=None, record=None, results=None):
    state = tmp_path / "state"
    (state / "diagnosis" / "ruled_additions").mkdir(parents=True)
    off = off or "IDENTICAL (diagnosis/ruled_additions/p8cls.c1.txt)"
    on = on or "chk-on (variant on): PASS on (results/p8cls/20261217T100000Z-author: ok)"
    path = tmp_path / "ruled_additions.md"
    path.write_text("| # | class | the addition | ruling | off | on | review | date |\n|---|---|---|---|---|---|---|---|\n"
                    f"| 1 | p8cls | x | {ruling} | {off} | {on} | pending | 2026-12-17 |\n")
    if record is not False:
        (state / "diagnosis" / "ruled_additions" / "p8cls.c1.txt").write_text(
            record or "class: p8cls\nbefore: c0\nafter: c1\nRULED_ADDITION_OFF p8cls: IDENTICAL\n")
    rdir = tmp_path / "results" / "p8cls"
    rdir.mkdir(parents=True)
    for name, (runner, passed) in (results or {"20261217T100000Z-author": ("c1", True)}).items():
        (rdir / f"{name}.json").write_text(json.dumps({"runner": runner, "applied": [], "variants": [
            {"name": "on", "applied": [{"id": "chk-on", "passed": passed}]}]}))
    return dict(path=path, results=tmp_path / "results", state=state)


def test_a_complete_ruled_addition_is_accepted(tmp_path):
    f = fixture(tmp_path)
    assert rc.ruled_addition_problems("p8cls", ["m.pp"], HEADER, changed=lambda r, x: False, **f) == []
    assert rc.ruled_addition_numbers("p8cls", f["path"]) == [1]


@pytest.mark.parametrize("kw, changed, message", [
    (dict(ruling="HQ's ruling on the report"), False, "not cited by date"),
    (dict(off="the catalog is the same"), False, "names no digest compare"),
    (dict(record=False), False, "does not exist"),
    (dict(record="after: c1\nRULED_ADDITION_OFF p8cls: DIFFERS (2 difference(s))\n"), False, "does not show"),
    (dict(), True, "changed since its digest compare"),
    (dict(on="chk-on (variant on): PASS on: pending"), False, "names no passing check"),
    (dict(results={"20261217T100000Z-author": ("c1", False)}), False, "did not pass in"),
])
def test_a_ruled_addition_missing_a_proof_is_refused(tmp_path, kw, changed, message):
    f = fixture(tmp_path, **kw)
    problems = rc.ruled_addition_problems("p8cls", ["m.pp"], HEADER, changed=lambda r, x: changed, **f)
    assert any(message in p for p in problems), problems


def test_the_header_must_name_the_addition(tmp_path):
    f = fixture(tmp_path)
    problems = rc.ruled_addition_problems("p8cls", ["m.pp"], "# Puppet 8 migration: validated unchanged.",
                                          changed=lambda r, x: False, **f)
    assert any("header does not name it" in p for p in problems)


def test_the_digest_compare_finds_added_removed_and_changed_resources():
    before = "RESOURCE_DIGEST File[/a] module:p sha256:1\nRESOURCE_DIGEST File[/b] module:p sha256:2\n"
    assert ra.compare(before, before) == []
    after = "RESOURCE_DIGEST File[/a] module:p sha256:9\nRESOURCE_DIGEST Firewall[201 x] module:p sha256:3\n"
    assert ra.compare(before, after) == ["added Firewall[201 x]", "removed File[/b]", "changed File[/a]"]
    assert ra.compare(before, "COMPILE_FAILED: x\n")[0].startswith("compile: before ok, after FAILED")


def test_the_deploy_override_is_for_compile_only():
    text = (TOOLS / "test_class.sh").read_text()
    assert 'P8_DEPLOY_SRC is for --compile-only only' in text and '"${src}/"' in text


def test_a_required_parameter_unset_on_both_sides_is_no_difference():
    # rsyslog_client's target has no default: its --defaults compile fails before and after alike (2026-12-24)
    fail = ("Error: Evaluation Error: Error while evaluating a Function Call, Class[Infra_populi::Rsyslog_client]: "
            "expects a value for parameter 'target' (file: x.pp)\nCOMPILE_FAILED\n")
    assert ra.required_unset(fail) == ["target"]
    assert ra.compare(fail, fail) == []
    # an addition that makes a parameter required shows: one side compiles, or other parameters are named
    ok = "RESOURCE_DIGEST File[/a] module:infra_populi sha256:1\n"
    assert ra.compare(ok, fail)[0] == "compile: before ok, after FAILED"
    other = fail.replace("'target'", "'port'")
    assert ra.compare(fail, other)[0] == "compile: before FAILED, after FAILED"
    # a failure for another reason is still a difference
    broken = "Error: Could not parse for environment production\nCOMPILE_FAILED\n"
    assert ra.compare(broken, broken) == ["compile: before FAILED, after FAILED"]
