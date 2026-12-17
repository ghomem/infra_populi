"""os_branches.py (HQ 2026-12-02 rulings on the canary stop, ruling 3): the OS-conditional branches of a class, which
node kinds take each arm, and which row of the set exercises it."""

import subprocess
import sys

import pytest
import yaml

from conftest import TOOLS

sys.path.insert(0, str(TOOLS))
import os_branches as ob  # noqa: E402

KINDS = {
    "ubuntu": {"os_family": "Debian", "os_name": "Ubuntu", "os_release": "24.04", "os_codename": "noble"},
    "rhel9": {"os_family": "RedHat", "os_name": "RedHat", "os_release": "9"},
    "ubuntu-next": {"os_family": "Debian", "os_name": "Ubuntu", "os_release": "26.04", "os_codename": "resolute"},
}

MANIFEST = """class p8test_osb ( $mode = 1 ) {
  $os_family = $facts['os']['family']
  if $os_family == 'RedHat' {
    $group = 'wheel'
  } else {
    $group = 'sudo'
  }
  case $::osfamily {
    # RedHat systems keep their keys elsewhere
    'RedHat': {
      $dir = '/etc/pki/tls/private'
    }
    # Ubuntu is the default ('Debian' family)
    default: {
      $dir = '/etc/ssl/private'
    }
  }
  if $mode == 2 {
    $major = $facts['os']['release']['major']
    if $major == '24.04' {
      $pkg = 'openscap-scanner'
    }
    else {
      $pkg = 'libopenscap8'
    }
  }
  $svc = $facts['os']['family'] ? {
    'RedHat' => 'named',
    default  => 'bind9',
  }
  unless $facts['os']['name'] == 'Ubuntu' {
    notify { 'not ubuntu': }
  }
  if versioncmp($facts['os']['release']['major'], '25') >= 0 { notify { 'new': } }
  if $mode == 3 { notify { 'plain': } }
}
"""

TEMPLATE = """[Service]
<% if @facts['os']['family'] == 'RedHat' -%>
ExecStart=/usr/bin/gunicorn
<% else -%>
ExecStart=/usr/bin/gunicorn3
<% end -%>
"""


@pytest.fixture
def synthetic(monkeypatch):
    monkeypatch.setattr(ob, "class_files", lambda cls: (None, [("manifests/p8test_osb.pp", MANIFEST),
                                                               ("templates/p8test/unit.erb", TEMPLATE)]))
    return ob.branches("p8test_osb", KINDS)


def arm(found, label_start, path="manifests/p8test_osb.pp", line=None):
    for b in found:
        for a in b.arms:
            if b.path == path and a.label.startswith(label_start) and (line is None or b.line == line):
                return b, a
    raise AssertionError(f"no arm {label_start!r} in {[(b.path, b.line, [a.label for a in b.arms]) for b in found]}")


def taken(a):
    return sorted(k for k, t in a.taken.items() if t is True)


def test_every_os_branch_is_found_with_its_arms_and_lines(synthetic):
    kinds = [(b.line, b.kind) for b in synthetic if b.path.endswith(".pp")]
    assert kinds == [(3, "if"), (8, "case"), (20, "if"), (27, "selector"), (31, "if"), (34, "if")]
    assert not any(b.line == 35 for b in synthetic)  # `$mode == 3` reads no OS fact
    b, a = arm(synthetic, "if $os_family")
    assert (a.start, a.end) == (3, 5) and b.reads == ["family"]
    _, e = arm(synthetic, "else", line=3)
    assert (e.start, e.end) == (5, 7)


def test_arms_are_evaluated_on_each_kinds_facts(synthetic):
    assert taken(arm(synthetic, "if $os_family")[1]) == ["rhel9"]
    assert taken(arm(synthetic, "else", line=3)[1]) == ["ubuntu", "ubuntu-next"]
    # comments before a case label are not part of it
    _, rh = arm(synthetic, "case $::osfamily: 'RedHat'")
    _, df = arm(synthetic, "case $::osfamily: default")
    assert taken(rh) == ["rhel9"] and taken(df) == ["ubuntu", "ubuntu-next"]
    # a release branch, nested in a parameter's condition: the guard names that arm
    b, a = arm(synthetic, "if $major == '24.04'")
    assert taken(a) == ["ubuntu"] and b.guards == ["18-26: if $mode == 2"]
    assert taken(arm(synthetic, "else", line=20)[1]) == ["rhel9", "ubuntu-next"]
    assert taken(arm(synthetic, "$facts['os']['family'] ? 'RedHat'")[1]) == ["rhel9"]
    assert taken(arm(synthetic, "unless")[1]) == ["rhel9"]
    assert taken(arm(synthetic, "if versioncmp")[1]) == ["ubuntu-next"]


