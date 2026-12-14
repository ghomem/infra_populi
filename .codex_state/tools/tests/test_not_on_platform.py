"""Coverage on another platform (HQ 2026-12-02 ruling 4; found 2026-12-09 in packages_base's 26.04 review): an arm taken
only on node kinds the platform does not map, and a parameter of a run it does not map, are "not run on this platform":
never a pass and never a gap of that platform. os_branches and review_coverage report the status; the coverage entry
`not_on_platform` is founded only on it."""
import sys

import pytest

from conftest import TOOLS

sys.path.insert(0, str(TOOLS))
import os_branches as ob  # noqa: E402
import review_coverage as rc  # noqa: E402
from test_os_branches import KINDS, MANIFEST, TEMPLATE, set_with, status  # noqa: E402

PLATFORM = {"ubuntu": "ubuntu-next"}  # maps the Ubuntu kind; rhel9 is not mapped


@pytest.fixture
def synthetic(monkeypatch):
    monkeypatch.setattr(ob, "class_files", lambda cls: (None, [("manifests/p8test_osb.pp", MANIFEST),
                                                               ("templates/p8test/unit.erb", TEMPLATE)]))


def test_an_arm_taken_only_on_an_unmapped_kind_is_not_run_on_the_platform(synthetic):
    rows = ob.coverage("p8test_osb", set_with([], [], variants=[("rhel", "rhel9")]), platform_map=PLATFORM, kinds=KINDS)
    st, _ = status(rows, 3, "if $os_family")
    assert st.startswith("not run on this platform (taken only on rhel9, which it does not map")
    assert status(rows, 3, "else")[0] == "NOT COVERED"  # taken on the mapped kind: it still needs its check


def test_on_the_default_platform_the_same_arm_is_not_covered(synthetic):
    rows = ob.coverage("p8test_osb", set_with([], [], variants=[("rhel", "rhel9")]), kinds=KINDS)
    assert status(rows, 3, "if $os_family")[0] == "NOT COVERED"


def test_the_coverage_entry_not_on_platform_needs_the_tools_status(monkeypatch):
    items = {"branch manifests/p8test.pp:3-4": {"list": "branch", "arm": "'RedHat'", "taken_on": ["rhel9"],
                                                "status": ob.not_on_platform_status(["rhel9"]), "leads": []},
             "param rhel mode": {"list": "param", "run": "rhel", "param": "mode", "production": 1,
                                 "status": "not run on this platform (the rhel run's node kind is not mapped here)",
                                 "leads": []},
             "branch manifests/p8test.pp:5-7": {"list": "branch", "arm": "else", "taken_on": ["ubuntu-next"],
                                                "status": "NOT COVERED", "leads": []}}
    monkeypatch.setattr(rc, "items", lambda cls, data, platform=None: items)
    monkeypatch.setattr(rc, "_run_kinds", lambda data, platform: {"base": "ubuntu-next", "rhel": None})
    problems, record, gaps = rc.check("p8test", {"checks": []}, {k: {"not_on_platform": True} for k in items},
                                      platform="next")
    assert problems == ["branch manifests/p8test.pp:5-7: not_on_platform only for an item the tool reports not run on "
                        "this platform (a run or arm whose node kind the review's --platform does not map); its status "
                        "is NOT COVERED"]
    assert gaps == [] and len(record) == 3  # the refused entry is a problem (the file is refused), not a gap


def test_a_parameter_of_an_unmapped_run_is_not_run_on_the_platform(monkeypatch):
    import nodes
    import phase3
    import variant_params as vp
    data = {"class": "p8test", "apply": {"node": "ubuntu"}, "checks": [],
            "variants": [{"name": "rhel", "node": "rhel9"}, {"name": "opt", "node": "ubuntu"}]}
    monkeypatch.setattr(phase3, "raw_set", lambda cls: data)
    monkeypatch.setattr(nodes, "platform_map", lambda d, name, cls=None: PLATFORM if name else None)
    monkeypatch.setattr(ob, "coverage", lambda cls, raw, pmap=None: [])
    monkeypatch.setattr(vp, "coverage", lambda cls, raw: [
        {"run": r, "param": "mode", "production": 1, "status": "state read only", "by": []} for r in ("rhel", "opt")])
    on = rc.items("p8test", data, "next")
    assert on["param rhel mode"]["status"].startswith("not run on this platform (the rhel run's node kind")
    assert on["param opt mode"]["status"] == "state read only"
    assert rc.items("p8test", data)["param rhel mode"]["status"] == "state read only"  # the default platform


