"""snapshot_master.sh (HQ VM-operations ruling): take-only, offline via ACPI, refuses on every unsafe state."""

import json
import subprocess

import pytest

from conftest import TOOLS

pytestmark = pytest.mark.slow  # excluded from the per-commit fast subset (HQ 2026-11-11 ruling 3)

REPO = TOOLS.parents[1]
MASTER = "Ubuntu24-puppet8-Master"
NODE = "ubuntu24-puppet8-Node"
MODULES = "/etc/puppetlabs/code/environments/production/modules\n├── puppetlabs-stdlib (v9.7.0)\n└── saz-sudo (v9.0.2)\n"


def git(cwd, *args):
    return subprocess.run(["git", "-C", str(cwd), *args], capture_output=True, text=True, check=True).stdout


@pytest.fixture
def clone(tmp_path, lab):
    work = tmp_path / "work"
    subprocess.run(["git", "clone", "-q", str(REPO), str(work)], check=True)
    git(work, "config", "user.email", "t@example.invalid")
    git(work, "config", "user.name", "t")
    # util/*.py too: the engine's module_name.py loads util/module_name.py (HQ 2026-12-26 item 11)
    for src in [*TOOLS.glob("*.py"), *TOOLS.glob("*.sh"), *(REPO / "util").glob("*.py")]:
        dst = work / src.relative_to(REPO)
        dst.parent.mkdir(parents=True, exist_ok=True)
        dst.write_bytes(src.read_bytes())
        dst.chmod(src.stat().st_mode)
    git(work, "add", "-A")
    if git(work, "status", "--porcelain"):
        git(work, "commit", "-q", "-m", "test: overlay tools")
    lab.world["ssh"][:0] = [
        {"match": r"puppet module list", "stdout": MODULES},
        {"match": r"systemctl is-active puppetserver; curl", "stdout": "active\nrunning\n"},
        {"match": r"puppet8master true$", "stdout": ""},
    ]
    lab.world["vms"][MASTER]["snapshots"] = [{"name": "P8MASTER_BASELINE_GREEN_v3", "uuid": "uuid-v3"}]
    record = tmp_path / "master_snapshots.jsonl"

    class Clone:
        root = work
        rec = record

        def run(self, *args, **env):
            return lab.run(["bash", str(work / ".codex_state/tools/snapshot_master.sh"), *args],
                           env={"P8_PUPPETFILE_CMD": "true", "P8_SNAPSHOT_RECORD": str(record),
                                "ACPI_TIMEOUT_SECONDS": "15", "BOOT_TIMEOUT_SECONDS": "15", **env}, cwd=work)
    return Clone()


def vbox_verbs(lab, vm):
    return [c[1:3] if c[1] in ("controlvm", "snapshot") else c[1:2] for c in lab.calls("VBoxManage") if vm in c]


def assert_nothing_done_to_the_master(lab):
    for call in lab.calls("VBoxManage"):
        if MASTER in call:
            assert call[1] in ("showvminfo",) or call[1:3] == ["snapshot", MASTER] and call[3] == "list", call


def test_happy_path_takes_offline_restarts_verifies_and_records(clone, lab):
    proc = clone.run("P8MASTER_BASELINE_GREEN_v4")
    assert proc.returncode == 0, proc.stderr
    calls = lab.calls("VBoxManage")
    acpi = calls.index(["VBoxManage", "controlvm", MASTER, "acpipowerbutton"])
    take = next(i for i, c in enumerate(calls) if c[1:4] == ["snapshot", MASTER, "take"])
    start = calls.index(["VBoxManage", "startvm", MASTER, "--type", "headless"])
    assert acpi < take < start
    assert not any(c[1] == "controlvm" and c[3] == "poweroff" for c in calls)  # never a hard poweroff
    assert not any(c[1] == "snapshot" and c[3] in ("restore", "delete", "restorecurrent", "edit") for c in calls)
    assert not any(NODE in c for c in calls)  # never touches the node
    desc = lab.state()["vms"][MASTER]["last_description"]
    assert "repo " in desc and "baseline release-0.9.10 (cf477c6)" in desc and "Puppetfile sha256" in desc \
        and "module list sha256" in desc and "(2 modules)" in desc
    (rec,) = [json.loads(l) for l in clone.rec.read_text().splitlines()]
    assert rec["name"] == "P8MASTER_BASELINE_GREEN_v4" and rec["uuid"] == "uuid-2"
    assert "8140 running" in proc.stdout
    # the UUID comes from the snapshot list: `snapshot showvminfo --machinereadable` exits 1 on VirtualBox 7.2 and,
    # under pipefail, ended the script silently with no record (v5)
    assert not any(c[1] == "snapshot" and c[3] == "showvminfo" for c in calls)


