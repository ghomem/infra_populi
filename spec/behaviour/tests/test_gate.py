"""The apply gate, one code path for the runner and any harness that calls it (`python3 -m behaviour.gate`)."""
import json
import subprocess
import sys
from pathlib import Path

SUITE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(SUITE / "lib"))
from behaviour import gate as g  # noqa: E402

APPLIED = "Notice: Applied catalog in 3.10 seconds\n"
CHANGE = "Notice: /Stage[main]/X/File[/etc/p8test]/ensure: created\n"


def cli(runs, expected=(), platform=None):
    data = {"runs": [{"rc": rc, "out": out} for rc, out in runs], "expected": list(expected)}
    if platform:
        data["platform"] = platform
    p = subprocess.run([sys.executable, "-m", "behaviour.gate"], cwd=SUITE / "lib", capture_output=True, text=True,
                       input=json.dumps(data))
    return p.returncode, json.loads(p.stdout)


def test_a_clean_second_run_is_green():
    rc, v = cli([(2, CHANGE + APPLIED), (0, APPLIED)])
    assert rc == 0 and v["green"] and v["reason"] == "" and v["expected_hits"] == 0


def test_an_error_in_either_run_fails_even_with_exit_0():
    err = "\x1b[1;31mError: /Stage[main]/X/Exec[e]/unless: Check \"x\" exceeded timeout\x1b[0m\n"
    for runs in ([(2, err + CHANGE + APPLIED), (0, APPLIED)], [(2, CHANGE + APPLIED), (0, err + APPLIED)]):
        rc, v = cli(runs)
        assert rc == 1 and v["reason"] == "a run logged an error" and v["errors"]


def test_a_change_only_the_report_shows_is_an_event():
    rc, v = cli([(2, CHANGE), (2, APPLIED + "CHANGED Notify[debug note]\n")])
    assert rc == 1 and v["unexpected"] == [g.SILENT + "Notify[debug note]"]
    rc, v = cli([(2, CHANGE), (2, APPLIED + "CHANGED Notify[debug note]\n")], ["Notify[debug *]"])
    assert rc == 0 and v["expected_hits"] == 1


def test_a_change_on_the_console_and_in_the_report_counts_once():
    apt = "Notice: /Stage[main]/Apt::Update/Exec[apt_update]/returns: executed successfully\n"
    rc, v = cli([(2, CHANGE), (2, apt + APPLIED + "CHANGED Exec[apt_update]\n")], ["Exec[apt_update]"])
    assert rc == 0 and v["expected_hits"] == 1


def test_a_plugin_file_changed_outside_the_catalog_still_counts():
    plug = "Notice: /File[/opt/puppetlabs/puppet/cache/lib/facter/x.rb]/content: defined content as '{sha256}ab'\n"
    rc, v = cli([(2, CHANGE), (2, plug + APPLIED)])
    assert rc == 1 and v["unexpected"]


def test_exit_2_needs_an_expected_event_and_other_exits_fail():
    assert cli([(2, CHANGE), (2, APPLIED)])[1]["reason"].startswith("run 2 exited 2 with no change event")
    assert cli([(2, CHANGE), (6, APPLIED)])[1]["reason"].startswith("run 2 exited 6")
    assert cli([(4, CHANGE), (0, APPLIED)])[1]["reason"] == "run 1 failed (exit 4)"


def test_bad_input_is_exit_2():
    p = subprocess.run([sys.executable, "-m", "behaviour.gate"], cwd=SUITE / "lib", capture_output=True, text=True,
                       input="{}")
    assert p.returncode == 2 and not json.loads(p.stdout)["green"]


# HQ 2026-12-12 ruling 1: first-run convergence, a platform-qualified expected ref
SITE = ("Notice: /Stage[main]/X/Concat[/etc/nginx/sites-available/s.conf]/File[/etc/nginx/sites-available/s.conf]/content:"
        " content changed\n")
QUALIFIED = ["ubuntu2604:File[/etc/nginx/sites-available/s.conf]"]


