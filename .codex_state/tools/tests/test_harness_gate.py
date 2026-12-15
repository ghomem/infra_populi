"""Gate v2 (step 1.1): run 2 must exit 0, exec/removed events fail, agent runs time out."""

from conftest import TOOLS
import pytest

pytestmark = pytest.mark.slow  # excluded from the per-commit fast subset (HQ 2026-11-11 ruling 3)

SCRIPT = str(TOOLS / "test_class.sh")
AGENT = r"puppet8node sudo /opt/puppetlabs/bin/puppet agent -t"
EXEC_EVENT = "Notice: /Stage[main]/Main/Node[puppet8node]/Exec[p8test unguarded exec]/returns: executed successfully\n"
PLUGINSYNC = "\x1b[mNotice: /File[/opt/puppetlabs/puppet/cache/lib/facter/apt_updates.rb]/ensure: defined content as '{sha256}f8'\x1b[0m\n"
APPLIED = "Notice: Applied catalog in 1.02 seconds\n"


def agent_runs(lab, *runs):
    lab.world["ssh"].insert(0, {"match": AGENT, "outputs": list(runs)})


def harness(lab, **env):
    return lab.run([SCRIPT, "--fixture", "unguarded_exec"], env={k: str(v) for k, v in env.items()})


def test_unguarded_exec_is_red(lab):
    agent_runs(lab, {"rc": 2, "stdout": EXEC_EVENT + APPLIED}, {"rc": 2, "stdout": EXEC_EVENT + APPLIED})
    proc = harness(lab)
    assert proc.returncode == 1
    assert "not idempotent" in proc.stderr and "executed successfully" in proc.stderr
    assert "GREEN" not in proc.stdout


def test_run2_exit_2_without_matching_text_is_red(lab):
    agent_runs(lab, {"rc": 2, "stdout": APPLIED}, {"rc": 2, "stdout": "Warning: something\n" + APPLIED})
    proc = harness(lab)
    assert proc.returncode == 1
    assert "Run 2 exited 2" in proc.stderr


def test_removed_on_run2_is_red_even_with_exit_0(lab):
    agent_runs(lab, {"rc": 2, "stdout": APPLIED},
               {"rc": 0, "stdout": "Notice: /Firewall[999 drop]/ensure: removed\n" + APPLIED})
    assert harness(lab).returncode == 1


# HQ review of the behaviour suite (2026-11-27) ruling 1: a run that logs an error fails, even when Puppet exits 0 (an
# exec check that times out is logged as an error and the exec taken as in sync); one gate with the public runner.
CHECK_TIMEOUT = ("\x1b[1;31mError: /Stage[main]/Main/Node[puppet8node]/Exec[p8test unguarded exec]/unless: Check "
                 "\"sleep 400\" exceeded timeout\x1b[0m\n")


@pytest.mark.parametrize("which", ["run 1", "run 2"])
def test_a_logged_error_in_either_run_is_red_even_with_exit_0(lab, which):
    first = {"rc": 2, "stdout": (CHECK_TIMEOUT if which == "run 1" else "") + EXEC_EVENT + APPLIED}
    second = {"rc": 0, "stdout": (CHECK_TIMEOUT if which == "run 2" else "") + APPLIED}
    agent_runs(lab, first, second)
    proc = harness(lab)
    assert proc.returncode == 1 and "A run logged an error." in proc.stderr
    assert "exceeded timeout" in proc.stderr and "GREEN" not in proc.stdout


def test_a_run_larger_than_an_environment_variable_still_reaches_the_gate(lab):
    # 2026-11-27: node_base's run 1 is larger than one environment variable may be (128 KiB); the gate then got no
    # input and the harness failed closed. The outputs now go through files.
    big = "".join(f"Notice: /Stage[main]/X/File[/etc/p8test/{i}]/ensure: created\n" for i in range(4000))
    assert len(big) > 200_000
    agent_runs(lab, {"rc": 2, "stdout": big + APPLIED}, {"rc": 0, "stdout": APPLIED})
    proc = harness(lab)
    assert proc.returncode == 0, proc.stderr[-500:]
    assert "GREEN: run 2 exited 0 with no change events (gate v2)." in proc.stdout


def test_the_harness_and_the_public_runner_share_one_gate():
    import re
    text = (TOOLS / "test_class.sh").read_text()
    assert "python3 -m behaviour.gate" in text and "RUN2_FORBIDDEN_RE\" <<<\"$out2\"" not in text
    assert not re.search(r"^filter_expected_run2\(\)|^run2_silent_changes\(\)", text, re.M)


