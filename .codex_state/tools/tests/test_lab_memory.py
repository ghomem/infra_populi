"""HQ 2026-12-14 ruling 2: no lab VM starts below the laptop's measured memory floor (lab_memory.py), and a run records
the laptop's lowest available memory."""
import subprocess
import sys

import yaml

from conftest import TOOLS, inventory_with_floor

sys.path.insert(0, str(TOOLS))
import lab_memory  # noqa: E402
import nodes  # noqa: E402

SCRIPT = str(TOOLS / "lab_memory.py")


def run(lab, tmp_path, avail_mb, *args, floor=4096):
    meminfo = tmp_path / "meminfo_case"
    meminfo.write_text(f"MemTotal: 32000000 kB\nMemAvailable: {avail_mb * 1024} kB\nSwapFree: 2048 kB\n")
    return lab.run(["python3", SCRIPT, *args],
                   env={"P8_MEMINFO": str(meminfo), "P8_NODES": str(inventory_with_floor(tmp_path, floor))})


def test_a_start_that_would_cross_the_floor_is_refused_with_the_numbers(lab, tmp_path):
    lab.world["vms"]["p8lab-x"] = {"state": "poweroff", "memory": 4096}
    proc = run(lab, tmp_path, 8000, "check", "p8lab-x")
    assert proc.returncode == 1
    assert "starting 'p8lab-x' (4096 MB) would leave 3904 MB available" in proc.stderr and "floor is 4096 MB" in proc.stderr


def test_a_start_that_keeps_the_floor_goes_ahead(lab, tmp_path):
    lab.world["vms"]["p8lab-x"] = {"state": "poweroff", "memory": 4096}
    proc = run(lab, tmp_path, 8192, "check", "p8lab-x")
    assert proc.returncode == 0 and "4096 MB left available (floor 4096 MB)" in proc.stdout


def test_a_running_vm_needs_no_memory(lab, tmp_path):
    lab.world["vms"]["p8lab-x"] = {"state": "running", "memory": 4096}
    assert run(lab, tmp_path, 100, "check", "p8lab-x").returncode == 0


def test_an_unknown_vm_or_a_missing_floor_is_unreadable_never_a_go(lab, tmp_path):
    assert run(lab, tmp_path, 100000, "check", "p8lab-nosuch").returncode == 2
    lab.world["vms"]["p8lab-x"] = {"state": "poweroff", "memory": 1024}
    data = yaml.safe_load(inventory_with_floor(tmp_path, 1).read_text())
    del data["laptop"]
    inv = tmp_path / "no_floor.yml"
    inv.write_text(yaml.safe_dump(data))
    meminfo = tmp_path / "m"
    meminfo.write_text("MemAvailable: 104857600 kB\n")
    proc = lab.run(["python3", SCRIPT, "check", "p8lab-x"], env={"P8_MEMINFO": str(meminfo), "P8_NODES": str(inv)})
    assert proc.returncode == 2 and "cannot read" in proc.stderr


def test_the_sampler_keeps_the_lowest_available_memory_and_swap(tmp_path, monkeypatch):
    meminfo = tmp_path / "meminfo"
    monkeypatch.setenv("P8_MEMINFO", str(meminfo))
    monkeypatch.setenv("P8_NODES", str(inventory_with_floor(tmp_path, 3000)))
    meminfo.write_text("MemAvailable: 8388608 kB\nSwapFree: 524288 kB\n")
    s = lab_memory.Sampler(every=60)
    s._take()
    meminfo.write_text("MemAvailable: 2097152 kB\nSwapFree: 1024 kB\n")
    s._take()
    meminfo.write_text("MemAvailable: 4194304 kB\nSwapFree: 4096 kB\n")
    s._take()
    assert s.summary() == {"min_available_mb": 2048, "min_swap_free_mb": 1, "samples": 3, "every_s": 60,
                           "floor_mb": 3000}


def test_the_inventory_names_a_measured_floor():
    # the real inventory: a floor, and how it was measured (HQ 2026-12-14 ruling 2: "measure and record")
    data = nodes.load()
    assert nodes.problems(data) == []
    assert data["laptop"]["memory_floor_mb"] > 0 and len(data["laptop"]["measured"]) >= 40


def test_a_malformed_laptop_block_is_invalid():
    data = nodes.load()
    for bad in ({"memory_floor_mb": "6 GB", "measured": "x" * 50}, {"memory_floor_mb": 6000, "measured": "short"},
                {"memory_floor_mb": 6000}, "6000"):
        data["laptop"] = bad
        assert any(p.startswith("laptop takes") for p in nodes.problems(data)), bad


def test_every_lab_vm_start_goes_through_the_floor():
    # the four starters of a lab VM call lab_memory.py check before VBoxManage startvm
    for tool in ("revert_node.sh", "lab_vm.sh", "lab_power.sh"):
        text = (TOOLS / tool).read_text()
        assert "lab_memory.py" in text, tool
    rv = (TOOLS / "revert_node.sh").read_text()
    assert rv.index('memory_ok "$MASTER_VM"') < rv.index('VBoxManage startvm "$MASTER_VM"')
    assert rv.index('memory_ok "$NODE_VM"') < rv.index('VBoxManage startvm "$NODE_VM"')
    out = subprocess.run(["grep", "-l", "startvm", *map(str, TOOLS.glob("*.sh")), *map(str, TOOLS.glob("*.py"))],
                         capture_output=True, text=True).stdout.split()
    starters = {p.rsplit("/", 1)[-1] for p in out} - {"lab_memory.py"}
    # snapshot_master.sh restarts the master it shut down for the snapshot, as it was (no new VM, no new memory)
    assert starters <= {"revert_node.sh", "lab_vm.sh", "lab_power.sh", "snapshot_master.sh"}, starters
