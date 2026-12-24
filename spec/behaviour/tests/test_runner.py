"""The public runner against a simulated node (no machine needed)."""
import json
import sys
from pathlib import Path

import pytest

SUITE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(SUITE / "lib"))
from behaviour import manifest as mf  # noqa: E402
from behaviour import results, runner, setfile  # noqa: E402

SET = SUITE / "checks" / "filesystem_lib64.yml"


class FakeNode:
    """A node that has the class's link only after an apply, and the plugin only after the action installs it."""

    def __init__(self, run2_events=0, apply_rc=2):
        self.applied = self.installed = False
        self.runs = []
        self.run2_events, self.apply_rc = run2_events, apply_rc
        self.marked = False

    def run(self, m, script, timeout=120, prefix="", root=True):
        if "behaviour-suite/used" in script:
            out = "USED" if self.marked else ""
            self.marked = True
            return 0, out, ""
        if "boot_id" in script:
            return 0, "b00t\n", ""
        if script.startswith("hostname -s"):
            return 0, "p8test-node\n", ""
        if "SSH_CLIENT" in script:
            return 0, "203.0.113.9\n", ""
        if "facter" in script:
            return 0, "203.0.113.20\n", ""
        if "puppet agent -t" in script or "puppet apply" in script:
            self.runs.append(script)
            if len(self.runs) == 1:
                self.applied = True
                return 0, "Notice: /Stage[main]/X/File[/usr/lib64]/ensure: created\nAGENT_RC=2\n", ""
            ev = "Notice: /Stage[main]/X/File[/usr/lib64]/mode: changed\n" * self.run2_events
            return 0, f"{ev}AGENT_RC={2 if self.run2_events else 0}\n", ""
        if "apt-get" in script:
            self.installed = True
            return 0, "", ""
        if "readlink" in script:
            return (0, "directory root:root\n/usr/lib/nagios\n", "") if self.applied else (1, "", "no such file")
        if "check_disk" in script:
            return (0, "DISK OK\n", "") if self.applied and self.installed else (127, "", "not found")
        raise AssertionError(f"unexpected script: {script[:80]}")


def make(node: FakeNode, mode="agent"):
    shell = runner.Shell(["ssh"])
    shell.run = node.run
    provider = runner.Provider(shell, None, {"ubuntu": [runner.Machine("ubuntu", "p8test@node", "203.0.113.20")]})
    applier = runner.Applier(mode, shell, modulepath="/opt/p8test/modules")
    return runner.Run(SET, provider, applier, shell, {"name": "puppet.example.invalid", "addr": "203.0.113.10"},
                      "/opt/site")


def test_a_set_whose_class_does_its_work_passes():
    node = FakeNode()
    record = make(node).run("agent", None, say=lambda *_: None)
    assert record["outcome"] == "ALL_PASS", record["problems"]
    assert [r["ok"] for r in record["clean"]] == [True, True]
    assert record["applied"][1]["mutating"] and record["applied"][1]["action"]["rc"] == 0
    assert record["nodes"]["node"]["fresh"] is True
    assert len(node.runs) == 2


def test_a_second_run_that_changes_something_fails_the_gate():
    record = make(FakeNode(run2_events=1)).run("agent", None, say=lambda *_: None)
    assert record["outcome"] == "APPLY_FAILED"


def test_a_used_node_is_refused():
    node = FakeNode()
    node.marked = True
    record = make(node).run("agent", None, say=lambda *_: None)
    assert record["outcome"] == "ENVIRONMENT_FAILED" and "not fresh" in record["problems"][0]


def test_local_mode_applies_the_built_manifest_with_puppet_apply():
    node = FakeNode()
    record = make(node, "local").run("local", None, say=lambda *_: None)
    assert record["outcome"] == "ALL_PASS"
    assert all("puppet apply" in r and "/opt/p8test/modules" in r for r in node.runs)


