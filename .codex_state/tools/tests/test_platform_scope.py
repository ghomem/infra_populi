"""platform_scope.py (HQ 2026-12-04 ruling 4): classes ruled to one OS family. The record is the single source; phase3
refuses a run on the excluded family, an arm taken only there is out of scope (os_branches, review_coverage), and the
approval report lists the record."""
import sys

import pytest
import yaml

from conftest import TOOLS

sys.path.insert(0, str(TOOLS))
import approval_report  # noqa: E402
import os_branches as ob  # noqa: E402
import platform_scope  # noqa: E402
import review_coverage as rc  # noqa: E402
from test_os_branches import KINDS, MANIFEST, TEMPLATE, set_with, status  # noqa: E402

RECORD = {"only": "Debian", "excludes": "RedHat", "reason": "its packages are Debian's, measured on the node",
          "ruling": "HQ 2026-12-04 ruling 4", "escalation": "escalations/x.md"}


@pytest.fixture
def scope(tmp_path, monkeypatch):
    def write(*classes):
        path = tmp_path / "platform_scope.yml"
        path.write_text(yaml.safe_dump([{"class": c, **RECORD} for c in classes]))
        monkeypatch.setenv(platform_scope.ENV, str(path))
        return path
    return write


def test_the_record_names_the_excluded_family(scope):
    scope("p8test_a")
    assert platform_scope.excluded("p8test_a") == "RedHat"
    assert platform_scope.excluded("p8test_b") is None
    assert "Debian-only, never RedHat (HQ 2026-12-04 ruling 4; escalations/x.md)" in platform_scope.line(
        platform_scope.load()["p8test_a"])


def test_a_malformed_record_is_an_error_never_an_empty_scope(tmp_path):
    bad = tmp_path / "s.yml"
    bad.write_text(yaml.safe_dump([{"class": "x", "only": "Debian", "excludes": "RedHat"}]))
    with pytest.raises(ValueError, match="missing reason, ruling, escalation"):
        platform_scope.load(bad)
    bad.write_text(yaml.safe_dump([{"class": "x", **RECORD, "excludes": "Debian"}]))
    with pytest.raises(ValueError, match="only and excludes name the same family"):
        platform_scope.load(bad)


def test_the_repository_record_is_well_formed():
    rows = platform_scope.load(platform_scope.SCOPE)
    assert {"nginx_frontend_mail", "postfix_smtp_base", "mysql_server", "sysmon_puppet_cert_status"} <= set(rows)


@pytest.fixture
def synthetic(monkeypatch):
    monkeypatch.setattr(ob, "class_files", lambda cls: (None, [("manifests/p8test_osb.pp", MANIFEST),
                                                               ("templates/p8test/unit.erb", TEMPLATE)]))


def test_an_arm_taken_only_on_the_excluded_family_is_out_of_scope(synthetic, scope):
    scope("p8test_osb")
    rows = ob.coverage("p8test_osb", set_with([], []), kinds=KINDS)
    st, _ = status(rows, 3, "if $os_family")
    assert st.startswith("out of scope (ruled Debian-only, HQ 2026-12-04 ruling 4")
    assert status(rows, 3, "else")[0] == "NOT COVERED"  # the Debian arm still needs its check


def test_without_a_record_the_same_arm_is_not_covered(synthetic, scope):
    scope("another_class")
    assert status(ob.coverage("p8test_osb", set_with([], []), kinds=KINDS), 3, "if $os_family")[0] == "NOT COVERED"


def test_the_coverage_entry_platform_scope_needs_the_tools_out_of_scope_status(monkeypatch):
    items = {"branch manifests/p8test.pp:3-4": {"list": "branch", "arm": "'RedHat'", "taken_on": ["rhel9"],
                                                "status": "out of scope (ruled Debian-only, HQ; rules/platform_scope.yml)",
                                                "leads": []},
             "branch manifests/p8test.pp:5-7": {"list": "branch", "arm": "else", "taken_on": ["ubuntu"],
                                                "status": "NOT COVERED", "leads": []}}
    monkeypatch.setattr(rc, "items", lambda cls, data, platform=None: items)
    monkeypatch.setattr(rc, "_run_kinds", lambda data, platform: {"base": "ubuntu"})
    problems, record, gaps = rc.check("p8test", {"checks": []}, {k: {"platform_scope": True} for k in items})
    assert problems == ["branch manifests/p8test.pp:5-7: platform_scope only for an arm the tool reports out of scope "
                        "(rules/platform_scope.yml); its status is NOT COVERED"]
    assert record[0]["entry"] == {"platform_scope": True} and gaps == []


def test_the_approval_report_lists_the_record(scope):
    scope("p8test_a")
    assert approval_report.scope_lines() == [
        "- **p8test_a** — Debian-only, never RedHat (HQ 2026-12-04 ruling 4; escalations/x.md): its packages are "
        "Debian's, measured on the node"]
