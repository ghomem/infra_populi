"""files/rsyslog/rsyslog-check.sh (HQ 2026-12-15 (5) item 8; in files/ since HQ 2026-12-24 C, so the rsyslog classes can install it): reads the rendered rsyslog configuration and asks for nothing.
Static tests (no root, no rsyslog): the parsing of both roles from text in the shape the templates render, usage and
refusals. Its behaviour on a client and a server is measured in the lab."""
import os
import subprocess

from conftest import TOOLS

SCRIPT = str(TOOLS.parents[1] / "files" / "rsyslog" / "rsyslog-check.sh")

# templates/rsyslog/listener_simple.conf.epp as rendered for port 6000, log_root /srv/p8test-logs, certname p8test-log
SERVER = """# TLS listener
module(load="imtcp")
global(
  DefaultNetstreamDriver="gtls"
  DefaultNetstreamDriverCAFile="/etc/rsyslog.d/tls/ca.pem"
  DefaultNetstreamDriverCertFile="/etc/rsyslog.d/tls/p8test-log.pem"
  DefaultNetstreamDriverKeyFile="/etc/rsyslog.d/tls/p8test-log.key"
)
input(
  type="imtcp"
  port="6000"
  maxSessions="2000"
  notifyOnConnectionClose="off"
  streamdriver.mode="1"
  streamdriver.authMode="x509/certvalid"   # accept any cert signed by CA
)
template(name="remote" type="list") {
  constant(value="/srv/p8test-logs/hosts/")
  property(name="hostname" securePath="replace")
  constant(value="/")
  property(name="programname" securePath="replace")
  constant(value=".log")
}
"""
# templates/rsyslog/forward_simple.conf.epp for target p8test-log.example.invalid, port 6000, failover p8test-log2
CLIENT = """# forward everything over TLS
$DefaultNetstreamDriver          gtls
$DefaultNetstreamDriverCAFile    /etc/rsyslog.d/tls/ca.pem
$DefaultNetstreamDriverCertFile  /etc/rsyslog.d/tls/p8test-node.pem
$DefaultNetstreamDriverKeyFile   /etc/rsyslog.d/tls/p8test-node.key
$ActionSendStreamDriverMode      1
$ActionSendStreamDriverAuthMode  x509/certvalid

*.*  @@p8test-log.example.invalid:6000
$ActionExecOnlyWhenPreviousIsSuspended on
*.*  @@p8test-log2.example.invalid:6000
$ActionExecOnlyWhenPreviousIsSuspended off
"""


def run(tmp_path, *args, files=None):
    d = tmp_path / "rsyslog.d"
    d.mkdir(exist_ok=True)
    for name, text in (files or {}).items():
        (d / name).write_text(text)
    return subprocess.run(["bash", SCRIPT, *args], capture_output=True, text=True,
                          env={**os.environ, "P8_RSYSLOG_DIR": str(d)})


def test_the_script_parses_and_is_shellcheck_clean():
    assert subprocess.run(["bash", "-n", SCRIPT]).returncode == 0
    assert subprocess.run(["shellcheck", SCRIPT], capture_output=True).returncode == 0


def test_a_server_is_read_from_the_rendered_listener(tmp_path):
    p = run(tmp_path, "--show", files={"30-listener.conf": SERVER})
    assert p.returncode == 0, p.stderr
    assert p.stdout.splitlines() == ["role=server", "port=6000", "log_root=/srv/p8test-logs",
                                     "cert=/etc/rsyslog.d/tls/p8test-log.pem", "key=/etc/rsyslog.d/tls/p8test-log.key"]


def test_a_client_is_read_from_the_rendered_forwarding_rule(tmp_path):
    p = run(tmp_path, "--show", files={"40-forward.conf": CLIENT})
    assert p.returncode == 0, p.stderr
    assert p.stdout.splitlines() == ["role=client", "port=6000", "target=p8test-log.example.invalid",
                                     "failover=p8test-log2.example.invalid", "cert=/etc/rsyslog.d/tls/p8test-node.pem",
                                     "key=/etc/rsyslog.d/tls/p8test-node.key"]


def test_neither_role_is_a_clear_refusal(tmp_path):
    p = run(tmp_path)
    assert p.returncode == 2 and "declares neither" in p.stderr


def test_server_only_modes_are_refused_on_a_client_and_the_tag_on_a_server(tmp_path):
    assert run(tmp_path, "--self-test", files={"40-forward.conf": CLIENT}).returncode == 2
    assert run(tmp_path, "--find", "x", files={"40-forward.conf": CLIENT}).returncode == 2
    p = run(tmp_path, "--tag", "x", files={"30-listener.conf": SERVER})
    assert p.returncode == 2 and "--find" in p.stderr


def test_usage_and_bad_arguments(tmp_path):
    h = run(tmp_path, "--help")
    assert h.returncode == 0 and "--self-test" in h.stdout
    assert run(tmp_path, "--bogus").returncode == 2
    assert run(tmp_path, "--find").returncode == 2


def test_it_needs_root_for_the_checks(tmp_path):
    if os.geteuid() == 0:
        return
    p = run(tmp_path, files={"40-forward.conf": CLIENT})
    assert p.returncode == 2 and "root" in p.stderr


def test_the_find_hint_matches_how_the_script_was_started():
    # script change 1 (HQ 2026-12-19 part B): a downloaded copy is run with bash; the installed copy by its path
    text = open(SCRIPT).read()
    assert 'if [[ "$0" == /*/bin/rsyslog-check.sh ]]; then run_as="sudo $0"; else run_as="sudo bash rsyslog-check.sh"; fi' in text
    assert 'echo "On the log server ($TARGET), run:  $run_as --find $TAG"' in text
