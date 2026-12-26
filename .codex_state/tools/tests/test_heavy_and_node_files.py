"""HQ 2026-12-03 ruling 2, two standing rules:
- node builds, release upgrades and other heavy downloads never run alongside a behaviour run: lab work holds the lab
  lock for its whole length (lab_exec.sh refuses a command that detaches on the lab host; lab_vm.sh create|clone and
  lab_heavy.sh take the lock);
- node files on the master are written through a tool that validates before it installs (master_node_file.sh; the
  harness's CODEX-block rewrite validates too; the hook refuses a hand write into the nodes directory)."""

import datetime as dt
import json
import subprocess
import sys
import threading

import pytest

from conftest import TOOLS

pytestmark = pytest.mark.slow  # stub-lab runs

EXEC = str(TOOLS / "lab_exec.sh")
HEAVY = str(TOOLS / "lab_heavy.sh")
NODE_FILE = str(TOOLS / "master_node_file.sh")
GUARD = str(TOOLS / "hooks" / "lab_ssh_guard.py")


@pytest.fixture
def holder(lab):
    """A live process holding the lab lock, as a behaviour run does."""
    procs = []

    def start():
        proc = subprocess.Popen(["bash", "-c", "while :; do command -p sleep 0.1; done"])
        procs.append(proc)
        threading.Thread(target=proc.wait, daemon=True).start()
        now = dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        (lab.root / "lab.lock").write_text(f"{proc.pid} {now} phase3.py run p8test reviewer\n")
        return proc
    yield start
    for proc in procs:
        proc.kill()


def ssh_calls(lab):
    return [c for c in lab.calls("ssh") if "date -u +%s.%N" not in c[-1]]


def sent(lab):
    path = lab.root / "calls.jsonl.stdin"
    return [json.loads(line) for line in path.read_text().splitlines()] if path.exists() else []


# ------------------------------------------------------------------ heavy work holds the lock

@pytest.mark.parametrize("command", [
    "sudo systemd-run --unit=p8-release-upgrade do-release-upgrade -f DistUpgradeViewNonInteractive",
    "nohup apt-get -y full-upgrade >/tmp/up.log 2>&1",
    "sudo setsid bash /root/upgrade.sh",
    "apt-get -y full-upgrade >/tmp/up.log 2>&1 &",
    "tmux new -d 'do-release-upgrade'",
    "echo now | at now",
    "U=user1  # a comment\nnohup sleep 60 >/dev/null 2>&1",  # a comment ends at its line: the next line still counts
    "nohup apt-get -y full-upgrade # (at most 20)",
])
def test_a_command_that_detaches_on_the_lab_host_is_refused(lab, command):
    proc = lab.run([EXEC, "p8lab-kubuntu2604", command])
    assert proc.returncode == 1 and "would outlive this command" in proc.stderr, proc.stderr
    assert not ssh_calls(lab), "nothing reached the lab"
    assert not (lab.root / "lab.lock").exists(), "the lock is released"


def test_a_script_on_stdin_that_detaches_is_refused(lab):
    script = "set -e\napt-get update\nsystemd-run --collect bash -c 'do-release-upgrade'\n"
    proc = subprocess.run([EXEC, "p8lab-kubuntu2604", "sudo bash -s"], input=script, text=True, capture_output=True,
                          env=lab_env(lab), timeout=60)
    assert proc.returncode == 1 and "systemd-run" in proc.stderr
    assert not ssh_calls(lab)


@pytest.mark.parametrize("command", [
    "apt-get -y full-upgrade >/tmp/up.log 2>&1 && echo done",
    "uptime; systemctl is-active rsyslog || true",
    "curl -s 'http://127.0.0.1/?a=1&b=2' &>/dev/null; echo $?",
    "journalctl -u batch-job --since today | tail -3",
    "U=user1   # a new user's name (at most 20 letters and digits)",  # a comment's words run nothing
])
def test_foreground_commands_run(lab, command):
    proc = lab.run([EXEC, "p8lab-kubuntu2604", command])
    assert proc.returncode == 0, proc.stderr
    assert ssh_calls(lab)[-1][-1] == command


def test_stdin_still_passes_through_unchanged(lab):
    lab.world["read_stdin"] = True
    script = "echo p8test-heredoc\nls -l /tmp 2>&1 | head -2\n"
    proc = subprocess.run([EXEC, "p8lab-kubuntu2604", "sudo bash -s"], input=script, text=True, capture_output=True,
                          env=lab_env(lab), timeout=60)
    assert proc.returncode == 0, proc.stderr
    assert sent(lab)[-1][2] == script


def lab_env(lab):
    import os
    lab.save()
    return dict(os.environ, PATH=f"{lab.bin}:{os.environ['PATH']}", FAKE_WORLD=str(lab.world_path),
                FAKE_CALLS=str(lab.calls_path), P8_LAB_LOCK=str(lab.root / "lab.lock"), P8_NO_SLEEP_GUARD="1")


def test_heavy_laptop_work_holds_the_lock_and_is_refused_during_a_run(lab, holder, tmp_path):
    mark = tmp_path / "ran"
    proc = lab.run([HEAVY, "bash", "-c", f'cut -d" " -f2- "$P8_LAB_LOCK" >"{mark}"'])
    assert proc.returncode == 0, proc.stderr
    assert "lab_heavy.sh bash" in mark.read_text(), "it ran holding the lock"
    assert not (lab.root / "lab.lock").exists()
    mark.unlink()
    holder()
    proc = lab.run([HEAVY, "touch", str(mark)])
    assert proc.returncode == 1 and "LAB_HEAVY REFUSED" in proc.stderr
    assert not mark.exists()


