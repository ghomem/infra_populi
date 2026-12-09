"""unreachable_arms.py (HQ 2026-12-09 (2) ruling 2): an arm no lab node kind takes, recorded with its Phase 5 backlog
row, is "recorded unreachable" (os_branches) and founds the coverage entry `unreachable` (review_coverage); a record
never hides an arm a lab kind takes."""
import sys

import pytest
import yaml

from conftest import TOOLS

sys.path.insert(0, str(TOOLS))
import os_branches as ob  # noqa: E402
import review_coverage as rc  # noqa: E402
import unreachable_arms  # noqa: E402
from test_os_branches import KINDS, MANIFEST, TEMPLATE, set_with, status  # noqa: E402

BACKLOG = "| # | change |\n|---|---|\n| 7 | remove the dead case |\n"


@pytest.fixture
def record(tmp_path, monkeypatch):
    backlog = tmp_path / "backlog.md"
    backlog.write_text(BACKLOG)
    monkeypatch.setattr(unreachable_arms, "BACKLOG", backlog)
    empty = tmp_path / "none.yml"
    empty.write_text("[]\n")
    monkeypatch.setenv(unreachable_arms.ENV, str(empty))  # no record until a test writes one

    def write(lines, row=7, cls="p8test_osb"):
        path = tmp_path / "arms.yml"
        path.write_text(yaml.safe_dump([{"class": cls, "path": "manifests/p8test_osb.pp", "lines": lines,
                                         "reason": "an empty arm", "backlog_row": row, "ruling": "HQ x"}]))
        monkeypatch.setenv(unreachable_arms.ENV, str(path))
        return path
    return write


@pytest.fixture
def synthetic(monkeypatch):
    monkeypatch.setattr(ob, "class_files", lambda cls: (None, [("manifests/p8test_osb.pp", MANIFEST),
                                                               ("templates/p8test/unit.erb", TEMPLATE)]))


def arm_lines(rows, line, label):
    return next(r["lines"] for r in rows if r["line"] == line and r["arm"].startswith(label))


def test_a_recorded_arm_no_kind_takes_is_recorded_unreachable(synthetic, record):
    kinds = {k: v for k, v in KINDS.items() if k != "rhel9"}  # no RedHat kind: the RedHat arm is taken by none
    rows = ob.coverage("p8test_osb", set_with([], []), kinds=kinds)
    assert status(rows, 3, "if $os_family")[0] == "taken on no lab node kind"
    record(arm_lines(rows, 3, "if $os_family"))
    st = status(ob.coverage("p8test_osb", set_with([], []), kinds=kinds), 3, "if $os_family")[0]
    assert st == "recorded unreachable (HQ x; Phase 5 backlog row 7; rules/unreachable_arms.yml)"


def test_a_record_never_hides_an_arm_a_lab_kind_takes(synthetic, record):
    rows = ob.coverage("p8test_osb", set_with([], []), kinds=KINDS)
    record(arm_lines(rows, 3, "if $os_family"))  # rhel9 takes it
    assert status(ob.coverage("p8test_osb", set_with([], []), kinds=KINDS), 3, "if $os_family")[0] == "NOT COVERED"


def test_a_record_needs_an_existing_backlog_row(record):
    record("3-4", row=99)
    with pytest.raises(ValueError, match="Phase 5 backlog row 99 does not exist"):
        unreachable_arms.load()


def test_the_repository_record_is_well_formed():
    rows = unreachable_arms.load(unreachable_arms.RECORD)
    assert [(r["class"], r["lines"]) for r in rows] == [("sysmon_base", "13-15")]


def test_the_coverage_entry_unreachable_needs_the_tools_status(monkeypatch):
    items = {"branch manifests/p8test.pp:13-15": {"list": "branch", "arm": "default", "taken_on": [],
                                                  "status": "recorded unreachable (HQ x; Phase 5 backlog row 7; ...)",
                                                  "leads": []},
             "branch manifests/p8test.pp:5-7": {"list": "branch", "arm": "else", "taken_on": [],
                                                "status": "taken on no lab node kind", "leads": []}}
    monkeypatch.setattr(rc, "items", lambda cls, data, platform=None: items)
    monkeypatch.setattr(rc, "_run_kinds", lambda data, platform: {"base": "ubuntu"})
    problems, record, gaps = rc.check("p8test", {"checks": []}, {k: {"unreachable": True} for k in items})
    assert problems == ["branch manifests/p8test.pp:5-7: unreachable only for an arm the tool reports recorded "
                        "unreachable (rules/unreachable_arms.yml); its status is taken on no lab node kind"]
    assert gaps == []
