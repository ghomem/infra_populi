"""Phase 3 runner (HQ batch-3 acceptance B): derived_from bound to the pinned baseline, probes on the node only,
negative controls that must fail on the clean node, JSON + JUnit output, reviewer spot-check and verdict."""

import copy
import sys
import json
import xml.etree.ElementTree as ET

import pytest
import yaml

from conftest import TOOLS, PLANNED_KIND, planned_inventory

pytestmark = pytest.mark.slow  # stub-lab subprocess runs (HQ 2026-11-11 ruling 3: full suite only)

SCRIPT = str(TOOLS / "phase3.py")
CLS = "backup_rsnapshot"
REF_CONF = {"path": "manifests/backup_rsnapshot.pp", "lines": "5-11", "text": 'rsnapshot-${title}.conf'}
REF_CRON = {"path": "manifests/backup_rsnapshot.pp", "lines": "13-19", "text": 'cron { "cron_snapshot_${title}_backup":'}


def check(cid, probe, control="negative", **extra):
    c = {"id": cid, "what": f"{cid} holds", "control": control, "derived_from": [REF_CONF], "probe": probe,
         "expect": {"rc": 0}}
    c.update(extra)
    return copy.deepcopy(c)  # the REF_* templates are shared; tests mutate their copy


PURPOSE = "keeps daily rsnapshot backups of a directory, restorable from the snapshot root"
COVERED = ("--purpose", "covered", "--purpose-evidence", "the checks back up and restore a file")


def check_set(*checks, on="ubuntu", **top):
    """A set for CLS; `on` is the node kind of its apply block, which must be the plan's (or P8_NODE's) kind."""
    data = {"class": CLS, "baseline": "release-0.9.10 (cf477c6)", "fixture": "params",
            "purpose": PURPOSE, "checks": list(checks),
            # the catalog the public runner applies (HQ review of the behaviour suite, ruling 2: runs go through it)
            "apply": {"resource_type": "class", "node": on,
                      "catalog": {"Debian": [{"class": CLS}], "RedHat": [{"class": CLS}]}}}
    ids = [c["id"] for c in checks if isinstance(c, dict) and "id" in c]
    if ids:  # HQ 2026-11-18 ruling 2: the default table maps the purpose to every check of the set
        data["outcomes"] = [{"outcome": "a daily snapshot of the directory exists", "from": "manifests/backup_rsnapshot.pp:5-19",
                             "checks": ids}]
    data.update(top)
    return data


# revert_node.sh stand-in: `--node-state` prints a boot ID per kind (P8_BOOT_<kind> overrides it, to fake a reboot
# mid-run), anything else is logged as a revert.
REVERT_STUB = """#!/bin/sh
case "$*" in
  *--node-state*) kind=$2; eval "b=\\${{P8_BOOT_$kind:-boot-$kind}}"; echo "$b"; echo absent ;;
  *--power-off*) echo "poweroff $2" >> "$(dirname "$0")/log" ;;
  *) echo "{log}" >> "$(dirname "$0")/log"
     kind=$2; eval "m=\\${{P8_MIRROR_$kind:-}}"; [ -z "$m" ] || echo "REVERT_METRICS {{\\"apt_mirror\\":\\"$m\\"}}" ;;
esac
"""


@pytest.fixture
def p3(tmp_path, lab):
    home = tmp_path / "home"
    params = home / ".config" / "infra_populi" / "params"
    params.mkdir(parents=True)
    (params / f"infra_populi::{CLS}.json").write_text("{}\n")
    checks = tmp_path / "checks"
    checks.mkdir()
    revert = tmp_path / "revert.sh"
    revert.write_text(REVERT_STUB.format(log="reverted"))
    harness = tmp_path / "harness.sh"
    harness.write_text(HARNESS_STUB.format(python=sys.executable, lib=SUITE_LIB, checks=checks, params=params))
    for f in (revert, harness):
        f.chmod(0o755)
    lab.world["read_stdin"] = True

    class P3:
        dir = checks
        log = tmp_path / "log"

        def write(self, data):
            (checks / f"{CLS}.yml").write_text(yaml.safe_dump(data, sort_keys=False))

        def probe_rule(self, marker, clean, applied):
            """ssh answers for a probe containing `marker`: first call = clean phase, second = applied phase."""
            lab.world["ssh"].insert(0, {"match": marker, "outputs": [clean, applied]})

        def env(self, **env):
            return {"P8_PARAMS_DIR": str(params), "P8_PHASE3_DIR": str(checks), "P8_PHASE3_REVERT": str(revert),
                    "P8_PHASE3_HARNESS": str(harness), **env}

        def coverage(self, cls, judge=None, **env):
            """A coverage file for the verdict (HQ 2026-12-03 ruling 5): the template's items, each judged by `judge`
            (item, tool) -> entry; by default a check of the item's run that cites it, else its tool lead."""
            proc = lab.run(["python3", str(TOOLS / "review_coverage.py"), "template", cls], env=self.env(**env))
            assert proc.returncode == 0, proc.stderr
            items = json.loads(proc.stdout)
            data = yaml.safe_load((checks / f"{cls}.yml").read_text())

            def default(key, tool):  # a check of the item's run (for an arm: of the run its leads name)
                run = tool.get("run") or next((lead.split("(")[1].split(" ")[0] for lead in tool["leads"]
                                                if lead.startswith("exercised")), "base")
                cid = next((c["id"] for c in data.get("checks") or [] if c.get("variant", "base") == run), None)
                if tool.get("status") == "the class default":
                    return {"class_default": True}
                return {"check": cid, "observes": "the stub run shows this item"} if cid else {"gap": "no check of its run"}
            path = tmp_path / f"coverage-{len(list(tmp_path.glob('coverage-*.json')))}.json"
            path.write_text(json.dumps({k: (judge or default)(k, v["tool"]) for k, v in items.items()}))
            return path

        def run(self, *args, **env):
            if args[:1] == ("verdict",) and "--coverage" not in args and "--no-coverage" not in args:
                args = (*args, "--coverage", str(self.coverage(args[1], **env)))
            args = tuple(a for a in args if a != "--no-coverage")
            return lab.run(["python3", SCRIPT, *args], env=self.env(**env))

        def result(self, role="author"):
            (path,) = sorted((checks / "results" / CLS).glob(f"*-{role}.json"))[-1:]
            return json.loads(path.read_text()), ET.parse(path.with_suffix(".xml")).getroot()

    return P3()


# The gate-v2 harness stand-in: logs each apply; with --render-only it prints the manifest the suite's own builder makes
# for the set (the lab's apply hook refuses to apply unless the harness renders exactly the runner's manifest).
SUITE_LIB = TOOLS.parents[1] / "spec" / "behaviour" / "lib"
HARNESS_STUB = """#!{python}
import os, sys
from pathlib import Path
args = sys.argv[1:]
if "--render-only" not in args:
    with open(Path(__file__).parent / "log", "a") as f:
        f.write("harness " + " ".join(args) + "\\n")
    print("NODE_FRESH: yes (boot x)")
    print("GREEN: run 2 exited 0 with no change events (gate v2).")
    sys.exit(0)
sys.path.insert(0, "{lib}")
from behaviour import manifest, setfile
cls = args[-1].split("::")[-1]
data, _ = setfile.load(Path("{checks}") / f"{{cls}}.yml")
kind = args[args.index("--node") + 1] if "--node" in args else data["apply"]["node"]
text = manifest.build(data, kind, setfile.kinds(), [Path("{params}"), setfile.SUITE / "fixtures" / "params"],
                      setfile.SUITE / "fixtures", variant=os.environ.get("P8_PARAMS_VARIANT"), render=lambda t: t)
print("# BEGIN CODEX MANAGED")
print(text, end="")
print("# END CODEX MANAGED")
"""

# The public runner reads four of the node's own values over ssh before the clean phase (its host name, the address it
# sees the controller at, its primary address, its release); the probe counts below add them.
VALUE_READS = 4  # host name, controller address, primary address, release (HQ 2026-12-13 (3) ruling 4)

FAIL = {"rc": 1, "stdout": ""}
OK = {"rc": 0, "stdout": "ok\n"}


# ------------------------------------------------------------------ validate

def test_a_set_bound_to_the_baseline_validates(p3):
    p3.write(check_set(check("conf", "test -f /etc/rsnapshot.d/x.conf"),
                       check("moduli", "true", control="invariant", why_invariant="x",
                             derived_from=[{"path": "files/ssh/moduli",
                                            "sha256": "01f903391abe367b549ae37822983bd3d5a8dd3d6465523f3b5f14729573b8b0"}])))
    proc = p3.run("validate", CLS)
    assert proc.returncode == 0, proc.stderr
    assert "VALID backup_rsnapshot: 2 checks (1 negative controls, 0 mutating, 0 mismatch), 2 baseline references at release-0.9.10" in proc.stdout


@pytest.mark.parametrize("mutate, message", [
    (lambda d: d["checks"][0]["derived_from"][0].update(text="no such text"), "is not in those lines at release-0.9.10"),
    (lambda d: d["checks"][0]["derived_from"][0].update(lines="400-401"), "not a range inside 1-21"),
    (lambda d: d["checks"][0]["derived_from"][0].update(path="manifests/nope.pp"), "does not exist at release-0.9.10"),
    (lambda d: d["checks"][0]["derived_from"][0].pop("text"), "`text` (an exact substring of those lines) is required"),
    (lambda d: d["checks"][0].update(derived_from=[]), "derived_from (baseline references) is required"),
    (lambda d: d["checks"][0]["derived_from"].append({"path": "files/ssh/moduli", "sha256": "0" * 64}),
     "sha256 differs from the file at release-0.9.10"),
    (lambda d: d.update(baseline="release-0.9.8"), "!= the class's baseline 'release-0.9.10 (cf477c6)'"),
    (lambda d: d["checks"][0].update(control="invariant", why_invariant="x"), "no negative control"),
    (lambda d: d["checks"].append(check("inv", "true", control="invariant")), "an invariant needs why_invariant"),
    (lambda d: d.update(authoring={"minutes": 5}), "authoring is not entered by hand"),
    (lambda d: d.update(fixture="defaults"), "fixture: defaults but"),
])
def test_invalid_sets_are_refused(p3, mutate, message):
    data = check_set(check("conf", "test -f /x"))
    mutate(data)
    p3.write(data)
    proc = p3.run("validate", CLS)
    assert proc.returncode == 2 and message in proc.stderr, proc.stderr


@pytest.mark.parametrize("probe, why", [
    ("/opt/puppetlabs/bin/puppet agent -t", "runs Puppet"),
    ("ssh puppet8master true", "names another lab host"),
    ("curl -s http://192.168.77.166:8140/", "names another lab host"),
    ("ssh -o BatchMode=yes git@github.com", "ssh to a host other than the node itself"),
    ("scp /etc/passwd x:", "copies to/from another host"),
    ("systemctl restart ssh", "changes a service"),
    ("apt-get -y install rsnapshot", "changes packages"),
    ("rm -f /etc/x", "changes files or accounts"),
    ("echo x > /etc/motd", "redirects into a file"),
])
def test_probes_test_the_node_only_and_change_nothing(p3, probe, why):
    p3.write(check_set(check("conf", probe)))
    proc = p3.run("validate", CLS)
    assert proc.returncode == 2 and why in proc.stderr, proc.stderr


@pytest.mark.parametrize("probe", ["sshd -T 2>&1 | grep -i kex", "test -f /x >/dev/null 2>&1",
                                   "dpkg-query -W rsnapshot",
                                   "sha256sum /etc/ssh/moduli | cut -d' ' -f1"])
def test_read_only_node_probes_are_allowed(p3, probe):
    p3.write(check_set(check("conf", probe)))
    assert p3.run("validate", CLS).returncode == 0


# ------------------------------------------------------------------ run

def test_all_pass_writes_json_and_junit_and_probes_only_the_node(p3, lab):
    p3.write(check_set(check("conf", "probe-conf"), check("cron", "probe-cron", derived_from=[REF_CRON]),
                       check("rsync", "probe-rsync", control="invariant", why_invariant="rsync is in the baseline")))
    p3.probe_rule("probe-conf", FAIL, OK)
    p3.probe_rule("probe-cron", FAIL, OK)
    p3.probe_rule("probe-rsync", OK, OK)
    proc = p3.run("run", CLS)
    assert proc.returncode == 0, proc.stdout + proc.stderr
    record, xml = p3.result()
    assert record["outcome"] == "ALL_PASS" and record["valid"] and record["findings"] == []
    assert [r["ok"] for r in record["clean"]] == [True, True, True] and record["apply"]["node_fresh"]
    assert [s.get("name") for s in xml.iter("testsuite")] == [f"phase3.{CLS}.clean", f"phase3.{CLS}.applied"]
    assert all(s.get("failures") == "0" for s in xml.iter("testsuite"))
    # HQ 2026-12-14 ruling 2: the run stops the node it used when it ends, the default node too
    assert p3.log.read_text().splitlines() == ["reverted", f"harness infra_populi::{CLS}", "poweroff ubuntu"]
    mem = record["laptop_memory"]  # HQ 2026-12-14 ruling 2: the laptop's lowest available memory during the run
    assert mem["samples"] >= 1 and mem["min_available_mb"] == 1048576 and mem["floor_mb"] > 0
    ssh = lab.calls("ssh")
    # 3 probes on the clean node, 3 after the apply, and the public runner's reads of the node's own values (its host
    # name, the address it sees the controller at, its primary address, its release): every call to the node, none elsewhere
    assert len(ssh) == 6 + VALUE_READS and {c[-2] for c in ssh} == {"puppet8node"}
    assert all(c[-1] in ("sudo -n bash -s", "bash -s") for c in ssh)