def test_a_negative_control_that_holds_on_the_clean_node_makes_the_set_invalid():
    node = FakeNode()
    node.applied = True  # the node already has what the class makes
    record = make(node).run("agent", None, say=lambda *_: None)
    assert record["outcome"] == "INVALID_SET"


def test_the_manifest_follows_the_catalog_with_params_fixtures(tmp_path):
    (tmp_path / "for" / "x").mkdir(parents=True)
    (tmp_path / "for" / "x" / "b.json").write_text(json.dumps({"peer": "{{PEER_ADDR}}"}))
    (tmp_path / "x.json").write_text(json.dumps({"names": ["a'b"], "on": True}))
    data = {"class": "x", "apply": {"resource_type": "class", "node": "ubuntu", "catalog": {
        "Debian": [{"external": "stdlib"}, {"class": "a"}, {"class": "b"}, {"class": "x"}]}}}
    text = mf.build(data, "ubuntu", setfile.kinds(), [tmp_path], tmp_path,
                    render=lambda t: t.replace("{{PEER_ADDR}}", "203.0.113.5"))
    assert text.splitlines() == [
        "include stdlib", "include infra_populi::a",
        "class { 'infra_populi::b':", "  peer => '203.0.113.5',", "}",
        "class { 'infra_populi::x':", "  names => ['a\\'b'],", "  on => true,", "}"]


def test_a_define_without_params_fixture_cannot_be_built(tmp_path):
    data = {"class": "x", "apply": {"resource_type": "define", "title": "p8test0", "node": "ubuntu",
                                    "catalog": {"Debian": [{"class": "x"}]}}}
    with pytest.raises(FileNotFoundError):
        mf.build(data, "ubuntu", setfile.kinds(), [tmp_path], tmp_path)


def test_the_junit_report_counts_a_finding():
    rec = {"outcome": "FINDINGS", "clean": [{"id": "a", "control": "negative", "ok": True, "rc": 1, "stdout": "",
                                              "stderr": ""}],
           "applied": [{"id": "a", "control": "negative", "passed": False, "rc": 1, "stdout": "", "stderr": ""}]}
    xml = results.junit("x", rec).decode()
    assert 'name="behaviour.x.applied" tests="1" failures="1"' in xml


def test_the_worst_outcome_wins():
    assert results.combined(["ALL_PASS", "FINDINGS", "SKIPPED"]) == "FINDINGS"
    assert results.combined(["ALL_PASS", None]) == "ENVIRONMENT_FAILED"


def test_a_base_define_is_declared_with_its_title(tmp_path):
    (tmp_path / "user_base.json").write_text(json.dumps({"uid": 2001}))
    data = {"class": "x", "apply": {"resource_type": "class", "node": "ubuntu", "catalog": {
        "Debian": [{"class": "user_base", "define": "p8testuser"}, {"class": "x"}]}}}
    text = mf.build(data, "ubuntu", setfile.kinds(), [tmp_path], tmp_path)
    assert text.splitlines()[:3] == ["infra_populi::user_base { 'p8testuser':", "  uid => 2001,", "}"]


def test_a_node_fixture_is_rendered_with_the_run(tmp_path):
    (tmp_path / "node").mkdir()
    (tmp_path / "node" / "p8x.pp").write_text("# a fixture\nhost { 'peer': ip => '{{PEER_ADDR}}' }\n")
    data = {"class": "x", "apply": {"resource_type": "class", "node": "ubuntu", "node_fixture": "p8x",
                                    "catalog": {"Debian": [{"class": "x"}]}}}
    text = mf.build(data, "ubuntu", setfile.kinds(), [tmp_path], tmp_path,
                    render=lambda t: t.replace("{{PEER_ADDR}}", "203.0.113.5"))
    assert "host { 'peer': ip => '203.0.113.5' }" in text


