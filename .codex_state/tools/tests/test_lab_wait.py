"""lab_wait.sh (HQ 2026-11-30 ruling 4): the one shared wait helper. It waits on the lab lock's live holder, never on a
process pattern (a hand-written `pgrep -f` loop matched its own shell and ran for up to 23 h, 2026-11-29)."""

import os
import re
import subprocess
import threading
import time

import pytest

from conftest import TOOLS

WAIT = str(TOOLS / "lab_wait.sh")


def reaped(seconds: int) -> subprocess.Popen:
    """A holder process that its parent reaps as soon as it ends, as a run's own parent does (kill -0 succeeds on a
    zombie)."""
    proc = subprocess.Popen(["sleep", str(seconds)])
    threading.Thread(target=proc.wait, daemon=True).start()
    return proc


@pytest.fixture
def lock(tmp_path):
    path = tmp_path / "lab.lock"
    env = {**os.environ, "P8_LAB_LOCK": str(path)}

    def hold(pid: int, what: str = "phase3.py run x reviewer"):
        path.write_text(f"{pid} 2026-11-30T00:00:00Z {what}\n")

    def wait(*args, timeout=30):
        return subprocess.run([WAIT, *args], capture_output=True, text=True, env=env, timeout=timeout)

    return hold, wait, path


def test_no_run_holding_the_lab_is_free_at_once(lock):
    _, wait, _ = lock
    t = time.monotonic()
    proc = wait("--appear", "0")
    # The count is whole seconds of bash's SECONDS: a slow `lab_lock.sh holder` under load can round it up by one
    # (2026-12-01: "after 1s" while the lab ran), so one second over is the tool's normal timing, not a fault.
    assert proc.returncode == 0 and re.fullmatch(r"LAB FREE after [01]s \(no run held the lab\)",
                                                 proc.stdout.splitlines()[-1]), proc.stdout
    assert time.monotonic() - t < 5


def test_it_waits_for_the_holder_to_end_and_names_it(lock):
    hold, wait, _ = lock
    run = reaped(3)
    hold(run.pid)
    proc = wait("--appear", "0", "--settle", "1", "--interval", "1")
    lines = proc.stdout.splitlines()
    assert proc.returncode == 0 and lines[0] == f"waiting for: {run.pid} 2026-11-30T00:00:00Z phase3.py run x reviewer"
    assert lines[-1].startswith("LAB FREE after ") and lines[-1].endswith("phase3.py run x reviewer)")
    assert any(l.startswith("still held after ") for l in lines)


def test_a_dead_holder_is_no_run(lock):
    hold, wait, _ = lock
    gone = subprocess.Popen(["true"])
    gone.wait()
    hold(gone.pid)
    proc = wait("--appear", "0")
    assert proc.returncode == 0 and "no run held the lab" in proc.stdout


def test_it_stops_at_its_timeout_while_the_run_goes_on(lock):
    hold, wait, _ = lock
    run = subprocess.Popen(["sleep", "30"])
    try:
        hold(run.pid)
        proc = wait("--timeout", "2", "--appear", "0")
        # it stops at the first check at or after the timeout: 2 s, or 3 s when a check under load crosses a second
        assert proc.returncode == 1 and re.match(r"LAB STILL HELD after [23]s: ", proc.stdout.splitlines()[-1]), \
            proc.stdout
    finally:
        run.kill()


def test_a_run_started_just_before_is_waited_for(lock):
    hold, wait, path = lock
    run = reaped(4)
    timer = threading.Timer(1.5, hold, args=(run.pid,))
    timer.start()
    try:
        proc = wait("--appear", "10", "--settle", "1", "--interval", "1")
    finally:
        timer.cancel()
        run.kill()
    assert proc.returncode == 0 and proc.stdout.startswith("waiting for: ") and "no run held" not in proc.stdout


def test_a_run_that_takes_the_lab_again_soon_after_is_waited_for(lock):
    # one tool's lab steps can take the lock in turn (a revert, then the harness): free for less than --settle is no end
    hold, wait, _ = lock
    first, second = reaped(2), reaped(5)
    hold(first.pid, "revert_node.sh")
    timer = threading.Timer(2.5, hold, args=(second.pid, "test_class.sh x"))
    timer.start()
    try:
        proc = wait("--appear", "0", "--settle", "3", "--interval", "1")
    finally:
        timer.cancel()
        second.kill()
    waited = [l for l in proc.stdout.splitlines() if l.startswith("waiting for: ")]
    assert proc.returncode == 0 and [l.split()[-1] for l in waited] == ["revert_node.sh", "x"], proc.stdout
    assert proc.stdout.splitlines()[-1].endswith("test_class.sh x)")


@pytest.mark.parametrize("args", [["--timeout", "600"], ["--timeout", "x"], ["--bogus"], ["--appear"], ["--settle", "-1"]])
def test_usage(lock, args):
    _, wait, _ = lock
    assert wait(*args).returncode == 2


def test_it_matches_no_process_pattern():
    text = open(WAIT).read().split("set -euo pipefail", 1)[1]
    assert "pgrep" not in text and "ps " not in text and "lab_lock.sh" in text
