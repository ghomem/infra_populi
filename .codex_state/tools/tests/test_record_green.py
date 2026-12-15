"""record_green.sh (step 3.2) in a throwaway clone with a bare origin: it refuses unless the code is what
went GREEN, the header is there and the worktree holds only the class; then tracker + commits + push."""

import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

from conftest import BOOT_ID, TOOLS

pytestmark = pytest.mark.slow  # excluded from the per-commit fast subset (HQ 2026-11-11 ruling 3)

REPO = TOOLS.parents[1]
CLS = "sysmon_fs_health"  # a baseline define without a node_fixture; the clone fixture resets it to pending
HEADER = ("# Puppet 8 migration: release-0.9.10 manifest validated unchanged.\n"
          "# Module dependencies: none.\n")
INVENTORY = "MODULE firewall env puppetlabs-firewall 8.3.0\n"
SHA = "ab" * 32


def mark_revert(lab, boot_id=BOOT_ID, last_run="absent"):
    """The latest revert as revert_node.sh records it (records.py revert-mark), at the lab's record path."""
    (lab.root / "node_revert.json").write_text(json.dumps(
        {"snapshot": "P8NODE_BASELINE_GREEN_v3", "boot_id": boot_id, "last_run": last_run, "at": "2026-11-10T00:00:00Z"}))


def stamp(lab, root, cls, env, fresh=True):
    """A GREEN stamp as the harness writes it; fresh = the run started on the latest revert's boot."""
    opts = ["--fresh-boot", BOOT_ID] if fresh else ["--stale-reason", "an agent run happened since the latest revert"]
    return lab.run(["python3", str(root / ".codex_state/tools/records.py"), "stamp", "--run1-events", "3", *opts,
                    "--", cls], env=env, cwd=root)


def git(cwd, *args):
    return subprocess.run(["git", "-C", str(cwd), *args], capture_output=True, text=True, check=True).stdout


@pytest.fixture
def clone(tmp_path, lab):
    origin = tmp_path / "origin.git"
    work = tmp_path / "work"
    subprocess.run(["git", "clone", "-q", "--bare", str(REPO), str(origin)], check=True)
    subprocess.run(["git", "clone", "-q", str(origin), str(work)], check=True)
    git(work, "config", "user.email", "test@example.invalid")
    git(work, "config", "user.name", "test")
    # overlay the tools under test and every other file changed in the real repo's worktree (they may be uncommitted:
    # the module's rename, for one, is tested by the hook before its commit exists), committed in the clone
    changed = subprocess.run(["git", "-C", str(REPO), "diff", "--name-only", "HEAD"], capture_output=True, text=True,
                             check=True).stdout.split()
    for src in {*TOOLS.glob("*.py"), *TOOLS.glob("*.sh"), REPO / ".codex_state/gen_migration_order.py",
                *(REPO / f for f in changed if (REPO / f).is_file())}:
        dst = work / src.relative_to(REPO)
        dst.parent.mkdir(parents=True, exist_ok=True)  # a changed file may sit in a directory new since HEAD
        dst.write_bytes(src.read_bytes())
        dst.chmod(src.stat().st_mode)
    # the sample class as a pending class: its baseline manifest and a plain tracker line, whatever the real repo's
    # state (the test must not depend on which classes have been migrated since)
    sys.path.insert(0, str(TOOLS))
    import baseline  # noqa: PLC0415
    base = baseline.for_class(CLS)
    (work / f"manifests/{CLS}.pp").write_bytes(baseline.git_show_current(base.upstream, base.commit, f"manifests/{CLS}.pp"))
    tracker = work / ".codex_state/migrated_classes.txt"
    tracker.write_text("".join(CLS + "\n" if line.split()[:1] == [CLS] else line + "\n"
                               for line in tracker.read_text().splitlines()))
    git(work, "add", "-A")
    if git(work, "status", "--porcelain"):
        git(work, "commit", "-q", "-m", "test: overlay tools under test; sample class reset to pending")
        git(work, "push", "-q")
    (work / ".codex_state" / "necessary_modules.txt").write_text("puppetlabs-stdlib\n")
    lab.world["ssh"].insert(0, {"match": "bash -s", "stdout": INVENTORY})
    env = {"P8_GREEN_DIR": str(tmp_path / "green"), "P8_COMPOSITE_CMD": "true", "P8_PUPPETFILE_CMD": "true"}
    mark_revert(lab)

    class Clone:
        root, bare = work, origin

        def run(self, *args, **extra):
            return lab.run(["bash", str(work / ".codex_state/tools/record_green.sh"), CLS, *args],
                           env={**env, **extra}, cwd=work)

        def stamp(self, fresh=True):
            return stamp(lab, work, CLS, env, fresh)

        def add_header(self):
            path = work / f"manifests/{CLS}.pp"
            path.write_text(HEADER + path.read_text())

    return Clone()