def test_clean_run2_is_green(lab):
    agent_runs(lab, {"rc": 2, "stdout": EXEC_EVENT + APPLIED}, {"rc": 0, "stdout": APPLIED})
    proc = harness(lab)
    assert proc.returncode == 0, proc.stderr
    assert proc.stdout.strip().endswith("GREEN: run 2 exited 0 with no change events (gate v2).")


def test_run1_failure_is_reported_with_exit_code(lab):
    agent_runs(lab, {"rc": 4, "stdout": "Error: boom\n"})
    proc = harness(lab)
    assert proc.returncode == 1
    assert "Agent run 1 failed (exit 4)" in proc.stderr


def test_hung_agent_run_times_out(lab):
    agent_runs(lab, {"rc": 0, "sleep": 5, "stdout": APPLIED})
    proc = harness(lab, AGENT_TIMEOUT_SECONDS=1)
    assert proc.returncode == 1
    assert "Agent run 1 timed out after 1s" in proc.stderr


def test_exactly_two_agent_runs(lab):
    agent_runs(lab, {"rc": 2, "stdout": APPLIED}, {"rc": 0, "stdout": APPLIED})
    assert harness(lab).returncode == 0
    agent_calls = [c for c in lab.calls("ssh") if "agent -t" in " ".join(c)]
    assert len(agent_calls) == 2


def test_fixture_name_is_validated(lab):
    proc = lab.run([SCRIPT, "--fixture", "../etc/passwd"])
    assert proc.returncode == 1 and "Invalid fixture name" in proc.stderr


def test_revert_first_restores_before_deploy_and_counts_run1_events(lab):
    agent_runs(lab, {"rc": 2, "stdout": EXEC_EVENT + EXEC_EVENT + APPLIED}, {"rc": 0, "stdout": APPLIED})
    proc = lab.run([SCRIPT, "--revert-first", "--fixture", "guarded_exec"])
    assert proc.returncode == 0, proc.stderr
    calls = lab.calls()
    restore = calls.index(["VBoxManage", "snapshot", "ubuntu24-puppet8-Node", "restore", "P8NODE_BASELINE_GREEN_v6"])
    first_rsync = next(i for i, c in enumerate(calls) if c[0] == "rsync")
    assert restore < first_rsync
    assert "RUN1_EVENTS: 2 catalog, 0 pluginsync (rc 2; node reverted first)" in proc.stdout


def test_revert_first_reads_the_node_s_identities_after_the_revert_and_before_run_1(lab):
    # HQ 2026-12-13 ruling 3: the reviewer's fixtures check takes the clean node's NICs and accounts from here
    lab.world["read_stdin"] = True
    lab.world["ssh"].insert(0, {"match": r"bash -s.*/sys/class/net/\*.*/device.*getent passwd",
                                "stdout": "enp0s3,enp0s8\nsalatiel,p8testuser\n"})
    agent_runs(lab, {"rc": 2, "stdout": EXEC_EVENT + APPLIED}, {"rc": 0, "stdout": APPLIED})
    proc = lab.run([SCRIPT, "--revert-first", "--fixture", "guarded_exec"])
    assert proc.returncode == 0, proc.stderr
    out = proc.stdout
    assert "NODE_IDENTITIES nics=enp0s3,enp0s8 users=salatiel,p8testuser" in out
    assert out.index("REVERT_METRICS") < out.index("NODE_IDENTITIES") < out.index("RUN1_EVENTS")


def test_a_harness_without_revert_first_reads_no_identities(lab):
    agent_runs(lab, {"rc": 2, "stdout": EXEC_EVENT + APPLIED}, {"rc": 0, "stdout": APPLIED})
    proc = lab.run([SCRIPT, "--fixture", "guarded_exec"])
    assert "NODE_IDENTITIES" not in proc.stdout


def test_revert_first_with_no_run1_events_warns(lab):
    agent_runs(lab, {"rc": 0, "stdout": APPLIED}, {"rc": 0, "stdout": APPLIED})
    proc = lab.run([SCRIPT, "--revert-first", "--fixture", "guarded_exec"])
    assert proc.returncode == 0
    assert "applied nothing" in proc.stderr


