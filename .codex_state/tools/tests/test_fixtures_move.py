"""The fixtures the public suite carries are the engine's, provably (HQ review of design note F, rulings 2 and 6)."""
import json
import sys
from pathlib import Path

TOOLS = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(TOOLS))
sys.path.insert(1, str(TOOLS.parent))
import fixtures_move as fm  # noqa: E402
import module_name  # noqa: E402
from behaviour import render as rn  # noqa: E402

SETS = fm.sets()
NOW_LOCALDIR = module_name.to_current("/opt/puppet-infrastructure")  # the lab Hiera's localdir under today's name


def local(tmp_path, monkeypatch, name, data):
    monkeypatch.setattr(fm, "LOCAL", tmp_path)
    (tmp_path / name).write_text(json.dumps(data))
    return Path(name)


def test_lab_values_become_role_placeholders_that_render_back(tmp_path, monkeypatch):
    # today's local files carry the current localdir, not the move's (HQ 2026-12-13 ruling 2: `write` had left it literal)
    rel = local(tmp_path, monkeypatch, f"{module_name.MODULE}::backup.json",
                {"dir": f"{NOW_LOCALDIR}/x", "from": ["192.168.56.1"]})
    template, why = fm.judge(rel, SETS)
    assert template == {"dir": "{{LOCALDIR}}/x", "from": ["{{CONTROLLER_ADDR}}"]}, why


def test_a_run_s_values_carry_the_current_localdir():
    ctx = fm.now_ctx({"LOCALDIR": "/opt/puppet-infrastructure", "NODE_ADDR": "192.168.56.20"})
    assert ctx == {"LOCALDIR": NOW_LOCALDIR, "NODE_ADDR": "192.168.56.20"}
    assert fm.now_ctx({"NODE_ADDR": "x"}) == {"NODE_ADDR": "x"}


HASHMAN = Path("variants/hashman") / f"{module_name.MODULE}::user_desktop.json"


def rendered_suite_fixture(rel):
    template = json.loads((fm.OUT / fm.short(rel)).read_text())
    (_, _, ctx), = fm.uses(rel, SETS)
    return template, fm.strings_map(template, lambda s: rn.render(s, ctx))


def test_a_suite_fixture_written_after_the_move_is_kept_when_it_renders_back(tmp_path, monkeypatch):
    # its throwaway placeholders ({{FIXTURE_B64:...}}) are not the move's roles: derive() cannot rebuild it
    template, local_data = rendered_suite_fixture(HASHMAN)
    (tmp_path / HASHMAN.parent).mkdir(parents=True)
    rel = local(tmp_path, monkeypatch, str(HASHMAN), local_data)
    assert fm.derive(rel, SETS)[0] is None
    kept, why = fm.judge(rel, SETS)
    assert kept == template and "renders back" in why


def test_a_suite_fixture_that_does_not_render_back_is_not_kept(tmp_path, monkeypatch):
    _, local_data = rendered_suite_fixture(HASHMAN)
    (tmp_path / HASHMAN.parent).mkdir(parents=True)
    rel = local(tmp_path, monkeypatch, str(HASHMAN), {**local_data, "myname": "P8 Other User"})
    assert fm.judge(rel, SETS)[0] is None


def test_a_value_that_may_be_real_stays_local(tmp_path, monkeypatch):
    rel = local(tmp_path, monkeypatch, "puppet_infrastructure::backup.json", {"dns": ["8.8.8.8"]})
    template, why = fm.judge(rel, SETS)
    assert template is None and "public address" in why


def test_the_short_name_drops_the_module_prefix():
    assert fm.short(Path("for/puppet_infrastructure::a/puppet_infrastructure::b.json")) == Path("for/a/b.json")


def test_a_node_fixture_names_the_peer_by_role_and_keeps_its_code():
    text, why = fm.judge_node("p8test_domain_dns", SETS)
    assert "nameserver {{PEER_ADDR}}" in text, why
    original = fm.code((fm.NODE_IN / "p8test_domain_dns.pp").read_text())
    assert len(fm.code(text)) == len(original)


def test_every_moved_fixture_is_still_neutral():
    assert fm.main(["verify"]) == 0