@pytest.mark.parametrize("name", ["v4", "P8MASTER_", "P8MASTER_a-b", "P8NODE_BASELINE_GREEN_v3", "P8MASTER_X; rm"])
def test_bad_name_is_refused(clone, lab, name):
    proc = clone.run(name)
    assert proc.returncode == 1 and "must match" in proc.stderr
    assert_nothing_done_to_the_master(lab)


def test_existing_name_is_refused(clone, lab):
    proc = clone.run("P8MASTER_BASELINE_GREEN_v3")
    assert proc.returncode == 1 and "already exists" in proc.stderr
    assert_nothing_done_to_the_master(lab)


@pytest.mark.parametrize("busy", ["4242 bash .codex_state/tools/test_class.sh --revert-first backup",
                                  "4243 timeout --kill-after=30 1800 codex exec -c sandbox",
                                  "4244 python3 .codex_state/tools/review_class.py check backup --fresh"])
def test_refuses_during_a_harness_codex_or_reviewer_run(clone, lab, busy):
    lab.world["busy"] = busy
    proc = clone.run("P8MASTER_BASELINE_GREEN_v4")
    assert proc.returncode == 1 and "engine run is in progress" in proc.stderr
    assert_nothing_done_to_the_master(lab)


def test_master_not_running_is_refused(clone, lab):
    lab.world["vms"][MASTER]["state"] = "poweroff"
    proc = clone.run("P8MASTER_BASELINE_GREEN_v4")
    assert proc.returncode == 1 and "expected running" in proc.stderr
    assert_nothing_done_to_the_master(lab)


def test_puppetfile_drift_is_refused_before_shutdown(clone, lab):
    proc = clone.run("P8MASTER_BASELINE_GREEN_v4", P8_PUPPETFILE_CMD="false")
    assert proc.returncode == 1 and "Puppetfile differs" in proc.stderr
    assert_nothing_done_to_the_master(lab)


def test_dirty_worktree_is_refused(clone, lab):
    (clone.root / "manifests" / "backup.pp").write_text("# dirty\n")
    proc = clone.run("P8MASTER_BASELINE_GREEN_v4")
    assert proc.returncode == 1 and "worktree not clean" in proc.stderr
    assert_nothing_done_to_the_master(lab)


def test_acpi_timeout_never_forces_and_takes_no_snapshot(clone, lab):
    lab.world["acpi_works"] = False
    proc = clone.run("P8MASTER_BASELINE_GREEN_v4")
    assert proc.returncode == 1 and "NOT forcing it" in proc.stderr
    calls = lab.calls("VBoxManage")
    assert ["VBoxManage", "controlvm", MASTER, "acpipowerbutton"] in calls
    assert not any(c[1] == "controlvm" and c[3] == "poweroff" for c in calls)
    assert not any(c[1:4] == ["snapshot", MASTER, "take"] for c in calls)
    assert lab.state()["vms"][MASTER]["state"] == "running"  # left as it was
    assert not clone.rec.exists()


def test_dry_run_describes_and_touches_nothing(clone, lab):
    proc = clone.run("P8MASTER_BASELINE_GREEN_v4", "--dry-run")
    assert proc.returncode == 0 and "DESCRIPTION: infra_populi lab master" in proc.stdout
    assert_nothing_done_to_the_master(lab)


def test_settings_allow_read_only_vboxmanage_and_keep_destructive_verbs_denied():
    settings = json.loads((REPO / ".claude" / "settings.json").read_text())["permissions"]
    allow, deny = settings["allow"], settings["deny"]
    assert "Bash(VBoxManage *)" not in allow  # no blanket VBoxManage
    for entry in ("Bash(.codex_state/tools/snapshot_master.sh *)", "Bash(VBoxManage list *)",
                  "Bash(VBoxManage showvminfo *)", f"Bash(VBoxManage snapshot {NODE} list*)",
                  f"Bash(VBoxManage snapshot {MASTER} list*)"):
        assert entry in allow, entry
    for vm in (MASTER, NODE):
        for verb in ("restore", "restorecurrent", "delete", "edit"):
            assert f"Bash(VBoxManage snapshot {vm} {verb}*)" in deny, (vm, verb)
    for entry in ("Bash(VBoxManage unregistervm *)", "Bash(VBoxManage modifyvm *)",
                  f"Bash(VBoxManage controlvm {MASTER} poweroff*)", f"Bash(VBoxManage snapshot {MASTER} take*)"):
        assert entry in deny, entry