def test_a_template_branch_is_found(synthetic):
    _, a = arm(synthetic, "if @facts", path="templates/p8test/unit.erb")
    _, e = arm(synthetic, "else", path="templates/p8test/unit.erb")
    assert (a.start, a.end, taken(a)) == (2, 3, ["rhel9"]) and (e.start, e.end, taken(e)) == (4, 5,
                                                                                            ["ubuntu", "ubuntu-next"])


@pytest.mark.parametrize("cond, facts, want", [
    ("$facts['os']['family'] == 'redhat'", {"family": "RedHat"}, True),  # Puppet's == ignores case
    ("$::osfamily != 'Debian'", {"family": "Debian"}, False),
    ("$facts['os']['name'] =~ /^(Ubuntu|Debian)$/", {"name": "Ubuntu"}, True),
    ("$facts['os']['name'] in ['CentOS', 'RedHat']", {"name": "RedHat"}, True),
    ("$facts['os']['family'] == 'RedHat' and $other", {"family": "Debian"}, False),
    ("$facts['os']['family'] == 'RedHat' and $other", {"family": "RedHat"}, None),  # undecided, never taken
    ("!($facts['os']['family'] == 'RedHat')", {"family": "RedHat"}, False),
    ("versioncmp($facts['os']['release']['major'], '22.04') < 0", {"release.major": "24.04"}, False),
    ("$facts['os']['release']['major'] == '24.04'", {}, None),
])
def test_conditions_are_decided_or_left_undecided(cond, facts, want):
    assert ob.evaluate(cond, facts, {}) is want


def set_with(rows, checks, variants=()):
    return {"class": "p8test_osb", "apply": {"node": "ubuntu"}, "outcomes": rows, "checks": checks,
            "variants": [{"name": n, "node": k} for n, k in variants]}


def check(cid, lines, variant=None):
    c = {"id": cid, "derived_from": [{"path": "manifests/p8test_osb.pp", "lines": lines}]}
    return {**c, "variant": variant} if variant else c


def status(rows, line, label):
    r = next(r for r in rows if r["line"] == line and r["arm"].startswith(label))
    return r["status"], r["by"]


def test_an_arm_cited_only_by_a_check_on_a_node_that_does_not_take_it_is_not_covered(synthetic):
    # node_base's gap (2026-12-01): the Ubuntu row cited the RedHat lines too, its check ran on ubuntu
    data = set_with([{"outcome": "the group is the one Hiera names", "from": "manifests/p8test_osb.pp:3-7",
                      "checks": ["group-ubuntu"]},
                     {"outcome": "the parameters production does not use", "from": "manifests/p8test_osb.pp:1-40",
                      "uncovered": {"why": "parameter variants", "accepted_gap": ["mode"]}}],
                    [check("group-ubuntu", "5-7")])
    rows = ob.coverage("p8test_osb", data, kinds=KINDS)
    assert status(rows, 3, "if $os_family")[0] == "NOT COVERED"  # the broad open row does not name RedHat
    assert status(rows, 3, "else")[0] == "exercised"


def test_a_check_on_a_kind_that_takes_the_arm_exercises_it(synthetic):
    data = set_with([{"outcome": "on RedHat the group is wheel", "from": "manifests/p8test_osb.pp:3-4",
                      "checks": ["group-rhel"]}], [check("group-rhel", "3-4", "rhel")], [("rhel", "rhel9")])
    st, by = status(ob.coverage("p8test_osb", data, kinds=KINDS), 3, "if $os_family")
    assert st == "exercised" and by == ["exercised: check group-rhel (rhel run on rhel9)"]


def test_an_open_row_that_names_the_platform_names_the_arm(synthetic):
    data = set_with([{"outcome": "on RedHat the key lives in /etc/pki", "from": "manifests/p8test_osb.pp:8-17",
                      "uncovered": {"why": "no RedHat node yet", "lifted_by": "capability: rhel"}}], [])
    assert status(ob.coverage("p8test_osb", data, kinds=KINDS), 8, "case $::osfamily: 'RedHat'")[0] == \
        "named by an open row"


def test_on_a_platform_the_arms_follow_the_mapped_kinds(synthetic):
    data = set_with([{"outcome": "the scanner package of the release", "from": "manifests/p8test_osb.pp:19-26",
                      "checks": ["scanner"]}], [check("scanner", "20-26")])
    default = ob.coverage("p8test_osb", data, kinds=KINDS)
    assert status(default, 20, "if $major")[0] == "exercised" and status(default, 20, "else")[0] == "NOT COVERED"
    plat = ob.coverage("p8test_osb", data, platform_map={"ubuntu": "ubuntu-next"}, kinds=KINDS)
    # the 24.04 arm is taken only on the unmapped 24.04 kind: not run on this platform, not a gap of it (2026-12-09)
    assert status(plat, 20, "else")[0] == "exercised" and \
        status(plat, 20, "if $major")[0].startswith("not run on this platform (taken only on ubuntu,")