def test_a_node_build_is_refused_during_a_run(lab, holder):
    holder()
    for args in (["clone", "ubuntu24-puppet8-Node", "p8lab-x"],
                 ["create", "ubuntu2604", "--image", "/nonexistent.vmdk", "--sha256", "0" * 64]):
        proc = lab.run([str(TOOLS / "lab_vm.sh"), *args])
        assert proc.returncode == 1 and "never runs alongside it" in proc.stderr, proc.stderr
    assert [c for c in lab.calls("VBoxManage") if c[1] not in ("showvminfo", "list")] == []


# ------------------------------------------------------------------ node files

GOOD = """node 'p8lab-ubuntu2604' {
  include infra_populi::passwd_common
  # BEGIN CODEX MANAGED
  # END CODEX MANAGED
}
"""


@pytest.mark.parametrize("content, text", [
    (GOOD.replace("p8lab-ubuntu2604", "p8lab-gnome2604"), "names 'p8lab-gnome2604', not 'p8lab-ubuntu2604'"),
    (GOOD + "node 'p8lab-other' {}\n", "holds 2 node statements"),
    (GOOD.replace("  # BEGIN CODEX MANAGED\n", ""), "lacks the CODEX MANAGED markers"),
    (GOOD.replace("\n", "\r\n"), "carriage returns"),
])
def test_a_node_file_is_checked_before_anything_reaches_the_master(lab, tmp_path, content, text):
    f = tmp_path / "node.pp"
    f.write_text(content)
    proc = lab.run([NODE_FILE, "install", "p8lab-ubuntu2604", str(f)])
    assert proc.returncode == 1 and text in proc.stderr, proc.stderr
    assert not ssh_calls(lab)


def test_the_master_validates_before_it_installs(lab, tmp_path):
    lab.world["read_stdin"] = True
    f = tmp_path / "node.pp"
    f.write_text(GOOD)
    proc = lab.run([NODE_FILE, "install", "p8lab-ubuntu2604", str(f)])
    assert proc.returncode == 0, proc.stderr
    assert ssh_calls(lab)[-1][-2:] == ["puppet8master", "sudo -n bash -s"]
    script = sent(lab)[-1][2]
    validate, install, rename = (script.index(s) for s in ("puppet parser validate", "install -o", "mv -f"))
    assert validate < install < rename
    assert "dir='/etc/puppetlabs/code/environments/production/manifests/nodes'" in script
    assert 'dest="${dir}/p8lab-ubuntu2604.pp"' in script


def test_the_harness_block_rewrite_validates_before_its_rename():
    text = (TOOLS / "test_class.sh").read_text()
    remote = text[text.index("Updating CODEX block"):]
    remote = remote[:remote.index("\nREMOTE\n")]
    assert remote.index("puppet parser validate") < remote.index('mv "${NODE_FILE}.tmp" "$NODE_FILE"')


def guard(command):
    event = {"tool_name": "Bash", "tool_input": {"command": command}}
    return subprocess.run([sys.executable, GUARD], input=json.dumps(event), text=True, capture_output=True)


@pytest.mark.parametrize("command", [
    ".codex_state/tools/lab_exec.sh puppet8master 'sudo tee /etc/puppetlabs/code/environments/production/manifests/nodes/p8lab-x.pp' <f",
    ".codex_state/tools/lab_exec.sh puppet8master 'sudo bash -s' <<'EOF'\ncat > /etc/puppetlabs/code/environments/production/manifests/nodes/p8lab-x.pp <<X\nnode x {}\nX\nEOF",
    ".codex_state/tools/lab_exec.sh puppet8master \"sudo sed -i 's/a/b/' /etc/puppetlabs/code/environments/production/manifests/nodes/p8lab-x.pp\"",
])
def test_the_hook_refuses_a_hand_write_into_the_nodes_directory(command):
    proc = guard(command)
    assert proc.returncode == 2 and "master_node_file.sh" in proc.stderr


@pytest.mark.parametrize("command", [
    ".codex_state/tools/lab_exec.sh puppet8master 'sudo cat /etc/puppetlabs/code/environments/production/manifests/nodes/p8lab-x.pp'",
    ".codex_state/tools/lab_exec.sh puppet8master 'ls -l /etc/puppetlabs/code/environments/production/manifests/nodes/'",
    ".codex_state/tools/master_node_file.sh install p8lab-x /tmp/x.pp",
])
def test_the_hook_lets_reads_and_the_tool_through(command):
    assert guard(command).returncode == 0


# 2026-12-03: an agent's shell hands its commands a socket for stdin that never ends; lab_exec.sh read stdin to its end
# to check it, and blocked forever. Only a pipe or a file (a heredoc) is read first; any other stdin passes through.
def test_a_stdin_that_never_ends_is_not_read_first(lab):
    import socket
    mine, theirs = socket.socketpair()
    try:
        proc = subprocess.run([EXEC, "p8lab-kubuntu2604", "uptime"], stdin=theirs, capture_output=True, text=True,
                              env=lab_env(lab), timeout=30)
    finally:
        mine.close()
        theirs.close()
    assert proc.returncode == 0, proc.stderr
    assert ssh_calls(lab)[-1][-1] == "uptime"