def test_an_error_puppet_logs_without_failing_the_run_fails_the_gate():
    first = runner.agent_result(0, "Notice: /Stage[main]/X/Exec[e]/returns: executed successfully\nAGENT_RC=2\n", "")
    second = runner.agent_result(0, "Error: /Stage[main]/X/Exec[e]/unless: Check \"x\" exceeded timeout\n"
                                    "Notice: Applied catalog in 300.21 seconds\nAGENT_RC=0\n", "")
    assert second["rc"] == 0 and not second["events"] and second["errors"]
    assert runner.gate(first, second, []) is False
    clean = runner.agent_result(0, "Notice: Applied catalog in 3.1 seconds\nAGENT_RC=0\n", "")
    assert runner.gate(first, clean, []) is True


def test_an_expected_run2_event_may_carry_a_wildcard():
    first = runner.agent_result(0, "AGENT_RC=2\n", "")
    second = runner.agent_result(0, "Notice: /Stage[main]/X/Notify[sync p8test0]/message: defined 'message' as 'x'\n"
                                    "AGENT_RC=2\n", "")
    assert runner.gate(first, second, ["Notify[sync *]"]) is True
    assert runner.gate(first, second, ["Notify[other *]"]) is False


def test_a_change_no_log_line_shows_is_still_an_event():
    second = runner.agent_result(0, "Notice: Applied catalog in 0.96 seconds\nAGENT_RC=2\nCHANGED Exec[quiet]\n", "")
    assert second["events"] == ["CHANGED Exec[quiet]"]
    first = runner.agent_result(0, "AGENT_RC=2\n", "")
    assert runner.gate(first, second, []) is False
    assert runner.gate(first, second, ["Exec[quiet]"]) is True
    logged = runner.agent_result(0, "Notice: /Stage[main]/X/Exec[e]/returns: executed successfully\nAGENT_RC=2\n"
                                    "CHANGED Exec[e]\n", "")
    assert len(logged["events"]) == 1


def test_every_root_script_starts_with_the_helpers_and_node_scripts_get_the_peer_address_only_with_a_peer(monkeypatch):
    seen = []

    class Done:
        returncode, stdout, stderr = 0, "", ""
    monkeypatch.setattr(runner.subprocess, "run", lambda *a, **k: (seen.append(k["input"]), Done())[1])
    shell = runner.Shell(["ssh"])
    node = runner.Machine("ubuntu", "p8test@node", "203.0.113.20")
    run = runner.Run(SET, runner.Provider(shell, None, {}), runner.Applier("agent", shell), shell,
                     {"name": "puppet.example.invalid", "addr": "203.0.113.10"}, "/opt/site")
    run.on({"id": "x"}, "echo a", node, None, {"PEER_ADDR": "198.51.100.1"})
    run.data = {**run.data, "peer": {"kind": "ubuntu2"}}
    run.on({"id": "x"}, "echo b", node, None, {"PEER_ADDR": "203.0.113.24"})
    shell.run(node, "echo c", root=False)
    assert seen == [runner.HELPERS + "echo a", runner.HELPERS + "PEER_ADDR=203.0.113.24\necho b", "echo c"]