def test_a_negative_control_that_passes_on_the_clean_node_invalidates_the_set(p3):
    p3.write(check_set(check("conf", "probe-conf")))
    p3.probe_rule("probe-conf", OK, OK)  # already true before the class: proves nothing
    proc = p3.run("run", CLS)
    assert proc.returncode == 2 and "PHASE3 INVALID_SET" in proc.stdout
    record, xml = p3.result()
    assert "controls did not hold on the clean node: conf" in record["problems"][0]
    assert p3.log.read_text().splitlines() == ["reverted", "poweroff ubuntu"]  # never applied; the node stopped
    failure = next(xml.iter("failure"))
    assert failure.get("message") == "negative control passed on the clean node"


def test_an_invariant_that_fails_on_the_clean_node_invalidates_the_set(p3):
    p3.write(check_set(check("conf", "probe-conf"), check("inv", "probe-inv", control="invariant", why_invariant="x")))
    p3.probe_rule("probe-conf", FAIL, OK)
    p3.probe_rule("probe-inv", FAIL, OK)
    proc = p3.run("run", CLS)
    assert proc.returncode == 2 and p3.result()[0]["outcome"] == "INVALID_SET"


def test_a_check_failing_after_apply_is_a_finding(p3):
    p3.write(check_set(check("conf", "probe-conf", expect={"rc": 0, "stdout": "^retain\\tdaily\\t7$"})))
    p3.probe_rule("probe-conf", FAIL, {"rc": 0, "stdout": "retain\tdaily\t9\n"})
    proc = p3.run("run", CLS)
    assert proc.returncode == 1 and "PHASE3 FINDINGS" in proc.stdout
    record, xml = p3.result()
    assert record["findings"] == ["conf"]
    assert any(f.get("message").startswith("check failed after the class was applied") for f in xml.iter("failure"))


def test_stdout_not_and_rc_expectations(p3):
    p3.write(check_set(check("listing", "probe-list", expect={"rc": 0, "stdout_not": "Index of /"})))
    p3.probe_rule("probe-list", {"rc": 7, "stdout": ""}, {"rc": 0, "stdout": "<h1>Index of /</h1>\n"})
    assert p3.run("run", CLS).returncode == 1


def test_a_red_harness_is_apply_failed_and_runs_no_applied_probes(p3, lab, tmp_path):
    p3.write(check_set(check("conf", "probe-conf")))
    p3.probe_rule("probe-conf", FAIL, OK)
    red = tmp_path / "red.sh"
    red.write_text("#!/bin/sh\necho 'ERROR: Run 2 still applied changes' >&2\nexit 1\n")
    red.chmod(0o755)
    proc = p3.run("run", CLS, P8_PHASE3_HARNESS=str(red))
    assert proc.returncode == 3
    record, xml = p3.result()
    assert record["outcome"] == "APPLY_FAILED" and record["applied"] == [] and len(lab.calls("ssh")) == 1 + VALUE_READS
    assert next(xml.iter("skipped")).get("message") == "APPLY_FAILED"


def test_an_invalid_file_never_touches_the_node(p3, lab):
    p3.write(check_set(check("conf", "rm -rf /x")))
    assert p3.run("run", CLS).returncode == 2
    assert lab.calls("ssh") == [] and not p3.log.exists()


# ------------------------------------------------------------------ reviewer

def test_spot_prints_the_baseline_lines_read_from_the_pin(p3):
    p3.write(check_set(check("conf", "probe-conf"), check("cron", "probe-cron", derived_from=[REF_CRON])))
    proc = p3.run("spot", CLS, "--n", "2", "--seed", "7")
    assert proc.returncode == 0, proc.stderr
    assert "SPOT backup_rsnapshot: 2 of 2 references (seed 7)" in proc.stdout
    assert '  |   $myconffile = "/etc/rsnapshot.d/rsnapshot-${title}.conf"' in proc.stdout
    assert '  |     command => "/usr/bin/rsnapshot -c ${myconffile} daily",' in proc.stdout
    assert p3.run("spot", CLS, "--n", "1", "--seed", "7").stdout == p3.run("spot", CLS, "--n", "1", "--seed", "7").stdout


def run_both(p3, applied_for_reviewer=OK):
    p3.write(check_set(check("conf", "probe-conf")))
    p3.probe_rule("probe-conf", FAIL, OK)
    assert p3.run("run", CLS).returncode == 0
    p3.probe_rule("probe-conf", FAIL, applied_for_reviewer)
    p3.run("run", CLS, "--role", "reviewer")


def test_verdict_passes_when_the_reviewer_reproduces_the_author_run(p3):
    run_both(p3)
    proc = p3.run("verdict", CLS, *COVERED, "--derived", "ok", "--evidence", "conf: lines 5-11 declare the file")
    assert proc.returncode == 0 and proc.stdout.startswith("VERDICT PASS"), proc.stdout + proc.stderr
    (path,) = (p3.dir / "reviews" / CLS).glob("*.json")
    verdict = json.loads(path.read_text())
    assert verdict["checks"] == {"reviewer_run": "ok", "author_run": "ok", "reproduced": "ok", "derived_from": "ok",
                                 "nodes_fresh": "ok", "purpose": "ok", "coverage": "ok"}
    assert verdict["nodes"]["node"]["boot_id"] == "boot-ubuntu" and verdict["nodes"]["node"]["fresh"] is True


def test_verdict_fails_when_the_reviewer_node_rebooted_during_its_run(p3, tmp_path):
    p3.write(check_set(check("conf", "probe-conf")))
    p3.probe_rule("probe-conf", FAIL, OK)
    assert p3.run("run", CLS).returncode == 0
    p3.probe_rule("probe-conf", FAIL, OK)
    # the boot ID read at the end differs from the one read after the revert: the stub answers per call count
    counter = tmp_path / "boots"
    (tmp_path / "revert.sh").write_text(
        "#!/bin/sh\ncase \"$*\" in *--node-state*) n=$(cat " + str(counter) + " 2>/dev/null || echo 0); "
        "echo $((n+1)) > " + str(counter) + "; echo boot-$n; echo absent ;; *) echo reverted >> \"$(dirname \"$0\")/log\" ;; esac\n")
    p3.run("run", CLS, "--role", "reviewer")
    record, _ = p3.result("reviewer")
    assert record["nodes"]["node"]["fresh"] is False
    proc = p3.run("verdict", CLS, *COVERED, "--derived", "ok", "--evidence", "x")
    assert proc.returncode == 1 and '"nodes_fresh": "fail"' in proc.stdout and "NOT FRESH" in proc.stdout


def test_verdict_fails_when_the_runs_differ_or_derivation_is_wrong(p3):
    run_both(p3, applied_for_reviewer=FAIL)
    proc = p3.run("verdict", CLS, *COVERED, "--derived", "ok", "--evidence", "x")
    assert proc.returncode == 1 and '"reproduced": "fail"' in proc.stdout
    proc = p3.run("verdict", CLS, *COVERED, "--derived", "fail", "--evidence", "cron check tests the wrong hour")
    assert proc.returncode == 1 and '"derived_from": "fail"' in proc.stdout


@pytest.mark.repo_state
@pytest.mark.parametrize("cls", ["backup_rsnapshot", "ssh_secure", "nginx_static_domain"])
def test_the_pilot_check_sets_validate(cls):
    # HQ 2026-11-18 ruling 2: the pilot sets gain their outcomes table when the backfill re-judges them; until then
    # the missing table is their only problem
    import subprocess
    proc = subprocess.run(["python3", SCRIPT, "validate", cls], capture_output=True, text=True)
    problems = [l for l in proc.stderr.splitlines() if l.startswith("INVALID")]
    assert proc.returncode == 0 or all("outcomes: the purpose as observable outcomes" in l for l in problems), proc.stderr


# HQ 2026-11-10: mutating probes — opt-in per check, declared change, after all read-only checks, evidence = effect.
def mutating(cid="backup-runs", action="act-backup; rm -f /tmp/x", effect="eff-backup",
             mutates="runs one rsnapshot daily snapshot into the snapshot root", **extra):
    return check(cid, action, mutates=mutates, effect=effect, **extra)


def test_a_mutating_check_validates_with_a_declared_change_and_a_read_only_effect(p3):
    p3.write(check_set(check("conf", "probe-conf"), mutating()))
    proc = p3.run("validate", CLS)
    assert proc.returncode == 0, proc.stderr
    assert "(2 negative controls, 1 mutating, 0 mismatch)" in proc.stdout


@pytest.mark.parametrize("bad, message", [
    (mutating(action="/opt/puppetlabs/bin/puppet agent -t"), "runs Puppet"),
    (mutating(action="ssh puppet8master true"), "names another lab host"),
    (mutating(effect="rm -f /x"), "effect probe changes files or accounts"),
    (mutating(effect=""), "needs a read-only `effect` probe"),
    (mutating(mutates="x"), "mutates must declare what the action changes"),
    (mutating(control="invariant", why_invariant="x"), "a mutating check is a negative control"),
    (check("conf2", "probe", effect="eff"), "`effect` without `mutates`"),
    (check("conf2", "rm -f /x"), "changes files or accounts"),  # without opt-in, still read-only
])
def test_mutating_checks_keep_the_host_rules_and_need_the_opt_in(p3, bad, message):
    p3.write(check_set(check("conf", "probe-conf"), bad))
    proc = p3.run("validate", CLS)
    assert proc.returncode == 2 and message in proc.stderr, proc.stderr


def test_the_action_runs_only_after_apply_after_every_read_only_check_and_is_judged_on_its_effect(p3, lab):
    p3.write(check_set(mutating(), check("conf", "probe-conf")))  # mutating listed first, still runs last
    p3.probe_rule("probe-conf", FAIL, OK)
    lab.world["ssh"].insert(0, {"match": "act-backup", "outputs": [{"rc": 3, "stdout": "rsnapshot said no\n"}]})
    p3.probe_rule("eff-backup", FAIL, OK)
    proc = p3.run("run", CLS)
    assert proc.returncode == 0, proc.stdout + proc.stderr
    record, _ = p3.result()
    clean = {r["id"]: r for r in record["clean"]}
    assert clean["backup-runs"]["action"] is None and clean["backup-runs"]["ok"]  # effect only, action never ran
    assert [r["id"] for r in record["applied"]] == ["conf", "backup-runs"]
    applied = record["applied"][1]
    assert applied["passed"] and applied["action"]["rc"] == 3  # evidence is the effect, the action's rc is recorded
    assert applied["action"]["mutates"].startswith("runs one rsnapshot")
    ssh = lab.calls("ssh")
    assert len(ssh) == 5 + VALUE_READS and {c[-2] for c in ssh} == {"puppet8node"}  # 2 clean + 3 applied
    out = proc.stdout
    assert out.index("pass conf") < out.index("pass backup-runs (mutating")


def test_a_failed_read_only_check_skips_every_mutating_action(p3, lab):
    p3.write(check_set(check("conf", "probe-conf"), mutating()))
    p3.probe_rule("probe-conf", FAIL, FAIL)
    lab.world["ssh"].insert(0, {"match": "act-backup", "stdout": "", "rc": 0})
    p3.probe_rule("eff-backup", FAIL, OK)
    proc = p3.run("run", CLS)
    assert proc.returncode == 1 and "SKIP backup-runs (mutating; not run: read-only checks failed (conf))" in proc.stdout
    record, xml = p3.result()
    assert record["findings"] == ["conf"] and record["not_run"] == ["backup-runs"]
    assert len(lab.calls("ssh")) == 3 + VALUE_READS  # 2 clean (probe + effect) + 1 applied read-only; no action
    assert any(s.get("message", "").startswith("not run: read-only checks failed") for s in xml.iter("skipped"))



# HQ 2026-11-16: mismatch controls — the same probe with one value wrong must FAIL on the applied node.
MM = {"varies": "the hostname: wrong.example.org must fail verification", "probe": "probe-wrong"}


@pytest.mark.parametrize("probe", [
    "openssl s_client -connect 127.0.0.1:443 -servername p8test.example.com </dev/null",
    "curl -s -H 'Host: p8test.example.com' http://127.0.0.1/",
    "curl -sk --resolve p8test.example.com:443:127.0.0.1 https://p8test.example.com/",
    "ssh -o BatchMode=yes nobody@127.0.0.1 true 2>&1",
    "ssh -o BatchMode=yes -o Ciphers=aes256-ctr localhost true",
    "sudo -u www-data cat /x",
])
def test_a_tool_verdict_probe_without_a_mismatch_is_refused(p3, probe):
    p3.write(check_set(check("conf", probe)))
    proc = p3.run("validate", CLS)
    assert proc.returncode == 2 and "a `mismatch` control is mandatory" in proc.stderr, proc.stderr
    p3.write(check_set(check("conf", probe, mismatch=dict(MM))))
    assert p3.run("validate", CLS).returncode == 0


@pytest.mark.parametrize("probe", ["sshd -T 2>/dev/null | grep -E '^kexalgorithms '", "getent group ssh_in",
                                   "crontab -l -u root", "nginx -t 2>&1"])
def test_a_direct_state_read_needs_no_mismatch(p3, probe):
    p3.write(check_set(check("conf", probe)))
    assert p3.run("validate", CLS).returncode == 0


@pytest.mark.parametrize("mm, message", [
    ({"varies": "x", "probe": "p"}, "mismatch.varies must say which value is wrong"),
    ({"varies": "the hostname is wrong", "probe": "probe-conf"}, "mismatch.probe is identical to the probe"),
    ({"varies": "the hostname is wrong", "probe": "rm -f /x"}, "mismatch probe changes files or accounts"),
    ({"varies": "the hostname is wrong"}, "mismatch takes exactly `varies` and `probe`"),
])
def test_bad_mismatch_controls_are_refused(p3, mm, message):
    p3.write(check_set(check("conf", "probe-conf", mismatch=mm)))
    proc = p3.run("validate", CLS)
    assert proc.returncode == 2 and message in proc.stderr, proc.stderr


