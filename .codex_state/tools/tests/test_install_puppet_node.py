"""util/install-puppet-node.sh (HQ 2026-12-15 (3) item 5): the node installer's argument handling, run without root
and without touching the machine (every path tested here stops before any change). Installs are tested in the lab
(the foolproofing pass, item 6)."""
import os
import subprocess

import pytest

from conftest import TOOLS

SCRIPT = str(TOOLS.parents[1] / "util" / "install-puppet-node.sh")


def run(*args):
    return subprocess.run(["bash", SCRIPT, *args], capture_output=True, text=True, timeout=30)


def test_the_script_parses():
    assert subprocess.run(["bash", "-n", SCRIPT]).returncode == 0


def test_without_a_node_and_a_domain_it_prints_the_usage():
    p = run()
    assert p.returncode == 1 and "NODENAME and DOMAIN are required" in p.stderr and "Usage:" in p.stdout


def test_an_unknown_option_and_a_missing_version_are_refused():
    assert run("--bogus", "n", "d").returncode == 1
    p = run("--agent-version")
    assert p.returncode == 1 and "--agent-version needs a version" in p.stderr


def test_a_bad_waitforcert_is_refused():
    p = run("p8testnode", "example.invalid", "puppet.example.invalid", "soon")
    assert p.returncode == 1 and "WAITFORCERT must be a number" in p.stderr


@pytest.mark.skipif(os.geteuid() == 0, reason="the root check needs a non-root caller")
def test_it_needs_root_and_changes_nothing_before_that_check():
    p = run("p8testnode", "example.invalid")
    assert p.returncode == 1 and "Run this as root" in p.stderr
    assert not os.path.exists("/var/log/install-puppet-node.log") or os.stat(
        "/var/log/install-puppet-node.log").st_mtime < __import__("time").time() - 5


def test_help_names_the_supported_releases():
    p = run("--help")
    assert p.returncode == 0 and "Usage:" in p.stdout
    head = open(SCRIPT).read().split("LOG=")[0]
    assert "Ubuntu 24.04 and 26.04" in head and "RHEL 9" in head and "/var/lib/puppet" in head