def test_the_peer_is_prepared_before_the_clean_phase_and_a_failed_setup_is_the_environments(tmp_path):
    # HQ 2026-11-27 item 2: peer.setup runs on the fresh peer, rendered with the run's values, before any probe
    data = {"class": "x", "fixture": "defaults", "purpose": "p" * 40,
            "outcomes": [{"outcome": "the thing works for the test", "from": "manifests/x.pp:1", "checks": ["the-check"]}],
            "checks": [{"id": "the-check", "what": "w", "control": "negative", "probe": "check-x", "expect": {"stdout": "^ok$"},
                        "derived_from": [{"path": "manifests/x.pp", "lines": "1"}]}],
            "peer": {"kind": "ubuntu2", "why": "a second machine serves what the class uses",
                     "setup": "prepare-peer {{NODE_ADDR}}\n"},
            "apply": {"resource_type": "class", "node": "ubuntu", "catalog": {"Debian": [{"class": "x"}]}}}
    path = tmp_path / "x.yml"
    path.write_text(__import__("yaml").safe_dump(data))
    for setup_rc, outcome in [(1, "ENVIRONMENT_FAILED"), (0, "APPLY_FAILED")]:
        calls = []

        def run(m, script, timeout=120, prefix="", root=True, rc=setup_rc):
            calls.append((m.dest, script))
            if "prepare-peer" in script:
                return rc, "", "no registry"
            return (1, "", "") if script == "check-x" else (0, "", "")  # fresh marks, host names, values
        shell = runner.Shell(["ssh"])
        shell.run = run
        provider = runner.Provider(shell, None, {"ubuntu": [runner.Machine("ubuntu", "p8test@node", "203.0.113.20")],
                                                 "ubuntu2": [runner.Machine("ubuntu2", "p8test@peer", "203.0.113.24")]})
        applier = runner.Applier("command", shell, ["false"])
        record = runner.Run(path, provider, applier, shell, {"name": "puppet.example.invalid", "addr": "203.0.113.10"},
                            "/opt/site").run("command", None, say=lambda *_: None)
        assert record["outcome"] == outcome, record["problems"]
        setup = next(i for i, (dest, s) in enumerate(calls) if "prepare-peer" in s)
        assert calls[setup] == ("p8test@peer", "prepare-peer 203.0.113.20\n")
        probes = [i for i, (_, s) in enumerate(calls) if s == "check-x"]
        if setup_rc:
            assert "peer setup failed (rc 1)" in record["problems"][0] and not probes
        else:
            assert probes and probes[0] > setup and record["peer_setup"]["rc"] == 0


def test_a_variant_node_fixture_follows_the_sets_own(tmp_path):
    # HQ 2026-11-27 item 4: a variant may need state its class does not make (an encrypted home)
    (tmp_path / "node").mkdir()
    (tmp_path / "node" / "p8set.pp").write_text("# the set's\n")
    (tmp_path / "node" / "p8var.pp").write_text("# the variant's\n")
    data = {"class": "x", "apply": {"resource_type": "class", "node": "ubuntu", "node_fixture": "p8set",
                                    "catalog": {"Debian": [{"class": "x"}]}}}
    text = mf.build(data, "ubuntu", setfile.kinds(), [tmp_path], tmp_path, variant_fixture="p8var")
    assert text.index("# the set's") < text.index("# the variant's") < text.index("include")
    with pytest.raises(FileNotFoundError, match="p8none"):
        mf.build(data, "ubuntu", setfile.kinds(), [tmp_path], tmp_path, variant_fixture="p8none")


def reboot_set(tmp_path, **extra):
    # HQ 2026-11-27 item 9: a check that only a boot can make pass (the class's state comes back after a reboot)
    data = {"class": "x", "fixture": "defaults", "purpose": "p" * 40,
            "outcomes": [{"outcome": "the thing is back after a boot", "from": "manifests/x.pp:1",
                          "checks": ["made-now", "back-after-boot"]}],
            "checks": [{"id": "made-now", "what": "w", "control": "negative", "probe": "check-now",
                        "expect": {"stdout": "^ok$"}, "derived_from": [{"path": "manifests/x.pp", "lines": "1"}]},
                       {"id": "back-after-boot", "what": "w", "control": "negative", "probe": "check-boot",
                        "after_reboot": True, "expect": {"stdout": "^ok$"},
                        "derived_from": [{"path": "manifests/x.pp", "lines": "1"}]}],
            "reboot": {"why": "the class's state must come back after the node boots"},
            "apply": {"resource_type": "class", "node": "ubuntu", "catalog": {"Debian": [{"class": "x"}]}}, **extra}
    path = tmp_path / "x.yml"
    path.write_text(__import__("yaml").safe_dump(data))
    return path