def test_failed_revert_stops_before_deploy(lab):
    lab.world["vms"]["ubuntu24-puppet8-Node"]["state"] = "restoring"
    proc = lab.run([SCRIPT, "--revert-first", "--fixture", "guarded_exec"])
    assert proc.returncode == 1 and "Node revert failed" in proc.stderr
    assert lab.calls("rsync") == []


def test_revert_first_rejects_render_only(lab):
    proc = lab.run([SCRIPT, "--revert-first", "--render-only", "infra_populi::dns_client"])
    assert proc.returncode == 1


def test_pluginsync_is_not_counted_as_class_events(lab):
    # Real shape from puppet_backup on 2026-10-26: 116 pluginsync lines, 9 catalog events.
    agent_runs(lab, {"rc": 2, "stdout": PLUGINSYNC * 3 + APPLIED}, {"rc": 0, "stdout": APPLIED})
    proc = lab.run([SCRIPT, "--revert-first", "--fixture", "guarded_exec"])
    assert "RUN1_EVENTS: 0 catalog, 3 pluginsync" in proc.stdout
    assert "applied nothing" in proc.stderr


COVERAGE_CALL = r"sudo -n python3 - puppet8node .*config print client_datadir --section agent.* infra_populi::puppet_backup$"
CLEAN = [{"rc": 2, "stdout": APPLIED}, {"rc": 0, "stdout": APPLIED}]


def test_coverage_lists_target_resources_and_is_green(lab):
    real = TOOLS.parent / "logs" / "green" / "puppet_backup.json"
    before = real.stat().st_mtime_ns if real.exists() else None
    agent_runs(lab, *CLEAN)
    lab.world["ssh"].insert(0, {"match": COVERAGE_CALL, "stdout":
        "COVERAGE infra_populi::puppet_backup: 2 concrete resources (+1 defined-type instances)\n"
        "  Cron[cron_puppet_backup]\n"})
    proc = lab.run([SCRIPT, "infra_populi::puppet_backup"])
    assert proc.returncode == 0, proc.stderr
    assert "COVERAGE infra_populi::puppet_backup: 2 concrete" in proc.stdout
    coverage_calls = [c for c in lab.calls("ssh") if "python3 -" in " ".join(c)]
    assert len(coverage_calls) == 1
    assert "filesystem_base" not in " ".join(coverage_calls[0])  # required base is not a target
    # a stub GREEN stamps into the test's own dir, never the real repo's logs (record_green.sh trusts those)
    assert (lab.root / "green" / "puppet_backup.json").is_file()
    assert (real.stat().st_mtime_ns if real.exists() else None) == before


def test_zero_coverage_is_red(lab):
    agent_runs(lab, *CLEAN)
    lab.world["ssh"].insert(0, {"match": COVERAGE_CALL, "rc": 3, "stdout":
        "COVERAGE infra_populi::puppet_backup: 0 concrete resources (+0 defined-type instances)\n"})
    proc = lab.run([SCRIPT, "infra_populi::puppet_backup"])
    assert proc.returncode == 1
    assert "no concrete resources" in proc.stderr and "GREEN" not in proc.stdout


def test_unreadable_catalog_is_red(lab):
    agent_runs(lab, *CLEAN)
    lab.world["ssh"].insert(0, {"match": COVERAGE_CALL, "rc": 1})
    proc = lab.run([SCRIPT, "infra_populi::puppet_backup"])
    assert proc.returncode == 1 and "could not read" in proc.stderr


RESOURCE_API_CREATE = ("Notice: /Stage[main]/Infra_populi::Firewall_addon_caching_nameserver/"
                       "Firewall[1301 accept nameserver]/ensure: defined 'ensure' as 'present'\n")


def test_resource_api_creation_counts_on_run1(lab):
    # Real line from puppetlabs-firewall 8.3.0 on 2026-10-27 (sweep: counted as 0 before the fix).
    agent_runs(lab, {"rc": 2, "stdout": RESOURCE_API_CREATE + APPLIED}, {"rc": 0, "stdout": APPLIED})
    proc = lab.run([SCRIPT, "--revert-first", "--fixture", "guarded_exec"])
    assert "RUN1_EVENTS: 1 catalog" in proc.stdout


def test_resource_api_creation_on_run2_is_red(lab):
    agent_runs(lab, {"rc": 2, "stdout": RESOURCE_API_CREATE + APPLIED}, {"rc": 0, "stdout": RESOURCE_API_CREATE + APPLIED})
    proc = harness(lab)
    assert proc.returncode == 1 and "not idempotent" in proc.stderr


