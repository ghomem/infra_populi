"""variant_params.py (HQ 2026-12-02 (2), ruling 3): the parameters each run of a set sets, and whether a check of that
run shows their effect or only their rendering."""

import json
import subprocess
import sys

import pytest
import yaml

from conftest import TOOLS

sys.path.insert(0, str(TOOLS))
import os_branches as ob  # noqa: E402
import variant_params as vp  # noqa: E402

MANIFEST = """class p8test_vp (
  String  $target,
  Integer $port        = 6514,
  Boolean $check_names = false,
  String  $unused_here = 'x',
) {
  file { '/etc/p8test.conf':
    content => epp('p8test/conf.epp', { target => $target, port => $port, check_names => $check_names }),
  }
}
"""
TEMPLATE = """<%- | String $target, Integer $port, Boolean $check_names | -%>
mode <%= $check_names ? { true => 'name', default => 'valid' } %>
send <%= $target %>:<%= $port %>
"""
ERB = """host <%= @target %>
# <%= @port %> in a comment line still counts: ERB comments are output
"""


def check(cid, probe, variant=None, cites=None, **extra):
    c = {"id": cid, "what": "w" * 20, "control": "negative", "probe": probe,
         "derived_from": cites if cites is not None else [{"path": "manifests/p8test_vp.pp", "lines": "3",
                                                           "text": "Integer $port        = 6514,"}], **extra}
    if variant:
        c["variant"] = variant
    return c


@pytest.fixture
def fake(monkeypatch, tmp_path):
    monkeypatch.setattr(ob, "class_files", lambda cls: (None, [("manifests/p8test_vp.pp", MANIFEST),
                                                               ("templates/p8test/conf.epp", TEMPLATE)]))
    params = tmp_path / "params"
    (params / "variants" / "opts").mkdir(parents=True)
    (params / "p8test_vp.json").write_text(json.dumps({"target": "a", "check_names": False}))
    (params / "variants" / "opts" / "p8test_vp.json").write_text(
        json.dumps({"target": "a", "port": 10514, "check_names": True}))

    def cov(data):
        return {(r["param"], r["run"]): r for r in vp.coverage("p8test_vp", data, [params], prod=lambda c, p: "7")}
    return cov


def data(*checks, outcomes=None):
    return {"apply": {"node": "ubuntu"}, "variants": [{"name": "opts", "params": "opts", "why": "w" * 20}],
            "checks": list(checks),
            "outcomes": outcomes or [{"outcome": "o" * 20, "from": "manifests/p8test_vp.pp:1",
                                      "checks": [c["id"] for c in checks]}]}


def test_probe_commands_skip_quoted_text_redirections_assignments_and_loop_headers():
    script = ("a=$(cat /etc/x) ; for i in 1 2; do logger -t x \"$(hostname) y\" 2>&1 >/dev/null; done\n"
              "grep -E '^(a|b; c)' f | wc -l && rsyslogd -N1 2>&1 | grep -c q\npython3 -c 'import os; os.system(1)'\n")
    assert vp.commands(script) == ["cat", "logger", "hostname", "grep", "wc", "rsyslogd", "grep", "python3"]
    assert vp.commands("cat > f <<'EOF'\ncurl x\nEOF\nsystemctl restart y\n") == ["cat", "systemctl"]