def test_a_mismatch_that_fails_as_required_keeps_the_set_valid(p3, lab):
    p3.write(check_set(check("conf", "probe-conf", mismatch=dict(MM)), mutating()))
    p3.probe_rule("probe-conf", FAIL, OK)
    lab.world["ssh"].insert(0, {"match": "probe-wrong", "stdout": "", "rc": 1})
    lab.world["ssh"].insert(0, {"match": "act-backup", "stdout": "", "rc": 0})
    p3.probe_rule("eff-backup", FAIL, OK)
    proc = p3.run("run", CLS)
    assert proc.returncode == 0, proc.stdout + proc.stderr
    record, xml = p3.result()
    assert record["applied"][0]["mismatch"]["passed"] is False and "mismatch failed as required" in proc.stdout
    assert any(c.get("name") == "conf.mismatch" for c in xml.iter("testcase"))
    # probes travel on stdin, so count calls: clean 2 (probe, effect) + applied 4 (probe, mismatch, action, effect)
    assert len(lab.calls("ssh")) == 6 + VALUE_READS


def test_a_mismatch_that_passes_invalidates_the_set_and_skips_mutating_actions(p3, lab):
    p3.write(check_set(check("conf", "probe-conf", mismatch=dict(MM)), mutating()))
    p3.probe_rule("probe-conf", FAIL, OK)
    lab.world["ssh"].insert(0, {"match": "probe-wrong", "stdout": "ok\n", "rc": 0})  # same verdict for a wrong value
    lab.world["ssh"].insert(0, {"match": "act-backup", "stdout": "", "rc": 0})
    p3.probe_rule("eff-backup", FAIL, OK)
    proc = p3.run("run", CLS)
    assert proc.returncode == 2 and "PHASE3 INVALID_SET" in proc.stdout
    record, xml = p3.result()
    assert record["valid"] is False and "do not discriminate): conf" in record["problems"][-1]
    assert record["applied"][1]["not_run"] == "not run: the set is invalid"
    assert len(lab.calls("ssh")) == 4 + VALUE_READS  # clean 2 + applied probe and mismatch; no action, no effect
    assert any("does not discriminate" in f.get("message", "") for f in xml.iter("failure"))


def test_no_mismatch_run_when_the_check_itself_fails(p3, lab):
    p3.write(check_set(check("conf", "probe-conf", mismatch=dict(MM))))
    p3.probe_rule("probe-conf", FAIL, FAIL)
    proc = p3.run("run", CLS)
    assert proc.returncode == 1
    record, _ = p3.result()
    assert record["applied"][0]["mismatch"] == {"varies": MM["varies"], "not_run": "the check itself failed"}
    assert len(lab.calls("ssh")) == 2 + VALUE_READS  # clean + applied probe; no mismatch call


# HQ 2026-11-16 item 2: behaviour state (derived) and deferrals.
DEFERRED = {"class": CLS, "baseline": "release-0.9.10 (cf477c6)", "purpose": PURPOSE,
            "outcomes": [{"outcome": "the backup reaches the remote host", "from": "manifests/backup_rsnapshot.pp:13-19",
                          "uncovered": {"why": "the cron pushes to a remote backup host", "lifted_by": "ubuntu2"}}],
            "deferred": {"needs": "second-node", "why": "the cron pushes to a remote backup host that the lab lacks",
                         "lifted_by": "ubuntu2"},
            "derived_from": [REF_CRON]}


def state_of(p3, *classes):
    proc = p3.run("state", *classes)
    assert proc.returncode == 0, proc.stderr
    row = next(l for l in proc.stdout.splitlines() if l.startswith(f"| {CLS} |"))
    return [c.strip() for c in row.strip("|").split("|")]


def test_a_deferral_validates_runs_nothing_and_is_the_state(p3, lab):
    p3.write(dict(DEFERRED))
    proc = p3.run("validate", CLS)
    assert proc.returncode == 0 and "DEFERRED (needs second-node, lifted by ubuntu2)" in proc.stdout
    assert p3.run("run", CLS).returncode == 2 and lab.calls("ssh") == [] and not p3.log.exists()
    assert state_of(p3, CLS)[1] == "unreviewed"  # a deferral counts only once the reviewer judged it


@pytest.mark.parametrize("mutate, message", [
    (lambda d: d["deferred"].update(needs="patience"), "deferred needs `needs`"),
    (lambda d: d["deferred"].update(why="short"), "a `why` of at least 20 characters"),
    (lambda d: d.update(derived_from=[]), "cites the baseline lines"),
    (lambda d: d.update(checks=[check("conf", "probe-conf")]), "a deferred set has no checks"),
])
def test_bad_deferrals_are_refused(p3, mutate, message):
    data = copy.deepcopy(DEFERRED)
    mutate(data)
    p3.write(data)
    proc = p3.run("validate", CLS)
    assert proc.returncode == 2 and message in proc.stderr, proc.stderr


def test_state_moves_from_none_to_unreviewed_to_pass_to_stale(p3):
    assert state_of(p3, CLS)[1] == "none"
    run_both(p3)
    assert state_of(p3, CLS)[1] == "unreviewed"
    record, _ = p3.result()
    assert record["duration_s"] >= 0 and "authoring_minutes" not in record and len(record["content_sha256"]) == 64
    assert p3.run("verdict", CLS, *COVERED, "--derived", "ok", "--evidence", "e").returncode == 0
    (review,) = (p3.dir / "reviews" / CLS).glob("*.json")
    assert json.loads(review.read_text())["review_s"] is not None
    row = state_of(p3, CLS)
    assert row[1] == "pass" and row[3].endswith(" s")  # the author run's time (no authoring column, 2026-11-20)
    data = yaml.safe_load((p3.dir / f"{CLS}.yml").read_text())
    data["checks"][0]["what"] = "edited after the review"
    p3.write(data)
    assert state_of(p3, CLS)[1:3] == ["stale", "the check file changed after its review"]


def test_a_reproduced_finding_is_the_state_and_flags_a_missing_escalation(p3):
    run_both(p3, applied_for_reviewer=FAIL)  # the reviewer reproduces nothing yet: author passed, reviewer failed
    p3.probe_rule("probe-conf", FAIL, FAIL)  # both runs see the failure now
    p3.run("run", CLS)
    p3.probe_rule("probe-conf", FAIL, FAIL)
    p3.run("run", CLS, "--role", "reviewer")
    proc = p3.run("verdict", CLS, *COVERED, "--derived", "ok", "--evidence", "finding conf: x")
    assert proc.returncode == 0 and "write .codex_state/escalations/backup_rsnapshot.behaviour.md" in proc.stdout
    row = state_of(p3, CLS)
    assert row[1] == "finding" and row[2] == "conf — NO ESCALATION FILE"


def test_a_failed_review_is_the_state(p3):
    run_both(p3, applied_for_reviewer=FAIL)
    p3.run("verdict", CLS, *COVERED, "--derived", "ok", "--evidence", "e")
    assert state_of(p3, CLS)[1:3] == ["review-failed", "reproduced"]


def test_a_run_is_refused_while_another_lab_run_holds_the_lock(p3, lab):
    import subprocess
    holder = subprocess.Popen(["sleep", "60"])
    try:
        assert lab.run([str(TOOLS / "lab_lock.sh"), "take", str(holder.pid), "reviewer harness"]).returncode == 0
        p3.write(check_set(check("conf", "probe-conf")))
        proc = p3.run("run", CLS)
        assert proc.returncode == 3 and "another lab run holds the lab lock" in proc.stderr
        assert lab.calls("ssh") == [] and not p3.log.exists()  # no revert, no probe, no apply
    finally:
        holder.kill()


def test_malformed_yaml_is_invalid_not_a_crash(p3):
    (p3.dir / f"{CLS}.yml").write_text("class: backup_rsnapshot\nchecks:\n  - what: the line `root: ` breaks yaml\n")
    proc = p3.run("validate", CLS)
    assert proc.returncode != 0 and "is not valid YAML" in proc.stderr and "Traceback" not in proc.stderr


def test_a_failed_revert_records_its_reason(p3, tmp_path):
    bad = tmp_path / "bad_revert.sh"
    bad.write_text("#!/bin/sh\necho 'ERROR: The node has no IPv4 default route after 60s' >&2\nexit 1\n")
    bad.chmod(0o755)
    p3.write(check_set(check("conf", "probe-conf")))
    proc = p3.run("run", CLS, P8_PHASE3_REVERT=str(bad))
    assert proc.returncode == 3
    record, _ = p3.result()
    assert record["problems"] == ["the provider gave no fresh ubuntu node: "
                                  "node revert failed: ERROR: The node has no IPv4 default route after 60s"]


