"""approval_report.py (HQ after batch 20, item 5): the behaviour approval report, one row per done class, generated from
the recorded state only."""

import sys

import pytest

from conftest import TOOLS

sys.path.insert(0, str(TOOLS))
import approval_report  # noqa: E402
import gen_migration_order as generator  # noqa: E402


def done_classes():
    rows = generator.parse_plan()
    migrations = generator.git_migrations()
    blocked = generator.read_blocked()
    tracker = generator.read_tracker()
    owner_validated = {n for n, r in rows.items() if r.owner_validated}
    retired = generator.retired_classes(tracker, rows, blocked)
    return set(migrations) - set(blocked) - owner_validated - set(retired)


def test_one_row_per_done_class_on_the_repo():
    rows, meta = approval_report.collect()
    names = [r["class"] for r in rows]
    assert len(names) == len(set(names)), "a class appears twice"
    assert set(names) == done_classes()
    assert meta["done"] == len(names)
    text = approval_report.render(rows, meta)
    for name in names:
        assert f"\n### {name}\n" in text and f"\n| {name} | " in text


def test_local_changes_are_read_by_exact_class_cell(tmp_path):
    p = tmp_path / "local_changes.md"
    p.write_text("| # | class | change (file:line) | check | reviewer | date |\n|---|---|---|---|---|---|\n"
                 "| 7 | backup | templates/x.erb:3: the dir declared. More words here. | c | r | d |\n"
                 "| 8 | backup | manifests/y.pp: one more; then a second clause | c | r | d |\n"
                 "| 9 | puppet_backup | not backup's | c | r | d |\n"
                 "| x | backup | not a numbered row | c | r | d |\n")
    got = approval_report.local_changes(p)
    assert got["backup"] == [("7", "templates/x.erb:3: the dir declared."), ("8", "manifests/y.pp: one more;")]
    assert got["puppet_backup"] == [("9", "not backup's")]


def test_a_set_splits_into_proven_and_open_rows(tmp_path, monkeypatch):
    (tmp_path / "p8test_klass.yml").write_text(
        "class: p8test_klass\nbaseline: release-0.9.10 (cf477c6)\nfixture: defaults\n"
        "purpose: >-\n  Does a thing\n  well.\n"
        "outcomes:\n"
        "  - outcome: the thing is done\n    from: manifests/x.pp:1\n    checks: [a, b]\n"
        "  - outcome: the other thing\n    from: manifests/x.pp:2\n"
        "    uncovered: {why: no node, lifted_by: 'capability: one', evidence: e}\n"
        "checks: []\n")
    monkeypatch.setenv("P8_PHASE3_DIR", str(tmp_path))
    row = approval_report.class_row("p8test_klass", None, None, 3, ("fx", "a lift"), [("5", "a change")])
    assert row["purpose"] == "Does a thing well."
    assert row["proven"] == [{"outcome": "the thing is done", "checks": ["a", "b"]}]
    assert row["open"] == [{"outcome": "the other thing", "why": "no node", "lifted_by": "capability: one",
                            "accepted_gap": []}]
    assert row["node"] == "ubuntu" and row["prod"] == 3 and row["standin"] == ("fx", "a lift")


@pytest.mark.parametrize("cls, start", [
    ("user_lock", "to be lifted:"),
    ("node_base_desktop", "to be lifted:"),
    ("user_samba", "accepted; to be tested against the client's Zentyal server"),  # Salatiel 2026-11-27
    ("user_sysmon", "accepted; to be tested on the monitoring server at the cutover"),
    ("openvpn_domain", "accepted (Salatiel, 2026-11-27)"),
    ("letsencrypt_certificate", "stays; for Salatiel's explicit acceptance: a real lift needs a sandbox DNS zone"),
    ("network_vpn", "accepted (Salatiel, 2026-11-27)"),
    ("p8test_no_such_class", "not in HQ's lift list"),
])
def test_standin_plans_follow_hq_item_6(cls, start):
    assert approval_report.standin_plan(cls).startswith(start)


def test_check_mode_reports_a_stale_report(tmp_path, monkeypatch, capsys):
    out = tmp_path / "approval_report.md"
    monkeypatch.setattr(approval_report, "OUT", out)
    monkeypatch.setattr(approval_report, "REPO", tmp_path)
    monkeypatch.setattr(approval_report, "collect", lambda: ([], {"done": 0, "verified": 0, "owner_validated": [],
                                                                  "blocked": [], "retired": []}))
    monkeypatch.setattr(approval_report, "open_escalations", lambda: [])
    assert approval_report.main([]) == 0 and out.is_file()
    assert approval_report.main(["--check"]) == 0
    out.write_text(out.read_text() + "hand edit\n")
    assert approval_report.main(["--check"]) == 1
    assert "APPROVAL REPORT STALE" in capsys.readouterr().err
    assert approval_report.main(["--bogus"]) == 2