@pytest.mark.parametrize("c, judged", [
    ({"probe": "grep -c x /etc/f\nrsyslogd -N1 >/dev/null 2>&1 && echo ok\n"}, "rendering"),
    ({"probe": "stat -c '%a' /f; cmp -s a b && echo same; p8_count x f\n"}, "rendering"),
    ({"probe": "ss -tnpH | grep -c x\n"}, "effect"),
    ({"probe": "openssl x509 -in /etc/c.pem -noout -subject\n"}, "rendering"),
    ({"probe": "crontab -l -u root | grep -c backup\n"}, "state"),
    ({"probe": "iptables -S INPUT | grep -c 22; id -nG u\n"}, "state"),
    ({"probe": "docker inspect -f '{{.State.Running}}' c\n"}, "state"),
    ({"probe": "docker inspect c >/dev/null && curl -s http://127.0.0.1:8080/\n"}, "effect"),
    ({"probe": "openssl s_client -connect 127.0.0.1:443 </dev/null | openssl x509 -noout\n"}, "effect"),
    ({"probe": "true\n", "host": "peer", "effect": "grep x f"}, "effect"),
    ({"probe": "grep x f\n", "mutates": "logs a line", "effect": "grep x f"}, "effect"),
])
def test_a_check_is_judged_by_what_it_runs(c, judged):
    assert vp.judge_check(c)[0] == judged


def test_a_parameter_is_read_on_the_lines_that_name_it():
    assert vp.usage_lines("port", "manifests/p8test_vp.pp", MANIFEST) == [3, 8]
    assert vp.usage_lines("check_names", "templates/p8test/conf.epp", TEMPLATE) == [1, 2]
    assert vp.usage_lines("port", "templates/p8test/x.erb", ERB) == [2]
    assert vp.usage_lines("port", "manifests/x.pp", "  # $port is documented here\n") == []


def test_a_variant_parameter_cited_only_by_a_rendering_check_is_rendering_only(fake):
    rows = fake(data(check("opts-render", "grep -c 'send a:10514' /etc/p8test.conf\n", variant="opts")))
    assert rows[("port", "opts")]["status"] == "rendering only"
    assert rows[("port", "opts")]["production"] == "7"
    assert ("target", "opts") not in rows  # the same value as the base run's: listed under base only
    assert rows[("check_names", "opts")]["status"] == "NOT SHOWN"  # set differently from base, cited by no check


def test_a_parameter_whose_checks_read_state_only_is_marked_so(fake):
    rows = fake(data(check("opts-cron", "crontab -l | grep -c 10514\n", variant="opts")))
    assert rows[("port", "opts")]["status"] == "state read only"


def test_a_check_of_another_run_does_not_count(fake):
    rows = fake(data(check("base-effect", "ss -tn | grep -c 6514\n")))
    assert rows[("port", "opts")]["status"] == "NOT SHOWN"


def test_an_effect_check_of_the_run_shows_the_parameter(fake):
    peer = check("opts-received", "true\n", variant="opts", host="peer", effect="grep x f",
                 cites=[{"path": "templates/p8test/conf.epp", "lines": "3", "text": "send"}])
    rows = fake(data(check("opts-render", "grep -c x /etc/p8test.conf\n", variant="opts"), peer))
    assert rows[("port", "opts")]["status"] == "effect shown"
    assert [b["check"] for b in rows[("port", "opts")]["by"]] == ["opts-render", "opts-received"]


def test_a_whole_file_citation_is_shown_apart(fake):
    whole = check("opts-any", "ss -tn\n", variant="opts", cites=[{"path": "templates/p8test/conf.epp", "sha256": "0"}])
    rows = fake(data(whole))
    assert rows[("port", "opts")]["status"] == "whole-file citation only"
    assert rows[("port", "opts")]["whole_file"] == ["opts-any"]


def test_a_fixture_value_that_is_the_class_default_is_not_a_gap(fake):
    # the base fixture names check_names false, the define's literal default: nothing differs from leaving it out
    rows = fake(data(check("x", "grep x f\n")))
    assert rows[("check_names", "base")]["status"] == "the class default"
    assert rows[("check_names", "opts")]["status"] == "NOT SHOWN"  # true is not the default


def test_class_defaults_reads_the_literal_defaults_only():
    files = [("manifests/p8test_vp.pp", MANIFEST.replace("String  $unused_here = 'x',",
                                                         "String  $unused_here = 'x',\n  Array $list = [],\n"
                                                         "  Hash $h = {},\n  $expr = lookup('k'),\n  $u = undef,"))]
    assert vp.class_defaults(files, "p8test_vp") == {"port": 6514, "check_names": False, "unused_here": "x",
                                                     "list": [], "h": {}, "u": None}


