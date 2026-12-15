"""prod_compile_export.sh (HQ 2026-12-15 (3), the compile run): the production-side export Salatiel reads and runs.
Synthetic fixtures only: p8test names, no production file is ever read here."""
import os
import subprocess
import tarfile

import pytest

from conftest import TOOLS

SCRIPT = str(TOOLS / "prod_compile_export.sh")
NOW = 1_800_000_000
# The scrubbing runs in the agent's Ruby. On the laptop that is puppet-agent 5's (Ruby 2.4, Psych 2.2: production's
# generation); it only interprets the script, nothing is installed and puppet is never run.
RUBY = os.environ.get("P8_RUBY", "/opt/puppetlabs/puppet/bin/ruby")
pytestmark = pytest.mark.skipif(not os.access(RUBY, os.X_OK), reason=f"no agent ruby at {RUBY}")

FACTS = """--- !ruby/object:Puppet::Node::Facts
name: {name}
values:
  hostname: {name}
  operatingsystem: Ubuntu
  sshrsakey: AAAAp8testkeyvalue
  sshfp_rsa: SSHFP 1 1 p8test
  ssh_server_version_release: '9.6'
  ssh:
    rsa:
      key: AAAAp8testkeyvalue
      fingerprints:
        sha256: SSHFP 1 2 p8test
  serialnumber: p8test-serial
  dmi:
    product:
      serial_number: p8test-serial
  macaddress: 02:00:00:00:00:01
  networking:
    ip: 192.0.2.10
  ntp_list:
  - p8test.pool.invalid
  os:
    name: Ubuntu
timestamp: 2026-12-15 00:00:00.000000000 +00:00
expiration: 2026-12-15 00:30:00.000000000 +00:00
"""


def site(tmp_path, ages=(1, 2, 45)):
    facts = tmp_path / "facts"
    facts.mkdir()
    for n, age in enumerate(ages):
        f = facts / f"p8test-node{n}.example.invalid.yaml"
        f.write_text(FACTS.format(name=f"p8test-node{n}.example.invalid"))
        t = NOW - age * 86400
        os.utime(f, (t, t))
    env = tmp_path / "env"
    (env / "data" / "nodes").mkdir(parents=True)
    (env / "hiera.yaml").write_text("---\nversion: 5\ndefaults:\n  datadir: data\n  data_hash: yaml_data\n")
    (env / "data" / "common.yaml").write_text(
        "puppet_infrastructure::ssh_secure::port: 22\np8test::secret: p8test-value\n"
        "postfix_smtp_node::relaypass: p8test-value\nhashman::company: p8test company\n"
        "p8test::db_port_password: 3306\np8test::api_tokens: [p8test-value, p8test-value]\n"
        "p8test::users:\n  p8testuser:\n    pwd_hash: p8test-value\n    shell: /bin/bash\n"
        "p8test::encrypted_password: ENC[PKCS7,p8test]\np8test::sitename: p8test-value\n")
    (env / "data" / "broken.yaml").write_text("p8test::password: [unclosed\n")
    (env / "data" / "notes.txt").write_text("p8test-value\n")
    (env / "data" / "nodes" / "p8test-node0.example.invalid.yaml").write_text("p8test::enc: ENC[PKCS7,p8test]\n")
    puppet = tmp_path / "puppet"
    puppet.write_text("#!/bin/sh\necho '/etc/puppetlabs/code/environments/production/modules'\n"
                      "echo '├── puppetlabs-stdlib (v4.25.1)'\necho '└── puppetlabs-firewall (v1.9.0)'\n")
    puppet.chmod(0o755)
    return facts, env, puppet


def run(tmp_path, *extra):
    facts, env, puppet = site(tmp_path)
    out = tmp_path / "out"
    p = subprocess.run(["bash", SCRIPT, str(out), "--facts-dir", str(facts), "--env-dir", str(env), *extra],
                       capture_output=True, text=True, env=script_env(puppet))
    return p, out


def script_env(puppet, ruby=RUBY):
    return {**os.environ, "P8_NOW": str(NOW), "P8_PUPPET": str(puppet), "P8_RUBY": ruby}


def bundle_members(out):
    with tarfile.open(out / "infra_populi-compile-bundle.tar.gz") as t:
        return {m.name: (t.extractfile(m).read().decode() if m.isfile() else None) for m in t.getmembers()}