def test_harness_writes_revert_and_harness_metrics_events_on_green_and_red(lab):
    import json
    agent_runs(lab, {"rc": 2, "stdout": APPLIED}, {"rc": 0, "stdout": APPLIED})
    lab.world["ssh"].insert(0, {"match": COVERAGE_CALL, "stdout":
        "COVERAGE infra_populi::puppet_backup: 2 concrete resources (+1 defined-type instances)\n"})
    lab.world["ssh"].insert(0, {"match": r'sudo -n cat "\$\(sudo -n \$P config print lastrunfile', "stdout":
        "resources:\n  changed: 9\n  total: 26\ntime:\n  total: 10.4\ntransaction_uuid: u-1\n"})
    assert lab.run([SCRIPT, "--revert-first", "infra_populi::puppet_backup"]).returncode == 0
    events = [json.loads(l) for l in (lab.root / "metrics" / "events.jsonl").read_text().splitlines()]
    assert [e["kind"] for e in events] == ["revert", "harness"]
    assert events[0]["data"]["snapshot"] == "P8NODE_BASELINE_GREEN_v6"
    h = events[1]["data"]
    assert h["rc"] == 0 and h["revert_first"] is True and h["run1_events"] == 0 and h["reason"] is None
    assert [r["transaction_uuid"] for r in h["agent_runs"]] == ["u-1", "u-1"] and h["agent_runs"][0]["res_changed"] == 9

    agent_runs(lab, {"rc": 4, "stdout": "Error: boom\n"})
    assert lab.run([SCRIPT, "infra_populi::puppet_backup"]).returncode == 1
    last = json.loads((lab.root / "metrics" / "events.jsonl").read_text().splitlines()[-1])
    assert last["kind"] == "harness" and last["data"]["rc"] == 1 and "Agent run 1 failed" in last["data"]["reason"]



# HQ NAT review F: the revert reports the bytes its boot and package refresh received on NIC1; the harness the bytes
# its agent runs received (counter delta); a counter that went down (a reboot) gives no figure.
def test_revert_and_harness_events_carry_nic1_bytes(lab):
    import json
    agent_runs(lab, {"rc": 2, "stdout": APPLIED}, {"rc": 0, "stdout": APPLIED})
    lab.world["ssh"].insert(0, {"match": COVERAGE_CALL, "stdout":
        "COVERAGE infra_populi::puppet_backup: 2 concrete resources (+1 defined-type instances)\n"})
    lab.world["ssh"].insert(0, {"match": r"statistics/rx_bytes", "outputs": [
        {"stdout": "50000000\n"}, {"stdout": "50000000\n"}, {"stdout": "80000000\n"}]})  # revert, harness start, end
    assert lab.run([SCRIPT, "--revert-first", "infra_populi::puppet_backup"]).returncode == 0
    events = [json.loads(l) for l in (lab.root / "metrics" / "events.jsonl").read_text().splitlines()]
    assert events[0]["kind"] == "revert" and events[0]["data"]["nic1_rx_bytes"] == 50_000_000
    assert events[1]["kind"] == "harness" and events[1]["data"]["nic1_rx_bytes"] == 30_000_000
    agent_runs(lab, {"rc": 2, "stdout": APPLIED}, {"rc": 0, "stdout": APPLIED})
    lab.world["ssh"][0] = {"match": r"statistics/rx_bytes", "outputs": [{"stdout": "90000000\n"}, {"stdout": "1000\n"}]}
    lab.run([SCRIPT, "infra_populi::puppet_backup"])  # the counter went down between start and end
    last = json.loads((lab.root / "metrics" / "events.jsonl").read_text().splitlines()[-1])
    assert last["kind"] == "harness" and last["data"]["nic1_rx_bytes"] is None

def test_fixture_runs_write_no_metrics(lab):
    agent_runs(lab, {"rc": 2, "stdout": APPLIED}, {"rc": 0, "stdout": APPLIED})
    assert harness(lab).returncode == 0
    assert not (lab.root / "metrics" / "events.jsonl").exists()


# --- HQ 2026-11-10 ruling 1: plan expected_run2_events (packages_base: Exec[apt_update])
APT_EVENT = "Notice: /Stage[main]/Apt::Update/Exec[apt_update]/returns: executed successfully\n"
PKG_COVERAGE = {"match": r"python3 - puppet8node infra_populi::packages_base$", "stdout":
                "COVERAGE infra_populi::packages_base: 7 concrete resources (+0 defined-type instances)\n"}


