#!/usr/bin/env python3
"""The laptop's memory floor for lab VMs (HQ 2026-12-14 ruling 2).

  lab_memory.py check <vm>   exit 0 when <vm> runs already, or when starting it leaves the laptop's MemAvailable minus
                             the VM's memory at or above the floor; exit 1 refused (the numbers on stderr); 2 unreadable
  lab_memory.py floor        the floor in MB and how it was measured (nodes.yml `laptop`)
  lab_memory.py now          MemAvailable and swap free in MB

Every VM start of the lab goes through `check`: revert_node.sh (the node and the master), lab_vm.sh start and
lab_power.sh up. A phase3 run samples the laptop's memory while it runs (Sampler) and records the lowest MemAvailable
and swap free in its result (`laptop_memory`). P8_MEMINFO overrides /proc/meminfo (tests).
"""

from __future__ import annotations

import os
import subprocess
import sys
import threading
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import nodes  # noqa: E402


def meminfo() -> dict[str, int]:
    """/proc/meminfo's fields in MB (P8_MEMINFO overrides the file)."""
    out = {}
    for line in Path(os.environ.get("P8_MEMINFO") or "/proc/meminfo").read_text().splitlines():
        key, _, rest = line.partition(":")
        words = rest.split()
        if words and words[0].isdigit():
            out[key.strip()] = int(words[0]) // 1024
    return out


def floor() -> tuple[int, str]:
    """(floor in MB, how it was measured) from the inventory's `laptop` block."""
    laptop = nodes.load().get("laptop") or {}
    return int(laptop["memory_floor_mb"]), str(laptop.get("measured", ""))


def vm_state_and_memory(vm: str) -> tuple[str, int | None]:
    p = subprocess.run(["VBoxManage", "showvminfo", vm, "--machinereadable"], capture_output=True, text=True)
    state, mem = "", None
    for line in p.stdout.splitlines():
        key, _, value = line.partition("=")
        if key == "VMState":
            state = value.strip('"')
        elif key == "memory" and value.strip('"').isdigit():
            mem = int(value.strip('"'))
    return state, mem


def check(vm: str) -> tuple[int, str]:
    """(exit code, message): 0 the start may go ahead, 1 it would cross the floor, 2 something is unreadable."""
    state, mem = vm_state_and_memory(vm)
    if state == "running":
        return 0, f"LAB_MEMORY {vm} runs already"
    if mem is None:
        return 2, f"LAB_MEMORY cannot read the memory of VM '{vm}'"
    try:
        avail = meminfo()["MemAvailable"]
        fl, _ = floor()
    except (OSError, KeyError, ValueError) as e:
        return 2, f"LAB_MEMORY cannot read MemAvailable or the floor ({e})"
    left = avail - mem
    if left < fl:
        return 1, (f"LAB_MEMORY REFUSED: starting '{vm}' ({mem} MB) would leave {left} MB available on the laptop; the "
                   f"floor is {fl} MB (nodes.yml laptop.memory_floor_mb). Stop a lab VM the step does not need first.")
    return 0, f"LAB_MEMORY {vm}: {mem} MB, {left} MB left available (floor {fl} MB)"


class Sampler:
    """The laptop's lowest MemAvailable and swap free while a run runs, sampled every `every` seconds."""

    def __init__(self, every: float = 2.0):
        self.every, self.samples, self.min_avail, self.min_swap_free = every, 0, None, None
        self._stop = threading.Event()
        self._thread = threading.Thread(target=self._loop, daemon=True)

    def _take(self) -> None:
        try:
            m = meminfo()
        except OSError:
            return
        self.samples += 1
        for attr, key in (("min_avail", "MemAvailable"), ("min_swap_free", "SwapFree")):
            if key in m and (getattr(self, attr) is None or m[key] < getattr(self, attr)):
                setattr(self, attr, m[key])

    def _loop(self) -> None:
        while True:
            self._take()
            if self._stop.wait(self.every):
                return

    def __enter__(self) -> "Sampler":
        self._thread.start()
        return self

    def __exit__(self, *exc) -> None:
        self._stop.set()
        self._thread.join(timeout=10)
        self._take()

    def summary(self) -> dict:
        try:
            fl = floor()[0]
        except (KeyError, ValueError, SystemExit):
            fl = None
        return {"min_available_mb": self.min_avail, "min_swap_free_mb": self.min_swap_free,
                "samples": self.samples, "every_s": self.every, "floor_mb": fl}


def main(argv: list[str]) -> int:
    if argv[:1] == ["check"] and len(argv) == 2:
        rc, msg = check(argv[1])
        print(msg, file=sys.stderr if rc else sys.stdout)
        return rc
    if argv == ["floor"]:
        fl, how = floor()
        print(f"{fl} MB — {how}")
        return 0
    if argv == ["now"]:
        m = meminfo()
        print(f"MemAvailable {m.get('MemAvailable')} MB, SwapFree {m.get('SwapFree')} MB")
        return 0
    print(__doc__.strip(), file=sys.stderr)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