def test_the_export_prints_counts_only_and_bundles_recent_nodes(tmp_path):
    p, out = run(tmp_path)
    assert p.returncode == 0, p.stdout + p.stderr
    assert "p8test-node" not in p.stdout + p.stderr and "p8test-value" not in p.stdout  # no name, no value
    assert "facts: 2 node(s) checked in within 30 days (1 older left out)" in p.stdout
    assert "hiera: hiera.yaml and 2 data file(s); 2 with encrypted values (left as they are; keys not copied)" in p.stdout
    assert "modules: 2 listed" in p.stdout
    m = bundle_members(out)
    facts = sorted(k for k in m if k.startswith("facts/") and k.endswith(".yaml"))
    assert facts == ["facts/p8test-node0.example.invalid.yaml", "facts/p8test-node1.example.invalid.yaml"]
    assert "puppet_infrastructure::ssh_secure::port: 22" in m["hiera/data/common.yaml"]  # renamed later, on the master
    assert oct((out / "infra_populi-compile-bundle.tar.gz").stat().st_mode & 0o777) == "0o600"


def test_key_and_serial_facts_are_removed_with_their_nested_values(tmp_path):
    p, out = run(tmp_path)
    f = bundle_members(out)["facts/p8test-node0.example.invalid.yaml"]
    for gone in ("sshrsakey", "  ssh:", "sshfp_rsa", "fingerprints", "AAAAp8test", "serialnumber", "dmi:",
                 "serial_number", "macaddress"):
        assert gone not in f, gone
    for kept in ("hostname: p8test-node0", "networking:\n    ip: 192.0.2.10", "ntp_list:\n  - p8test.pool.invalid",
                 "os:\n    name: Ubuntu", "timestamp: 2026-12-15", "name: p8test-node0.example.invalid",
                 "ssh_server_version_release: '9.6'"):  # HQ 2026-12-15 (4) item 3: only the host keys go
        assert kept in f, kept
    assert "12 key/serial fact(s) removed" in p.stdout  # 6 per node: ssh, sshrsakey, sshfp_rsa, serialnumber, dmi, mac


def test_labels_map_every_exported_node_and_a_copy_stays_beside_the_bundle(tmp_path):
    p, out = run(tmp_path)
    rows = [line.split("\t") for line in (out / "labels.tsv").read_text().splitlines()]
    assert sorted(r[1] for r in rows) == ["m001", "m002"]
    assert sorted(r[0] for r in rows) == ["p8test-node0.example.invalid", "p8test-node1.example.invalid"]
    assert bundle_members(out)["labels.tsv"] == (out / "labels.tsv").read_text()


def test_nothing_recent_exports_nothing(tmp_path):
    p, out = run(tmp_path, "--days", "0")
    assert p.returncode == 1 and "nothing exported" in p.stderr
    assert not (out / "infra_populi-compile-bundle.tar.gz").exists()


def test_secret_looking_hiera_values_are_scrubbed_to_placeholders_of_their_type(tmp_path):
    # HQ 2026-12-15 (4) item 1
    import yaml
    p, out = run(tmp_path)
    assert p.returncode == 0, p.stderr
    m = bundle_members(out)
    assert "p8test-value" not in m["hiera/data/common.yaml"].replace("p8test::sitename: p8test-value", "")
    d = yaml.safe_load(m["hiera/data/common.yaml"])
    assert d["p8test::secret"] == "p8-scrubbed" and d["postfix_smtp_node::relaypass"] == "p8-scrubbed"
    assert d["p8test::db_port_password"] == 0 and d["p8test::api_tokens"] == ["p8-scrubbed", "p8-scrubbed"]
    assert d["p8test::users"] == {"p8testuser": {"pwd_hash": "p8-scrubbed", "shell": "/bin/bash"}}
    assert d["p8test::encrypted_password"] == "ENC[PKCS7,p8test]"  # encrypted values stay as they are
    assert d["hashman::company"] == "p8test company"  # a namespace never counts, only the key's own name
    assert d["puppet_infrastructure::ssh_secure::port"] == 22 and d["p8test::sitename"] == "p8test-value"
    assert "hiera/data/broken.yaml" not in m and "hiera/data/notes.txt" not in m  # never copied unscrubbed
    assert "hiera scrubbing: 6 value(s) scrubbed" in p.stdout
    assert "left out: 1 unparseable, 1 not data" in p.stdout
    assert "hiera scrubbing:" in m["summary.txt"]