def test_an_open_row_s_evidence_does_not_name_a_parameter(fake):
    rows = fake(data(check("x", "grep x f\n", cites=[]), outcomes=[
        {"outcome": "o" * 20, "from": "manifests/p8test_vp.pp:1", "checks": ["x"]},
        {"outcome": "other values", "from": "manifests/p8test_vp.pp:5",
         "uncovered": {"why": "w" * 20, "accepted_gap": ["unused_here"],
                       "evidence": "production sets target, port and check_names, none of these"}}]))
    assert rows[("port", "opts")]["status"] == "NOT SHOWN"


def test_an_accepted_gap_or_an_open_row_naming_the_parameter_is_reported(fake):
    rows = fake(data(check("x", "grep x f\n", cites=[]), outcomes=[
        {"outcome": "o" * 20, "from": "manifests/p8test_vp.pp:1", "checks": ["x"]},
        {"outcome": "the name check", "from": "manifests/p8test_vp.pp:4",
         "uncovered": {"why": "w" * 20, "accepted_gap": ["check_names"]}},
        {"outcome": "the port is honoured", "from": "manifests/p8test_vp.pp:3",
         "uncovered": {"why": "port needs a second machine", "lifted_by": "capability: a listener"}}]))
    assert rows[("check_names", "opts")]["status"] == "accepted gap"
    assert rows[("port", "opts")]["status"] == "named by an open row"


def test_a_deferred_set_has_no_parameter_rows(fake):
    assert fake({"deferred": {"needs": "rhel", "why": "w" * 20}}) == {}


def test_the_listing_names_runs_production_lines_and_the_judgement(fake, capsys):
    rows = vp.coverage("p8test_vp", data(check("opts-render", "grep -c x f\n", variant="opts")),
                       [ob.Path("/nonexistent")], prod=lambda c, p: "0")
    vp.show_coverage("p8test_vp", rows)
    assert "PARAMETERS p8test_vp: no run's params fixture sets one" in capsys.readouterr().out
    rows = list(fake(data(check("opts-render", "grep -c x f\n", variant="opts"))).values())
    vp.show_coverage("p8test_vp", rows)
    out = capsys.readouterr().out
    assert "- port [opts run, on ubuntu] production: 7" in out
    assert "read at: manifests/p8test_vp.pp:3,8; templates/p8test/conf.epp:1,3" in out
    assert "rendering: check opts-render" in out
    assert vp.record(rows)[0].keys() == {"param", "run", "production", "status", "by"}


UPSTREAM = TOOLS.parents[1]


def git_show(ref: str, path: str) -> str:
    return subprocess.run(["git", "-C", str(UPSTREAM), "show", f"{ref}:{path}"], capture_output=True, text=True,
                          check=True).stdout


@pytest.mark.skipif(not ob.baseline.load().upstream.is_dir(), reason="needs the upstream baseline repository")
def test_rsyslog_client_s_port_and_check_names_were_only_rendered_in_the_approved_set():
    # the canary review of 2026-12-02 found this by reading; the sweep finds it from the files
    approved = yaml.safe_load(git_show("4a1b8579", "spec/behaviour/checks/rsyslog_client.yml"))
    suite = UPSTREAM / "spec" / "behaviour" / "fixtures" / "params"
    rows = {(r["param"], r["run"]): r for r in vp.coverage("rsyslog_client", approved, [suite], prod=lambda c, p: "-")}
    assert rows[("port", "options")]["status"] == "rendering only"
    assert rows[("check_names", "options")]["status"] == "rendering only"
    assert rows[("target", "base")]["status"] == "effect shown"


def test_the_command_line_refuses_an_unknown_command():
    proc = subprocess.run([sys.executable, str(TOOLS / "variant_params.py"), "nosuchcommand"], capture_output=True,
                          text=True)
    assert proc.returncode == 2 and "variant_params.py coverage" in proc.stderr