def test_a_local_change_arm_the_platform_does_not_run_is_not_run_on_it(synthetic, monkeypatch):
    # filesystem_apt 2026-12-10: the pre-24.04 arm inside local change #29 kept the 'local change' label on 26.04
    real = ob.branches

    def marked(cls, kinds):
        out = real(cls, kinds)
        for b in out:
            b.local_change = True
        return out
    monkeypatch.setattr(ob, "branches", marked)
    rows = ob.coverage("p8test_osb", set_with([], [], variants=[("rhel", "rhel9")]), platform_map=PLATFORM, kinds=KINDS)
    st, _ = status(rows, 3, "if $os_family")
    assert st.startswith("not run on this platform (taken only on rhel9") and st.endswith("; a local change's arm")


SELECTOR = """class p8test_sel {
  $p = ($facts['os']['name'] == 'Ubuntu' and versioncmp($facts['os']['release']['major'], '24.04') > 0) ? {
    true    => 'new',
    default => 'old',
  }
}
"""


def test_a_selector_on_a_boolean_expression_is_decided(monkeypatch):
    # node_base's local change #30 (2026-12-10): the subject is an expression, not a fact; its arms were undecided
    monkeypatch.setattr(ob, "class_files", lambda cls: (None, [("manifests/p8test_sel.pp", SELECTOR)]))
    rows = ob.coverage("p8test_sel", {"class": "p8test_sel", "apply": {"node": "ubuntu"}, "outcomes": [], "checks": []},
                       kinds=KINDS)
    taken = {r["arm"].rsplit("? ", 1)[1]: r["taken_on"] for r in rows}
    assert taken == {"true": ["ubuntu-next"], "default": ["rhel9", "ubuntu"]}


def test_the_default_platform_does_not_run_another_platforms_kinds(monkeypatch):
    # an arm taken only on kinds another platform maps to is not run on the default platform either
    monkeypatch.setattr(ob, "nodes_data", lambda: {"platforms": {"base": {"default": True},
                                                                 "next": {"nodes": {"ubuntu": "ubuntu-next"}}}})
    assert ob.default_platform_kinds(KINDS) == {"ubuntu", "rhel9"}
    monkeypatch.setattr(ob, "class_files", lambda cls: (None, [("manifests/p8test_sel.pp", SELECTOR)]))
    rows = ob.coverage("p8test_sel", {"class": "p8test_sel", "apply": {"node": "ubuntu"}, "outcomes": [], "checks": []},
                       kinds=KINDS)
    st = {r["arm"].rsplit("? ", 1)[1]: r["status"] for r in rows}
    assert st["true"].startswith("not run on this platform (taken only on ubuntu-next")
    assert st["default"] == "NOT COVERED"


def test_a_kind_a_platform_maps_for_one_class_is_not_the_default_platforms(monkeypatch):
    # HQ 2026-12-13 (3) ruling 3 (openvpn_domain's ubuntu2604s, 2026-12-14): a kind named only in a platform's `classes`
    # runs nothing on the default platform, so an arm only it takes is not run there (the reviewer's verdict refused
    # `not_on_platform` for openvpn_domain's 26.04 arm while the tool counted ubuntu2604s as a default-platform kind)
    kinds = {**KINDS, "ubuntu-short": {**KINDS["ubuntu-next"]}}
    monkeypatch.setattr(ob, "nodes_data", lambda: {"platforms": {
        "base": {"default": True},
        "next": {"nodes": {"ubuntu": "ubuntu-next"}, "classes": {"p8test_sel": {"ubuntu": "ubuntu-short"}}}}})
    assert ob.default_platform_kinds(kinds) == {"ubuntu", "rhel9"}