def test_a_platform_ref_allows_nothing_on_another_platform():
    for platform in (None, "ubuntu2404"):
        rc, v = cli([(2, CHANGE + APPLIED), (2, SITE + APPLIED)], QUALIFIED, platform)
        assert rc == 1 and not v["green"] and v["reason"] == "run 2 still applied changes (not idempotent)"
        assert not v["needs_run3"]


def test_on_its_platform_a_converging_run_2_asks_for_run_3():
    rc, v = cli([(2, CHANGE + APPLIED), (2, SITE + APPLIED)], QUALIFIED, "ubuntu2604")
    assert rc == 1 and not v["green"] and v["needs_run3"] and v["expected_hits"] == 1
    assert v["converging"] and "run 3 must be clean" in v["reason"]


def test_a_clean_run_3_makes_the_convergence_green():
    rc, v = cli([(2, CHANGE + APPLIED), (2, SITE + APPLIED), (0, APPLIED)], QUALIFIED, "ubuntu2604")
    assert rc == 0 and v["green"] and v["run3"] == {"rc": 0, "events": 0}


def test_a_run_3_that_changes_the_same_resource_again_fails():
    rc, v = cli([(2, CHANGE + APPLIED), (2, SITE + APPLIED), (2, SITE + APPLIED)], QUALIFIED, "ubuntu2604")
    assert rc == 1 and not v["green"]
    assert v["reason"] == "run 3 still applied changes (first-run convergence did not settle)"


def test_run_3_may_show_only_the_unqualified_expected_events():
    apt = "Notice: /Stage[main]/Apt::Update/Exec[apt_update]/returns: executed successfully\n"
    expected = QUALIFIED + ["Exec[apt_update]"]
    rc, v = cli([(2, CHANGE + APPLIED), (2, SITE + apt + APPLIED), (2, apt + APPLIED)], expected, "ubuntu2604")
    assert rc == 0 and v["green"]


def test_an_unqualified_ref_needs_no_run_3():
    rc, v = cli([(2, CHANGE + APPLIED), (2, SITE + APPLIED)], ["File[/etc/nginx/sites-available/s.conf]"],
                "ubuntu2604")
    assert rc == 0 and v["green"] and not v["needs_run3"]


def test_four_runs_are_bad_input():
    rc, v = cli([(2, APPLIED)] * 4)
    assert rc == 2 and not v["green"]


# A file content diff as `puppet agent -t` prints it (colour on), whose lines stand for a secret: the record's tail
# withholds it.
KEY_DIFF = ("\x1b[mNotice: /Stage[main]/X/File[/etc/p8test/k.pem]/content: \n"
            "--- /etc/p8test/k.pem\t2026-12-26 10:00:00.000000000 +0000\n"
            "+++ /tmp/puppet-file20261226-1-abc\t2026-12-26 10:01:00.000000000 +0000\n"
            "@@ -1 +1,3 @@\n"
            "-p8test-placeholder\n"
            "+p8test-secret-first\n"
            "+p8test-secret-middle\n"
            "+p8test-secret-last\n"
            "\\ No newline at end of file\x1b[0m\n"
            "\x1b[mNotice: /Stage[main]/X/File[/etc/p8test/k.pem]/content: content changed '{sha256}aa' to '{sha256}bb'"
            "\x1b[0m\n")


def test_the_tail_withholds_a_file_diff_and_keeps_the_notices():
    r = g.agent_result(0, KEY_DIFF + APPLIED + "AGENT_RC=2\n")
    assert "p8test-secret" not in r["tail"] and "placeholder" not in r["tail"]
    assert "[diff of 8 lines withheld]" in r["tail"]
    assert "content changed '{sha256}aa' to '{sha256}bb'" in r["tail"] and "Applied catalog" in r["tail"]
    assert r["rc"] == 2 and len(r["events"]) == 2  # the events are the notices, as before


def test_output_without_a_diff_is_kept_as_it_is():
    out = CHANGE + "--- not a diff header\n" + APPLIED + "AGENT_RC=2\n"
    assert g.withhold_diffs(out) == out and g.agent_result(0, out)["tail"] == out