def test_expected_run2_event_only_is_green(lab):
    agent_runs(lab, {"rc": 2, "stdout": APT_EVENT + APPLIED}, {"rc": 2, "stdout": APT_EVENT + APPLIED})
    lab.world["ssh"].insert(0, PKG_COVERAGE)
    proc = lab.run([SCRIPT, "infra_populi::packages_base"])
    assert proc.returncode == 0, proc.stderr
    assert "RUN2_EXPECTED_EVENTS: 1 from Exec[apt_update]" in proc.stdout
    assert "GREEN: run 2 events limited to the plan's expected_run2_events (Exec[apt_update] Exec[dnf-makecache])" in proc.stdout


def test_an_unexpected_event_beside_an_expected_one_is_red(lab):
    other = "Notice: /Stage[main]/Infra_populi::Packages_base/Package[vim]/ensure: created\n"
    agent_runs(lab, {"rc": 2, "stdout": APPLIED}, {"rc": 2, "stdout": APT_EVENT + other + APPLIED})
    lab.world["ssh"].insert(0, PKG_COVERAGE)
    proc = lab.run([SCRIPT, "infra_populi::packages_base"])
    assert proc.returncode == 1 and "Package[vim]" in proc.stderr and "not idempotent" in proc.stderr


def test_expected_events_do_not_excuse_a_failed_run2(lab):
    agent_runs(lab, {"rc": 2, "stdout": APPLIED}, {"rc": 6, "stdout": APT_EVENT + "Error: boom\n"})
    lab.world["ssh"].insert(0, PKG_COVERAGE)
    proc = lab.run([SCRIPT, "infra_populi::packages_base"])
    assert proc.returncode == 1


def test_class_without_expected_events_still_fails_on_the_same_event(lab):
    agent_runs(lab, {"rc": 2, "stdout": APPLIED}, {"rc": 2, "stdout": APT_EVENT + APPLIED})
    lab.world["ssh"].insert(0, {"match": COVERAGE_CALL, "stdout":
        "COVERAGE infra_populi::puppet_backup: 2 concrete resources (+1 defined-type instances)\n"})
    proc = lab.run([SCRIPT, "infra_populi::puppet_backup"])
    assert proc.returncode == 1 and "Exec[apt_update]" in proc.stderr


def test_inherited_expected_run2_is_named_in_output_and_metrics(lab):
    import json
    # sysmon_base's required_base includes packages_base, whose plan entry is Exec[apt_update]
    agent_runs(lab, {"rc": 2, "stdout": APPLIED}, {"rc": 2, "stdout": APT_EVENT + APPLIED})
    lab.world["ssh"].insert(0, {"match": r"python3 - puppet8node infra_populi::sysmon_base$", "stdout":
                                "COVERAGE infra_populi::sysmon_base: 13 concrete resources (+0 defined-type instances)\n"})
    proc = lab.run([SCRIPT, "infra_populi::sysmon_base"])
    assert proc.returncode == 0, proc.stderr
    assert "[own: none; inherited: Exec[apt_update] via packages_base, Exec[dnf-makecache] via packages_base]" in proc.stdout
    h = [json.loads(l) for l in (lab.root / "metrics" / "events.jsonl").read_text().splitlines()][-1]["data"]
    assert h["run2_expected"] == {"hits": 1, "own": [],
                                  "inherited": {"packages_base": ["Exec[apt_update]", "Exec[dnf-makecache]"]}}


# --- run-2 REPORT stage (batch 3, nginx_frontend_domain): a change logged below notice has no console line
REPORT_CALL = r"puppet/bin/ruby - .*config print lastrunreport"
DEBUG_NOTIFY = ("Notify[Generated Upstream members for p8test.example.com are: {127.0.0.1:8080 in p8test.example.com"
                " => {server => 127.0.0.1, port => 8080}}]")


def report(lab, stdout, rc=0):
    lab.world["ssh"].insert(0, {"match": REPORT_CALL, "stdout": stdout, "rc": rc})


def test_silent_report_change_without_expectation_is_red(lab):
    agent_runs(lab, {"rc": 2, "stdout": APPLIED}, {"rc": 2, "stdout": APPLIED})
    report(lab, "Notify[debug note]\n")
    proc = harness(lab)
    assert proc.returncode == 1 and "not idempotent" in proc.stderr
    assert "Run-2 report, changed with no console event (log level below notice): Notify[debug note]" in proc.stderr