def test_note_is_appended_to_the_description(clone, lab):
    """HQ 2026-11-16 item 6: the snapshot description names what it captures (e.g. the master's hosts fixes)."""
    proc = clone.run("P8MASTER_BASELINE_GREEN_v4", "--note", "enp0s8 192.168.56.10; hosts own name -> .10")
    assert proc.returncode == 0, proc.stderr
    assert lab.state()["vms"][MASTER]["last_description"].endswith("; note: enp0s8 192.168.56.10; hosts own name -> .10")


@pytest.mark.parametrize("args, message", [(["--note"], "--note needs a text"), (["--note", "a\nb"], "one line"),
                                           (["--bogus"], "unknown argument")])
def test_bad_note_or_argument_is_refused_before_anything(clone, lab, args, message):
    proc = clone.run("P8MASTER_BASELINE_GREEN_v4", *args)
    assert proc.returncode == 1 and message in proc.stderr
    assert_nothing_done_to_the_master(lab)


@pytest.mark.parametrize("answer, ok", [("active\nrunning", True),          # the real endpoint: no trailing newline
                                        ("active\r\nrunning\r\n", True),    # a TTY-allocating alias
                                        ("active\nrunning\n", True),
                                        ("activating\nrunning", False), ("active\nstarting", False)])
def test_health_check_reads_the_real_endpoint_output(clone, lab, answer, ok):
    """First real run (2026-11-16, P8MASTER_BASELINE_GREEN_v4): curl's 'running' has no newline, so the old exact match
    on 'active running ' refused a healthy master after taking the snapshot."""
    lab.world["ssh"].insert(0, {"match": r"systemctl is-active puppetserver; curl", "stdout": answer})
    proc = clone.run("P8MASTER_BASELINE_GREEN_v4")
    assert (proc.returncode == 0) == ok, proc.stderr
    if not ok:
        assert "not healthy" in proc.stderr



# HQ batch-5 ruling 4: the full path against a disposable p8lab VM (a puppetserver stand-in), never the master.
LABVM = "p8lab-snaptest"


def lab_target(lab):
    lab.world["vms"][LABVM] = {"state": "running", "snapshot": "", "snapshots": []}
    lab.world["ssh"][:0] = [{"match": rf"{LABVM} true$", "stdout": ""}]


def test_lab_test_runs_the_full_path_on_the_p8lab_vm_only(clone, lab, tmp_path):
    lab_target(lab)
    rec = tmp_path / "labtests.jsonl"
    proc = clone.run("P8LABTEST_exercise_1", "--lab-test", LABVM, LABVM, P8_SNAPSHOT_RECORD=str(rec))
    assert proc.returncode == 0, proc.stderr
    calls = lab.calls("VBoxManage")
    assert ["VBoxManage", "controlvm", LABVM, "acpipowerbutton"] in calls
    assert any(c[1:4] == ["snapshot", LABVM, "take"] for c in calls)
    assert ["VBoxManage", "startvm", LABVM, "--type", "headless"] in calls
    assert_nothing_done_to_the_master(lab)
    (r,) = [json.loads(l) for l in rec.read_text().splitlines()]
    assert r["name"] == "P8LABTEST_exercise_1" and r["uuid"]
    assert not clone.rec.exists()  # never the master's record


@pytest.mark.parametrize("args, text", [
    (["P8LABTEST_x", "--lab-test", MASTER, "p8lab-a"], "must be a p8lab-* VM"),
    (["P8LABTEST_x", "--lab-test", NODE, "p8lab-a"], "must be a p8lab-* VM"),
    (["P8LABTEST_x", "--lab-test", "p8lab-a", "puppet8master"], "must be a p8lab-* alias"),
    (["P8MASTER_x", "--lab-test", "p8lab-a", "p8lab-a"], "must match P8LABTEST_"),
    (["P8LABTEST_x"], "must match P8MASTER_"),
    (["P8LABTEST_x", "--lab-test", "p8lab-a"], "needs <p8lab-vm> <ssh-alias>"),
])
def test_lab_test_refusals_touch_nothing(clone, lab, args, text):
    proc = clone.run(*args)
    assert proc.returncode != 0 and text in proc.stderr
    assert [c for c in lab.calls("VBoxManage") if c[1] not in ("showvminfo", "list")
            and not (c[1] == "snapshot" and c[3] == "list")] == []