def test_accepted_gaps_are_listed_for_salatiels_acceptance(tmp_path, monkeypatch):
    """HQ 2026-11-23 ruling 1c: a parameter variant no production node sets is listed for Salatiel's acceptance."""
    (tmp_path / "p8test_klass.yml").write_text(
        "class: p8test_klass\nbaseline: release-0.9.10 (cf477c6)\nfixture: defaults\n"
        "purpose: >-\n  Does a thing well.\n"
        "outcomes:\n"
        "  - outcome: the strict mode refuses unknown rules\n    from: manifests/x.pp:1\n"
        "    uncovered: {why: one set holds one fixture, accepted_gap: [strict_purge], evidence: e}\n"
        "checks: []\n")
    monkeypatch.setenv("P8_PHASE3_DIR", str(tmp_path))
    row = approval_report.class_row("p8test_klass", None, None, 0, None, [])
    assert row["open"][0]["accepted_gap"] == ["strict_purge"]
    text = approval_report.render([row], {"blocked": [], "done": 1, "owner_validated": [], "retired": [], "verified": 1})
    assert "### Accepted gaps (parameter variants production does not use)" in text
    assert "- **p8test_klass** — strict_purge: the strict mode refuses unknown rules — one set holds one fixture" in text
    assert "accepted gap (production does not use strict_purge)" in text


def test_the_rename_reviews_are_summed_up_and_each_failure_named(tmp_path, monkeypatch):
    """HQ review of the behaviour suite, rulings 9-10: the report states the re-verification and lists what failed."""
    import json  # noqa: PLC0415
    for cls, verdict, selected, at in [("p8a", "PASS", "node-visible", "1"), ("p8b", "PASS", None, "2"),
                                       ("p8c", "FAIL", "random", "3")]:
        (tmp_path / "rename" / cls).mkdir(parents=True)
        (tmp_path / "rename" / cls / f"{at}.json").write_text(json.dumps(
            {"verdict": verdict, "selected": selected, "at": at,
             "checks": {"rename_only": "ok", "reverified": "ok" if verdict == "PASS" else "fail", "rerun": "ok"}}))
    (tmp_path / "esc").mkdir()
    (tmp_path / "esc" / "p8c.behaviour.md").write_text("# p8c\n")
    monkeypatch.setattr(approval_report, "ESCALATIONS", tmp_path / "esc")
    summary, fails = approval_report.rename_lines(approval_report.rename_reviews(tmp_path / "rename"),
                                                  ["p8a", "p8b", "p8c", "p8d"])
    assert summary == ["- Re-verification after the rename (HQ review of the behaviour suite, ruling 9): 3 rename reviews, "
                       "2 PASS, 1 FAIL; re-run by the reviewer: 2 (1 whose node-visible names changed, 1 drawn at "
                       "random). Not reviewed: p8d."]
    assert fails == ["- **p8c** — reverified (reviews/rename/p8c/3.json; escalations/p8c.behaviour.md)"]
    text = approval_report.render([], {"blocked": [], "done": 0, "owner_validated": [], "retired": [], "verified": 0,
                                       "rename": (summary, fails)})
    assert summary[0] in text and "### Rename reviews that did not pass (escalated per class, ruling 10)" in text
    assert approval_report.rename_lines({}, ["p8a"]) == ([], [])


def test_environment_limited_checks_are_listed_and_lifted_passes_named(tmp_path):
    """HQ 2026-11-29 rulings 1-2: the ruled environment-limited checks are listed from their single source, and the
    rename summary names the passes that lifted one."""
    import json  # noqa: PLC0415
    rulings = tmp_path / "environment_rulings.yml"
    rulings.write_text("- class: p8a\n  check: p8-check\n  reason: the uplink\n    is slow\n  ruling: HQ p8 ruling\n"
                       "  escalation: escalations/p8a.behaviour.md\n")
    lines = approval_report.environment_lines(rulings)
    assert lines == ["- **p8a** — `p8-check`: the uplink is slow (HQ p8 ruling; escalations/p8a.behaviour.md)"]
    assert approval_report.environment_lines(tmp_path / "absent.yml") == []
    (tmp_path / "rename" / "p8a").mkdir(parents=True)
    (tmp_path / "rename" / "p8a" / "1.json").write_text(json.dumps(
        {"verdict": "PASS", "selected": None, "at": "1", "environment_lifted": ["base p8-check: ..."]}))
    summary, fails = approval_report.rename_lines(approval_report.rename_reviews(tmp_path / "rename"), ["p8a"])
    assert summary[0].endswith("Of the passes, 1 with a check environment-lifted (HQ 2026-11-29 ruling 1): p8a.")
    text = approval_report.render([], {"blocked": [], "done": 0, "owner_validated": [], "retired": [], "verified": 0,
                                       "rename": (summary, fails), "environment": lines})
    assert "### Environment-limited checks (ruled; rules/environment_rulings.yml)\n\n" + lines[0] in text
    assert approval_report.rows_of(text) == []  # section headings are not class rows