def test_unreadable_run2_report_fails_closed(lab):
    agent_runs(lab, {"rc": 2, "stdout": APPLIED}, {"rc": 2, "stdout": APPLIED})
    report(lab, "", rc=255)
    proc = harness(lab)
    assert proc.returncode == 1 and "report could not be read" in proc.stderr and "GREEN" not in proc.stdout


def test_expected_silent_event_with_a_glob_title_is_green(lab):
    params = lab.root / "home" / ".config" / "infra_populi" / "params"
    params.mkdir(parents=True)
    (params / "infra_populi::nginx_frontend_domain.json").write_text('{"domain": "p8test.example.com"}')
    agent_runs(lab, {"rc": 2, "stdout": APPLIED}, {"rc": 2, "stdout": APPLIED})
    report(lab, DEBUG_NOTIFY + "\n")
    lab.world["ssh"].insert(0, {"match": r"python3 - puppet8node infra_populi::nginx_frontend_domain$", "stdout":
                                "COVERAGE infra_populi::nginx_frontend_domain: 9 concrete resources (+3 defined-type instances)\n"})
    proc = lab.run([SCRIPT, "infra_populi::nginx_frontend_domain"], env={"HOME": str(lab.root / "home")})
    assert proc.returncode == 0, proc.stderr
    assert "RUN2_EXPECTED_EVENTS: 1 from Notify[Generated Upstream members for *]" in proc.stdout
    assert "GREEN: run 2 events limited to the plan's expected_run2_events" in proc.stdout
    import json
    h = [json.loads(l) for l in (lab.root / "metrics" / "events.jsonl").read_text().splitlines()
         if json.loads(l)["kind"] == "harness"][-1]["data"]
    assert h["run2_expected"]["own"][0] == "Notify[Generated Upstream members for *]"  # a ref with spaces, whole
    # its 26.04-only refs (HQ 2026-12-12 ruling 1) are listed too, and allow nothing on this (default) platform
    assert all(r.startswith("ubuntu2604:") for r in h["run2_expected"]["own"][1:])


def test_an_event_on_console_and_in_the_report_counts_once(lab):
    agent_runs(lab, {"rc": 2, "stdout": APPLIED}, {"rc": 2, "stdout": APT_EVENT + APPLIED})
    report(lab, "Exec[apt_update]\n")
    lab.world["ssh"].insert(0, PKG_COVERAGE)
    proc = lab.run([SCRIPT, "infra_populi::packages_base"])
    assert proc.returncode == 0, proc.stderr
    assert "RUN2_EXPECTED_EVENTS: 1 from Exec[apt_update]" in proc.stdout


# HQ 2026-11-18 ruling C2: the master-role node (capability puppet-server) also receives the module under test in its
# own code tree; an ordinary node never does.
def test_a_puppet_server_node_gets_the_module_in_its_own_code_tree(lab):
    lab.world["ssh"].insert(0, {"match": r"p8lab-puppetserver sudo /opt/puppetlabs/bin/puppet agent -t",
                                "outputs": [{"rc": 2, "stdout": EXEC_EVENT + APPLIED}, {"rc": 0, "stdout": APPLIED}]})
    proc = lab.run([SCRIPT, "--node", "puppetserver", "--fixture", "guarded_exec"])
    assert proc.returncode == 0, proc.stderr
    assert any(c[0] == "rsync" and c[-1] == "p8lab-puppetserver:/var/tmp/infra_populi_stage/infra_populi/"
               for c in lab.calls())
    module = "/etc/puppetlabs/code/environments/production/modules/infra_populi"
    assert any("p8lab-puppetserver" in c and f'sudo -n mv "/var/tmp/infra_populi_stage/infra_populi" "{module}"' in " ".join(c)
               for c in lab.calls("ssh"))


def test_an_ordinary_node_gets_no_module_copy(lab):
    agent_runs(lab, {"rc": 2, "stdout": EXEC_EVENT + APPLIED}, {"rc": 0, "stdout": APPLIED})
    proc = lab.run([SCRIPT, "--fixture", "guarded_exec"])
    assert proc.returncode == 0, proc.stderr
    assert [c for c in lab.calls() if c[0] == "rsync" and not c[-1].startswith("puppet8master")] == []