OLD_RELEASE = """class p8test_old {
  if $facts['os']['release']['major'] == '18.04' {
    $pkg = 'libmariadb2'
  } else {
    $pkg = 'libmariadb3'
  }
}
"""


def test_an_arm_no_lab_kind_takes_is_named_by_an_open_row_that_names_the_missing_kind(monkeypatch):
    # HQ 2026-12-02 (2) ruling 5: the two arms no lab node takes get open rows naming the missing node kind
    monkeypatch.setattr(ob, "class_files", lambda cls: (None, [("manifests/p8test_old.pp", OLD_RELEASE)]))
    data = {"apply": {"node": "ubuntu"}, "checks": [], "outcomes": []}
    (old,) = [r for r in ob.coverage("p8test_old", data, kinds=KINDS) if r["lines"] == "2-4"]
    assert old["status"] == "taken on no lab node kind"
    data["outcomes"] = [{"outcome": "on Ubuntu 18.04 the older client library", "from": "manifests/p8test_old.pp:2-4",
                         "uncovered": {"why": "w" * 20, "lifted_by": "ubuntu1804", "evidence": "e"}}]
    (old,) = [r for r in ob.coverage("p8test_old", data, kinds=KINDS) if r["lines"] == "2-4"]
    assert old["status"] == "named by an open row"
    data["outcomes"][0]["uncovered"]["lifted_by"] = "capability: an Ubuntu 18.04 node"
    (old,) = [r for r in ob.coverage("p8test_old", data, kinds=KINDS) if r["lines"] == "2-4"]
    assert old["status"] == "taken on no lab node kind"  # a capability names no node kind


def test_a_deferred_set_says_so_for_every_arm(synthetic):
    rows = ob.coverage("p8test_osb", {"class": "p8test_osb", "deferred": {"needs": "rhel"}}, kinds=KINDS)
    assert rows and all(r["status"] == "deferred set (rhel)" for r in rows)


def test_parse_from_reads_every_shape():
    assert ob.parse_from("manifests/a.pp:3, 5-9 (parameters); templates/b.erb:1-4", "manifests/x.pp") == [
        ("manifests/a.pp", 3, 3), ("manifests/a.pp", 5, 9), ("templates/b.erb", 1, 4)]
    assert ob.parse_from("templates/c.erb", "manifests/x.pp") == [("templates/c.erb", 1, 10 ** 9)]


UPSTREAM = TOOLS.parents[1]


def git_show(ref: str, path: str) -> str:
    return subprocess.run(["git", "-C", str(UPSTREAM), "show", f"{ref}:{path}"], capture_output=True, text=True,
                          check=True).stdout


@pytest.mark.skipif(not ob.baseline.load().upstream.is_dir(), reason="needs the upstream baseline repository")
def test_node_base_s_redhat_restricted_group_was_not_covered_before_round_1_and_is_now():
    # the canary review of 2026-12-02 found this by reading; the sweep finds it from the files
    kinds = ob.nodes_data()["nodes"]
    before = yaml.safe_load(git_show("ddba6b43", "spec/behaviour/checks/node_base.yml"))
    rows = ob.coverage("node_base", before, kinds=kinds)
    assert status(rows, 125, "if $os_family")[0] == "NOT COVERED"
    after = yaml.safe_load(git_show("fa5f29e8", "spec/behaviour/checks/node_base.yml"))
    st, by = status(ob.coverage("node_base", after, kinds=kinds), 125, "if $os_family")
    assert st == "exercised" and "on-redhat-the-tools-are-restricted-to-the-rhel-group" in by[0]


def test_the_command_line_lists_and_covers(tmp_path):
    proc = subprocess.run([sys.executable, str(TOOLS / "os_branches.py"), "nosuchcommand"], capture_output=True,
                          text=True)
    assert proc.returncode == 2 and "os_branches.py list" in proc.stderr


def test_a_number_inside_a_from_note_is_not_a_line():
    # rsyslog_base 2026-12-09: "(...; local change #23 ...)" was split at its `;` and read as line 23
    assert ob.parse_from("manifests/x.pp:32-35 (the undef arm; local change #23 keeps it); templates/y.erb:4",
                         "manifests/x.pp") == [("manifests/x.pp", 32, 35), ("templates/y.erb", 4, 4)]