class BootingNode:
    def __init__(self, comes_back=True):
        self.boots, self.applied, self.comes_back, self.calls, self.closed = 0, False, comes_back, [], 0

    def run(self, m, script, timeout=120, prefix="", root=True):
        self.calls.append(script)
        if script == runner.REBOOT:
            self.boots += 1 if self.comes_back else 0
            return 0, "REBOOTING\n", ""
        if "boot_id" in script:
            return 0, f"boot-{self.boots}\n", ""
        if "is-system-running" in script:
            return 0, "running\n", ""
        if "puppet agent -t" in script:
            self.applied = True
            return 0, "AGENT_RC=0\n", ""
        if script == "check-now":
            return 0, "ok\n" if self.applied else "no\n", ""
        if script == "check-boot":  # what the class configures takes effect only at boot
            return 0, "ok\n" if self.applied and self.boots else "no\n", ""
        return 0, "", ""  # the fresh mark, host names, values


def reboot_run(path, node, monkeypatch):
    monkeypatch.setattr(runner.time, "sleep", lambda *_: None)
    monkeypatch.setattr(runner, "REBOOT_TIMEOUT", 1)
    shell = runner.Shell(["ssh"])
    shell.run = node.run
    shell.close = lambda m: setattr(node, "closed", node.closed + 1)
    provider = runner.Provider(shell, None, {"ubuntu": [runner.Machine("ubuntu", "p8test@node", "203.0.113.20")]})
    applier = runner.Applier("agent", shell)
    return runner.Run(path, provider, applier, shell, {"name": "puppet.example.invalid", "addr": "203.0.113.10"},
                      "/opt/site").run("agent", None, say=lambda *_: None)


def test_the_reboot_step_runs_the_after_reboot_checks_on_the_rebooted_node(tmp_path, monkeypatch):
    assert setfile.validate(reboot_set(tmp_path)) == []
    node = BootingNode()
    record = reboot_run(reboot_set(tmp_path), node, monkeypatch)
    assert record["outcome"] == "ALL_PASS", record["problems"]
    assert [r["ok"] for r in record["clean"]] == [True, True]  # both fail on the clean node
    rb = record["reboot"]
    assert rb["ok"] and (rb["boot_id_before"], rb["boot_id_after"], rb["system"]) == ("boot-0", "boot-1", "running")
    assert node.closed == 1  # the shared connection to the node is closed once it goes down
    assert [(r["id"], r.get("after_reboot", False)) for r in record["applied"]] == \
        [("made-now", False), ("back-after-boot", True)]
    # the reboot is the run's own: the node stays fresh
    assert record["nodes"]["node"]["fresh"] is True and record["nodes"]["node"]["boot_id_at_end"] == "boot-1"
    reboot_at = node.calls.index(runner.REBOOT)
    assert node.calls.index("check-boot", node.calls.index("check-boot") + 1) > reboot_at > \
        max(i for i, s in enumerate(node.calls) if s == "check-now")


def test_a_node_that_does_not_come_back_is_the_environments_failure(tmp_path, monkeypatch):
    record = reboot_run(reboot_set(tmp_path), BootingNode(comes_back=False), monkeypatch)
    assert record["outcome"] == "ENVIRONMENT_FAILED"
    assert "did not come back with a new boot id" in record["problems"][-1]
    assert record["nodes"]["node"]["fresh"] is False


def test_a_set_without_after_reboot_checks_never_reboots(monkeypatch):
    node = FakeNode()
    record = make(node).run("agent", None, say=lambda *_: None)
    assert "reboot" not in record and record["outcome"] == "ALL_PASS"


@pytest.mark.parametrize("change, problem", [
    ({"reboot": None}, "after_reboot needs the set's `reboot:` block"),
    ({"reboot": {"why": "short"}}, "reboot takes why"),
    ({"marked": False}, "reboot: no check is marked after_reboot: true"),
    ({"marked": "yes"}, "after_reboot is `true`"),
])
def test_the_reboot_block_and_the_after_reboot_checks_need_each_other(tmp_path, change, problem):
    import yaml  # noqa: PLC0415
    path = reboot_set(tmp_path)
    data = yaml.safe_load(path.read_text())
    if "reboot" in change:
        if change["reboot"] is None:
            del data["reboot"]
        else:
            data["reboot"] = change["reboot"]
    if change.get("marked") is False:
        del data["checks"][1]["after_reboot"]
    elif "marked" in change:
        data["checks"][1]["after_reboot"] = change["marked"]
    path.write_text(yaml.safe_dump(data))
    assert any(problem in p for p in setfile.validate(path)), setfile.validate(path)


