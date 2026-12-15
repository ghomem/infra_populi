"""prod_compile_export.sh (HQ 2026-12-15 (3), the compile run): the production-side export Salatiel reads and runs.
Synthetic fixtures only: p8test names, no production file is ever read here."""
import os
import subprocess
import tarfile

from conftest import TOOLS

SCRIPT = str(TOOLS / "prod_compile_export.sh")
NOW = 1_800_000_000

FACTS = """--- !ruby/object:Puppet::Node::Facts
name: {name}
values:
  hostname: {name}
  operatingsystem: Ubuntu
  sshrsakey: AAAAp8testkeyvalue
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
    (env / "data" / "common.yaml").write_text("puppet_infrastructure::ssh_secure::port: 22\np8test::secret: p8test-value\n")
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
                       capture_output=True, text=True, env={**os.environ, "P8_NOW": str(NOW), "P8_PUPPET": str(puppet)})
    return p, out


def bundle_members(out):
    with tarfile.open(out / "infra_populi-compile-bundle.tar.gz") as t:
        return {m.name: (t.extractfile(m).read().decode() if m.isfile() else None) for m in t.getmembers()}


def test_the_export_prints_counts_only_and_bundles_recent_nodes(tmp_path):
    p, out = run(tmp_path)
    assert p.returncode == 0, p.stdout + p.stderr
    assert "p8test-node" not in p.stdout + p.stderr and "p8test-value" not in p.stdout  # no name, no value
    assert "facts: 2 node(s) checked in within 30 days (1 older left out)" in p.stdout
    assert "hiera: hiera.yaml and 2 data file(s); 1 with encrypted values (keys not copied)" in p.stdout
    assert "modules: 2 listed" in p.stdout
    m = bundle_members(out)
    facts = sorted(k for k in m if k.startswith("facts/") and k.endswith(".yaml"))
    assert facts == ["facts/p8test-node0.example.invalid.yaml", "facts/p8test-node1.example.invalid.yaml"]
    assert m["hiera/data/common.yaml"].startswith("puppet_infrastructure::ssh_secure::port")  # unchanged here
    assert oct((out / "infra_populi-compile-bundle.tar.gz").stat().st_mode & 0o777) == "0o600"


def test_key_and_serial_facts_are_removed_with_their_nested_values(tmp_path):
    p, out = run(tmp_path)
    f = bundle_members(out)["facts/p8test-node0.example.invalid.yaml"]
    for gone in ("sshrsakey", "ssh:", "fingerprints", "AAAAp8test", "serialnumber", "dmi:", "serial_number",
                 "macaddress"):
        assert gone not in f, gone
    for kept in ("hostname: p8test-node0", "networking:\n    ip: 192.0.2.10", "ntp_list:\n  - p8test.pool.invalid",
                 "os:\n    name: Ubuntu", "timestamp: 2026-12-15", "name: p8test-node0.example.invalid"):
        assert kept in f, kept
    assert "10 key/serial fact(s) removed" in p.stdout  # 5 per node: sshrsakey, ssh, serialnumber, dmi, macaddress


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


def test_bad_arguments_are_refused(tmp_path):
    assert subprocess.run(["bash", SCRIPT], capture_output=True).returncode == 2
    p, _ = run(tmp_path, "--days", "x")
    assert p.returncode == 2