def test_probes_may_not_name_any_lab_node():
    """HQ 2026-11-16 item 2: the runner targets the class's own node; naming another lab VM is refused."""
    import importlib.util
    spec = importlib.util.spec_from_file_location("phase3_nodes_t", TOOLS / "phase3.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    assert any("another lab host" in p for p in mod.probe_problems("ssh p8lab-rhel9 true"))
    assert any("another lab host" in p for p in mod.probe_problems("ping -c1 puppet8node"))



# HQ 2026-11-16 item 7: deferrals name the node kind that lifts them and are judged by the reviewer; `uncovered` notes.
@pytest.mark.parametrize("mutate, message", [
    (lambda d: d["deferred"].pop("lifted_by"), "lifted_by None is not a node kind"),
    (lambda d: d["deferred"].update(lifted_by="solaris"), "lifted_by 'solaris' is not a node kind"),
    (lambda d: d["deferred"].update(needs="desktop", lifted_by="ubuntu2"), "lacks the capability 'desktop'"),
    (lambda d: d["deferred"].update(needs="rhel", lifted_by="kubuntu"), "lacks the capability 'rhel-subscription'"),
])
def test_a_deferral_must_name_a_node_kind_that_lifts_it(p3, mutate, message):
    data = copy.deepcopy(DEFERRED)
    mutate(data)
    p3.write(data)
    proc = p3.run("validate", CLS)
    assert proc.returncode == 2 and message in proc.stderr, proc.stderr


def test_the_reviewer_judges_a_deferral_and_only_then_it_counts(p3):
    p3.write(dict(DEFERRED))
    spot = p3.run("spot", CLS)
    assert "DEFERRAL — needs second-node, lifted by node kind ubuntu2" in spot.stdout
    assert '  |     command => "/usr/bin/rsnapshot -c ${myconffile} daily",' in spot.stdout  # baseline lines, fresh
    proc = p3.run("verdict", CLS, *COVERED, "--derived", "ok", "--evidence", "lines 13-19: cron needs a remote host")
    assert proc.returncode == 0 and proc.stdout.startswith("VERDICT PASS")
    assert state_of(p3, CLS)[1:3] == ["deferred", "second-node, lifted by ubuntu2"]
    data = copy.deepcopy(DEFERRED)
    data["deferred"]["why"] += " (edited)"
    p3.write(data)
    assert state_of(p3, CLS)[1] == "unreviewed"
    p3.run("verdict", CLS, *COVERED, "--derived", "fail", "--evidence", "the reason does not follow from the lines")
    assert state_of(p3, CLS)[1:3] == ["review-failed", "deferral rejected"]


@pytest.mark.parametrize("uncovered, message", [
    ([{"what": "x", "why": "short", "lifted_by": "kubuntu"}], "uncovered[0] takes what, why"),
    ([{"what": "x", "why": "a long enough reason for the note", "lifted_by": "solaris"}], "is not a node kind"),
])
def test_uncovered_notes_are_validated(p3, uncovered, message):
    p3.write(check_set(check("conf", "probe-conf"), uncovered=uncovered))
    proc = p3.run("validate", CLS)
    assert proc.returncode == 2 and message in proc.stderr
    p3.write(check_set(check("conf", "probe-conf"),
                       uncovered=[{"what": "x", "why": "a long enough reason for the note", "lifted_by": "kubuntu"}]))
    assert p3.run("validate", CLS).returncode == 0


# ------------------------------------------------------------------ peer node (HQ 2026-11-17 ruling 1: the VPN client)
PEER = {"kind": "ubuntu2", "why": "the VPN client must be a second machine on the lab network", "files": ["/etc/x/ca.crt"]}


def test_a_peer_set_validates_and_peer_probes_may_name_only_the_class_node(p3):
    p3.write(check_set(check("conf", "probe-conf"),
                       check("client", "ping -c1 192.168.56.20 && ls /run/p8test-from-node/ca.crt", host="peer"),
                       peer=PEER))
    assert p3.run("validate", CLS).returncode == 0
    for probe, message in [("ping -c1 192.168.56.10", "names another lab host"),
                           ("ssh p8lab-ubuntu2 true", "names another lab host")]:
        p3.write(check_set(check("conf", "probe-conf"), check("client", probe, host="peer"), peer=PEER))
        proc = p3.run("validate", CLS)
        assert proc.returncode == 2 and message in proc.stderr, proc.stderr
    p3.write(check_set(check("conf", "ping -c1 192.168.56.20")))  # a node probe still names no lab host
    assert "names another lab host" in p3.run("validate", CLS).stderr


@pytest.mark.parametrize("top, on, message", [
    ({}, "peer", "host: peer needs the set's `peer` block"),
    ({"peer": {**PEER, "kind": "gnome"}}, "peer", "lacks the capability 'second-node'"),
    ({"peer": {**PEER, "kind": "ubuntu"}}, "peer", "the peer is the class's own node"),
    ({"peer": {**PEER, "files": ["relative/path"]}}, "peer", "peer.files is a list of absolute paths"),
    ({"peer": PEER}, "elsewhere", "host must be node|peer"),
])
def test_bad_peer_declarations_are_refused(p3, top, on, message):
    p3.write(check_set(check("conf", "probe-conf"), check("client", "probe-client", host=on), **top))
    proc = p3.run("validate", CLS)
    assert proc.returncode == 2 and message in proc.stderr, proc.stderr


def test_a_peer_run_reverts_both_nodes_hands_the_files_over_and_powers_the_peer_off(p3, lab, tmp_path):
    labvm = tmp_path / "labvm.sh"
    labvm.write_text("#!/bin/sh\necho \"labvm $*\" >> \"$(dirname \"$0\")/log\"\n")
    labvm.chmod(0o755)
    (tmp_path / "revert.sh").write_text(REVERT_STUB.format(log="reverted $*"))
    p3.write(check_set(check("conf", "probe-conf"), check("client", "probe-client", host="peer"), peer=PEER))
    p3.probe_rule("probe-conf", FAIL, OK)
    p3.probe_rule("probe-client", FAIL, OK)
    lab.world["ssh"].insert(0, {"match": "base64 -w0 /etc/x/ca.crt", "outputs": [{"rc": 0, "stdout": "\n"},
                                                                                 {"rc": 0, "stdout": "Q0EK\n"}]})
    proc = p3.run("run", CLS, P8_PHASE3_LABVM=str(labvm))
    assert proc.returncode == 0, proc.stdout + proc.stderr
    record, _ = p3.result()
    assert record["outcome"] == "ALL_PASS" and record["peer"] == "ubuntu2"
    assert [r.get("host") for r in record["applied"]] == [None, "peer"]
    assert p3.log.read_text().splitlines() == ["reverted --node ubuntu", "reverted --node ubuntu2",
                                               f"harness infra_populi::{CLS}", "labvm stop p8lab-ubuntu2",
                                               "poweroff ubuntu"]
    peer_calls = [c for c in lab.calls("ssh") if c[-2] == "p8lab-ubuntu2"]
    assert len(peer_calls) == 2 + 1  # clean + applied, and the runner's read of the peer's host name
    # both nodes fresh, both recorded (HQ 2026-11-17 batch-8 ruling 3)
    assert {k: (v["kind"], v["boot_id"], v["fresh"]) for k, v in record["nodes"].items()} == \
        {"node": ("ubuntu", "boot-ubuntu", True), "peer": ("ubuntu2", "boot-ubuntu2", True)}
    stdin = [c for c in lab.calls("ssh") if c[-2] == "p8lab-ubuntu2"]
    assert all(c[-1] == "sudo -n bash -s" for c in stdin)



def test_a_bare_yaml_on_key_cannot_select_the_peer(p3):
    # YAML 1.1 reads `on:` as the boolean true: the field is `host`, and a written `on: peer` stays a node probe
    (p3.dir / f"{CLS}.yml").write_text(yaml.safe_dump(check_set(check("conf", "probe-conf")), sort_keys=False)
                                       .replace("  probe: probe-conf", "  on: peer\n  probe: probe-conf"))
    assert yaml.safe_load((p3.dir / f"{CLS}.yml").read_text())["checks"][0].get(True) == "peer"
    proc = p3.run("validate", CLS)
    assert proc.returncode == 2 and "a key read as a boolean" in proc.stderr


# ------------------------------------------------------------------ desktop session (2026-11-17, HQ batch-8 ruling 5)

SESSION = {"user": "p8testuser", "desktop": "plasma", "why": "the exec applies only while the user is logged in"}
KDE = {"P8_NODE": "kubuntu"}  # the real inventory: kubuntu is active with the kde capability


def session_lab(p3, lab, login="SESSION_UP\n", runs=("Notice: /Stage[main]/X/Exec[configure p8testuser]/returns: "
                                                     "executed successfully\nAGENT_RC=2\n", "AGENT_RC=0\n")):
    p3.write(check_set(check("conf", "probe-conf"), session=SESSION, on="kubuntu"))
    p3.probe_rule("probe-conf", FAIL, OK)
    lab.world["ssh"].insert(0, {"match": "zz-p8test-autologin", "stdout": login})
    lab.world["ssh"].insert(0, {"match": r"puppet agent -t --detailed-exitcodes",
                                "outputs": [{"rc": 0, "stdout": out} for out in runs]})


def test_a_session_set_needs_a_kde_node_and_a_fixture_user(p3):
    p3.write(check_set(check("conf", "probe-conf"), session=SESSION, on="kubuntu"))
    assert p3.run("validate", CLS, **KDE).returncode == 0
    proc = p3.run("validate", CLS)  # the default node, ubuntu, has no kde
    assert proc.returncode == 2 and "lacks the capability 'kde'" in proc.stderr
    for bad, message in [({**SESSION, "user": "salatiel"}, "p8test* fixture account"),
                         ({**SESSION, "desktop": "gnome"}, "must be plasma"),
                         ({"user": "p8testuser"}, "session takes user, desktop and why")]:
        p3.write(check_set(check("conf", "probe-conf"), session=bad, on="kubuntu"))
        proc = p3.run("validate", CLS, **KDE)
        assert proc.returncode == 2 and message in proc.stderr, proc.stderr


def test_a_session_run_logs_the_user_in_after_the_apply_then_makes_two_agent_runs(p3, lab):
    session_lab(p3, lab)
    proc = p3.run("run", CLS, **KDE)
    assert proc.returncode == 0, proc.stdout + proc.stderr
    record, _ = p3.result()
    s = record["session"]
    assert s["user"] == "p8testuser" and s["up"] is True
    assert [r["rc"] for r in s["runs"]] == [2, 0] and len(s["runs"][0]["events"]) == 1 and s["runs"][1]["events"] == []
    sent = [json.loads(l) for l in (lab.calls_path.parent / "calls.jsonl.stdin").read_text().splitlines()]
    login = next(i for i, s in enumerate(sent) if "zz-p8test-autologin" in s[2])
    agents = [i for i, s in enumerate(sent) if "puppet agent -t --detailed-exitcodes" in s[2]]
    probes = [i for i, s in enumerate(sent) if "probe-conf" in s[2]]
    assert probes[0] < login < agents[0] < agents[1] < probes[-1] and len(agents) == 2  # clean, login, 2 runs, APPLIED
    assert all(s[1].endswith("p8lab-kubuntu sudo -n bash -s") for s in sent if "zz-p8test" in s[2] or "puppet" in s[2])
    assert p3.log.read_text().splitlines()[-1].startswith("harness ")  # the harness applied before the login


def test_a_session_that_does_not_come_up_is_an_environment_failure(p3, lab):
    session_lab(p3, lab, login="SESSION_DOWN\n")
    proc = p3.run("run", CLS, **KDE)
    record, _ = p3.result()
    assert proc.returncode == 3 and record["outcome"] == "ENVIRONMENT_FAILED"
    assert "session did not come up" in record["problems"][-1]
    assert not [c for c in lab.calls("ssh") if "puppet agent" in " ".join(c)]


def test_a_second_run_with_changes_fails_the_apply(p3, lab):
    changed = "Notice: /Stage[main]/X/Exec[configure p8testuser]/returns: executed successfully\nAGENT_RC=2\n"
    session_lab(p3, lab, runs=(changed, changed))
    proc = p3.run("run", CLS, **KDE)
    record, _ = p3.result()
    assert proc.returncode == 3 and record["outcome"] == "APPLY_FAILED"
    assert "did not apply cleanly and idempotently: run 2 still applied changes" in record["problems"][-1]


def test_the_login_and_agent_runs_stay_out_of_probes():
    import sys
    sys.path.insert(0, str(TOOLS))
    import phase3
    assert phase3.probe_problems("timeout 900 /opt/puppetlabs/bin/puppet agent -t")  # probes keep the Puppet ban


# ------------------------------------------------------------------ peer agent run (2026-11-18, HQ ruling C2: Hashman)

MASTER_ROLE = {"P8_NODE": "puppetserver"}  # the real inventory: the master-role node, capability puppet-server
PEER_AGENT = {"after": "user-changes-password", "certname": "p8test-hashman-client",
              "why": "the user record reaches another machine only through its agent run against the server"}


def peer_agent_set(**over):
    return check_set(check("page", "probe-page"),
                     mutating("user-changes-password", action="act-change", effect="eff-change",
                              mutates="changes the fixture user's password in the web page", host="peer"),
                     mutating("new-password-accepted", action="act-login", effect="eff-login",
                              mutates="authenticates the fixture user with PAM", host="peer"),
                     peer={"kind": "ubuntu2", "why": "the browser and the agent of another machine run there"},
                     peer_agent={**PEER_AGENT, **over}, on="puppetserver")


def test_a_peer_agent_set_needs_a_puppet_server_node_a_fixture_identity_and_a_mutating_anchor(p3):
    p3.write(peer_agent_set())
    assert p3.run("validate", CLS, **MASTER_ROLE).returncode == 0
    proc = p3.run("validate", CLS)  # the default node, ubuntu, is no Puppet server
    assert proc.returncode == 2 and "lacks the capability 'puppet-server'" in proc.stderr
    for over, message in [({"certname": "salatiel"}, "p8test* fixture identity"),
                          ({"after": "page"}, "must name a mutating check"),
                          ({"why": "short"}, "peer_agent takes after, certname and why")]:
        p3.write(peer_agent_set(**over))
        proc = p3.run("validate", CLS, **MASTER_ROLE)
        assert proc.returncode == 2 and message in proc.stderr, proc.stderr
    data = peer_agent_set()
    del data["peer"]
    for c in data["checks"]:
        c.pop("host", None)
    p3.write(data)
    proc = p3.run("validate", CLS, **MASTER_ROLE)
    assert proc.returncode == 2 and "needs the set's `peer` block" in proc.stderr


def test_the_peer_agent_run_follows_its_anchor_against_the_class_node_from_its_own_confdir(p3, lab, tmp_path):
    labvm = tmp_path / "labvm.sh"
    labvm.write_text("#!/bin/sh\necho \"labvm $*\" >> \"$(dirname \"$0\")/log\"\n")
    labvm.chmod(0o755)
    p3.write(peer_agent_set())
    p3.probe_rule("probe-page", FAIL, OK)
    lab.world["read_stdin"] = True
    # the peer's agent asks the class node by its host name, which the runner reads from the node (the lab's host names
    # are its aliases)
    lab.world["ssh"].insert(0, {"match": r"p8lab-puppetserver sudo -n bash -s\n.*\nhostname -s\s*$",
                                "stdout": "p8lab-puppetserver\n"})
    for marker in ("act-change", "act-login"):
        lab.world["ssh"].insert(0, {"match": marker, "stdout": "", "rc": 0})
    p3.probe_rule("eff-change", FAIL, OK)
    p3.probe_rule("eff-login", FAIL, OK)
    lab.world["ssh"].insert(0, {"match": r"/etc/p8test-agent/p8test-hashman-client", "stdout":
                                "Notice: /Stage[main]/Main/Node[p8test-hashman-client]/Infra_populi::User"
                                "[p8hashuser]/User[p8hashuser]/password: changed [redacted] to [redacted]\nAGENT_RC=2\n"})
    proc = p3.run("run", CLS, P8_PHASE3_LABVM=str(labvm), **MASTER_ROLE)
    assert proc.returncode == 0, proc.stdout + proc.stderr
    record, _ = p3.result()
    run = record["peer_agent"]
    assert run["certname"] == "p8test-hashman-client" and run["server"] == "p8lab-puppetserver"
    assert run["rc"] == 2 and len(run["events"]) == 1
    sent = [json.loads(l) for l in (lab.calls_path.parent / "calls.jsonl.stdin").read_text().splitlines()]
    order = [i for i, s in enumerate(sent) if any(m in s[2] for m in ("act-change", "eff-change", "p8test-agent",
                                                                       "act-login"))]
    kinds = ["agent" if "p8test-agent" in sent[i][2] else sent[i][2].strip().split()[-1] for i in order]
    # clean: the effect only; applied: action, effect, then the agent run, then the next mutating check
    assert kinds == ["eff-change", "act-change", "eff-change", "agent", "act-login"]
    agent = next(s for s in sent if "p8test-agent" in s[2])
    assert agent[1].endswith("p8lab-ubuntu2 sudo -n bash -s")  # on the peer, never on the node
    assert '--confdir "$d"' in agent[2] and "server = %s" in agent[2] and "p8lab-puppetserver" in agent[2]
    assert "echo '192.168.56.26 p8lab-puppetserver' >> /etc/hosts" in agent[2]


def test_the_peer_agent_run_stays_out_of_probes():
    import sys
    sys.path.insert(0, str(TOOLS))
    import phase3
    assert phase3.probe_problems("timeout 900 /opt/puppetlabs/bin/puppet agent -t --confdir /etc/p8test-agent/x")


def test_a_file_a_node_action_writes_reaches_the_next_peer_check(p3, lab, tmp_path):
    # 2026-11-18 (hashman): the admin's action on the node writes the initial password; the peer's browser needs it
    labvm = tmp_path / "labvm.sh"
    labvm.write_text("#!/bin/sh\necho \"labvm $*\" >> \"$(dirname \"$0\")/log\"\n")
    labvm.chmod(0o755)
    p3.write(check_set(check("conf", "probe-conf"),
                       mutating("admin-adds", action="act-admin", effect="eff-admin", mutates="adds the fixture user"),
                       mutating("peer-uses", action="act-peer", effect="eff-peer", host="peer",
                                mutates="logs the fixture user in from the peer"),
                       peer={**PEER, "files": ["/run/p8test-x/initial"]}))
    p3.probe_rule("probe-conf", FAIL, OK)
    lab.world["read_stdin"] = True
    lab.world["ssh"].insert(0, {"match": "act-admin", "stdout": "", "rc": 0})
    lab.world["ssh"].insert(0, {"match": "act-peer", "stdout": "", "rc": 0})
    p3.probe_rule("eff-admin", FAIL, OK)
    p3.probe_rule("eff-peer", FAIL, OK)
    # clean phase, before the applied phase, before the peer check: empty, empty, then written by the node action
    lab.world["ssh"].insert(0, {"match": "base64 -w0 /run/p8test-x/initial", "outputs": [
        {"rc": 0, "stdout": "\n"}, {"rc": 0, "stdout": "\n"}, {"rc": 0, "stdout": "aW5pdGlhbAo=\n"}]})
    proc = p3.run("run", CLS, P8_PHASE3_LABVM=str(labvm))
    assert proc.returncode == 0, proc.stdout + proc.stderr
    sent = [json.loads(l) for l in (lab.calls_path.parent / "calls.jsonl.stdin").read_text().splitlines()]
    act_peer = next(s for s in sent if "act-peer" in s[2])
    assert "aW5pdGlhbAo=" in act_peer[2] and "/run/p8test-from-node/initial" in act_peer[2]



# ------------------------------------------------------------------ purpose coverage (HQ 2026-11-18 ruling C1)

def test_a_set_must_state_the_class_purpose(p3):
    data = check_set(check("conf", "probe-conf"))
    del data["purpose"]
    p3.write(data)
    proc = p3.run("validate", CLS)
    assert proc.returncode == 2 and "purpose: the class's purpose" in proc.stderr
    assert state_of(p3, CLS)[1:3] == ["unjudged", "no purpose yet"]


def test_the_verdict_needs_a_purpose_judgement_and_a_gap_fails_it(p3):
    run_both(p3)
    proc = p3.run("verdict", CLS, "--derived", "ok", "--evidence", "conf: lines 5-11 declare the file")
    assert proc.returncode != 0 and "--purpose covered|gap" in proc.stderr
    proc = p3.run("verdict", CLS, "--purpose", "gap", "--purpose-evidence", "nothing restores a file from a snapshot",
                  "--derived", "ok", "--evidence", "conf: lines 5-11 declare the file")
    assert proc.returncode == 1 and proc.stdout.startswith("VERDICT FAIL") and '"purpose": "fail"' in proc.stdout
    assert "evidence purpose gap: nothing restores a file" in proc.stdout
    assert state_of(p3, CLS)[1:3] == ["review-failed", "purpose"]


def test_a_review_before_the_purpose_judgement_leaves_the_set_unjudged(p3):
    run_both(p3)
    assert p3.run("verdict", CLS, *COVERED, "--derived", "ok", "--evidence", "e").returncode == 0
    (path,) = (p3.dir / "reviews" / CLS).glob("*.json")
    old = json.loads(path.read_text())
    del old["checks"]["purpose"]  # as every review before 2026-11-18 was written
    path.write_text(json.dumps(old))
    assert state_of(p3, CLS)[1:3] == ["unjudged", "the review predates the purpose judgement"]


# ------------------------------------------------------------------ node agent run (2026-11-18: drift correction)

def test_a_node_agent_run_follows_its_anchor_and_is_recorded(p3, lab):
    p3.write(check_set(check("conf", "probe-conf"),
                       mutating("rogue-rule", action="act-rogue", effect="eff-rogue", mutates="adds an unmanaged rule"),
                       mutating("rogue-purged", action="true", effect="eff-purged", mutates="none beyond reading"),
                       node_agent={"after": "rogue-rule", "why": "the class purges what it does not manage on its run"}))
    p3.probe_rule("probe-conf", FAIL, OK)
    lab.world["read_stdin"] = True
    lab.world["ssh"].insert(0, {"match": "act-rogue", "stdout": "", "rc": 0})
    p3.probe_rule("eff-rogue", FAIL, OK)
    p3.probe_rule("eff-purged", FAIL, OK)
    lab.world["ssh"].insert(0, {"match": r"puppet agent -t --detailed-exitcodes", "stdout":
                                "Notice: /Stage[main]/X/Firewall[9999 rogue]/ensure: removed\nAGENT_RC=2\n"})
    proc = p3.run("run", CLS)
    assert proc.returncode == 0, proc.stdout + proc.stderr
    record, _ = p3.result()
    assert record["node_agent"]["rc"] == 2 and len(record["node_agent"]["events"]) == 1
    sent = [json.loads(l) for l in (lab.calls_path.parent / "calls.jsonl.stdin").read_text().splitlines()]
    order = [("agent" if "puppet agent" in s[2] else next(m for m in ("act-rogue", "eff-rogue", "eff-purged") if m in s[2]))
             for s in sent if any(m in s[2] for m in ("act-rogue", "eff-rogue", "eff-purged", "puppet agent"))]
    assert order == ["eff-rogue", "eff-purged", "act-rogue", "eff-rogue", "agent", "eff-purged"]


def test_a_node_agent_needs_a_mutating_anchor(p3):
    p3.write(check_set(check("conf", "probe-conf"), node_agent={"after": "conf", "why": "x" * 25}))
    proc = p3.run("validate", CLS)
    assert proc.returncode == 2 and "node_agent.after must name a mutating check" in proc.stderr


def test_the_reboot_step_is_validated_by_the_suites_rule_and_its_record_kept(p3):
    # HQ 2026-11-27 item 9: `reboot:` and `after_reboot: true` need each other (setfile.reboot_problems, one source)
    back = check("back", "probe-back", after_reboot=True)
    p3.write(check_set(check("conf", "probe-conf"), back, reboot={"why": "the interface must come back at boot"}))
    proc = p3.run("validate", CLS)
    assert proc.returncode == 0, proc.stderr
    p3.write(check_set(check("conf", "probe-conf"), back))
    proc = p3.run("validate", CLS)
    assert proc.returncode == 2 and "after_reboot needs the set's `reboot:` block" in proc.stderr
    sys.path.insert(0, str(TOOLS))
    import phase3  # noqa: PLC0415
    assert "reboot" in phase3.TAKEN  # the runner's reboot record (both boot ids) reaches the engine's result


def test_a_comment_cutting_an_unquoted_value_is_refused_by_the_engine_too(p3):
    # 2026-11-29: ` #` after an unquoted value starts a YAML comment and cuts the value (setfile.comment_problems)
    p3.write(check_set(check("conf", "probe-conf")))
    path = p3.dir / f"{CLS}.yml"
    path.write_text(path.read_text().replace("what: conf holds\n", "what: conf holds (local change #1)\n", 1))
    proc = p3.run("validate", CLS)
    assert proc.returncode == 2 and "starts a comment and cuts the value there" in proc.stderr, proc.stderr


def test_only_a_mutating_action_may_take_a_longer_timeout(p3):
    p3.write(check_set(check("conf", "probe-conf"), mutating(timeout=300)))
    assert p3.run("validate", CLS).returncode == 0
    for bad in (check("conf2", "probe", timeout=300), mutating("m2", timeout=900), mutating("m3", timeout="5")):
        p3.write(check_set(check("conf", "probe-conf"), bad))
        proc = p3.run("validate", CLS)
        assert proc.returncode == 2 and "timeout (seconds, 1-600)" in proc.stderr, proc.stderr


def test_node_agent_runs_after_each_listed_anchor(p3, lab):
    p3.write(check_set(check("conf", "probe-conf"),
                       mutating("drift-one", action="act-one", effect="eff-one", mutates="first drift"),
                       mutating("drift-two", action="act-two", effect="eff-two", mutates="second drift"),
                       node_agent={"after": ["drift-one", "drift-two"], "why": "each drift is corrected by a run"}))
    p3.probe_rule("probe-conf", FAIL, OK)
    for m in ("act-one", "act-two"):
        lab.world["ssh"].insert(0, {"match": m, "stdout": "", "rc": 0})
    p3.probe_rule("eff-one", FAIL, OK)
    p3.probe_rule("eff-two", FAIL, OK)
    lab.world["ssh"].insert(0, {"match": r"puppet agent -t --detailed-exitcodes", "stdout": "AGENT_RC=0\n"})
    proc = p3.run("run", CLS)
    assert proc.returncode == 0, proc.stdout + proc.stderr
    record, _ = p3.result()
    assert set(record["node_agent"]) == {"drift-one", "drift-two"}
    assert proc.stdout.count("node agent run:") == 2



# ------------------------------------------------------------------ outcomes table (HQ 2026-11-18 ruling 2)

def test_every_outcome_maps_to_checks_or_is_uncovered(p3):
    base = check_set(check("conf", "probe-conf"))
    for outcomes, message in [
        (None, "outcomes: the purpose as observable outcomes"),
        ([{"outcome": "a daily snapshot exists", "from": "x.pp:1"}], "exactly one of them"),
        ([{"outcome": "a daily snapshot exists", "from": "x.pp:1", "checks": ["nope"]}], "no check 'nope' in the set"),
        ([{"outcome": "a daily snapshot exists", "from": "x.pp:1", "checks": []}], "at least one check id"),
        ([{"outcome": "short", "from": "x.pp:1", "checks": ["conf"]}], "outcome (>= 15 characters)"),
        ([{"outcome": "a daily snapshot exists", "from": "x.pp:1", "uncovered": {"why": "w" * 25, "lifted_by": "nope", "evidence": "e" * 25}}],
         "is not a node kind"),
    ]:
        data = dict(base)
        data.pop("outcomes")
        if outcomes is not None:
            data["outcomes"] = outcomes
        p3.write(data)
        proc = p3.run("validate", CLS)
        assert proc.returncode == 2 and message in proc.stderr, (message, proc.stderr)
    data = dict(base)
    data["outcomes"] = base["outcomes"] + [{"outcome": "the snapshot reaches a remote host", "from": "x.pp:2",
                                            "uncovered": {"why": "the lab has no remote backup host",
                                                          "lifted_by": "capability: a remote backup host in the lab",
                                                          "evidence": "nodes.yml lists no node with a backup-host role"}}]
    p3.write(data)
    assert p3.run("validate", CLS).returncode == 0


def test_a_set_without_outcomes_is_unjudged(p3):
    data = check_set(check("conf", "probe-conf"))
    data.pop("outcomes")
    p3.write(data)
    assert state_of(p3, CLS)[1:3] == ["unjudged", "no outcomes table yet (HQ 2026-11-18 ruling 2)"]


def test_the_run_records_each_outcome_with_its_checks(p3, lab):
    p3.write(check_set(check("conf", "probe-conf")))
    p3.probe_rule("probe-conf", FAIL, OK)
    assert p3.run("run", CLS).returncode == 0
    record, _ = p3.result()
    assert record["outcomes"] == [{"outcome": "a daily snapshot of the directory exists", "checks": ["conf"], "passed": True}]


def test_a_read_only_peer_probe_may_name_the_class_node_before_a_port():
    # 2026-11-18: the placeholder for the allowed address was "<class-node>", whose `>` read as a file redirect in
    # `--resolve name:443:<address>` (hashman_web's peer check)
    import sys
    sys.path.insert(0, str(TOOLS))
    import phase3
    probe = "curl -sk --resolve puppet.example.com:443:192.168.56.26 https://puppet.example.com/ | head -1"
    assert phase3.probe_problems(probe, allow="192.168.56.26") == []
    assert phase3.probe_problems(probe.replace("192.168.56.26", "192.168.56.10"), allow="192.168.56.26")


# ------------------------------------------------------------------ probe helpers (HQ batch-12 ruling 6)
def test_mutating_helpers_only_in_an_action():
    import sys
    sys.path.insert(0, str(TOOLS))
    import phase3
    assert any("mutating helper" in p for p in phase3.probe_problems("p8_hold 127.0.0.1 22 30"))
    assert phase3.probe_problems("p8_hold 127.0.0.1 22 30", mutating=True) == []
    assert phase3.probe_problems("p8_count x /etc/hosts; p8_established 127.0.0.1 22; p8_http http://127.0.0.1/") == []


def test_the_engine_view_of_a_peer_address_passes_the_probe_rules():
    # the public runner hands node scripts $PEER_ADDR (spec/behaviour tests); the engine validates the lab view, in
    # which the set's $PEER_ADDR reads as P8_PEER_ADDR
    import sys
    sys.path.insert(0, str(TOOLS))
    import phase3
    assert phase3.probe_problems('echo "$P8_PEER_ADDR mailserver.p8test.invalid" >> /etc/hosts', mutating=True) == []


# HQ batch-14 ruling 7: the mirror each revert used (primary, or the fallback) is in the run record.
def test_the_run_record_carries_each_reverts_apt_mirror(p3, lab, tmp_path):
    labvm = tmp_path / "labvm.sh"
    labvm.write_text("#!/bin/sh\necho \"labvm $*\" >> \"$(dirname \"$0\")/log\"\n")
    labvm.chmod(0o755)
    (tmp_path / "revert.sh").write_text(REVERT_STUB.format(log="reverted $*"))
    p3.write(check_set(check("conf", "probe-conf"), check("client", "probe-client", host="peer"), peer=PEER))
    p3.probe_rule("probe-conf", FAIL, OK)
    p3.probe_rule("probe-client", FAIL, OK)
    lab.world["ssh"].insert(0, {"match": "base64 -w0 /etc/x/ca.crt", "outputs": [{"rc": 0, "stdout": "\n"},
                                                                                 {"rc": 0, "stdout": "Q0EK\n"}]})
    proc = p3.run("run", CLS, P8_PHASE3_LABVM=str(labvm), P8_MIRROR_ubuntu="primary",
                  P8_MIRROR_ubuntu2="fallback http://mirror.p8test.invalid/ubuntu/")
    assert proc.returncode == 0, proc.stdout + proc.stderr
    record, _ = p3.result()
    assert {k: v["apt_mirror"] for k, v in record["nodes"].items()} == \
        {"node": "primary", "peer": "fallback http://mirror.p8test.invalid/ubuntu/"}


# HQ 2026-12-25: each revert's whole REVERT_METRICS (cache_started, its timings, ...) is in the run record's node entry.
def test_the_run_record_carries_each_reverts_metrics(p3, lab, tmp_path):
    labvm = tmp_path / "labvm.sh"
    labvm.write_text("#!/bin/sh\necho \"labvm $*\" >> \"$(dirname \"$0\")/log\"\n")
    labvm.chmod(0o755)
    (tmp_path / "revert.sh").write_text(REVERT_STUB.format(log="reverted $*"))
    p3.write(check_set(check("conf", "probe-conf"), check("client", "probe-client", host="peer"), peer=PEER))
    p3.probe_rule("probe-conf", FAIL, OK)
    p3.probe_rule("probe-client", FAIL, OK)
    lab.world["ssh"].insert(0, {"match": "base64 -w0 /etc/x/ca.crt", "outputs": [{"rc": 0, "stdout": "\n"},
                                                                                 {"rc": 0, "stdout": "Q0EK\n"}]})
    proc = p3.run("run", CLS, P8_PHASE3_LABVM=str(labvm), P8_MIRROR_ubuntu="primary")
    assert proc.returncode == 0, proc.stdout + proc.stderr
    record, _ = p3.result()
    assert record["nodes"]["node"]["revert_metrics"] == {"apt_mirror": "primary"}
    assert record["nodes"]["peer"]["revert_metrics"] is None  # a revert that printed no metrics line


def test_a_revert_without_the_field_records_no_mirror():
    import sys
    sys.path.insert(0, str(TOOLS))
    import behaviour_lab
    assert behaviour_lab.revert_mirror("SUCCESS\nREVERT_METRICS {\"node\":\"ubuntu\"}\n") is None
    assert behaviour_lab.revert_mirror("no metrics\n") is None
    assert behaviour_lab.revert_mirror('REVERT_METRICS {"apt_mirror":"primary"}') == "primary"
    assert behaviour_lab.revert_metrics('REVERT_METRICS {"cache_started":true}') == {"cache_started": True}
    assert behaviour_lab.revert_metrics("REVERT_METRICS not json") is None


# HQ batch-15 ruling 3 (applied capability-based): an uncovered row carries evidence, and is lifted by a node kind that
# is not active or by a named missing capability; a set approved as it stands keeps the earlier rule until the sweep.
UNC_OUTCOME = {"outcome": "the snapshot reaches a remote host", "from": "x.pp:2"}


def with_uncovered(u):
    data = check_set(check("conf", "probe-conf"))
    data["outcomes"] = data["outcomes"] + [{**UNC_OUTCOME, "uncovered": u}]
    return data


WHY = "the lab has no remote backup host"
EVIDENCE = "nodes.yml lists no node with a backup-host role"


@pytest.mark.parametrize("u, message", [
    ({"why": WHY, "lifted_by": "ubuntu2"}, "lifted_by and evidence"),
    ({"why": WHY, "lifted_by": "ubuntu2", "evidence": EVIDENCE}, "is an active node kind"),
    ({"why": WHY, "lifted_by": "capability: x", "evidence": EVIDENCE}, "names the missing capability"),
    ({"why": WHY, "lifted_by": "capability: a remote backup host", "evidence": "short"}, "evidence (>= 20 characters)"),
])
def test_a_new_uncovered_row_needs_evidence_and_no_active_lifting_node(p3, u, message):
    p3.write(with_uncovered(u))
    proc = p3.run("validate", CLS)
    assert proc.returncode == 2 and message in proc.stderr, proc.stderr


def test_a_row_lifted_by_a_node_kind_not_active_yet_is_accepted(p3, tmp_path):
    p3.write(with_uncovered({"why": WHY, "lifted_by": PLANNED_KIND, "evidence": EVIDENCE}))
    proc = p3.run("validate", CLS, P8_NODES=planned_inventory(tmp_path))
    assert proc.returncode == 0, proc.stderr


def approve_as_it_stands(p3):
    import hashlib
    sha = hashlib.sha256((p3.dir / f"{CLS}.yml").read_bytes()).hexdigest()
    reviews = p3.dir / "reviews" / CLS
    reviews.mkdir(parents=True, exist_ok=True)
    (reviews / "20261119T120000Z.json").write_text(json.dumps({"verdict": "PASS", "check_file_sha256": sha}))


def test_an_approved_unchanged_set_keeps_the_earlier_rule_until_the_sweep(p3):
    p3.write(with_uncovered({"why": WHY, "lifted_by": "ubuntu2"}))
    approve_as_it_stands(p3)
    proc = p3.run("validate", CLS)
    assert proc.returncode == 0, proc.stderr
    assert f"SWEEP {CLS}: 1 uncovered row(s)" in proc.stdout
    sweep = p3.run("sweep")
    assert f"{CLS}: 1" in sweep.stdout and "SWEEP: 1 uncovered row(s)" in sweep.stdout
    changed = with_uncovered({"why": WHY + ", none at all", "lifted_by": "ubuntu2"})  # any change ends the grace
    p3.write(changed)
    proc = p3.run("validate", CLS)
    assert proc.returncode == 2 and "lifted_by and evidence" in proc.stderr



# HQ batch-15 follow-up 3: status.py and the approval report show each class's open uncovered rows.
def test_open_uncovered_counts_the_uncovered_outcomes(tmp_path, monkeypatch):
    import sys
    sys.path.insert(0, str(TOOLS))
    import phase3
    monkeypatch.setenv("P8_PHASE3_DIR", str(tmp_path))
    (tmp_path / "x.yml").write_text(yaml.safe_dump({"outcomes": [
        {"outcome": "a", "checks": ["c"]}, {"outcome": "b", "uncovered": {"why": "w"}}, {"outcome": "c", "uncovered": {}}]}))
    (tmp_path / "broken.yml").write_text("outcomes: [unclosed\n")
    assert phase3.open_uncovered("x") == 2
    assert phase3.open_uncovered("missing") == 0 and phase3.open_uncovered("broken") == 0


# HQ 2026-11-20 item 2: authoring time is computed by the tool or not recorded; removing the hand-entered block from a
# reviewed set must not make it stale.
WITH_AUTHORING = b"class: x\nauthoring:\n  minutes: 1.2\n  notes: >-\n    two\n    lines\n\npurpose: p\nchecks: []\n"
WITHOUT = b"class: x\npurpose: p\nchecks: []\n"


def test_strip_authoring_removes_only_the_block():
    import sys
    sys.path.insert(0, str(TOOLS))
    import phase3
    assert phase3.strip_authoring(WITH_AUTHORING) == WITHOUT
    assert phase3.strip_authoring(WITHOUT) == WITHOUT
    assert phase3.content_sha(WITH_AUTHORING) == phase3.content_sha(WITHOUT)


def test_a_legacy_review_still_matches_once_the_block_is_removed_and_a_real_change_does_not(tmp_path, monkeypatch):
    import hashlib
    import subprocess
    import sys
    sys.path.insert(0, str(TOOLS))
    import phase3
    repo = tmp_path / "repo"
    checks = repo / "checks"
    checks.mkdir(parents=True)
    git = ["git", "-C", str(repo), "-c", "user.name=t", "-c", "user.email=t@t.invalid"]
    subprocess.run(["git", "init", "-q", str(repo)], check=True)
    (checks / "x.yml").write_bytes(WITH_AUTHORING)
    subprocess.run(git + ["add", "-A"], check=True)
    subprocess.run(git + ["commit", "-q", "-m", "set"], check=True)
    legacy = {"verdict": "PASS", "check_file_sha256": hashlib.sha256(WITH_AUTHORING).hexdigest()}  # no content sha
    monkeypatch.setenv("P8_PHASE3_DIR", str(checks))
    phase3._content_shas_by_full_sha.cache_clear()
    assert phase3.reviewed_as_is("x", legacy, WITHOUT, repo=repo)
    assert not phase3.reviewed_as_is("x", legacy, WITHOUT.replace(b"purpose: p", b"purpose: q"), repo=repo)
    assert phase3.reviewed_as_is("x", {"content_sha256": phase3.content_sha(WITHOUT)}, WITH_AUTHORING)



# 2026-11-20: an approved set keeps the earlier rule for its earlier rows only; a row already in the new form (with
# evidence and a `capability:` lifting) is judged by the new rule, not refused as "not a node kind" once approved.
def test_an_approved_set_with_new_form_rows_stays_valid(p3):
    p3.write(with_uncovered({"why": WHY, "lifted_by": "capability: a remote backup host in the lab", "evidence": EVIDENCE}))
    approve_as_it_stands(p3)
    proc = p3.run("validate", CLS)
    assert proc.returncode == 0, proc.stderr
    assert "SWEEP" not in proc.stdout


# ------------------------------------------------------------------ variants (HQ 2026-11-23 ruling 1a)

VARIANTS = [{"name": "on-rhel", "why": "the RedHat branch, on the rhel9 node", "node": "rhel9"},
            {"name": "strict", "why": "the strict parameter variant, on the plan's node", "params": "strict"}]


def variant_set(*extra_checks):
    return check_set(check("conf", "probe-conf"), check("conf-rhel", "probe-rhel", variant="on-rhel"),
                     check("conf-strict", "probe-strict", variant="strict"), *extra_checks,
                     variants=copy.deepcopy(VARIANTS))


@pytest.fixture
def p3v(p3, tmp_path):
    params = tmp_path / "home" / ".config" / "infra_populi" / "params"
    (params / "variants" / "strict").mkdir(parents=True)
    (params / "variants" / "strict" / f"infra_populi::{CLS}.json").write_text('{"strict": true}\n')
    harness = tmp_path / "harness.sh"
    harness.rename(tmp_path / "harness_render.py")  # p3's stand-in, kept for --render-only
    harness.write_text("#!/bin/sh\ncase \"$*\" in *--render-only*) exec \"$(dirname \"$0\")/harness_render.py\" \"$@\" ;; esac\n"
                       "echo \"harness $* params=${P8_PARAMS_VARIANT:-}${P8_VARIANT_NO_RESOURCES:+ nores}\" "
                       ">> \"$(dirname \"$0\")/log\"\n"
                       "echo 'NODE_FRESH: yes (boot x)'\necho 'GREEN: run 2 exited 0 with no change events (gate v2).'\n")
    harness.chmod(0o755)
    labvm = tmp_path / "labvm.sh"
    labvm.write_text("#!/bin/sh\necho \"labvm $*\" >> \"$(dirname \"$0\")/log\"\n")
    labvm.chmod(0o755)
    p3.labvm = labvm
    return p3


@pytest.mark.parametrize("mutate, message", [
    (lambda d: d["checks"][1].update(variant="nope"), "variant 'nope' is not declared"),
    (lambda d: d["variants"][0].update(node="nosuchkind"), "is not an active node kind"),
    (lambda d: d["variants"][1].update(params="missing"), "params missing but"),
    (lambda d: d["variants"][1].pop("params"), "needs node and/or params"),
    (lambda d: d["variants"][0].update(why="short"), "why (>= 20 characters)"),
    (lambda d: d["checks"][2].update(control="invariant", why_invariant="x"), "variant strict: needs >= 1 negative"),
    (lambda d: d.pop("variants"), "names no variant"),
    (lambda d: d["variants"][0].update(no_resources=True), "no_resources is `true`, for a params variant"),
    (lambda d: d["variants"][1].update(no_resources="yes"), "no_resources is `true`, for a params variant"),
])
def test_bad_variants_are_refused(p3v, mutate, message):
    data = variant_set()
    mutate(data)
    p3v.write(data)
    proc = p3v.run("validate", CLS)
    assert proc.returncode != 0 and message in proc.stderr, proc.stderr


def test_variants_run_on_their_node_with_their_params_in_one_result(p3v, lab):
    p3v.write(variant_set())
    for marker in ("probe-conf", "probe-rhel", "probe-strict"):
        p3v.probe_rule(marker, FAIL, OK)
    proc = p3v.run("run", CLS, P8_PHASE3_LABVM=str(p3v.labvm))
    assert proc.returncode == 0, proc.stdout + proc.stderr
    record, xml = p3v.result()
    assert record["outcome"] == "ALL_PASS"
    assert [r["id"] for r in record["applied"]] == ["conf"]
    assert {n: [r["id"] for r in v["applied"]] for n, v in record["variants"].items()} == \
        {"on-rhel": ["conf-rhel"], "strict": ["conf-strict"]}
    assert record["variants"]["on-rhel"]["node"] == "rhel9" and record["variants"]["strict"]["params"] == "strict"
    assert p3v.log.read_text().splitlines() == [
        "reverted", f"harness infra_populi::{CLS} params=", "poweroff ubuntu",
        "reverted", f"harness --node rhel9 infra_populi::{CLS} params=", "labvm stop p8lab-rhel9",
        "reverted", f"harness --node ubuntu infra_populi::{CLS} params=strict", "poweroff ubuntu"]
    hosts = {c[-2] for c in lab.calls("ssh") if c[-1] == "sudo -n bash -s"}
    assert hosts == {"puppet8node", "p8lab-rhel9"}
    assert [s.get("name") for s in xml.iter("testsuite")] == [
        f"phase3.{CLS}.clean", f"phase3.{CLS}.applied", f"phase3.{CLS}.on-rhel.clean", f"phase3.{CLS}.on-rhel.applied",
        f"phase3.{CLS}.strict.clean", f"phase3.{CLS}.strict.applied"]
    assert all(o.get("passed") for o in record["outcomes"])


def test_a_finding_in_a_variant_run_is_the_result_outcome(p3v):
    p3v.write(variant_set())
    p3v.probe_rule("probe-conf", FAIL, OK)
    p3v.probe_rule("probe-rhel", FAIL, FAIL)
    p3v.probe_rule("probe-strict", FAIL, OK)
    proc = p3v.run("run", CLS, P8_PHASE3_LABVM=str(p3v.labvm))
    assert proc.returncode == 1
    record, _ = p3v.result()
    assert record["outcome"] == "FINDINGS" and record["variants"]["on-rhel"]["findings"] == ["conf-rhel"]
    assert record["findings"] == [] and record["variants"]["strict"]["outcome"] == "ALL_PASS"


def variant_runs(p3v, rhel_for_author, rhel_for_reviewer):
    p3v.write(variant_set())
    for role, rhel in (("author", rhel_for_author), ("reviewer", rhel_for_reviewer)):
        p3v.probe_rule("probe-conf", FAIL, OK)
        p3v.probe_rule("probe-rhel", FAIL, rhel)
        p3v.probe_rule("probe-strict", FAIL, OK)
        p3v.run("run", CLS, *(["--role", "reviewer"] if role == "reviewer" else []), P8_PHASE3_LABVM=str(p3v.labvm))


def test_a_finding_in_a_variant_alone_reaches_the_review_and_the_state(p3v):
    # 2026-11-30: the review copied the base run's findings only, so ssh_secure's rhel-variant finding read as a pass
    variant_runs(p3v, FAIL, FAIL)
    proc = p3v.run("verdict", CLS, *COVERED, "--derived", "ok", "--evidence", "conf: lines 5-11 declare the file")
    assert proc.returncode == 0 and "findings ['conf-rhel (variant on-rhel)']" in proc.stdout, proc.stdout + proc.stderr
    (path,) = (p3v.dir / "reviews" / CLS).glob("*.json")
    assert json.loads(path.read_text())["findings"] == ["conf-rhel (variant on-rhel)"]
    sys.path.insert(0, str(TOOLS))
    import phase3  # noqa: PLC0415
    assert phase3.all_findings({"findings": ["a"], "variants": {"v": {"findings": ["b"]}, "w": {"findings": []}}}) \
        == ["a", "b (variant v)"]
    # a review persisted before the fix (findings of the base run only) still yields the state from its run
    record = json.loads(path.read_text())
    path.write_text(json.dumps({**record, "findings": []}))
    proc = p3v.run("state", CLS)
    assert "| finding | conf-rhel (variant on-rhel)" in proc.stdout, proc.stdout + proc.stderr


def test_a_failing_run_after_a_passing_review_ends_the_pass(p3v):
    # HQ 2026-11-30 ruling 1: a re-run on a refreshed baseline that fails a variant's check is not hidden by the review
    variant_runs(p3v, OK, OK)
    assert p3v.run("verdict", CLS, *COVERED, "--derived", "ok", "--evidence", "conf: lines 5-11").returncode == 0
    assert "| pass |" in p3v.run("state", CLS).stdout
    p3v.probe_rule("probe-conf", FAIL, OK)
    p3v.probe_rule("probe-rhel", FAIL, FAIL)
    p3v.probe_rule("probe-strict", FAIL, OK)
    p3v.run("run", CLS, P8_PHASE3_LABVM=str(p3v.labvm))
    record, _ = p3v.result()
    out = p3v.run("state", CLS).stdout
    assert f"| finding | conf-rhel (variant on-rhel) [{record['at']}-author] — NO ESCALATION FILE |" in out, out


def test_failing_checks_names_every_kind_of_failure():
    sys.path.insert(0, str(TOOLS))
    import phase3  # noqa: PLC0415
    record = {"applied": [{"id": "a", "passed": True}, {"id": "b", "passed": False, "not_run": "x"},
                          {"id": "c", "passed": True, "mismatch": {"passed": True}}],
              "clean": [{"id": "d", "ok": False}, {"id": "a", "ok": True}],
              "variants": {"v": {"applied": [{"id": "e", "passed": False}], "clean": [{"id": "f", "ok": False}]}}}
    assert phase3.failing_checks(record) == ["b", "c (mismatch)", "d (clean)", "e (variant v)", "f (clean, variant v)"]
    assert phase3.failing_checks({}) == []


def test_a_run_that_did_not_apply_after_a_passing_review_ends_the_pass(p3v, tmp_path):
    # 2026-11-30: a re-run whose rhel variant did not apply has no failing check, and the class read `pass` on its review
    variant_runs(p3v, OK, OK)
    assert p3v.run("verdict", CLS, *COVERED, "--derived", "ok", "--evidence", "conf: lines 5-11").returncode == 0
    red = tmp_path / "red_on_rhel.sh"
    red.write_text("#!/bin/sh\ncase \"$*\" in *--render-only*) ;; *\"--node rhel9\"*) echo 'Error: exceeded timeout'; "
                   "exit 1 ;; esac\nexec \"$(dirname \"$0\")/harness.sh\" \"$@\"\n")
    red.chmod(0o755)
    for marker in ("probe-conf", "probe-rhel", "probe-strict"):
        p3v.probe_rule(marker, FAIL, OK)
    p3v.run("run", CLS, P8_PHASE3_LABVM=str(p3v.labvm), P8_PHASE3_HARNESS=str(red))
    record, _ = p3v.result()
    assert record["outcome"] == "APPLY_FAILED" and record["variants"]["on-rhel"]["outcome"] == "APPLY_FAILED"
    out = p3v.run("state", CLS).stdout
    assert f"| incomplete | APPLY_FAILED (variant on-rhel) [{record['at']}-author] — run it again |" in out, out
    for marker in ("probe-conf", "probe-rhel", "probe-strict"):
        p3v.probe_rule(marker, FAIL, OK)
    p3v.run("run", CLS, P8_PHASE3_LABVM=str(p3v.labvm))  # run again: it applies, and the pass is back
    assert "| pass |" in p3v.run("state", CLS).stdout


def test_incomplete_run_names_the_outcome_and_the_variants_that_did_not_pass():
    sys.path.insert(0, str(TOOLS))
    import phase3  # noqa: PLC0415
    assert phase3.incomplete_run({"outcome": "APPLY_FAILED", "applied": [],
                                  "variants": {"rhel": {"outcome": "APPLY_FAILED"}, "x": {"outcome": "ALL_PASS"}}}) \
        == "APPLY_FAILED (variant rhel)"
    assert phase3.incomplete_run({"outcome": "ENVIRONMENT_FAILED"}) == "ENVIRONMENT_FAILED"
    assert phase3.incomplete_run({"outcome": "ALL_PASS"}) is None and phase3.incomplete_run(None) is None
    assert phase3.incomplete_run({"outcome": "FINDINGS", "applied": [{"id": "a", "passed": False}]}) is None


RECORDS = TOOLS.parents[0] / "checks"


def latest_run(cls: str, role: str) -> dict | None:
    files = sorted((RECORDS / "results" / cls).glob(f"*-{role}.json"))
    return json.loads(files[-1].read_text()) if files else None


def run_failures(record: dict) -> list[str]:
    """Read independently of phase3.failing_checks: the raw fields a failing check leaves in a recorded run."""
    out = []
    for name, run in [("base", record)] + list((record.get("variants") or {}).items()):
        out += [f"{name}:{r['id']}" for r in run.get("applied") or []
                if r.get("passed") is not True or (r.get("mismatch") or {}).get("passed") is True]
        out += [f"{name}:{r['id']} (clean)" for r in run.get("clean") or [] if r.get("ok") is False]
    return out


def test_no_class_reads_pass_while_a_recorded_run_has_a_failing_check(monkeypatch):
    # HQ 2026-11-30 ruling 1 (standing, over the recorded data): the latest author and reviewer run of every class, the
    # base run and every variant (and so every node kind), against the behaviour state. Only the classes with a
    # failing run are judged, so the test stays in the fast subset.
    monkeypatch.delenv("P8_PHASE3_DIR", raising=False)
    sys.path.insert(0, str(TOOLS))
    import phase3  # noqa: PLC0415
    failing, read = {}, 0
    for d in sorted((RECORDS / "results").iterdir()):
        for role in ("author", "reviewer"):
            record = latest_run(d.name, role)
            read += bool(record and record.get("applied"))
            found = run_failures(record or {})
            if found:
                failing.setdefault(d.name, []).extend(f"{role} {f}" for f in found)
    assert read > 100, f"the scan read {read} recorded runs"  # not vacuous: the records are where it looks
    wrong = {c: f for c, f in failing.items() if phase3.behaviour_state(c)["state"] == "pass"}
    assert not wrong, f"classes reading pass with a failing check in a recorded run: {wrong}"


def test_no_class_reads_pass_while_its_latest_run_did_not_pass(monkeypatch):
    # the same, for a latest run that ended before its checks could judge the class (2026-11-30: a re-run whose rhel
    # variant did not apply left three classes reading `pass`); the outcomes are read from the records directly
    monkeypatch.delenv("P8_PHASE3_DIR", raising=False)
    sys.path.insert(0, str(TOOLS))
    import phase3  # noqa: PLC0415
    unfinished, read = {}, 0
    for d in sorted((RECORDS / "results").iterdir()):
        for role in ("author", "reviewer"):
            record = latest_run(d.name, role) or {}
            read += "outcome" in record
            outcomes = [("base", record.get("outcome"))] + [(n, v.get("outcome"))
                                                            for n, v in (record.get("variants") or {}).items()]
            bad = [f"{role} {n}: {o}" for n, o in outcomes if o is not None and o != "ALL_PASS"]
            if bad:
                unfinished.setdefault(d.name, []).extend(bad)
    assert read > 100, f"the scan read {read} recorded runs"
    wrong = {c: f for c, f in unfinished.items() if phase3.behaviour_state(c)["state"] == "pass"}
    assert not wrong, f"classes reading pass while a latest run did not pass: {wrong}"


def test_a_variant_the_reviewer_does_not_reproduce_fails_the_reproduction(p3v):
    variant_runs(p3v, FAIL, OK)
    p3v.run("verdict", CLS, *COVERED, "--derived", "ok", "--evidence", "conf: lines 5-11 declare the file")
    (path,) = (p3v.dir / "reviews" / CLS).glob("*.json")
    assert json.loads(path.read_text())["checks"]["reproduced"] == "fail"


# ------------------------------------------------------------------ accepted gaps (HQ 2026-11-23 ruling 1c)

def test_an_accepted_gap_is_only_a_variant_no_production_node_sets(tmp_path, monkeypatch):
    import sys
    sys.path.insert(0, str(TOOLS))
    import phase3  # noqa: PLC0415
    usage = tmp_path / "fleet_variant_usage.md"
    usage.write_text("| class | parameter | production node statements |\n|---|---|---:|\n"
                     "| firewall_secure | strict | 3 |\n| firewall_secure | ignore_patterns | 0 |\n"
                     "| firewall_addon_caching_nameserver | lan_iface | 4 |\n")
    monkeypatch.setattr(phase3, "FLEET_USAGE", usage)
    row = {"why": "a fixture variant: one set holds one fixture", "evidence": "fleet_variant_usage.md, 2026-11-23"}
    ok = phase3.uncovered_problems({**row, "accepted_gap": ["port"]}, "o", True, "firewall_addon_caching_nameserver")
    assert ok == []  # absent from the table and set by no composite: no production node statement sets it
    bogus = phase3.uncovered_problems({**row, "accepted_gap": ["no_such_param"]}, "o", True, "firewall_secure")
    assert bogus and "not a parameter of manifests/firewall_secure.pp" in bogus[0]
    hiera = phase3.uncovered_problems({**row, "accepted_gap": ["whitelist"]}, "o", True, "firewall_secure")
    assert hiera and "Hiera lookup()" in hiera[0]
    composite = phase3.uncovered_problems({**row, "accepted_gap": ["nameservers"]}, "o", True, "dns_client")
    assert composite and "node_base set(s) nameservers on dns_client" in composite[0]
    passwd = phase3.uncovered_problems({**row, "accepted_gap": ["shell"]}, "o", True, "user_base")
    assert passwd and "undeterminable" in passwd[0]
    shape = phase3.uncovered_problems({"why": row["why"], "accepted_gap": ["strict_purge"]}, "o", True,
                                      "firewall_secure")
    assert shape and "accepted_gap and evidence" in shape[0]
    monkeypatch.setattr(phase3, "composite_sets", lambda c, p: [])  # the count branch on its own
    used = phase3.uncovered_problems({**row, "accepted_gap": ["lan_iface"]}, "o", True,
                                     "firewall_addon_caching_nameserver")
    assert used and "production sets lan_iface on 4 node statement(s)" in used[0]


def test_a_no_resources_variant_tells_the_harness(p3v):
    data = variant_set()
    data["variants"][1]["no_resources"] = True
    p3v.write(data)
    for marker in ("probe-conf", "probe-rhel", "probe-strict"):
        p3v.probe_rule(marker, FAIL, OK)
    assert p3v.run("run", CLS, P8_PHASE3_LABVM=str(p3v.labvm)).returncode == 0
    assert f"harness --node ubuntu infra_populi::{CLS} params=strict nores" in p3v.log.read_text().splitlines()


def test_a_node_agent_anchor_in_a_variant_runs_the_agent_in_that_variant_run(p3v, lab):
    data = variant_set(check("strict-drift", "act-drift", variant="strict", mutates="plants a rule by hand",
                             effect="eff-drift"))
    data["node_agent"] = {"after": ["strict-drift"], "why": "the agent run after the drift is the evidence"}
    p3v.write(data)
    for marker in ("probe-conf", "probe-rhel", "probe-strict", "eff-drift"):
        p3v.probe_rule(marker, FAIL, OK)
    lab.world["ssh"].insert(0, {"match": "puppet agent", "stdout": "AGENT_RC=0\n"})
    assert p3v.run("run", CLS, P8_PHASE3_LABVM=str(p3v.labvm)).returncode == 0
    record, _ = p3v.result()
    assert "node_agent" in record["variants"]["strict"] and "node_agent" not in record


def test_a_composite_forwarding_its_own_parameter_with_the_same_default_is_no_variant():
    """2026-11-23: fleet_variant_usage.md follows `param => $own` forwarding; only a composite whose own default differs
    from the class's (node_base's nameservers [] for dns_client's required list) makes its default a variant."""
    import sys
    sys.path.insert(0, str(TOOLS))
    import phase3  # noqa: PLC0415
    assert phase3.composite_sets("dns_client", "nameservers") == ["node_base"]
    assert phase3.composite_sets("nginx_frontend_domain", "servers_create") == []
    assert phase3.param_default("class x (\n  Boolean $a = true,\n  $b,\n  $c = 'x', # note\n) {\n", "a") == "true"
    assert phase3.param_default("class x (\n  Boolean $a = true,\n  $b,\n) {\n", "b") is None


@pytest.mark.parametrize("lifted, has", [
    ("capability: a second node kind for the RedHat branch", "another node kind"),
    ("capability: more than one params fixture per set", "params fixture"),
    ("capability: a peer node that mounts the share", "second machine"),
    ("capability: a reboot of the class's node inside a phase3 run", "a reboot of the class's node"),
    ("capability: an ecryptfs fixture user with a mounted private directory", None),
])
def test_a_row_naming_a_capability_the_runner_has_is_refused(lifted, has):
    # HQ 2026-11-27 item 1: the capability list lives in one place (the suite's setfile.RUNNER_CAPABILITIES)
    import sys
    sys.path.insert(0, str(TOOLS))
    import phase3  # noqa: PLC0415
    row = {"why": "the fixture cannot show this outcome yet", "lifted_by": lifted, "evidence": "p8test evidence line"}
    problems = phase3.uncovered_problems(row, "o", True, "p8test")
    if has:
        assert problems and "the runner has" in problems[0] and has in problems[0], problems
    else:
        assert not any("the runner has" in p for p in problems), problems


def test_freshness_follows_the_runs_the_peer_serves():
    # docker_container (2026-11-28): the peer serves only the registry variant, so the base run has no peer
    import sys
    sys.path.insert(0, str(TOOLS))
    import phase3  # noqa: PLC0415
    fresh = {"fresh": True}
    data = {"peer": {"kind": "ubuntu2", "runs": ["registry"]}}
    record = {"nodes": {"node": fresh}, "variants": {"registry": {"nodes": {"node": fresh, "peer": fresh}},
                                                       "plain": {"nodes": {"node": fresh}}}}
    assert phase3.runs_fresh(data, record)
    record["variants"]["registry"]["nodes"]["peer"] = {"fresh": False}
    assert not phase3.runs_fresh(data, record)
    assert not phase3.runs_fresh(data, {"nodes": {"node": fresh, "peer": fresh}, "variants": {}})  # a peer it should not have
    assert phase3.runs_fresh({"peer": {"kind": "ubuntu2"}}, {"nodes": {"node": fresh, "peer": fresh}})  # base by default
    assert not phase3.runs_fresh({"peer": {"kind": "ubuntu2"}}, {"nodes": {"node": fresh}})
    assert phase3.runs_fresh({}, {"nodes": {"node": fresh}}) and not phase3.runs_fresh({}, None)


def test_a_composite_no_production_node_declares_sets_nothing_in_production(monkeypatch):
    # nginx_static (0 machines in fleet_class_usage.md) forwards https_port to nginx_static_domain (2026-11-28)
    import sys
    sys.path.insert(0, str(TOOLS))
    sys.path.insert(0, str(TOOLS.parent))
    import gen_migration_order  # noqa: PLC0415
    import phase3  # noqa: PLC0415
    monkeypatch.setattr(gen_migration_order, "read_prod_nodes", lambda path=None: {"nginx_static": 1})
    assert "nginx_static" in phase3.composite_sets("nginx_static_domain", "https_port")
    monkeypatch.setattr(gen_migration_order, "read_prod_nodes", lambda path=None: {"nginx_static": 0, "x": 3})
    assert "nginx_static" not in phase3.composite_sets("nginx_static_domain", "https_port")


# ------------------------------------------------------------------ platforms (HQ 2026-12-02 rulings, ruling 4)

RENDER_ON_SET_KIND = """#!{python}
import os, sys
args = sys.argv[1:]
if "--node" in args:  # the stand-in kind renders as the set's own kind (the public builder knows the public kinds)
    i = args.index("--node")
    if args[i + 1] not in ("rhel9", "ubuntu"):
        del args[i:i + 2]
os.execv("{render}", ["{render}", *args])
"""


@pytest.fixture
def p3p(p3v, tmp_path):
    """p3v on an inventory where the 26.04 stand-in for ubuntu is active (P8_NODES)."""
    data = yaml.safe_load((TOOLS.parent / "lab" / "nodes.yml").read_text())
    data["nodes"]["ubuntu2604"].update(status="active", baseline_snapshot="P8LAB_UBUNTU2604_BASELINE_v1")
    inv = tmp_path / "nodes-2604.yml"
    inv.write_text(yaml.safe_dump(data))
    wrapper = tmp_path / "harness_render_kind.py"
    wrapper.write_text(RENDER_ON_SET_KIND.format(python=sys.executable, render=tmp_path / "harness_render.py"))
    wrapper.chmod(0o755)
    harness = tmp_path / "harness.sh"
    harness.write_text(harness.read_text().replace("harness_render.py", "harness_render_kind.py"))
    run = p3v.run
    p3v.run = lambda *args, **env: run(*args, **{"P8_NODES": str(inv), "P8_PHASE3_LABVM": str(p3v.labvm), **env})
    return p3v


def platform_runs(p3p, *roles):
    p3p.write(variant_set())
    for role in roles:
        p3p.probe_rule("probe-conf", FAIL, OK)
        p3p.probe_rule("probe-strict", FAIL, OK)
        proc = p3p.run("run", CLS, "--role", role, "--platform", "ubuntu2604")
        assert proc.returncode == 0, proc.stdout + proc.stderr


def test_a_run_on_a_platform_keeps_its_own_results_and_does_not_run_the_rhel_variant(p3p, lab):
    platform_runs(p3p, "author")
    assert not (p3p.dir / "results" / CLS).exists()  # the default platform's evidence is untouched
    (path,) = (p3p.dir / "platforms" / "ubuntu2604" / "results" / CLS).glob("*-author.json")
    record = json.loads(path.read_text())
    assert record["platform"] == "ubuntu2604" and record["outcome"] == "ALL_PASS"
    assert record["nodes"]["node"]["kind"] == "ubuntu2604" and record["nodes"]["node"]["set_kind"] == "ubuntu"
    rhel = record["variants"]["on-rhel"]
    assert rhel["outcome"] == "NOT_RUN" and "not run on this platform" in rhel["not_run_reason"]
    assert record["variants"]["strict"]["nodes"]["node"]["kind"] == "ubuntu2604"
    log = p3p.log.read_text().splitlines()
    assert f"harness --node ubuntu2604 infra_populi::{CLS} params=" in log
    assert not any("rhel9" in line for line in log)
    hosts = {c[-2] for c in lab.calls("ssh") if c[-1] == "sudo -n bash -s"}
    assert hosts == {"p8lab-ubuntu2604"}


def test_a_platform_review_is_kept_apart_and_its_state_names_what_was_not_run(p3p):
    platform_runs(p3p, "author", "reviewer")
    proc = p3p.run("verdict", CLS, *COVERED, "--derived", "ok", "--evidence", "conf: lines 5-11 declare the file",
                   "--platform", "ubuntu2604")
    assert proc.returncode == 0 and proc.stdout.startswith("VERDICT PASS"), proc.stdout + proc.stderr
    assert "platform ubuntu2604; not run on this platform: on-rhel" in proc.stdout
    assert not (p3p.dir / "reviews").exists()
    (path,) = (p3p.dir / "platforms" / "ubuntu2604" / "reviews" / CLS).glob("*.json")
    review = json.loads(path.read_text())
    assert review["platform"] == "ubuntu2604" and review["not_run"] == ["on-rhel"]
    assert review["os_branches"] == []  # backup_rsnapshot has no OS branch
    assert isinstance(review["variant_params"], list)  # HQ 2026-12-02 (2) ruling 3: the parameter list is recorded too
    state = p3p.run("state", CLS, "--platform", "ubuntu2604").stdout
    assert f"| {CLS} | pass | on-rhel: not run on this platform |" in state, state
    assert f"| {CLS} | unreviewed |" in p3p.run("state", CLS).stdout  # the default platform has no runs


def test_a_set_whose_node_kinds_the_platform_does_not_map_reads_not_run(p3p):
    p3p.write(check_set(check("conf", "probe-conf"), on="rhel9"))
    proc = p3p.run("run", CLS, "--platform", "ubuntu2604", P8_NODE="rhel9")
    assert proc.returncode == 4 and "PHASE3 NOT_RUN" in proc.stdout, proc.stdout + proc.stderr
    state = p3p.run("state", CLS, "--platform", "ubuntu2604", P8_NODE="rhel9").stdout
    assert f"| {CLS} | not-run | not run on this platform (every run's node kind) |" in state, state


@pytest.mark.parametrize("cmd", [["run", CLS], ["state", CLS], ["spot", CLS], ["verdict", CLS, "--derived", "ok"]])
def test_a_platform_the_inventory_does_not_define_is_refused(p3p, cmd):
    p3p.write(variant_set())
    proc = p3p.run(*cmd, "--platform", "ubuntu2610")
    assert proc.returncode != 0 and "platform 'ubuntu2610' is not defined" in proc.stderr
    assert not (p3p.dir / "platforms").exists() and not (p3p.dir / "results").exists()


def test_spot_hands_the_reviewer_the_os_branches(p3):
    p3.write(check_set(check("conf", "probe-conf")))
    proc = p3.run("spot", CLS, "--n", "1", "--seed", "1")
    assert proc.returncode == 0 and "OS BRANCHES backup_rsnapshot: none in its manifest or templates" in proc.stdout


def test_spot_hands_the_reviewer_the_parameters_after_the_branches(p3):
    # HQ 2026-12-02 (2) ruling 3: the parameter list is the coverage step's second standing input
    p3.write(check_set(check("conf", "probe-conf")))
    out = p3.run("spot", CLS, "--n", "1", "--seed", "1").stdout
    assert out.index("OS BRANCHES backup_rsnapshot") < out.index("PARAMETERS backup_rsnapshot") < out.index(
        "Coverage step, parameters:")


# HQ 2026-12-03 ruling 5: the review records every item of the branch and parameter lists; a coverage FAIL names it.
def test_verdict_needs_the_coverage_file(p3):
    run_both(p3)
    proc = p3.run("verdict", CLS, *COVERED, "--derived", "ok", "--evidence", "e", "--no-coverage")
    assert proc.returncode != 0 and "verdict needs --coverage FILE" in proc.stderr
    assert not list((p3.dir / "reviews").glob(f"{CLS}/*.json"))


def test_a_coverage_gap_fails_the_review_and_names_the_item(p3, tmp_path):
    run_both(p3)
    (tmp_path / "home" / ".config" / "infra_populi" / "params" / f"infra_populi::{CLS}.json").write_text(
        '{"ndays": 3}\n')
    gap = lambda k, t: {"gap": "only the rendered config holds the value"}  # noqa: E731
    path = p3.coverage(CLS, judge=gap)
    items = list(json.loads(path.read_text()))
    assert "param base ndays" in items
    proc = p3.run("verdict", CLS, *COVERED, "--derived", "ok", "--evidence", "e", "--coverage", str(path))
    assert proc.returncode != 0 and "--purpose gap" in proc.stderr, "a gap is not judged covered"
    proc = p3.run("verdict", CLS, "--purpose", "gap", "--purpose-evidence", "ndays reaches the config only",
                  "--derived", "ok", "--evidence", "e", "--coverage", str(path))
    assert proc.returncode == 1 and "VERDICT FAIL" in proc.stdout
    assert "coverage FAIL: " in proc.stdout and "param base ndays" in proc.stdout
    (review,) = (p3.dir / "reviews" / CLS).glob("*.json")
    record = json.loads(review.read_text())
    assert record["checks"]["coverage"] == "fail" and "param base ndays" in record["coverage_gaps"]
    assert {x["item"] for x in record["coverage"]} == set(items)


# HQ 2026-12-04 ruling 4: a class ruled to one OS family has no run on the other (rules/platform_scope.yml).
def test_a_run_on_a_family_the_class_is_ruled_never_to_run_on_is_refused(p3v, tmp_path):
    record = tmp_path / "platform_scope.yml"
    record.write_text(yaml.safe_dump([{"class": CLS, "only": "Debian", "excludes": "RedHat", "reason": "measured",
                                       "ruling": "HQ 2026-12-04 ruling 4", "escalation": "escalations/x.md"}]))
    p3v.write(variant_set())
    proc = p3v.run("validate", CLS, P8_PLATFORM_SCOPE=str(record))
    assert proc.returncode != 0
    assert f"variant on-rhel: node rhel9 is RedHat, which {CLS} is ruled never to run on" in proc.stderr


def test_a_row_accepted_untested_says_who_accepted_it_and_lifts_nothing():
    # HQ 2026-12-13 ruling 5 (mount_shares_desktop's already-mounted path): the engine's strict rule, as setfile's
    import sys
    sys.path.insert(0, str(TOOLS))
    import phase3  # noqa: PLC0415
    row = {"why": "the set runs the mount script once, on a share not mounted",
           "accepted": "Salatiel, HQ 2026-12-13 ruling 5: not used in production",
           "evidence": "{{SITE:fleet-usage}}: no production node statement declares the class"}
    assert phase3.uncovered_problems(row, "o", True, "mount_shares_desktop") == []
    assert phase3.uncovered_problems({**row, "accepted": "yes"}, "o", True, "mount_shares_desktop")
    assert phase3.uncovered_problems({**row, "lifted_by": "ubuntu"}, "o", True, "mount_shares_desktop")


# 2026-12-14 (letsencrypt_certificate's 26.04 deferral review): a deferral no lab node can lift names what is missing
@pytest.mark.parametrize("deferred, message", [
    ({"needs": "outside-service", "lifted_by": "capability: a delegated DNS zone and its API token"}, None),
    ({"needs": "outside-service", "lifted_by": "ubuntu2"}, "an outside service is lifted by `capability: <what is missing>`"),
    ({"needs": "outside-service", "lifted_by": "capability: a zone"}, "`capability: <what is missing>` names it"),
    ({"needs": "outside-service"}, "an outside service is lifted by `capability: <what is missing>`"),
])
def test_an_outside_service_deferral_is_lifted_by_a_capability(p3, deferred, message):
    data = copy.deepcopy(DEFERRED)
    data["deferred"] = {"why": "issuance needs a DNS zone and token no lab node supplies", **deferred}
    p3.write(data)
    proc = p3.run("validate", CLS)
    if message is None:
        assert proc.returncode == 0 and "lifted by capability: a delegated DNS zone" in proc.stdout, proc.stderr
    else:
        assert proc.returncode == 2 and message in proc.stderr, proc.stderr


def test_a_variant_on_the_plans_node_differs_by_params_or_its_own_node_fixture(p3v):
    # HQ 2026-12-14 (3) ruling 1: mariadb_server's existing-database run differs from the base run only by its node fixture
    data = variant_set()
    plan_node = data["apply"]["node"]
    data["variants"].append({"name": "same", "why": "the plan's node again, nothing else differs", "node": plan_node})
    p3v.write(data)
    proc = p3v.run("validate", CLS)
    assert proc.returncode != 0 and "a variant there needs params or a node fixture" in proc.stderr, proc.stderr
    data["variants"][-1]["node_fixture"] = "p8test_ssldir_copy"
    p3v.write(data)
    proc = p3v.run("validate", CLS)
    assert "a variant there needs" not in proc.stderr, proc.stderr

