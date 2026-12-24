"""The lab's hooks for the public runner: the apply hook applies only the manifest the runner built."""
import sys
from pathlib import Path

TOOLS = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(TOOLS))
sys.path.insert(1, str(TOOLS.parent))
import behaviour_lab as bl  # noqa: E402

RENDERED = "# BEGIN CODEX MANAGED (do not edit by hand)\ninclude infra_populi::backup\n# END CODEX MANAGED\n"


def test_a_manifest_the_harness_would_not_apply_is_refused(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(bl.mc, "harness", lambda *a: (0, RENDERED))
    called = []
    monkeypatch.setattr(bl.subprocess, "run", lambda *a, **k: called.append(a))
    m = tmp_path / "m.pp"
    m.write_text("include infra_populi::backup\ninclude infra_populi::other\n")
    assert bl.harness(["backup", "puppet8node", "ubuntu", str(m)]) == 1
    assert "MANIFEST DIFFERS" in capsys.readouterr().out and not called


def test_the_same_manifest_goes_to_the_harness(tmp_path, monkeypatch):
    monkeypatch.setattr(bl.mc, "harness", lambda *a: (0, RENDERED))
    runs = []

    class Done:
        returncode, stdout, stderr = 0, "GREEN: run 2 exited 0 with no change events (gate v2).\n", ""
    monkeypatch.setattr(bl.subprocess, "run", lambda args, **k: runs.append(args) or Done())
    m = tmp_path / "m.pp"
    m.write_text("# a comment\ninclude infra_populi::backup\n")
    assert bl.harness(["backup", "puppet8node", "ubuntu", str(m)]) == 0
    assert runs[0][-1] == "infra_populi::backup" and "--node" not in runs[0]


def test_a_base_run_on_a_platform_s_stand_in_applies_on_that_node(tmp_path, monkeypatch):
    # HQ 2026-12-02 ruling 4: the base run of the 26.04 pass is on ubuntu2604, not the default node
    seen = []
    monkeypatch.setattr(bl.mc, "harness", lambda cls, kind, params: seen.append(kind) or (0, RENDERED))
    runs = []

    class Done:
        returncode, stdout, stderr = 0, "GREEN: run 2 exited 0 with no change events (gate v2).\n", ""
    monkeypatch.setattr(bl.subprocess, "run", lambda args, **k: runs.append(args) or Done())
    m = tmp_path / "m.pp"
    m.write_text("include infra_populi::backup\n")
    assert bl.harness(["backup", "p8lab-ubuntu2604", "ubuntu2604", str(m)]) == 0
    assert seen == ["ubuntu2604"] and runs[0][-3:] == ["--node", "ubuntu2604", "infra_populi::backup"]


def test_the_runner_command_carries_the_platform_and_its_map(tmp_path):
    cmd, _ = bl.runner_command(tmp_path, platform="ubuntu2604")
    i = cmd.index("--platform")
    assert cmd[i + 1] == "ubuntu2604"
    assert {a for a in cmd if a.startswith("--map=")} == {"--map=ubuntu=ubuntu2604", "--map=puppetserver=puppetserver2604",
                                                         "--map=kubuntu=kubuntu2604", "--map=gnome=gnome2604",
                                                         "--map=inst2604=inst2604"}
    for default in (None, "ubuntu2404"):
        cmd, _ = bl.runner_command(tmp_path, platform=default)
        assert "--platform" not in cmd and not any(a.startswith("--map") for a in cmd)


def test_a_sets_agent_timeout_becomes_the_harness_limit(tmp_path, monkeypatch, capsys):
    # HQ 2026-12-24 B: the runner passes the set's apply.agent_timeout; the harness waits that long for each agent run
    monkeypatch.setattr(bl.mc, "harness", lambda *a: (0, RENDERED))
    envs = []

    class Done:
        returncode, stdout, stderr = 0, "GREEN: run 2 exited 0 with no change events (gate v2).\n", ""
    monkeypatch.setattr(bl.subprocess, "run", lambda args, **k: envs.append(k["env"]) or Done())
    m = tmp_path / "m.pp"
    m.write_text("include infra_populi::backup\n")
    monkeypatch.delenv("AGENT_TIMEOUT_SECONDS", raising=False)
    monkeypatch.delenv("BEHAVIOUR_AGENT_TIMEOUT", raising=False)
    assert bl.harness(["backup", "puppet8node", "ubuntu", str(m)]) == 0
    assert "AGENT_TIMEOUT_SECONDS" not in envs[-1]
    monkeypatch.setenv("BEHAVIOUR_AGENT_TIMEOUT", "2400")
    assert bl.harness(["backup", "puppet8node", "ubuntu", str(m)]) == 0
    assert envs[-1]["AGENT_TIMEOUT_SECONDS"] == "2400" and "AGENT_TIMEOUT: 2400 s" in capsys.readouterr().out