def test_lift_groups_put_each_open_row_under_what_would_lift_it():
    # HQ 2026-12-01 item 5
    import approval_report as a  # noqa: PLC0415
    assert a.lift_group({"accepted_gap": ["port"], "lifted_by": ""}).startswith("Salatiel's acceptance")
    assert a.lift_group({"lifted_by": "capability: a RHEL 8 node kind in nodes.yml"}).startswith("a node kind")
    assert a.lift_group({"lifted_by": "capability: a clock-controlled cron trigger inside a phase3 run"}).startswith("a runner")
    assert a.lift_group({"lifted_by": "capability: an ACME test endpoint in the lab"}).startswith("a lab service")
    assert a.lift_group({"lifted_by": "capability: nginx composed with letsencrypt_base on the class's node"}) \
        .startswith("composing")
    assert a.lift_group({"lifted_by": "capability: something new"}) == a.OTHER_GROUP
    dec = {"gaps": {"c1": {"port": "2026-12-01"}}}
    rows = [{"class": "c1", "open": [{"accepted_gap": ["port"], "lifted_by": ""},
                                     {"accepted_gap": [], "lifted_by": "capability: a RHEL 8 node kind in nodes.yml"}]},
            {"class": "c2", "open": [{"accepted_gap": ["x"], "lifted_by": ""}]}]
    text = "\n".join(a.lift_table(rows, dec))
    assert "| Salatiel's acceptance (parameter variants production does not use) | 2 | 2 |" in text
    assert "| **total** | 3 | 2 |" in text and "accepted (1); for acceptance (1)" in text
    assert "a RHEL 8 node kind in nodes.yml (1)" in text


def test_every_recorded_open_row_has_a_lift_group():
    # standing: a new open row whose lift no group names fails here, so the table never hides it under `other`
    import approval_report as a  # noqa: PLC0415
    rows, _ = a.collect()
    other = [(r["class"], o["lifted_by"]) for r in rows for o in r["open"] if a.lift_group(o) == a.OTHER_GROUP]
    assert sum(len(r["open"]) for r in rows) > 40 and not other, other


def test_the_phase1_approval_is_shown_with_what_it_leaves_open(tmp_path, monkeypatch):
    """HQ 2026-12-01 (Salatiel's Phase 1 approval): the summary says whether Phase 1 is approved, when, and what is
    open; without a recorded approval it says Phase 1 is not approved."""
    meta = {"blocked": [], "done": 0, "owner_validated": [], "retired": [], "verified": 0}
    empty = tmp_path / "none.yml"
    empty.write_text("[]\n")
    monkeypatch.setattr(approval_report, "DECISIONS", empty)
    assert "- **Phase 1:** not approved yet (Phase 1 approval is Salatiel's)." in approval_report.render([], meta)
    dec = tmp_path / "dec.yml"
    dec.write_text("- date: 2026-12-01\n  source: s\n  phase1_approved:\n    open: [the p8test staging test]\n")
    monkeypatch.setattr(approval_report, "DECISIONS", dec)
    text = approval_report.render([], meta)
    assert "- **Phase 1: approved by Salatiel (2026-12-01).** Open: the p8test staging test." in text
    assert "not approved yet" not in text


def test_a_full_pass_approval_is_shown_with_what_it_covers_and_leaves_open(tmp_path, monkeypatch):
    """HQ 2026-12-25 (4) (Salatiel approves the full pass): the summary names the date, what was approved and what stays
    open; without a record nothing is claimed."""
    meta = {"blocked": [], "done": 0, "owner_validated": [], "retired": [], "verified": 0}
    empty = tmp_path / "none.yml"
    empty.write_text("[]\n")
    monkeypatch.setattr(approval_report, "DECISIONS", empty)
    assert "Full pass" not in approval_report.render([], meta)
    dec = tmp_path / "dec.yml"
    dec.write_text("- date: 2026-12-25\n  source: s\n  full_pass_approved:\n    what: the p8test pass\n"
                   "    open: [p8test_klass waits on a p8test zone]\n")
    monkeypatch.setattr(approval_report, "DECISIONS", dec)
    assert ("- **Full pass: approved by Salatiel (2026-12-25)** as the p8test pass. Open: p8test_klass waits on a p8test "
            "zone.") in approval_report.render([], meta)


