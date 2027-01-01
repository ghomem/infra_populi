"""util/module_name.py: the module's name, single source (metadata.json)."""
import json
import os
import subprocess
import sys
from pathlib import Path

UTIL = Path(__file__).resolve().parents[1]
REPO = UTIL.parent
NEW = {"P8_MODULE_NAME": "infra_populi"}


def py(code: str, env: dict | None = None) -> str:
    p = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, cwd=UTIL,
                       env={**os.environ, **(env or {})})
    assert p.returncode == 0, p.stderr
    return p.stdout


def test_the_name_is_metadata_json_s():
    name = json.loads((REPO / "metadata.json").read_text())["name"]
    assert py("import module_name; print(module_name.MODULE, module_name.PREFIX)").split() == [name, f"{name}::"]


def test_under_the_old_name_the_baseline_view_is_the_baseline_itself():
    out = py("import module_name as m; print(m.to_current('x puppet_infrastructure::a Puppet_infrastructure::B "
             "/opt/puppet-infrastructure'))", {"P8_MODULE_NAME": "puppet_infrastructure"})
    assert out.strip() == "x puppet_infrastructure::a Puppet_infrastructure::B /opt/puppet-infrastructure"


def test_under_a_new_name_every_form_of_the_old_one_reads_as_the_new_one():
    out = py("import module_name as m; print(m.to_current(b'include puppet_infrastructure::a\\n"
             "Class[Puppet_infrastructure::B]\\n/opt/puppet-infrastructure/bin\\n').decode(), end='');"
             "print(m.short('puppet_infrastructure::x'), m.short('infra_populi::y'), m.short('z'))", NEW)
    assert out.splitlines() == ["include infra_populi::a", "Class[Infra_populi::B]", "/opt/infra-populi/bin", "x y z"]