# ------------------------------------------------------------------ platforms (HQ 2026-12-02 rulings, ruling 4)

def platform_set(tmp_path, base="ubuntu"):
    data = {"class": "x", "fixture": "defaults", "purpose": "p" * 40,
            "outcomes": [{"outcome": "the thing is made on each node", "from": "manifests/x.pp:1",
                          "checks": ["made", "made-on-redhat"]}],
            "checks": [{"id": "made", "what": "w", "control": "negative", "probe": "check-{{NODE:" + base + "}}",
                        "expect": {"stdout": "^ok$"}, "derived_from": [{"path": "manifests/x.pp", "lines": "1"}]},
                       {"id": "made-on-redhat", "what": "w", "control": "negative", "probe": "check-rh",
                        "variant": "rhel", "expect": {"stdout": "^ok$"},
                        "derived_from": [{"path": "manifests/x.pp", "lines": "1"}]}],
            "variants": [{"name": "rhel", "why": "the RedHat branch on a RedHat node", "node": "rhel9"}],
            "apply": {"resource_type": "class", "node": base,
                      "catalog": {"Debian": [{"class": "x"}], "RedHat": [{"class": "x"}]}}}
    path = tmp_path / "x.yml"
    path.write_text(__import__("yaml").safe_dump(data))
    return path


class PlatformNode:
    def __init__(self):
        self.applied, self.calls = set(), []

    def run(self, m, script, timeout=120, prefix="", root=True):
        self.calls.append((m.dest, script))
        if "behaviour-suite/used" in script:
            return 0, "", ""
        if script.startswith("hostname -s"):
            return 0, f"{m.dest.split('@')[-1]}\n", ""
        if "puppet agent -t" in script:
            self.applied.add(m.dest)
            return 0, "AGENT_RC=0\n", ""
        if script.startswith("check-"):
            return 0, ("ok\n" if m.dest in self.applied else "no\n"), ""
        return 0, "", ""


def platform_run(path, node, platform, machines):
    shell = runner.Shell(["ssh"])
    shell.run = node.run
    provider = runner.Provider(shell, None, {k: [runner.Machine(k, d, a)] for k, d, a in machines})
    applier = runner.Applier("agent", shell)
    return runner.Run(path, provider, applier, shell, {"name": "puppet.example.invalid", "addr": "203.0.113.10"},
                      "/opt/site", platform=platform).run("agent", None, say=lambda *_: None)


def test_on_a_platform_the_mapped_kind_runs_and_an_unmapped_variant_is_not_run_never_passed(tmp_path):
    path = platform_set(tmp_path)
    assert setfile.validate(path) == []
    node = PlatformNode()
    plat = {"name": "p8test-next", "map": {"ubuntu": "ubuntu-next"}}
    record = platform_run(path, node, plat, [("ubuntu-next", "p8test@next", "203.0.113.30")])
    assert record["platform"] == "p8test-next"
    assert record["nodes"]["node"]["kind"] == "ubuntu-next" and record["nodes"]["node"]["set_kind"] == "ubuntu"
    assert [r["passed"] for r in record["applied"]] == [True]
    # the set's own kind still names the run's node in its probes ({{NODE:ubuntu}} is the stand-in)
    assert ("p8test@next", "check-next") in node.calls
    rhel = record["variants"]["rhel"]
    assert rhel["outcome"] == "NOT_RUN" and "not run on this platform" in rhel["not_run_reason"]
    assert rhel["applied"] == [] and rhel["clean"] == []
    assert record["outcome"] == "ALL_PASS"  # the base run's; the variant adds nothing and passes nothing
    xml = results.junit("x", record).decode()
    assert "not run on this platform" in xml


