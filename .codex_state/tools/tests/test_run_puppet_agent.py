"""util/run-puppet-agent.sh (page: Launching agent runs from the puppet master using SSH; HQ 2026-12-25 (2) batch 1):
run with fake id, sudo and ssh on PATH and a temporary signed-certificate directory. Nothing leaves the laptop."""
import os
import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[3]
SCRIPT = ROOT / "util" / "run-puppet-agent.sh"


@pytest.fixture
def world(tmp_path):
    bindir = tmp_path / "bin"
    bindir.mkdir()
    signed = tmp_path / "signed"
    signed.mkdir()
    for name in ("node1.pem", "web1.example.com.pem"):
        (signed / name).write_text("cert\n")
    stubs = {
        # root, and an existing user on the master
        "id": '[ "$1" = -u ] && { echo "${FAKE_UID:-0}"; exit 0; }; exit 0\n',
        "sudo": 'echo "sudo $*" >> "$CALLS"; shift 2; exec "$@"\n',
        "ssh": 'echo "ssh $*" >> "$CALLS"; exit "${AGENT_RC:-0}"\n',
    }
    for name, body in stubs.items():
        (bindir / name).write_text("#!/bin/bash\n" + body)
        (bindir / name).chmod(0o755)

    def run(*args, **env):
        e = {**os.environ, "PATH": f"{bindir}:{os.environ['PATH']}", "CALLS": str(tmp_path / "calls"),
             "CA_SIGNED": str(signed), **env}
        p = subprocess.run(["bash", str(SCRIPT), *args], capture_output=True, text=True, env=e, timeout=30)
        calls = (tmp_path / "calls").read_text() if (tmp_path / "calls").exists() else ""
        return p, calls
    return run


def test_the_script_parses_and_shellcheck_is_clean():
    assert subprocess.run(["bash", "-n", str(SCRIPT)]).returncode == 0
    if shutil.which("shellcheck"):
        p = subprocess.run(["shellcheck", str(SCRIPT)], capture_output=True, text=True)
        assert p.returncode == 0, p.stdout


def test_a_node_without_a_signed_certificate_is_refused_and_the_signed_ones_listed(world):
    p, calls = world("--user", "remcmd", "--domain", "example.com", "node9")
    assert p.returncode == 1 and "No signed certificate for 'node9'" in p.stderr
    assert "node1 web1.example.com" in p.stderr and calls == ""


def test_a_name_without_a_dot_is_reached_in_the_domain_and_exit_2_is_a_success(world):
    p, calls = world("--user", "remcmd", "--domain", "example.com", "node1", AGENT_RC="2")
    assert p.returncode == 0 and "changes applied (exit 2)" in p.stdout
    assert "sudo -u remcmd ssh" in calls
    assert ("ssh -p 22 -o BatchMode=yes -o StrictHostKeyChecking=accept-new node1.example.com "
            "sudo -n /opt/puppetlabs/bin/puppet agent -t") in calls


def test_a_name_with_a_dot_is_used_as_it_is(world):
    p, calls = world("--user", "remcmd", "--port", "2222", "web1.example.com")
    assert p.returncode == 0 and "-p 2222" in calls and " web1.example.com sudo -n" in calls


def test_agent_failures_keep_their_exit_code(world):
    for rc in ("4", "6"):
        p, _ = world("--user", "remcmd", "--domain", "example.com", "node1", AGENT_RC=rc)
        assert p.returncode == int(rc) and f"reported failures (exit {rc})" in p.stderr
    p, _ = world("--user", "remcmd", "--domain", "example.com", "node1", AGENT_RC="255")
    assert p.returncode == 255 and "SSH to remcmd@node1.example.com failed" in p.stderr


def test_a_name_without_a_dot_needs_the_domain(world):
    p, calls = world("--user", "remcmd", "node1")
    assert p.returncode == 1 and "has no domain: give --domain" in p.stderr and calls == ""


def test_a_non_root_caller_is_refused(world):
    p, calls = world("--user", "remcmd", "--domain", "example.com", "node1", FAKE_UID="1000")
    assert p.returncode == 1 and "Run this as root" in p.stderr and calls == ""


@pytest.mark.parametrize("args,message", [
    (("node1",), "--user is required"),
    (("--user", "Bad User", "node1"), "--user takes a user name"),
    (("--user", "remcmd", "--port", "99999", "web1.example.com"), "--port takes a port number"),
    (("--user", "remcmd", "a", "b"), "One node at a time"),
    (("--user", "remcmd", "-x", "node1"), "Unknown option: -x"),
])
def test_bad_arguments_are_refused_before_anything_runs(world, args, message):
    p, calls = world(*args)
    assert p.returncode == 1 and message in p.stderr and calls == ""