# Between-runs gate (HQ after batch 20, item 6: a harness mode that tolerates a running agent daemon).
DAEMON_LOG = r"puppet8node sudo -n journalctl --no-pager -q -o cat -u puppet\.service -t puppet-agent --since @1795000000 --until @1795000000"


def daemon_log(lab, text, rc=0):
    lab.world["ssh"].insert(0, {"match": DAEMON_LOG, "stdout": text, "rc": rc})


def test_agent_runs_wait_for_the_agent_lock(lab):
    agent_runs(lab, {"rc": 2, "stdout": APPLIED}, {"rc": 0, "stdout": APPLIED})
    assert harness(lab).returncode == 0
    agent_calls = [" ".join(c) for c in lab.calls("ssh") if "agent -t" in " ".join(c)]
    assert len(agent_calls) == 2 and all("--waitforlock 10 --maxwaitforlock 600" in c for c in agent_calls)


def test_a_daemon_run_that_changed_something_between_the_runs_is_red(lab):
    agent_runs(lab, {"rc": 2, "stdout": EXEC_EVENT + APPLIED}, {"rc": 0, "stdout": APPLIED})
    daemon_log(lab, "Requesting catalog from puppet8master:8140\n"
                    "(/Stage[main]/Main/File[/etc/p8test]/content) content changed '{sha256}a' to '{sha256}b'\n"
                    "Applied catalog in 0.50 seconds\n")
    proc = harness(lab)
    assert proc.returncode == 1
    assert "File[/etc/p8test]/content) content changed" in proc.stderr and "the agent daemon" in proc.stderr
    assert "GREEN" not in proc.stdout


def test_a_failed_daemon_run_between_the_runs_is_red(lab):
    agent_runs(lab, {"rc": 2, "stdout": EXEC_EVENT + APPLIED}, {"rc": 0, "stdout": APPLIED})
    daemon_log(lab, "Could not retrieve catalog from remote server: boom\n")
    assert harness(lab).returncode == 1


def test_an_unchanged_daemon_run_between_the_runs_is_green_and_reported(lab):
    agent_runs(lab, {"rc": 2, "stdout": EXEC_EVENT + APPLIED}, {"rc": 0, "stdout": APPLIED})
    daemon_log(lab, "Requesting catalog from puppet8master:8140\nApplied catalog in 0.42 seconds\n")
    proc = harness(lab)
    assert proc.returncode == 0, proc.stderr
    assert "BETWEEN_RUNS: 1 agent daemon run(s) between run 1 and the end of run 2, with no resource event" in proc.stdout


def test_an_unreadable_daemon_log_fails_closed(lab):
    agent_runs(lab, {"rc": 2, "stdout": EXEC_EVENT + APPLIED}, {"rc": 0, "stdout": APPLIED})
    daemon_log(lab, "", rc=1)
    proc = harness(lab)
    assert proc.returncode == 1 and "between-runs gate fails closed" in proc.stderr


def test_zero_coverage_is_green_only_for_a_params_variant_that_declares_nothing(lab, tmp_path):
    """HQ 2026-11-23 ruling 1a: a Phase 3 params variant with no_resources (its class declares nothing)."""
    home = tmp_path / "home"
    variant = home / ".config" / "infra_populi" / "params" / "variants" / "none"
    variant.mkdir(parents=True)
    (variant / "infra_populi::puppet_backup.json").write_text("{}\n")
    agent_runs(lab, *CLEAN)
    lab.world["ssh"].insert(0, {"match": COVERAGE_CALL, "rc": 3, "stdout":
        "COVERAGE infra_populi::puppet_backup: 0 concrete resources (+0 defined-type instances)\n"})
    env = {"HOME": str(home), "P8_PARAMS_VARIANT": "none"}
    proc = lab.run([SCRIPT, "infra_populi::puppet_backup"], env={**env, "P8_VARIANT_NO_RESOURCES": "1"})
    assert proc.returncode == 0, proc.stderr
    assert "COVERAGE: no concrete resources, as the params variant none declares (no_resources)" in proc.stdout
    assert "GREEN_STAMP: none (a Phase 3 variant run" in proc.stdout
    lab.world["ssh"][0]["_i"] = 0
    agent_runs(lab, *CLEAN)
    proc = lab.run([SCRIPT, "infra_populi::puppet_backup"], env=env)  # no opt-in: still RED
    assert proc.returncode == 1 and "no concrete resources" in proc.stderr