def test_a_set_whose_runs_are_all_off_the_platform_is_not_run(tmp_path):
    path = platform_set(tmp_path, base="ubuntu2")
    record = platform_run(path, PlatformNode(), {"name": "p8test-next", "map": {"ubuntu": "ubuntu-next"}}, [])
    assert record["outcome"] == "NOT_RUN" and record["variants"]["rhel"]["outcome"] == "NOT_RUN"
    assert results.OUTCOME_RC[record["outcome"]] == 4


def test_without_a_platform_every_run_uses_its_own_kind(tmp_path):
    path = platform_set(tmp_path)
    record = platform_run(path, PlatformNode(), None, [("ubuntu", "p8test@node", "203.0.113.20"),
                                                     ("rhel9", "p8test@rh", "203.0.113.21")])
    assert record["platform"] is None and record["outcome"] == "ALL_PASS"
    assert record["variants"]["rhel"]["outcome"] == "ALL_PASS"
    assert "set_kind" not in record["nodes"]["node"]


def test_combined_ignores_runs_not_on_the_platform():
    assert results.combined(["ALL_PASS", "NOT_RUN"]) == "ALL_PASS"
    assert results.combined(["FINDINGS", "NOT_RUN"]) == "FINDINGS"
    assert results.combined(["NOT_RUN", "NOT_RUN"]) == "NOT_RUN"
    assert results.combined([None, "NOT_RUN"]) == "ENVIRONMENT_FAILED"


@pytest.mark.parametrize("display, plasma, up", [
    ("7", True, True),     # a graphical session and plasmashell: logged in
    ("", True, False),     # plasmashell without a graphical session (e.g. a stale process): not logged in
    ("7", False, False),   # a graphical session whose shell has not started yet: not yet
])
def test_the_session_test_reads_logind_not_who(tmp_path, display, plasma, up):
    """Ubuntu 26.04 keeps no utmp and its `who` prints UIDs, so the session is read from logind's Display property."""
    import subprocess
    bin_ = tmp_path / "bin"
    bin_.mkdir()
    (bin_ / "loginctl").write_text(
        '#!/bin/sh\n[ "$1 $2 $3 $4 $5" = "show-user p8testuser -p Display --value" ] || exit 9\n'
        f'echo "{display}"\n')
    (bin_ / "pgrep").write_text(f'#!/bin/sh\nexit {0 if plasma else 1}\n')
    (bin_ / "who").write_text('#!/bin/sh\necho "who must not be called" >&2; exit 7\n')
    for f in bin_.iterdir():
        f.chmod(0o755)
    script = f'u=p8testuser\nif {runner.SESSION_IS_UP}; then echo UP; else echo DOWN; fi\n'
    out = subprocess.run(["sh", "-c", script], capture_output=True, text=True,
                         env={"PATH": f"{bin_}:/usr/bin:/bin"}).stdout
    assert out == ("UP\n" if up else "DOWN\n")
    assert "who" not in runner.SESSION_LOGIN.format(user="p8testuser").split()


# HQ 2026-12-13 (3) ruling 4: values only one OS release needs come from a release overlay, by the node's own release
def overlay_case(tmp_path):
    (tmp_path / "releases" / "ubuntu-26.04").mkdir(parents=True)
    (tmp_path / "x.json").write_text(json.dumps({"version": "8.0", "base_dir": "/srv"}))
    (tmp_path / "releases" / "ubuntu-26.04" / "x.json").write_text(json.dumps({"version": "8.4"}))
    return {"class": "x", "apply": {"resource_type": "class", "node": "ubuntu", "catalog": {"Debian": [{"class": "x"}]}}}


def test_a_release_overlay_overrides_the_keys_it_names_on_its_release_only(tmp_path):
    data = overlay_case(tmp_path)
    on = lambda release: mf.build(data, "ubuntu", setfile.kinds(), [tmp_path], tmp_path, release=release)  # noqa: E731
    assert on("ubuntu-26.04").splitlines() == ["class { 'infra_populi::x':", "  version => '8.4',",
                                               "  base_dir => '/srv',", "}"]
    assert "version => '8.0'" in on("ubuntu-24.04") and "version => '8.0'" in on(None)