def tracker_line(root, cls=CLS):
    return next(l for l in (root / ".codex_state/migrated_classes.txt").read_text().splitlines()
                if l.split()[0] == cls or l.split()[:2] == ["Done", cls])


def test_happy_path_records_commits_regenerates_and_pushes(clone):
    assert clone.stamp().returncode == 0
    clone.add_header()
    proc = clone.run()
    assert proc.returncode == 0, proc.stderr + proc.stdout
    assert tracker_line(clone.root) == f"{CLS} Done [from: release-0.9.10]"
    subjects = git(clone.root, "log", "--format=%s", "-2").splitlines()
    assert subjects == [f"P8: regenerate migration order after {CLS}", f"P8: migrate infra_populi::{CLS}"]
    files = git(clone.root, "show", "--name-only", "--format=", "HEAD~1").split()
    assert sorted(files) == [".codex_state/migrated_classes.txt", f"manifests/{CLS}.pp"]
    assert git(clone.bare, "rev-parse", "main") == git(clone.root, "rev-parse", "HEAD")
    assert git(clone.root, "status", "--porcelain") == ""


def test_defect_marker(clone):
    clone.stamp()
    clone.add_header()
    proc = clone.run("--defect", "exec guarded by its post-condition", "--no-push")
    assert proc.returncode == 0, proc.stderr
    assert tracker_line(clone.root) == \
        f"{CLS} Done [from: release-0.9.10; upstream defect fixed: exec guarded by its post-condition]"


def test_no_stamp_is_refused(clone):
    clone.add_header()
    head = git(clone.root, "rev-parse", "HEAD")
    proc = clone.run("--no-push")
    assert proc.returncode == 1 and "NO GREEN STAMP" in proc.stderr
    assert git(clone.root, "rev-parse", "HEAD") == head


def test_code_changed_after_green_is_refused_but_header_is_not_a_code_change(clone):
    clone.stamp()
    clone.add_header()  # comment lines only: stamp still valid
    path = clone.root / f"manifests/{CLS}.pp"
    path.write_text(path.read_text().replace("{", "{\n  $p8_extra = 1", 1))
    proc = clone.run("--no-push")
    assert proc.returncode == 1 and "STALE GREEN STAMP" in proc.stderr
    assert tracker_line(clone.root) == CLS


def test_missing_header_is_refused(clone):
    clone.stamp()
    proc = clone.run("--no-push")
    assert proc.returncode == 1 and "NO HEADER" in proc.stderr


def test_unrelated_dirty_file_is_refused(clone):
    clone.stamp()
    clone.add_header()
    (clone.root / "manifests/backup.pp").write_text("# x\n" + (clone.root / "manifests/backup.pp").read_text())
    proc = clone.run("--no-push")
    assert proc.returncode == 1 and "manifests/backup.pp" in proc.stderr


def test_composite_diff_refuses_with_exit_4_and_commits_nothing(clone):
    clone.stamp()
    clone.add_header()
    head = git(clone.root, "rev-parse", "HEAD")
    proc = clone.run("--no-push", P8_COMPOSITE_CMD="false")
    assert proc.returncode == 4
    assert git(clone.root, "rev-parse", "HEAD") == head
    assert tracker_line(clone.root) == CLS