# --- first-run convergence (HQ 2026-12-12 ruling 1): a platform-qualified ref and run 3
NSD = "infra_populi::nginx_static_domain"
NSD_FILE = "/etc/nginx/sites-available/static_https_p8test.example.com.conf"
NSD_RUN2 = (f"Notice: /Stage[main]/Main/Node[puppet8node]/Infra_populi::Nginx_static_domain[nginx_static_domain]/"
            f"Nginx::Resource::Server[static_https_p8test.example.com]/Concat[{NSD_FILE}]/File[{NSD_FILE}]/content: "
            "content changed '{sha256}aa' to '{sha256}bb'\n"
            f"Info: Concat[{NSD_FILE}]: Scheduling refresh of Class[Nginx::Service]\n"
            "Info: Class[Nginx::Service]: Scheduling refresh of Service[nginx]\n"
            "Notice: /Stage[main]/Nginx::Service/Service[nginx]: Triggered 'refresh' from 1 event\n")


def nsd_lab(lab, tmp_path, platform_of_default):
    import yaml
    from conftest import TOOLS as T
    data = yaml.safe_load((T.parent / "lab" / "nodes.yml").read_text())
    if platform_of_default:  # the default node kind stands in for a kind of that platform
        data["platforms"][platform_of_default].setdefault("nodes", {})["ubuntu"] = "ubuntu"
    inv = tmp_path / "nodes-convergence.yml"
    inv.write_text(yaml.safe_dump(data))
    params = lab.root / "home" / ".config" / "infra_populi" / "params"
    params.mkdir(parents=True)
    (params / f"{NSD}.json").write_text('{"domain": "p8test.example.com", "www_root": "/var/www/p8test"}')
    lab.world["ssh"].insert(0, {"match": rf"python3 - puppet8node {NSD}$", "stdout":
                                f"COVERAGE {NSD}: 12 concrete resources (+4 defined-type instances)\n"})
    return {"HOME": str(lab.root / "home"), "P8_NODES": str(inv)}


def test_on_its_platform_a_converging_run_2_gets_a_clean_run_3(lab, tmp_path):
    env = nsd_lab(lab, tmp_path, "ubuntu2604")
    agent_runs(lab, {"rc": 2, "stdout": APPLIED}, {"rc": 2, "stdout": NSD_RUN2 + APPLIED}, {"rc": 0, "stdout": APPLIED})
    proc = lab.run([SCRIPT, NSD], env=env)
    assert proc.returncode == 0, proc.stderr
    assert "==> Platform: ubuntu2604" in proc.stdout
    assert "RUN2_CONVERGENCE: run 2 changed only ubuntu2604's first-run convergence refs" in proc.stdout
    assert "first-run convergence settled: run 3 clean" in proc.stdout


def test_a_run_3_that_changes_again_is_red(lab, tmp_path):
    env = nsd_lab(lab, tmp_path, "ubuntu2604")
    agent_runs(lab, {"rc": 2, "stdout": APPLIED}, {"rc": 2, "stdout": NSD_RUN2 + APPLIED},
               {"rc": 2, "stdout": NSD_RUN2 + APPLIED})
    proc = lab.run([SCRIPT, NSD], env=env)
    assert proc.returncode == 1 and "run 3 still applied changes" in proc.stderr.lower()
    assert "GREEN" not in proc.stdout


def test_off_its_platform_the_same_run_2_is_red(lab, tmp_path):
    env = nsd_lab(lab, tmp_path, None)  # the real inventory: the default node is on the default platform
    agent_runs(lab, {"rc": 2, "stdout": APPLIED}, {"rc": 2, "stdout": NSD_RUN2 + APPLIED})
    proc = lab.run([SCRIPT, NSD], env=env)
    assert proc.returncode == 1 and "not idempotent" in proc.stderr
    assert "==> Platform: ubuntu2404" in proc.stdout and "RUN2_CONVERGENCE" not in proc.stdout


def test_a_failed_agent_run_prints_its_errors(lab):
    err = "\x1b[1;31mError: /Stage[main]/X/Package[p8test]/ensure: change from 'purged' to 'present' failed\x1b[0m\n"
    agent_runs(lab, {"rc": 6, "stdout": err + APPLIED})
    proc = harness(lab)
    assert proc.returncode == 1
    assert "Errors logged by agent run 1:\nError: /Stage[main]/X/Package[p8test]/ensure" in proc.stderr
