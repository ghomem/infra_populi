"""review_coverage.py (HQ 2026-12-03 ruling 5): the review records, for every item of the branch and parameter lists,
the check that shows its effect or the open row that names it; a coverage FAIL names the item; two reviews of one set
are comparable item by item."""

import json
import sys

import pytest

from conftest import TOOLS

sys.path.insert(0, str(TOOLS))
import review_coverage as rc  # noqa: E402

SET = {
    "checks": [{"id": "base-serves", "what": "x"}, {"id": "rhel-serves", "what": "x", "variant": "rhel"},
               {"id": "prod-serves", "what": "x", "variant": "prod"}],
    "outcomes": [{"outcome": "served on 18.04", "uncovered": {"why": "no 18.04 node", "lifted_by": "ubuntu1804"}}],
}
ITEMS = {
    "branch manifests/p8test.pp:10-12": {"list": "branch", "arm": "'RedHat'", "taken_on": ["rhel9"],
                                         "status": "exercised", "leads": []},
    "branch manifests/p8test.pp:14-16": {"list": "branch", "arm": "'18.04'", "taken_on": [],
                                         "status": "named by an open row", "leads": []},
    "param prod www_root": {"list": "param", "run": "prod", "param": "www_root", "production": "7",
                            "status": "rendering only", "leads": []},
    "param base port": {"list": "param", "run": "base", "param": "port", "production": "0",
                        "status": "rendering only", "leads": []},
    "param base mode": {"list": "param", "run": "base", "param": "mode", "production": "3",
                        "status": "the class default", "leads": []},
}
GOOD = {
    "branch manifests/p8test.pp:10-12": {"check": "rhel-serves", "observes": "HTTPS answers with the pki key on rhel9"},
    "branch manifests/p8test.pp:14-16": {"row": "served on 18.04"},
    "param prod www_root": {"check": "prod-serves", "observes": "the served page is the www_root file"},
    "param base port": {"production_unset": True},
    "param base mode": {"class_default": True},
}


@pytest.fixture(autouse=True)
def lists(monkeypatch):
    monkeypatch.setattr(rc, "items", lambda cls, data, platform=None: ITEMS)
    monkeypatch.setattr(rc, "_run_kinds", lambda data, platform: {"base": "ubuntu", "rhel": "rhel9", "prod": "ubuntu"})


def test_every_item_founded_passes_and_is_recorded():
    problems, record, gaps = rc.check("p8test", SET, GOOD)
    assert problems == [] and gaps == []
    assert [r["item"] for r in record] == list(ITEMS)
    assert record[2] == {"item": "param prod www_root", "tool_status": "rendering only", "entry": GOOD["param prod www_root"]}


def test_a_template_entry_is_accepted_as_filled():
    filled = {k: {"tool": ITEMS[k], "entry": v} for k, v in GOOD.items()}
    assert rc.check("p8test", SET, filled)[0] == []


def test_a_gap_names_the_item():
    entries = {**GOOD, "param prod www_root": {"gap": "only nginx -T reads the value; nothing is served from it"}}
    problems, _, gaps = rc.check("p8test", SET, entries)
    assert problems == [] and gaps == ["param prod www_root"]


@pytest.mark.parametrize("key, entry, text", [
    ("param prod www_root", None, "needs exactly one of"),
    ("param prod www_root", {"check": "prod-serves", "row": "served on 18.04"}, "needs exactly one of"),
    ("param prod www_root", {"check": "nope", "observes": "the served page is the file"}, "no check 'nope'"),
    ("param prod www_root", {"check": "prod-serves"}, "says what it observes"),
    ("param prod www_root", {"check": "base-serves", "observes": "the served page is the file"},
     "belongs to the base run, not to the prod run"),
    ("branch manifests/p8test.pp:10-12", {"check": "base-serves", "observes": "HTTPS answers with the key"},
     "runs on ubuntu, which does not take the arm"),
    ("branch manifests/p8test.pp:14-16", {"row": "served on 20.04"}, "no open (`uncovered`) row"),
    ("param prod www_root", {"production_unset": True}, "production count is 0 (it is 7)"),
    ("param base port", {"class_default": True}, "needs the tool's status `the class default`"),
    ("branch manifests/p8test.pp:14-16", {"deferred": True}, "deferred only for a deferred set"),
    ("param base port", {"gap": "short"}, "a gap says why"),
])
def test_an_unfounded_entry_is_refused(key, entry, text):
    entries = dict(GOOD)
    if entry is None:
        del entries[key]
    else:
        entries[key] = entry
    problems, _, _ = rc.check("p8test", SET, entries)
    assert len(problems) == 1 and problems[0].startswith(key) and text in problems[0], problems


def test_an_item_the_lists_do_not_hold_is_refused():
    problems, _, _ = rc.check("p8test", SET, {**GOOD, "param base gone": {"production_unset": True}})
    assert problems == ["param base gone: not an item of p8test's lists (the set or the tools changed since the template?)"]