def test_header_modules_feed_necessary_modules(clone):
    clone.stamp()
    path = clone.root / f"manifests/{CLS}.pp"
    path.write_text("# Puppet 8 migration: release-0.9.10 manifest validated unchanged.\n"
                    "# Module dependency: puppetlabs-firewall 8.3.0.\n" + path.read_text())
    proc = clone.run("--no-push")
    assert proc.returncode == 0, proc.stderr
    assert (clone.root / ".codex_state/necessary_modules.txt").read_text().splitlines() == \
        ["puppetlabs-stdlib", "puppetlabs-firewall"]


def test_harness_green_writes_the_stamp(lab, tmp_path):
    lab.world["ssh"].insert(0, {"match": r"agent -t", "outputs": [
        {"rc": 2, "stdout": "Notice: /Stage[main]/X/File[/a]/ensure: created\n"}, {"rc": 0, "stdout": ""}]})
    lab.world["ssh"].insert(0, {"match": r"python3 - puppet8node .* infra_populi::dns_client",
                                "stdout": "COVERAGE infra_populi::dns_client: 1 concrete resources (+0 defined-type instances)\n"})
    green = tmp_path / "green"
    proc = lab.run([str(TOOLS / "test_class.sh"), "--revert-first", "dns_client"], env={"P8_GREEN_DIR": str(green)})
    assert proc.returncode == 0, proc.stderr
    stamp = json.loads((green / "dns_client.json").read_text())
    assert stamp["revert_first"] is True and stamp["run1_events"] == 1
    assert stamp["coverage"][0].startswith("COVERAGE infra_populi::dns_client: 1 concrete")
    check = lab.run(["python3", str(TOOLS / "records.py"), "verify-stamp", "dns_client"], env={"P8_GREEN_DIR": str(green)})
    assert check.returncode == 0, check.stderr


def test_tracker_text_rewrites_historical_order_to_canonical(tmp_path):
    import importlib.util
    import sys
    spec = importlib.util.spec_from_file_location("records_under_test", TOOLS / "records.py")
    records = importlib.util.module_from_spec(spec)
    sys.modules["records_under_test"] = records
    spec.loader.exec_module(records)
    text = "a\nDone firewall\nb Done [from: x]\n"
    assert records.tracker_text(text, "firewall", "release-0.9.10", "") == \
        "a\nfirewall Done [from: release-0.9.10]\nb Done [from: x]\n"
    with pytest.raises(SystemExit):
        records.tracker_text(text, "missing", "release-0.9.10", "")
    assert records.code_lines("m.pp", b"# h\n\nclass x {\n  # c\n  a => 1,\n}\n") == b"class x {\n  a => 1,\n}"


def test_fix_mode_commits_comment_and_tracker_only_as_a_record_commit(clone, lab):
    done = "backup"
    env = {"P8_GREEN_DIR": str(clone.root.parent / "green")}
    stamp(lab, clone.root, done, env)
    path = clone.root / f"manifests/{done}.pp"
    path.write_text(path.read_text().replace("# Puppet 8 migration:", "# Puppet 8 migration (records fix):", 1))
    proc = lab.run(["bash", str(clone.root / ".codex_state/tools/record_green.sh"), done, "--fix", "header wording",
                    "--no-push"], env={**env, "P8_COMPOSITE_CMD": "true", "P8_PUPPETFILE_CMD": "true"}, cwd=clone.root)
    assert proc.returncode == 0, proc.stderr
    assert git(clone.root, "log", "--format=%s", "-2").splitlines()[1] == f"P8: record {done}: header wording"


def test_a_migrate_commit_without_a_class_change_is_refused_and_points_to_fix(clone, lab):
    """HQ 2026-11-23 ruling 1: re-recording a class whose files did not change (a marker-only change) is a records
    commit (--fix), never a `P8: migrate` commit that changes no class file."""
    done = "backup"
    env = {"P8_GREEN_DIR": str(clone.root.parent / "green")}
    stamp(lab, clone.root, done, env)
    head = git(clone.root, "rev-parse", "HEAD")
    proc = lab.run(["bash", str(clone.root / ".codex_state/tools/record_green.sh"), done, "--no-push"],
                   env={**env, "P8_COMPOSITE_CMD": "true", "P8_PUPPETFILE_CMD": "true"}, cwd=clone.root)
    assert proc.returncode != 0
    assert f"no file of {done} changed" in proc.stderr and "--fix" in proc.stderr
    assert git(clone.root, "rev-parse", "HEAD") == head and git(clone.root, "status", "--porcelain") == ""


