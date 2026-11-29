"""The reviewer's rename mode (HQ review of the behaviour suite, ruling 9), on a synthetic repository: the class's diff
is the rename only, its run after the rename is green and identical check for check to the run reviewed before, and
the re-run selection is every class whose node-visible names change plus a seeded 15% of the rest."""
import json
import shutil
import subprocess
import sys

import pytest

from conftest import TOOLS

MANIFESTS = {
    "a": "class puppet_infrastructure::a {\n  include puppet_infrastructure::b\n}\n",  # references only
    "b": "class puppet_infrastructure::b {\n  file { '/etc/p8test/puppet_infrastructure.conf': ensure => file }\n}\n",
    "c": "class puppet_infrastructure::c (\n  $localdir = lookup('filesystem::localdir'),\n) {\n}\n",
}


def git(repo, *args):
    return subprocess.run(["git", "-C", str(repo), "-c", "user.email=p8test@example.invalid", "-c",
                           "user.name=p8test", *args], capture_output=True, text=True, check=True).stdout


def result(at, role, passed=True, green=True):
    return {"class": "a", "role": role, "at": at, "valid": True, "outcome": "ALL_PASS" if passed else "FINDINGS",
            "apply": {"green": green}, "clean": [{"id": "x", "ok": True}],
            "applied": [{"id": "x", "passed": passed}]}


@pytest.fixture
def repo(tmp_path):
    r = tmp_path / "repo"
    (r / "manifests").mkdir(parents=True)
    for c, text in MANIFESTS.items():
        (r / "manifests" / f"{c}.pp").write_text(text)
    (r / "spec" / "behaviour" / "checks").mkdir(parents=True)
    for c in MANIFESTS:
        (r / "spec" / "behaviour" / "checks" / f"{c}.yml").write_text(f"class: {c}\nchecks: []\n")
    (r / "spec" / "behaviour" / "probe_helpers.sh").write_text("")
    (r / "metadata.json").write_text(json.dumps({"name": "puppet_infrastructure", "version": "0.9.4"}) + "\n")
    (r / ".codex_state" / "rules").mkdir(parents=True)
    shutil.copy(TOOLS.parent / "rules" / "rename_scope.txt", r / ".codex_state" / "rules")
    (r / ".codex_state" / "tools").mkdir()
    for t in ("rename_module.py", "rename_check.py", "rename_review.py", "behaviour_sample.py"):
        shutil.copy(TOOLS / t, r / ".codex_state" / "tools")
    subprocess.run(["git", "init", "-q", str(r)], check=True)
    git(r, "add", "-A")
    git(r, "commit", "-q", "-m", "before")
    git(r, "tag", "pre-rename")
    return r


def renamed(r, extra=None):
    subprocess.run([sys.executable, str(r / ".codex_state/tools/rename_module.py"), "apply", "infra_populi"],
                   check=True, capture_output=True)
    if extra:
        extra(r)
    git(r, "add", "-A")
    git(r, "commit", "-q", "-m", "P2: rename module to infra_populi")


def write(r, run):
    d = r / ".codex_state" / "checks" / "results" / "a"
    d.mkdir(parents=True, exist_ok=True)
    (d / f"{run['at']}-{run['role']}.json").write_text(json.dumps(run))


def review(r, *args):
    return subprocess.run([sys.executable, str(r / ".codex_state/tools/rename_review.py"), *args],
                          capture_output=True, text=True)


def test_selection_is_every_node_visible_class(repo):
    renamed(repo)
    out = review(repo, "selection").stdout
    assert "node-visible (2): b c" in out and "random 15% of the rest (0):" in out


def test_a_renamed_class_reverified_identically_passes(repo):
    renamed(repo)
    write(repo, result("20000101T000000Z", "reviewer"))
    write(repo, result("29990101T000000Z", "author"))
    p = review(repo, "verdict", "a", "--evidence", "diff renamed only; run identical")
    assert p.returncode == 0 and "VERDICT PASS" in p.stdout, p.stdout + p.stderr
    rec = json.loads(next((repo / ".codex_state" / "reviews" / "rename" / "a").glob("*.json")).read_text())
    assert rec["checks"] == {"rename_only": "ok", "reverified": "ok"} and rec["selected"] is None


def test_a_change_beyond_the_rename_fails(repo):
    renamed(repo, lambda r: (r / "manifests" / "a.pp").write_text((r / "manifests" / "a.pp").read_text() + "# x\n"))
    write(repo, result("20000101T000000Z", "reviewer"))
    write(repo, result("29990101T000000Z", "author"))
    out = review(repo, "check", "a").stdout
    assert "rename_only: fail" in out and "manifests/a.pp: not the rename of its old content" in out


@pytest.mark.parametrize("after, why", [
    (result("29990101T000000Z", "author", passed=False), "applied x: before True, after False"),
    (result("29990101T000000Z", "author", green=False), "apply NOT green"),
])
def test_a_reverification_that_differs_or_is_not_green_fails(repo, after, why):
    renamed(repo)
    write(repo, result("20000101T000000Z", "reviewer"))
    write(repo, after)
    out = review(repo, "check", "a").stdout
    assert "reverified: fail" in out and why in out, out


