"""HQ 2026-12-12 ruling 1: the harness tells a node kind's platform (nodes.yml `platforms`) for platform-qualified
expected_run2_events refs."""
import subprocess

from conftest import TOOLS

SCRIPT = TOOLS / "test_class.sh"


def platform_of(kind: str) -> subprocess.CompletedProcess:
    fn = subprocess.run(["sed", "-n", "/^node_platform() {/,/^}/p", str(SCRIPT)], capture_output=True, text=True,
                        check=True).stdout
    assert fn.startswith("node_platform() {")
    return subprocess.run(["bash", "-c", f'NODES_TOOL="{TOOLS / "nodes.py"}"\n{fn}\nnode_platform "$1"', "x", kind],
                          capture_output=True, text=True)


def test_a_mapped_kind_is_on_its_platform():
    for kind in ("ubuntu2604", "puppetserver2604", "kubuntu2604", "gnome2604"):
        p = platform_of(kind)
        assert p.returncode == 0 and p.stdout.strip() == "ubuntu2604", (kind, p.stderr)


def test_any_other_kind_is_on_the_default_platform():
    for kind in ("ubuntu", "rhel9", "kubuntu", "puppetserver", "ubuntu2"):
        p = platform_of(kind)
        assert p.returncode == 0 and p.stdout.strip() == "ubuntu2404", (kind, p.stderr)
