"""prod_os_counts.sh (HQ 2026-12-09 (2) ruling 3): for Salatiel to run on the production master. Counts of nodes by OS
and release from the facts cache, by last check-in; never a node's name."""
import os
import subprocess
import time

from conftest import TOOLS

SCRIPT = TOOLS / "prod_os_counts.sh"
LEGACY = '--- !ruby/object:Puppet::Node::Facts\n  name: {n}\n  values:\n    operatingsystem: Ubuntu\n' \
         '    operatingsystemrelease: "{r}"\n    os:\n      name: Ubuntu\n'
STRUCTURED = '--- !ruby/object:Puppet::Node::Facts\n  name: {n}\n  values:\n    os:\n      family: RedHat\n' \
             '      name: RedHat\n      release:\n        full: "{r}"\n        major: "9"\n'


def run(d, now):
    return subprocess.run(["bash", str(SCRIPT), str(d)], capture_output=True, text=True,
                          env={**os.environ, "P8_NOW": str(now)})


def test_counts_by_os_release_and_check_in_and_never_a_name(tmp_path):
    now = int(time.time())
    for name, body, age in (("secret-a", LEGACY.format(n="secret-a.example", r="22.04"), 1),
                            ("secret-b", LEGACY.format(n="secret-b.example", r="22.04"), 1),
                            ("secret-c", LEGACY.format(n="secret-c.example", r="22.04"), 40),
                            ("secret-d", STRUCTURED.format(n="secret-d.example", r="9.4"), 10)):
        f = tmp_path / f"{name}.yaml"
        f.write_text(body)
        os.utime(f, (now - age * 86400, now - age * 86400))
    proc = run(tmp_path, now)
    assert proc.returncode == 0, proc.stderr
    rows = [line.split(None, 3) for line in proc.stdout.splitlines()[2:]]
    assert rows == [["1", "RedHat", "9.4", "last check-in 8-30 days ago"],
                    ["2", "Ubuntu", "22.04", "checked in within 7 days"],
                    ["1", "Ubuntu", "22.04", "last check-in over 30 days ago"]]
    assert "secret" not in proc.stdout.replace(str(tmp_path), "")


def test_no_cache_is_an_error(tmp_path):
    proc = run(tmp_path / "absent", int(time.time()))
    assert proc.returncode == 1 and "no facts cache found" in proc.stderr