def test_fix_mode_refuses_a_code_change(clone, lab):
    done = "backup"
    env = {"P8_GREEN_DIR": str(clone.root.parent / "green")}
    path = clone.root / f"manifests/{done}.pp"
    path.write_text(path.read_text().replace("{", "{\n  $p8_extra = 1", 1))
    stamp(lab, clone.root, done, env)
    proc = lab.run(["bash", str(clone.root / ".codex_state/tools/record_green.sh"), done, "--fix", "x", "--no-push"],
                   env={**env, "P8_COMPOSITE_CMD": "true", "P8_PUPPETFILE_CMD": "true"}, cwd=clone.root)
    assert proc.returncode == 1 and "may not change code" in proc.stderr



def test_fix_mode_refuses_to_drop_a_ruled_defect_marker(clone, lab):
    # 2026-11-17: a --fix without --defect dropped linux_policies_user's `upstream defect fixed: ...` marker
    done = "user_base"
    marker = next(l for l in (clone.root / ".codex_state/migrated_classes.txt").read_text().splitlines()
                  if l.split()[:1] == [done])
    defect = marker.split("upstream defect fixed: ", 1)[1].rstrip("]")
    env = {"P8_GREEN_DIR": str(clone.root.parent / "green")}
    stamp(lab, clone.root, done, env)
    path = clone.root / f"manifests/{done}.pp"
    path.write_text(path.read_text().replace("# Puppet 8 migration", "# Puppet 8 migration (records fix)", 1))
    cmd = ["bash", str(clone.root / ".codex_state/tools/record_green.sh"), done, "--fix", "header wording", "--no-push"]
    lab_env = {**env, "P8_COMPOSITE_CMD": "true", "P8_PUPPETFILE_CMD": "true"}
    proc = lab.run(cmd, env=lab_env, cwd=clone.root)
    assert proc.returncode == 1 and f'repeat --defect "{defect}"' in proc.stderr
    proc = lab.run([*cmd, "--defect", defect], env=lab_env, cwd=clone.root)
    assert proc.returncode == 0, proc.stderr
    assert marker in (clone.root / ".codex_state/migrated_classes.txt").read_text().splitlines()

def test_fix_mode_refuses_a_class_that_is_not_recorded(clone):
    clone.stamp()
    clone.add_header()
    proc = clone.run("--fix", "x", "--no-push")
    assert proc.returncode == 1 and "not Done" in proc.stderr


def test_orientation_reads_the_params_file_the_harness_reads(tmp_path):
    import importlib.util
    import sys
    spec = importlib.util.spec_from_file_location("orientation_under_test", TOOLS / "orientation.py")
    orientation = importlib.util.module_from_spec(spec)
    sys.modules["orientation_under_test"] = orientation
    spec.loader.exec_module(orientation)
    (tmp_path / "infra_populi::dns_client.json").write_text('{"nameservers": ["192.0.2.53"]}')
    line = orientation.params_line("dns_client", tmp_path)
    assert line.endswith("infra_populi::dns_client.json keys: nameservers")
    assert "192.0.2.53" not in line  # keys only, never values
    assert orientation.params_line("backup", tmp_path).startswith("none")


def test_header_naming_a_module_without_a_version_is_refused(clone):
    # real case 2026-10-27: "puppetlabs-firewall 8 attribute renames" failed the reviewer's header_modules
    clone.stamp()
    path = clone.root / f"manifests/{CLS}.pp"
    path.write_text("# Puppet 8 migration: release-0.9.10 manifest; puppetlabs-firewall 8 attribute renames only.\n"
                    "# Module dependency: puppetlabs-firewall 8.3.0.\n" + path.read_text())
    proc = clone.run("--no-push")
    assert proc.returncode == 1 and "puppetlabs-firewall without a version" in proc.stderr