# HQ 2026-12-14 (3) ruling 2: an OS condition that reaches a template as a parameter (local change #45's
# `$native_password_plugin`) or as a class variable read by ERB is a branch of the template, decided on each kind's facts.
EXPR_MANIFEST = """class p8test_tpl {
  $after_noble = $facts['os']['name'] == 'Ubuntu' and versioncmp($facts['os']['release']['major'], '24.04') > 0
  $os_family = $facts['os']['family']
  file { '/etc/p8test.cnf': content => epp('infra_populi/p8test/conf.epp', { 'plugin_on' => $after_noble, 'other' => 'x' }) }
  file { '/etc/p8test.erb': content => template('infra_populi/p8test/conf.erb') }
}
"""
EPP = "<%- | Boolean $plugin_on = false | -%>\n[x]\n<% if $plugin_on { -%>\nplugin = ON\n<% } -%>\n"
ERB = "[y]\n<% if @after_noble -%>\nplugin = ON\n<% end -%>\n<% if @os_family == 'RedHat' -%>\nrh = 1\n<% end -%>\n"


def taken_on(branch, alias):
    arm = branch.arms[0]
    return sorted(k for k, n in KINDS.items() if ob.arm_taken(arm, ob.kind_facts(n), alias) is True)


def test_an_os_expression_variable_is_an_alias_and_decided_from_the_facts():
    alias = ob.aliases(EXPR_MANIFEST)
    assert alias["os_family"] == "family" and alias["after_noble"][0] == "expr"
    assert ob.os_reads("$after_noble", alias) == ["name", "release.major"]
    facts = {k: ob.kind_facts(n) for k, n in KINDS.items()}
    assert [ob.evaluate("$after_noble", facts[k], alias) for k in ("ubuntu", "rhel9", "ubuntu-next")] == [False, False, True]


def test_an_epp_parameter_and_an_erb_variable_carry_the_manifests_os_condition():
    talias = ob.template_alias([EXPR_MANIFEST], "templates/p8test/conf.epp")
    assert set(talias) == {"plugin_on"}  # 'other' is a constant, not an OS read
    (b,) = ob.erb_branches("templates/p8test/conf.epp", EPP, talias)
    assert b.reads == ["name", "release.major"] and taken_on(b, talias) == ["ubuntu-next"]
    ealias = ob.template_alias([EXPR_MANIFEST], "templates/p8test/conf.erb")
    found = ob.erb_branches("templates/p8test/conf.erb", ERB, ealias)
    assert [taken_on(b, ealias) for b in found] == [["ubuntu-next"], ["rhel9"]]
    assert ob.erb_branches("templates/p8test/conf.epp", EPP) == []  # without the manifest it reads no OS fact


MIXED = """class p8test_mixed ( $dir = '/var/lib/p8test' ) {
  exec { 'p8test guard':
    command => '/bin/true',
    unless  => "/bin/sh -c 'test -d ${dir}'",
  }
  if $facts['os']['family'] == 'Debian' and $dir !~ /^\\/var\\/lib\\/(p8a|p8b)(\\/|$)/ {
    notify { 'moved': }
  } else {
    notify { 'kept': }
  }
}
"""


@pytest.fixture
def mixed(monkeypatch):
    monkeypatch.setattr(ob, "class_files", lambda cls: (None, [("manifests/p8test_mixed.pp", MIXED)]))
    return ob.branches("p8test_mixed", KINDS)


def test_an_exec_unless_attribute_is_not_a_branch(mixed):
    # 2026-12-17: mariadb_server's `unless => "..."` was read as an `unless` chain running to the class's end
    assert [(b.line, b.kind) for b in mixed] == [(6, "if")]


def test_an_os_test_and_a_parameter_test_are_decided_by_the_os_term(mixed):
    # 2026-12-17 (mariadb_server's local change #50): the parameter term is the run's fixture's, judged by the reviewer
    _, a = arm(mixed, "if $facts", path="manifests/p8test_mixed.pp")
    assert taken(a) == ["ubuntu", "ubuntu-next"] and a.taken["rhel9"] is False
    # the else arm: taken on RedHat, and possibly on Debian (when the parameter term is false): undecided there
    _, e = arm(mixed, "else", path="manifests/p8test_mixed.pp")
    assert taken(e) == ["rhel9"] and e.taken["ubuntu"] is None


def test_and_terms_keep_regexes_quotes_and_parentheses_whole():
    assert ob.and_terms("$a == 'x and y' and $b =~ /(c|d) and e/ and ($f or $g)") == \
        ["$a == 'x and y'", "$b =~ /(c|d) and e/", "($f or $g)"]
    assert ob.and_terms("$a && $b") == ["$a", "$b"]
    assert ob.and_terms("$facts['os']['family'] == 'Debian'") == ["$facts['os']['family'] == 'Debian'"]
