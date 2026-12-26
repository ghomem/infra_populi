"""node-examples/ (HQ 2026-12-15 (3) item 5): every example is a node declaration that compiles against the current
module. The passwd/ layer of the examples is never read. The compile runs on the lab master (examples_compile.sh)."""
import os
import re
import subprocess

import pytest

from conftest import TOOLS

REPO = TOOLS.parents[1]
EXAMPLES = REPO / "node-examples"
LAB = pytest.mark.skipif(not os.environ.get("P8_LAB_TESTS"), reason="needs puppet8master (set P8_LAB_TESTS=1)")


def examples():
    return sorted(p for p in EXAMPLES.rglob("*.pp") if "passwd" not in p.relative_to(EXAMPLES).parts)


def test_every_example_declares_one_node_and_the_names_are_unique():
    names = []
    for p in examples():
        found = re.findall(r"^node\s+['\"]([^'\"]+)['\"]", p.read_text(), re.M)
        assert len(found) == 1, f"{p.relative_to(REPO)}: {len(found)} node declarations"
        names += found
    assert len(names) == len(set(names)), "two examples declare the same node"
    assert len(names) >= 25


def test_no_example_uses_what_the_migrated_module_dropped():
    for p in examples():
        text = p.read_text()
        rel = p.relative_to(REPO)
        assert "puppet_infrastructure" not in text and "Puppet_infrastructure" not in text, rel
        assert not re.search(r"\baction\s*=>", text), f"{rel}: firewall's action is jump in puppetlabs-firewall 8"
        assert "mcollective" not in text.lower(), f"{rel}: MCollective is gone (Puppet 6+)"
        decls = re.findall(r"class\s*\{\s*'infra_populi::mysql_server'\s*:(.*?)\n\s*\}", text, re.S)
        for body in decls:  # F2: the release-0.9.10 API is mariadb_server's
            assert not re.search(r"\b(rw_user|rw_hash|ro_user|ro_hash|custom_mariadb_configs)\s*=>", body), rel


@LAB
def test_every_example_compiles_on_the_lab_master():
    p = subprocess.run([str(TOOLS / "examples_compile.sh")], capture_output=True, text=True, timeout=1500)
    assert p.returncode == 0 and "FAIL " not in p.stdout, p.stdout[-3000:] + p.stderr[-1000:]
    assert p.stdout.count("\nOK ") + p.stdout.startswith("OK ") == len(examples())


@LAB
def test_letsencrypt_certificate_names_the_certificate_by_its_certificate_path():
    """HQ 2026-12-26 (2) item 2 (finding 2, design a): the certbot command letsencrypt_certificate compiles names the
    certificate (--cert-name, so certbot's lineage /etc/letsencrypt/live/<name>) by its certificate_path: for the wiki
    page's wildcard, for one name under a name of its own, and (unchanged) for one name named after it."""
    p = subprocess.run([str(TOOLS / "examples_compile.sh"), "--execs"], capture_output=True, text=True, timeout=1500)
    lines = p.stdout.splitlines()
    start = next(i for i, line in enumerate(lines) if line.startswith("OK ") and " letsencrypt-test " in line)
    execs = {}
    for line in lines[start + 1:]:
        if not line.startswith("  EXEC "):
            break
        title, _, command = line[len("  EXEC "):].partition("\t")
        execs[title] = command
    want = {"star.example.com": "--cert-name 'star.example.com' -d '*.example.com' -d 'example.com' ",
            "www.example.com": "--cert-name 'www.example.com' -d 'www.example.com' ",
            "www2": "--cert-name 'www2' -d 'www2.example.com' "}
    for name, part in want.items():
        command = execs.get(f"letsencrypt certonly {name}", "")
        assert part in command, f"{name}: {command}"
