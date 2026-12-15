"""fleet_compile_bundle.sh (HQ 2026-12-15 (3), the compile run): Salatiel's install step. The script the lab master runs
is written with --print-remote and run here against a temporary root; nothing reaches the lab."""
import os
import subprocess
import tarfile

from conftest import TOOLS
from test_prod_compile_export import NOW, site

SCRIPT = str(TOOLS / "fleet_compile_bundle.sh")
EXPORT = str(TOOLS / "prod_compile_export.sh")


def bundle(tmp_path):
    facts, env, puppet = site(tmp_path)
    (env / "data" / "nodes" / "p8test-node1.example.invalid.yaml").write_text(
        "puppet_infrastructure::mysql_server::rw_user: 'p8test-value'\n")
    out = tmp_path / "out"
    p = subprocess.run(["bash", EXPORT, str(out), "--facts-dir", str(facts), "--env-dir", str(env)],
                       capture_output=True, text=True, env={**os.environ, "P8_NOW": str(NOW), "P8_PUPPET": str(puppet)})
    assert p.returncode == 0, p.stderr
    return out / "infra_populi-compile-bundle.tar.gz"


def test_the_master_side_unpacks_root_only_and_converts_hiera_printing_counts_only(tmp_path):
    b = bundle(tmp_path)
    remote = tmp_path / "remote.sh"
    w = subprocess.run(["bash", SCRIPT, "--print-remote", str(b), str(remote)], capture_output=True, text=True)
    assert w.returncode == 0 and "nothing sent" in w.stdout, w.stderr
    root = tmp_path / "fleet"
    text = remote.read_text().replace("root='/root/p8-fleet'", f"root='{root}'")
    p = subprocess.run(["bash", "-s"], input=text, capture_output=True, text=True)
    assert p.returncode == 0, p.stdout + p.stderr
    assert "p8test" not in p.stdout.replace(str(root), "") and "p8test" not in p.stderr
    assert "facts files on the master: 2; labels: 2" in p.stdout and "BUNDLE INSTALLED" in p.stdout
    assert oct(root.stat().st_mode & 0o777) == "0o700"
    node = (root / "bundle" / "hiera" / "data" / "nodes" / "p8test-node1.example.invalid.yaml").read_text()
    assert node == "infra_populi::mariadb_server::rw_user: 'p8test-value'\n"  # renamed, then the MySQL rule
    common = (root / "bundle" / "hiera" / "data" / "common.yaml").read_text()
    assert common.startswith("infra_populi::ssh_secure::port: 22")


def test_a_bundle_with_unexpected_members_is_refused_without_naming_them(tmp_path):
    bad = tmp_path / "bad.tar.gz"
    (tmp_path / "p8test-secret-name.txt").write_text("x")
    with tarfile.open(bad, "w:gz") as t:
        t.add(tmp_path / "p8test-secret-name.txt", arcname="p8test-secret-name.txt")
    p = subprocess.run(["bash", SCRIPT, "--print-remote", str(bad), str(tmp_path / "r.sh")], capture_output=True, text=True)
    assert p.returncode == 1 and "REFUSED: 1 member(s)" in p.stderr and "p8test-secret-name" not in p.stderr


def test_usage(tmp_path):
    assert subprocess.run(["bash", SCRIPT], capture_output=True).returncode == 2