def test_an_overlay_alone_declares_the_class_with_its_keys(tmp_path):
    data = overlay_case(tmp_path)
    (tmp_path / "x.json").unlink()
    assert mf.build(data, "ubuntu", setfile.kinds(), [tmp_path], tmp_path, release="ubuntu-26.04").splitlines() == [
        "class { 'infra_populi::x':", "  version => '8.4',", "}"]


def test_param_values_name_the_run_s_parameters_the_class_under_test_first(tmp_path):
    data = overlay_case(tmp_path)
    data["apply"]["catalog"]["Debian"] = [{"class": "b"}, {"class": "x"}]
    (tmp_path / "b.json").write_text(json.dumps({"version": "9", "root_pw": "p8test", "list": [1]}))
    v = mf.param_values(data, "ubuntu", setfile.kinds(), [tmp_path], release="ubuntu-26.04")
    assert v == {"PARAM:root-pw": "p8test", "PARAM:base-dir": "/srv"}  # version: x says 8.4, b 9: two values, so none
    (tmp_path / "b.json").write_text(json.dumps({"version": "8.4", "on": True}))
    v = mf.param_values(data, "ubuntu", setfile.kinds(), [tmp_path], release="ubuntu-26.04")
    assert v == {"PARAM:version": "8.4", "PARAM:base-dir": "/srv", "PARAM:on": "true"}


def test_an_overlay_s_null_leaves_the_key_out_and_its_param_value_is_empty(tmp_path):
    # HQ 2026-12-14 ruling 3: mysql_server on 26.04 is declared without version (the class's default, the unversioned
    # package); the checks read {{PARAM:version}} as the empty value there
    data = overlay_case(tmp_path)
    (tmp_path / "releases" / "ubuntu-26.04" / "x.json").write_text(json.dumps({"version": None}))
    assert mf.build(data, "ubuntu", setfile.kinds(), [tmp_path], tmp_path, release="ubuntu-26.04").splitlines() == [
        "class { 'infra_populi::x':", "  base_dir => '/srv',", "}"]
    v = mf.param_values(data, "ubuntu", setfile.kinds(), [tmp_path], release="ubuntu-26.04")
    assert v == {"PARAM:version": "", "PARAM:base-dir": "/srv"}
    v = mf.param_values(data, "ubuntu", setfile.kinds(), [tmp_path], release="ubuntu-24.04")
    assert v == {"PARAM:version": "8.0", "PARAM:base-dir": "/srv"}


def test_a_sets_agent_timeout_reaches_the_apply_and_its_record():
    # HQ 2026-12-24 B: the limit changes how long the tool waits, and every run's record names it
    import sys as _sys  # noqa: PLC0415
    node = runner.Machine("ubuntu", "p8test@node", "203.0.113.20")
    show = [_sys.executable, "-c", "import os; print('GREEN:', os.environ.get('BEHAVIOUR_AGENT_TIMEOUT', 'unset'))"]
    applier = runner.Applier("command", runner.Shell(["ssh"]), show)
    r = applier.apply("x", node, "include x\n", [])
    assert r["agent_timeout_s"] is None and "GREEN: unset" in r["tail"]
    applier.agent_timeout = 2400
    r = applier.apply("x", node, "include x\n", [])
    assert r["agent_timeout_s"] == 2400 and "GREEN: 2400" in r["tail"]
    # the runner's own agent runs (local and agent modes) wait that long too
    seen = []
    shell = runner.Shell(["ssh"])
    shell.run = lambda m, script, timeout=120, **k: seen.append(timeout) or (0, "Notice: Applied catalog", "")
    agent = runner.Applier("agent", shell)
    agent.once(node)
    agent.agent_timeout = 2400
    agent.once(node)
    assert seen == [runner.AGENT_TIMEOUT, 2400]