def review(at, coverage, verdict="PASS"):
    return {"at": at, "verdict": verdict, "content_sha256": "abc", "coverage": [
        {"item": k, "tool_status": ITEMS[k]["status"], "entry": v} for k, v in coverage.items()]}


def test_two_reviews_compare_item_by_item():
    a = review("1", GOOD)
    b = review("2", {**GOOD, "param prod www_root": {"gap": "only nginx -T reads the value; nothing is served"}}, "FAIL")
    lines, same = rc.compare(a, b)
    assert not same
    assert any(line.startswith("DIFFERS") and "param prod www_root" in line for line in lines)
    assert "A: check prod-serves" in "\n".join(lines) and "B: gap: only nginx -T" in "\n".join(lines)
    lines, same = rc.compare(a, review("3", GOOD))
    assert same and lines[-1] == "every item judged alike (gap or not) in both reviews"


def test_other_evidence_for_the_same_judgement_is_shown_but_agrees():
    other = {**GOOD, "param base port": {"check": "base-serves", "observes": "the port answers on the node"}}
    lines, same = rc.compare(review("1", GOOD), review("2", other))
    assert same and any(line.startswith("OTHER EVIDENCE") and "param base port" in line for line in lines)


def test_a_review_before_the_ruling_has_no_items():
    lines, same = rc.compare({"at": "0", "verdict": "PASS"}, review("1", GOOD))
    assert not same and "predates HQ 2026-12-03 ruling 5" in lines[0]


def test_template_lists_every_item_with_an_empty_entry():
    t = rc.template("p8test", SET)
    assert list(t) == list(ITEMS) and all(v["entry"] == {} for v in t.values())
    assert json.loads(json.dumps(t)) == t


# HQ 2026-12-03 (2) ruling 4: the static form (`<class> --coverage`) judges the committed set without running anything,
# persists the item list and the verdict, and routes each gap.
@pytest.fixture
def committed(tmp_path, monkeypatch):
    import subprocess
    import phase3
    repo = tmp_path / "repo"
    (repo / "sets").mkdir(parents=True)
    path = repo / "sets" / "p8test.yml"
    path.write_text("class: p8test\n")
    for cmd in (["init", "-q"], ["add", "."], ["-c", "user.name=t", "-c", "user.email=t@t", "commit", "-qm", "x"]):
        subprocess.run(["git", "-C", str(repo), *cmd], check=True)
    monkeypatch.setattr(phase3, "REPO", repo)
    monkeypatch.setattr(phase3, "set_path", lambda cls: path)
    monkeypatch.setattr(phase3, "validate", lambda cls: ([], SET, path.read_bytes()))
    monkeypatch.setenv("P8_COVERAGE_DIR", str(tmp_path / "coverage"))
    return path


def write(tmp_path, entries):
    f = tmp_path / "cov.json"
    f.write_text(json.dumps(entries))
    return str(f)


def test_the_static_form_passes_and_persists(committed, tmp_path, capsys):
    assert rc.static_verdict("p8test", write(tmp_path, GOOD)) == 0
    out = capsys.readouterr().out
    assert out.startswith("COVERAGE PASS\nclass p8test\n") and "items 5:" in out
    (saved,) = (tmp_path / "coverage" / "p8test").glob("*.json")
    record = json.loads(saved.read_text())
    assert record["verdict"] == "PASS" and record["items"] == 5 and record["coverage_gaps"] == []
    assert record["form"].startswith("coverage (static")


def test_the_static_form_routes_each_gap(committed, tmp_path, capsys):
    entries = {**GOOD, "param prod www_root": {"gap": "only nginx -T reads the value"},
               "param base port": {"gap": "only the rendered file holds the port"},
               "branch manifests/p8test.pp:10-12": {"gap": "no check reads the RedHat key path"}}
    assert rc.static_verdict("p8test", write(tmp_path, entries)) == 1
    out = capsys.readouterr().out
    assert "gap param prod www_root -> ruling 4 queue" in out
    assert "gap param base port -> acceptance list" in out
    assert "gap branch manifests/p8test.pp:10-12 -> HQ" in out
    assert rc.table() == 0
    assert "| p8test | FAIL | 5 | 3 |" in capsys.readouterr().out


def test_the_static_form_judges_only_the_committed_set(committed, tmp_path, capsys):
    committed.write_text("class: p8test\n# an edit\n")
    assert rc.static_verdict("p8test", write(tmp_path, GOOD)) == 2
    assert "is not the committed set" in capsys.readouterr().err
    assert not (tmp_path / "coverage").exists()


def test_the_static_form_refuses_an_unfounded_file(committed, tmp_path, capsys):
    assert rc.static_verdict("p8test", write(tmp_path, {k: v for k, v in GOOD.items() if "port" not in k})) == 2
    assert "param base port: needs exactly one of" in capsys.readouterr().err
