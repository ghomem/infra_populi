"""Old-name values that flow from an excluded file into live code (HQ 2026-12-13 ruling 2). behaviour_move.py keeps the
move's frame, whose lab localdir is the old module name's path; fixtures_move.py's write step took it through
behaviour_move.context() and left today's path literal. rename_check.py's line comparison could not see that: the
consumer's text names no old form. Its --frozen-uses check follows such names, and every flow is declared."""
import json
import subprocess
import sys

from conftest import TOOLS

sys.path.insert(0, str(TOOLS))
import module_name  # noqa: E402
import rename_check as rc  # noqa: E402

NOW_LOCALDIR = module_name.to_current("/opt/puppet-infrastructure")
FROZEN = 'LAB = {"LOCALDIR": "/opt/puppet-infrastructure", "N": "x"}\nPLAIN = 1\n\n\ndef ctx():\n    return dict(LAB)\n\n\n' \
         'def other():\n    return PLAIN\n'


def scope(*lines):
    return rc.read_scope("\n".join(["exclude tools/frozen.py -- the frame", *lines]))


def files(consumer):
    return {"tools/frozen.py": FROZEN, "tools/live.py": consumer}


def test_a_name_whose_value_carries_the_old_name_is_found_through_the_module_s_own_names():
    assert rc.carriers(FROZEN) == {"LAB", "ctx"}


def test_an_undeclared_flow_into_live_code_fails():
    problems = rc.frozen_flows(files("import frozen as f\nprint(f.ctx())\n"), scope())
    assert len(problems) == 1 and "tools/live.py: takes frozen.ctx" in problems[0]


def test_a_from_import_is_a_flow_too():
    problems = rc.frozen_flows(files("from frozen import LAB\n"), scope())
    assert len(problems) == 1 and "takes frozen.LAB" in problems[0]


def test_a_name_that_carries_nothing_old_is_no_flow():
    assert rc.frozen_flows(files("import frozen\nfrozen.other()\n"), scope()) == []


def test_a_declared_use_or_an_old_name_api_passes():
    live = "import frozen as f\nprint(f.ctx())\n"
    assert rc.frozen_flows(files(live), scope("frozen-use tools/live.py frozen.ctx -- maps it")) == []
    assert rc.frozen_flows(files(live), scope("old-name-api tools/frozen.py -- a mapper")) == []


def test_a_test_file_may_take_the_frame():
    f = {"tools/frozen.py": FROZEN, "tools/tests/test_x.py": "import frozen\nfrozen.ctx()\n"}
    assert rc.frozen_flows(f, scope()) == []


def test_a_declared_use_that_is_gone_fails():
    problems = rc.frozen_flows(files("x = 1\n"), scope("frozen-use tools/live.py frozen.ctx -- maps it"))
    assert problems == ["frozen-use tools/live.py frozen.ctx: declared, but no such use is left"]


def test_the_repository_declares_every_flow():
    p = subprocess.run([sys.executable, str(TOOLS / "rename_check.py"), "--frozen-uses"], capture_output=True, text=True)
    assert p.returncode == 0 and "FROZEN_USES PASS" in p.stdout, p.stdout


def test_the_engine_reads_a_set_with_today_s_localdir_and_keeps_the_move_s_frame_for_identities():
    import behaviour_move as bm  # noqa: PLC0415
    import phase3  # noqa: PLC0415
    import yaml  # noqa: PLC0415
    data, raw = phase3.load_set("backup")
    text = json.dumps(data)
    assert f"{NOW_LOCALDIR}/backup" in text and "/opt/puppet-infrastructure" not in text
    frame = json.dumps(bm.lab_view("backup", yaml.safe_load(raw)))
    assert "/opt/puppet-infrastructure/backup" in frame  # what view_sha hashes: the move's recorded identities