def test_list_keys_prints_names_with_their_fate_never_a_value_and_writes_nothing(tmp_path):
    # HQ 2026-12-15 (4) item 2
    facts, env, puppet = site(tmp_path)
    p = subprocess.run(["bash", SCRIPT, "--list-keys", "--env-dir", str(env)], capture_output=True, text=True,
                       env=script_env(puppet))
    assert p.returncode == 0, p.stderr
    assert "p8test-value" not in p.stdout and "p8test company" not in p.stdout
    lines = p.stdout.splitlines()
    assert "scrubbed\tpostfix_smtp_node::relaypass" in lines and "kept\thashman::company" in lines
    assert "scrubbed\tp8test::users.p8testuser.pwd_hash" in lines and "kept\tp8test::sitename" in lines
    assert len(lines) == len(set(lines))
    assert not (tmp_path / "out").exists()
    extra = subprocess.run(["bash", SCRIPT, "--list-keys", "--env-dir", str(env), "--scrub-key", "^site"],
                           capture_output=True, text=True, env=script_env(puppet))
    assert "scrubbed\tp8test::sitename" in extra.stdout.splitlines()


def test_scrub_key_adds_names_the_default_misses(tmp_path):
    import yaml
    p, out = run(tmp_path, "--scrub-key", "sitename")
    d = yaml.safe_load(bundle_members(out)["hiera/data/common.yaml"])
    assert d["p8test::sitename"] == "p8-scrubbed" and "hiera scrubbing: 7 value(s) scrubbed" in p.stdout
    assert "p8test-value" not in bundle_members(out)["hiera/data/common.yaml"]


def test_without_the_agent_ruby_nothing_is_exported(tmp_path):
    facts, env, puppet = site(tmp_path)
    out = tmp_path / "out"
    p = subprocess.run(["bash", SCRIPT, str(out), "--facts-dir", str(facts), "--env-dir", str(env)],
                       capture_output=True, text=True, env=script_env(puppet, ruby=str(tmp_path / "no-ruby")))
    assert p.returncode == 1 and "never bundled unscrubbed" in p.stderr
    assert not (out / "infra_populi-compile-bundle.tar.gz").exists()


def test_the_wording_says_where_the_labels_go(tmp_path):
    # HQ 2026-12-15 (4) item 4: labels.tsv travels in the bundle to the lab master; the copy beside it stays
    p, out = run(tmp_path)
    assert "labels.tsv travels in the bundle for the run; the copy beside the bundle is yours" in p.stdout
    head = open(SCRIPT).read().split("set -euo pipefail")[0]
    assert "stays with you" not in head.replace("is the one that stays with you", "")
    assert "file names" not in head.replace("Hiera file names can be machine names", "")


def test_bad_arguments_are_refused(tmp_path):
    assert subprocess.run(["bash", SCRIPT], capture_output=True).returncode == 2
    p, _ = run(tmp_path, "--days", "x")
    assert p.returncode == 2



def chown_stub(tmp_path):
    stub = tmp_path / "stubbin"
    stub.mkdir()
    log = tmp_path / "chown.log"
    (stub / "chown").write_text(f'#!/bin/sh\necho "$@" >> {log}\n')
    (stub / "chown").chmod(0o755)
    return stub, log


def test_the_output_directory_and_the_parents_it_creates_go_to_the_caller(tmp_path):
    # HQ 2026-12-15 (5) item 3: made by root under umask 077, the caller could neither read nor remove it
    facts, env, puppet = site(tmp_path)
    stub, log = chown_stub(tmp_path)
    out = tmp_path / "p8-bundle" / "run1"
    e = {**script_env(puppet), "PATH": f"{stub}:{os.environ['PATH']}", "SUDO_USER": "p8testcaller"}
    p = subprocess.run(["bash", SCRIPT, str(out), "--facts-dir", str(facts), "--env-dir", str(env)],
                       capture_output=True, text=True, env=e)
    assert p.returncode == 0, p.stderr
    calls = log.read_text().splitlines()
    assert f"p8testcaller: {out} {out.parent}" in calls
    assert not any(str(tmp_path) in c.split() for c in calls)  # a directory that existed before is left alone
    assert any(c.startswith("p8testcaller ") and "infra_populi-compile-bundle.tar.gz" in c for c in calls)


def test_an_existing_output_directory_keeps_its_owner(tmp_path):
    facts, env, puppet = site(tmp_path)
    stub, log = chown_stub(tmp_path)
    out = tmp_path / "out"
    out.mkdir()
    e = {**script_env(puppet), "PATH": f"{stub}:{os.environ['PATH']}", "SUDO_USER": "p8testcaller"}
    p = subprocess.run(["bash", SCRIPT, str(out), "--facts-dir", str(facts), "--env-dir", str(env)],
                       capture_output=True, text=True, env=e)
    assert p.returncode == 0, p.stderr
    assert not any(c.split()[-1] == str(out) for c in log.read_text().splitlines())