def test_record_event_and_metrics_close_commit(clone, lab):
    import json
    clone.stamp()
    clone.add_header()
    assert clone.run("--no-push").returncode == 0
    events = [json.loads(l) for l in (lab.root / "metrics" / "events.jsonl").read_text().splitlines()]
    assert events[-1]["kind"] == "record" and len(events[-1]["data"]["commits"]) == 2
    runs = clone.root / ".codex_state/runs/metrics.jsonl"
    proc = lab.run(["python3", str(clone.root / ".codex_state/tools/metrics.py"), "close", CLS, "--outcome", "GREEN",
                    "--path", "unchanged-validated"], env={"P8_RUNS_FILE": str(runs)}, cwd=clone.root)
    assert proc.returncode == 0, proc.stderr
    assert git(clone.root, "log", "--format=%s", "-1").strip() == f"P8: record metrics after {CLS}"
    assert git(clone.root, "show", "--name-only", "--format=", "HEAD").split() == [".codex_state/runs/metrics.jsonl"]
    record = json.loads(runs.read_text().splitlines()[-1])
    assert record["commits"] and record["path"] == "unchanged-validated"
    assert git(clone.bare, "rev-parse", "main") == git(clone.root, "rev-parse", "HEAD")


def test_puppetfile_export_out_of_date_is_refused(clone):
    clone.stamp()
    clone.add_header()
    head = git(clone.root, "rev-parse", "HEAD")
    proc = clone.run("--no-push", P8_PUPPETFILE_CMD="false")
    assert proc.returncode == 1 and "differs from .codex_state/lab/Puppetfile" in proc.stderr
    assert git(clone.root, "rev-parse", "HEAD") == head


def test_updated_puppetfile_export_rides_with_the_class_commit(clone):
    clone.stamp()
    clone.add_header()
    export = clone.root / ".codex_state/lab/Puppetfile"
    export.write_text(export.read_text() + "mod 'puppet-example', '1.2.3'\n")
    assert clone.run("--no-push").returncode == 0
    files = git(clone.root, "show", "--name-only", "--format=", "HEAD~1").split()
    assert ".codex_state/lab/Puppetfile" in files


def test_mock_apply_marker_is_required_exactly_with_a_node_fixture(clone):
    clone.stamp()
    clone.add_header()
    proc = clone.run("--mock-apply", "not a fixture class", "--no-push")  # the sample class has no node_fixture
    assert proc.returncode == 1 and "--mock-apply is required exactly when" in proc.stderr
    import importlib.util, sys
    spec = importlib.util.spec_from_file_location("records_mock", TOOLS / "records.py")
    records = importlib.util.module_from_spec(spec); sys.modules["records_mock"] = records; spec.loader.exec_module(records)
    assert records.tracker_text("user_sysmon\n", "user_sysmon", "release-0.9.10", "", "synthetic Naemon/Thruk") == \
        "user_sysmon Done [from: release-0.9.10; mock-apply: synthetic Naemon/Thruk]\n"


def test_harness_renders_the_node_fixture_before_the_class(lab):
    proc = lab.run([str(TOOLS / "test_class.sh"), "--render-only", "infra_populi::user_sysmon"])
    assert proc.returncode == 0, proc.stderr
    out = proc.stdout
    assert out.index("# MOCK-APPLY node fixture: sysmon_server") < out.index("infra_populi::user_sysmon {")
    assert "user { 'naemon':" in out


# HQ batch-3 acceptance, item 1: a GREEN counts only if its harness run started after the node's latest revert.
def test_green_from_a_run_not_started_on_a_fresh_revert_is_refused(clone):
    clone.stamp(fresh=False)
    clone.add_header()
    proc = clone.run("--no-push")
    assert proc.returncode == 1 and "did not start after the node's latest revert" in proc.stderr
    assert "an agent run happened since the latest revert" in proc.stderr
    assert not git(clone.root, "log", "--format=%s", "-1").startswith("P8: migrate")


def test_a_revert_after_the_green_run_voids_it(clone, lab):
    clone.stamp()
    clone.add_header()
    mark_revert(lab, boot_id="99999999-0000-0000-0000-000000000000")  # e.g. the reviewer reverted since
    proc = clone.run("--no-push")
    assert proc.returncode == 1 and "reverted again after the GREEN run" in proc.stderr