def test_no_run_after_the_rename_fails(repo):
    renamed(repo)
    write(repo, result("20000101T000000Z", "reviewer"))
    assert "no author run after the rename" in review(repo, "check", "a").stdout


def changed_set(r):
    """The set changed after the rename (HQ 2026-11-27 items 1-8): a check added and committed."""
    p = r / "spec" / "behaviour" / "checks" / "a.yml"
    p.write_text(p.read_text() + "# a new check\n")
    git(r, "add", "-A")
    git(r, "commit", "-q", "-m", "P8: a new check")
    return p


def run_with(at, role, ids):
    return {**result(at, role), "applied": [{"id": i, "passed": ok} for i, ok in ids]}


def test_a_set_changed_after_the_rename_needs_its_own_review_of_the_set_as_it_stands(repo):
    import hashlib
    renamed(repo)
    p = changed_set(repo)
    write(repo, result("20000101T000000Z", "reviewer"))
    write(repo, run_with("29990101T000000Z", "author", [("x", True), ("y", True)]))
    out = review(repo, "check", "a").stdout
    assert "reverified: fail" in out and "need a phase 3 review PASS of the set as it stands" in out, out
    d = repo / ".codex_state" / "checks" / "reviews" / "a"
    d.mkdir(parents=True)
    (d / "29990101T000001Z.json").write_text(json.dumps({"at": "29990101T000001Z", "verdict": "PASS",
                                                         "check_file_sha256": hashlib.sha256(p.read_bytes()).hexdigest()}))
    out = review(repo, "check", "a").stdout
    assert "reverified: ok" in out and "passed phase 3 review 29990101T000001Z" in out, out


def test_a_changed_set_still_keeps_the_verdicts_of_the_checks_it_held(repo):
    import hashlib
    renamed(repo)
    p = changed_set(repo)
    write(repo, result("20000101T000000Z", "reviewer"))
    write(repo, run_with("29990101T000000Z", "author", [("x", False), ("y", True)]))
    d = repo / ".codex_state" / "checks" / "reviews" / "a"
    d.mkdir(parents=True)
    (d / "29990101T000001Z.json").write_text(json.dumps({"at": "29990101T000001Z", "verdict": "PASS",
                                                         "check_file_sha256": hashlib.sha256(p.read_bytes()).hexdigest()}))
    out = review(repo, "check", "a").stdout
    assert "reverified: fail" in out and "applied x: before True, after False" in out, out


def environment_ruled(r, check="x"):
    (r / ".codex_state" / "rules" / "environment_rulings.yml").write_text(
        f"- class: a\n  check: {check}\n  reason: the uplink\n  ruling: HQ p8test ruling\n  escalation: escalations/a.md\n")


def test_a_ruled_environment_failure_that_passes_after_the_rename_is_no_difference(repo):
    # HQ 2026-11-29 rulings on the rename re-verification, ruling 1
    renamed(repo)
    before = result("20000101T000000Z", "reviewer", passed=False)
    before["applied"][0]["action"] = {"rc": 124}
    after = result("29990101T000000Z", "author")
    after["applied"][0]["action"] = {"rc": 0}
    write(repo, before)
    write(repo, after)
    assert "reverified: fail" in review(repo, "check", "a").stdout  # no ruling recorded: a difference
    environment_ruled(repo)
    p = review(repo, "verdict", "a", "--evidence", "diff renamed only; the ruled check passes now")
    assert p.returncode == 0 and "VERDICT PASS (1 environment-lifted check(s), HQ 2026-11-29 ruling 1)" in p.stdout, p.stdout
    rec = json.loads(next((repo / ".codex_state" / "reviews" / "rename" / "a").glob("*.json")).read_text())
    assert rec["checks"]["reverified"] == "ok"
    assert len(rec["environment_lifted"]) == 1 and "base x: failed before the rename for a recorded environment " \
        "reason (HQ p8test ruling; escalations/a.md) and passes after" in rec["environment_lifted"][0]


@pytest.mark.parametrize("ruled, before, after", [
    ("x", True, False),   # the other direction: a ruled check that now fails is a difference like any other
    ("other", False, True),  # a ruling for another check lifts nothing
])
def test_only_the_ruled_check_failing_before_and_passing_after_is_lifted(repo, ruled, before, after):
    renamed(repo)
    write(repo, result("20000101T000000Z", "reviewer", passed=before))
    write(repo, result("29990101T000000Z", "author", passed=after))
    environment_ruled(repo, ruled)
    out = review(repo, "check", "a").stdout
    assert "reverified: fail" in out and "environment reason" not in out, out


def test_a_lifted_check_leaves_any_other_difference_standing(repo):
    renamed(repo)
    before = result("20000101T000000Z", "reviewer", passed=False)
    after = result("29990101T000000Z", "author")
    before["applied"].append({"id": "y", "passed": True})
    after["applied"].append({"id": "y", "passed": False})
    after["outcome"] = "FINDINGS"
    write(repo, before)
    write(repo, after)
    environment_ruled(repo)
    out = review(repo, "check", "a").stdout
    assert "reverified: fail" in out and "applied y: before True, after False" in out and "base x: failed before" in out