def test_each_other_platform_gets_its_own_column_and_line(tmp_path, monkeypatch):
    # HQ 2026-12-02 ruling 4: the report shows 26.04 as its own column; a run not made there is never a pass
    (tmp_path / "p8test_klass.yml").write_text(
        "class: p8test_klass\nbaseline: release-0.9.10 (cf477c6)\nfixture: defaults\n"
        "purpose: Does a thing well enough to be judged.\n"
        "outcomes:\n  - outcome: the thing is done\n    from: manifests/x.pp:1\n    checks: [a]\n"
        "variants:\n  - {name: rhel, why: the RedHat branch on a RedHat node, node: rhel9}\n"
        "checks: []\n")
    monkeypatch.setenv("P8_PHASE3_DIR", str(tmp_path))
    row = approval_report.class_row("p8test_klass", None, None, 0, None, [])
    assert set(row["platforms"]) == {"26.04"}
    row["platforms"]["26.04"] = {"state": "pass", "detail": "rhel: not run on this platform"}
    text = approval_report.render([row], {"blocked": [], "done": 1, "owner_validated": [], "retired": [],
                                          "verified": 1})
    assert "| class | prod | node | behaviour | 26.04 | proven |" in text
    assert "- **Behaviour on 26.04:** pass — rhel: not run on this platform" in text
    assert "- Behaviour on 26.04 (its own runs and reviews; HQ 2026-12-02 ruling 4): 1 pass." in text


def test_an_open_row_lifted_by_a_planned_kind_has_its_own_group(tmp_path, monkeypatch):
    """HQ 2026-12-12 ruling 5: planned, not built kinds (ubuntu1804, ubuntu2204) lift open rows; the table names them."""
    import approval_report as a  # noqa: PLC0415
    from conftest import planned_inventory  # noqa: PLC0415
    monkeypatch.setenv("P8_NODES", planned_inventory(tmp_path))
    assert a.lift_group({"lifted_by": "future"}) == a.PLANNED_GROUP  # conftest's synthetic planned kind
    assert a.lift_group({"lifted_by": "rhel9"}) == a.OTHER_GROUP  # an active kind is not a planned one
    monkeypatch.delenv("P8_NODES")
    assert a.lift_group({"lifted_by": "ubuntu2204"}) == a.PLANNED_GROUP  # the real inventory's


def test_an_open_row_accepted_untested_has_its_own_group():
    # HQ 2026-12-13 ruling 5: mount_shares_desktop's "already mounted" path, accepted as a gap (not a parameter)
    import approval_report as a  # noqa: PLC0415
    row = {"accepted": "Salatiel, HQ 2026-12-13 ruling 5: the class is not used in production", "lifted_by": ""}
    assert a.lift_group(row) == a.ACCEPTED_GROUP
    text = "\n".join(a.lift_table([{"class": "c", "open": [{**row, "accepted_gap": []}]}], {"gaps": {}}))
    assert f"| {a.ACCEPTED_GROUP} | 1 | 1 |" in text



def test_a_confirmed_platform_is_shown_with_what_it_covers_and_leaves_open(tmp_path, monkeypatch):
    """HQ 2026-12-14 (4) (Salatiel's 26.04 confirmation): the summary names the confirmed release by its label, the
    date, the local changes and cutover rows it covers and what stays open; without a record nothing is claimed."""
    meta = {"blocked": [], "done": 0, "owner_validated": [], "retired": [], "verified": 0}
    empty = tmp_path / "none.yml"
    empty.write_text("[]\n")
    monkeypatch.setattr(approval_report, "DECISIONS", empty)
    assert "confirmed by Salatiel" not in approval_report.render([], meta)
    dec = tmp_path / "dec.yml"
    dec.write_text("- date: 2026-12-14\n  source: s\n  platform_confirmed:\n    ubuntu2604:\n"
                   "      what: a verified release of the module\n      local_changes: [29, 30, 46]\n"
                   "      cutover_rows: [5, 13]\n      open: [p8test_klass waits on a p8test zone]\n"
                   "    p8test_unknown:\n      what: a p8test release\n")
    monkeypatch.setattr(approval_report, "DECISIONS", dec)
    text = approval_report.render([], meta)
    assert ("- **26.04: confirmed by Salatiel (2026-12-14)** as a verified release of the module. Local changes: #29, "
            "#30, #46. Cutover rows (rules/documentation_list.md), instructions for the move: 5, 13. Open: p8test_klass "
            "waits on a p8test zone.") in text
    assert "- **p8test_unknown: confirmed by Salatiel (2026-12-14)** as a p8test release. Open: nothing." in text