def test_a_stamp_without_revert_state_is_refused(clone, lab, tmp_path):
    clone.stamp()
    clone.add_header()
    path = tmp_path / "green" / f"{CLS}.json"
    legacy = json.loads(path.read_text())
    del legacy["revert"]  # a stamp written before this rule
    path.write_text(json.dumps(legacy))
    proc = clone.run("--no-push")
    assert proc.returncode == 1 and "no revert state in the stamp" in proc.stderr


def harness_rules(lab):
    lab.world["ssh"].insert(0, {"match": r"agent -t", "outputs": [
        {"rc": 2, "stdout": "Notice: /Stage[main]/X/File[/a]/ensure: created\n"}, {"rc": 0, "stdout": ""}]})
    lab.world["ssh"].insert(0, {"match": r"python3 - puppet8node .* infra_populi::dns_client",
                                "stdout": "COVERAGE infra_populi::dns_client: 1 concrete resources (+0 defined-type instances)\n"})


def test_harness_revert_first_stamps_the_revert_boot_as_fresh(lab, tmp_path):
    harness_rules(lab)
    green = tmp_path / "green"
    proc = lab.run([str(TOOLS / "test_class.sh"), "--revert-first", "dns_client"], env={"P8_GREEN_DIR": str(green)})
    assert proc.returncode == 0, proc.stderr
    assert "NODE_FRESH: yes" in proc.stdout
    assert json.loads((lab.root / "node_revert.json").read_text())["boot_id"] == BOOT_ID  # revert_node marked it
    assert json.loads((green / "dns_client.json").read_text())["revert"] == {"fresh": True, "boot_id": BOOT_ID}
    check = lab.run(["python3", str(TOOLS / "records.py"), "verify-fresh", "dns_client"], env={"P8_GREEN_DIR": str(green)})
    assert check.returncode == 0, check.stderr


@pytest.mark.parametrize("token, reason", [
    (BOOT_ID + "\n" + SHA + "\n", "an agent run happened since the latest revert"),
    ("11111111-2222-3333-4444-555555555555\nabsent\n", "the node rebooted or was reverted elsewhere"),
])
def test_harness_without_revert_after_an_agent_run_or_reboot_stamps_stale(lab, tmp_path, token, reason):
    harness_rules(lab)
    mark_revert(lab)  # the latest revert: boot BOOT_ID, no last_run_summary
    lab.world["ssh"].insert(0, {"match": r"random/boot_id", "stdout": token})
    green = tmp_path / "green"
    proc = lab.run([str(TOOLS / "test_class.sh"), "dns_client"], env={"P8_GREEN_DIR": str(green)})
    assert proc.returncode == 0, proc.stderr  # still GREEN (it is evidence), but not recordable
    assert "NODE_FRESH: no" in proc.stderr and reason in proc.stderr
    stamp_rec = json.loads((green / "dns_client.json").read_text())["revert"]
    assert stamp_rec["fresh"] is False and reason in stamp_rec["reason"]
    check = lab.run(["python3", str(TOOLS / "records.py"), "verify-fresh", "dns_client"], env={"P8_GREEN_DIR": str(green)})
    assert check.returncode == 1 and "STALE NODE" in check.stderr


def test_harness_with_no_revert_recorded_stamps_stale(lab, tmp_path):
    harness_rules(lab)
    green = tmp_path / "green"
    proc = lab.run([str(TOOLS / "test_class.sh"), "dns_client"], env={"P8_GREEN_DIR": str(green)})
    assert proc.returncode == 0, proc.stderr
    assert json.loads((green / "dns_client.json").read_text())["revert"] == \
        {"fresh": False, "reason": "no revert recorded on this laptop"}


def test_composites_that_could_not_run_refuse_as_environment(clone):
    # 2026-11-18: the default node was powered off; that is no regression, so the refusal names the environment
    clone.stamp()
    clone.add_header()
    head = git(clone.root, "rev-parse", "HEAD")
    stub = Path(clone.root).parent / "composites-env.sh"
    stub.write_text("#!/bin/sh\nexit 3\n")
    stub.chmod(0o755)
    proc = clone.run("--no-push", P8_COMPOSITE_CMD=str(stub))
    assert proc.returncode == 1 and "default node does not answer" in proc.stderr
    assert git(clone.root, "rev-parse", "HEAD") == head
