"""util/install-puppet-node.sh (HQ 2026-12-15 (3) item 5): the node installer's argument handling, run without root
and without touching the machine (every path tested here stops before any change). Installs are tested in the lab
(the foolproofing pass, item 6)."""
import os
import re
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


def test_ubuntus_background_apt_jobs_are_held_for_the_whole_run_and_released_at_exit():
    # master rehearsal pass 1 (2026-12-17): on 26.04 apt's udev rule restarts apt-daily whenever the power supply
    # reports, so a stop is not enough; the mask is --runtime and goes at exit
    text = open(SCRIPT).read()
    assert "systemctl mask --runtime apt-daily.service apt-daily-upgrade.service" in text
    assert "trap unmask_apt EXIT" in text and "systemctl unmask --runtime apt-daily.service" in text


def test_a_pending_request_of_this_node_is_kept_on_a_rerun():
    # master rehearsal pass 1: a rerun wiped the key whose request the master was about to sign
    text = open(SCRIPT).read()
    keep = text.index('[ -f "$SSLDIR/certificate_requests/${NODENAME}.pem" ]')
    assert keep < text.index("    set_aside_ssldir\n")


def set_aside(ssldir, tmp_path):
    """Runs the script's own set_aside_ssldir (its text, cut from the script) with run_cmd and print_warning stubbed."""
    text = open(SCRIPT).read()
    fn = re.search(r"^set_aside_ssldir \(\) \{\n.*?^\}\n", text, re.M | re.S).group(0)
    script = ('run_cmd () { bash -c "$1"; }\nprint_warning () { echo "WARN $1"; }\n'
              f'SSLDIR={ssldir}\nMASTER=puppet.example.com\n{fn}set_aside_ssldir\n')
    return subprocess.run(["bash", "-c", script], capture_output=True, text=True, cwd=tmp_path)


def test_an_earlier_ssl_directory_is_moved_aside_under_a_dated_name_never_deleted(tmp_path):
    # HQ 2026-12-26 (2) item 4: going back to the earlier master needs its certificate and key
    assert 'rm -rf $SSLDIR' not in open(SCRIPT).read()
    ssl = tmp_path / "ssl"
    (ssl / "certs").mkdir(parents=True)
    (ssl / "certs" / "node1.pem").write_text("p8test earlier certificate\n")
    p = set_aside(ssl, tmp_path)
    assert p.returncode == 0 and not ssl.exists()
    aside = [d for d in tmp_path.iterdir() if d.name.startswith("ssl.before-")]
    assert len(aside) == 1 and re.fullmatch(r"ssl\.before-\d{8}T\d{6}Z", aside[0].name)
    assert (aside[0] / "certs" / "node1.pem").read_text() == "p8test earlier certificate\n"
    assert f"WARN This machine's earlier ssl directory is now {aside[0]} " in p.stdout


def test_without_an_ssl_directory_nothing_is_moved(tmp_path):
    p = set_aside(tmp_path / "ssl", tmp_path)
    assert p.returncode == 0 and p.stdout == "" and not [d for d in tmp_path.iterdir() if d.name.startswith("ssl")]
