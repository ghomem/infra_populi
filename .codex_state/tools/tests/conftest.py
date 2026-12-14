"""Shared fixture: a fake lab (stub VBoxManage/ssh/scp/rsync/sleep) for testing the shell tools.

The stubs read and update one JSON "world" file and append every invocation to calls.jsonl, so a
test can both script the lab's answers and assert on exactly what a tool asked the lab to do.
No test ever touches a real VM, the master or the node.
"""

import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

TOOLS = Path(__file__).resolve().parents[1]
# HQ 2026-12-14 ruling 2: on the advisor laptop /tmp is a tmpfs (RAM). A full run's tmp_path trees took 4.9 GB there and
# pytest keeps the last three runs', so two full runs held 9.8 GB of RAM beside the lab's VMs (the 2026-12-14 memory
# stop). The tests' temporary root is on disk; the pre-commit hook also keeps only failed tests' directories.
TEMPROOT = Path.home() / ".cache" / "infra_populi" / "pytest-tmp"
if not os.environ.get("PYTEST_DEBUG_TEMPROOT"):
    TEMPROOT.mkdir(parents=True, exist_ok=True)
    os.environ["PYTEST_DEBUG_TEMPROOT"] = str(TEMPROOT)
BOOT_ID = "0f1e2d3c-4b5a-6978-8796-a5b4c3d2e1f0"

STUB = r'''#!/usr/bin/env python3
import json, os, re, sys
sys.dont_write_bytecode = True
name = os.path.basename(sys.argv[0])
world_path = os.environ["FAKE_WORLD"]
with open(world_path) as f:
    world = json.load(f)
with open(os.environ["FAKE_CALLS"], "a") as f:
    f.write(json.dumps([name] + sys.argv[1:]) + "\n")
args = sys.argv[1:]

def save():
    # atomic: a stub or test reading the world while it is rewritten never sees a half-written file
    tmp = f"{world_path}.{os.getpid()}.tmp"
    with open(tmp, "w") as f:
        json.dump(world, f)
    os.replace(tmp, world_path)

if name == "VBoxManage":
    vms = world["vms"]
    if args[:1] == ["showvminfo"]:
        vm = vms.get(args[1])
        if vm is None:
            sys.exit(1)
        print(f'VMState="{vm["state"]}"')
        print(f'CurrentSnapshotName="{vm.get("snapshot", "")}"')
        print(f'memory={vm.get("memory", 2048)}')
        for key, value in sorted(vm.get("config", {}).items()):
            print(f'{key}="{value}"')
        if "effparavirtprovider" not in vm.get("config", {}):  # HQ 2026-11-24: the lab's provider unless a test sets one
            print(f'effparavirtprovider="{vm.get("config", {}).get("paravirtprovider", "hyperv")}"')
    elif args[:1] == ["controlvm"] and args[2] == "poweroff":
        vms[args[1]]["state"] = "poweroff"; save()
    elif args[:1] == ["snapshot"] and args[2] == "restore":
        if not world.get("restore_ignores_name"):
            vms[args[1]]["snapshot"] = args[3]
        save()
    elif args[:1] == ["startvm"]:
        vms[args[1]]["state"] = "running"; save()
    elif args[:2] == ["list", "runningvms"]:  # lab_sleep_guard.sh
        for name, vm in sorted(vms.items()):
            if vm["state"] == "running":
                print(f'"{name}" {{00000000-0000-0000-0000-{abs(hash(name)) % 10**12:012d}}}')
    elif args[:1] == ["controlvm"] and args[2] == "acpipowerbutton":
        if world.get("acpi_works", True):
            vms[args[1]]["state"] = "poweroff"; save()
    elif args[:1] == ["snapshot"] and args[2] == "list":
        for i, snap in enumerate(vms[args[1]].get("snapshots", [])):
            suffix = "" if i == 0 else "-" + "-".join(["1"] * i)
            print(f'SnapshotName{suffix}="{snap["name"]}"')
            print(f'SnapshotUUID{suffix}="{snap["uuid"]}"')
    elif args[:1] == ["snapshot"] and args[2] == "take":
        vm = vms[args[1]]
        if vm["state"] != "poweroff" and world.get("require_offline_take", True):
            print("take while running", file=sys.stderr); sys.exit(1)
        vm.setdefault("snapshots", []).append({"name": args[3], "uuid": f"uuid-{len(vm['snapshots']) + 1}"})
        vm["last_description"] = args[args.index("--description") + 1] if "--description" in args else ""
        save()
    elif args[:1] == ["clonevm"]:
        src = vms[args[1]]
        name = args[args.index("--name") + 1]
        vms[name] = {"state": "poweroff", "snapshots": [], "memory": src.get("memory", 2048),
                     "config": dict(src.get("config", {}))}
        save()
    elif args[:1] == ["createvm"]:  # lab_vm.sh create: registers an empty VM in world["vbox_dir"]/<name>/
        name = args[args.index("--name") + 1]
        d = os.path.join(world["vbox_dir"], name)
        os.makedirs(d, exist_ok=True)
        vms[name] = {"state": "poweroff", "snapshots": [], "memory": 1024,
                     "config": {"CfgFile": os.path.join(d, name + ".vbox")}}
        save()
    elif args[:2] == ["clonemedium", "disk"]:  # the copy appears; a test may make the source change under it
        open(args[3], "w").close()
        if world.get("clonemedium_touches_source"):
            with open(args[2], "a") as f:
                f.write("changed")
    elif args[:1] == ["modifyvm"]:
        vm = vms[args[1]]
        opts = args[2:]
        for i in range(0, len(opts) - 1, 2):
            vm.setdefault("config", {})[opts[i].lstrip("-")] = opts[i + 1]
        save()
    elif args[:1] == ["snapshot"] and args[2] == "showvminfo":
        snap = next((x for x in vms[args[1]].get("snapshots", []) if x["name"] == args[3]), None)
        if snap is None or "--machinereadable" in args:  # VirtualBox 7.2: `snapshot showvminfo` has no --machinereadable
            sys.exit(1)
        print(f'SnapshotUUID="{snap["uuid"]}"')
    sys.exit(0)

if name == "pgrep":
    busy = world.get("busy", "")
    if busy:
        print(busy)
        sys.exit(0)
    sys.exit(1)

if name in ("ssh", "scp", "rsync"):
    line = " ".join(args)
    stdin = sys.stdin.read() if world.get("read_stdin") and not sys.stdin.isatty() else ""
    if stdin:  # what the tool sent on stdin (runner scripts), in call order, for tests that check the sequence
        with open(os.environ["FAKE_CALLS"] + ".stdin", "a") as f:
            f.write(json.dumps([name, line, stdin]) + "\n")
    for rule in world.get(name, []):
        if re.search(rule["match"], line + "\n" + stdin, re.S):
            if "clock" in rule:  # clock_check.py: this host's `date -u +%s.%N`, off by rule["clock"] seconds
                import time; print(f"{time.time() + rule['clock']:.9f}"); sys.exit(0)
            seq = rule.get("outputs")
            if seq:  # successive calls consume successive outputs
                idx = rule.setdefault("_i", 0)
                rule["_i"] = min(idx + 1, len(seq) - 1)
                save()
                out = seq[idx]
                if out.get("sleep"):
                    import time; time.sleep(out["sleep"])
                sys.stdout.write(out.get("stdout", ""))
                sys.exit(out.get("rc", 0))
            sys.stdout.write(rule.get("stdout", ""))
            sys.exit(rule.get("rc", 0))
    sys.exit(world.get(name + "_default_rc", 0))

sys.exit(0)  # sleep and anything else: instant success
'''


PLENTY_MEMINFO = "MemTotal: 1073741824 kB\nMemAvailable: 1073741824 kB\nSwapTotal: 524284 kB\nSwapFree: 524284 kB\n"


def inventory_with_floor(tmp_path: Path, floor_mb: int) -> Path:
    """The real inventory with the laptop's memory floor set to `floor_mb` (HQ 2026-12-14 ruling 2), for P8_NODES."""
    import yaml
    data = yaml.safe_load((TOOLS.parent / "lab" / "nodes.yml").read_text())
    data["laptop"] = {"memory_floor_mb": floor_mb, "measured": "a test inventory: the floor the test names, not measured"}
    path = tmp_path / "nodes_floor.yml"
    path.write_text(yaml.safe_dump(data, sort_keys=False))
    return path


class FakeLab:
    def __init__(self, root: Path):
        self.root = root
        self.bin = root / "bin"
        self.bin.mkdir()
        self.world_path = root / "world.json"
        self.calls_path = root / "calls.jsonl"
        self.calls_path.write_text("")
        # HQ 2026-12-14 ruling 2: every VM start checks the laptop's memory floor; the fake laptop has plenty, so only the
        # floor's own tests (which pass their own meminfo) meet it
        self.meminfo = root / "meminfo"
        self.meminfo.write_text(PLENTY_MEMINFO)
        for name in ("VBoxManage", "ssh", "scp", "rsync", "sleep", "pgrep", "genisoimage"):
            path = self.bin / name
            path.write_text(STUB)
            path.chmod(0o755)
        # logind's systemd-inhibit (2026-11-17 sleep inhibitor): log the call, then run the command after the options
        inhibit = self.bin / "systemd-inhibit"
        inhibit.write_text('#!/usr/bin/env bash\nprintf "%s\\n" "$*" >> "$(dirname "$0")/../inhibit.log"\n'
                           'while [[ "${1:-}" == --* ]]; do shift; done\nexec "$@"\n')
        inhibit.chmod(0o755)
        self.world = {
            "vms": {
                "ubuntu24-puppet8-Node": {"state": "running", "snapshot": "P8NODE_BASELINE_GREEN_v6"},
                "Ubuntu24-puppet8-Master": {"state": "running", "snapshot": "P8MASTER_BASELINE_GREEN"},
            },
            "ssh": [
                {"match": r"systemctl is-active puppetserver", "stdout": "active\n"},
                {"match": r"puppet8node hostname$", "stdout": "puppet8node\n"},
                # revert_node.sh --node-state: boot ID, last_run_summary sha256 (HQ batch-3 acceptance item 1)
                {"match": r"random/boot_id", "stdout": BOOT_ID + "\nabsent\n"},
                # revert_node.sh's internet check before the apt refresh (2026-11-16)
                {"match": r"ip -4 route show default",
                 "stdout": "default via 10.0.2.2 dev enp0s3 proto dhcp src 10.0.2.15 metric 100\n"},
                # revert_node.sh's NIC1 NAT asserts (lab-network-nat.md step 5)
                {"match": r"ip -4 -br addr",
                 "stdout": "lo               UNKNOWN        127.0.0.1/8\nenp0s3           UP             10.0.2.15/24\n"
                           "enp0s8           UP             192.168.56.20/24\n"},
                # revert_node.sh's post-restore host-only asserts (lab-network plan step 9)
                {"match": r"SSH_CONNECTION", "stdout": "192.168.56.1 51234 192.168.56.20 22\n"},
                {"match": r"ip -br addr", "stdout": "enp0s8           UP             192.168.56.20/24\n"},
                {"match": r"getent hosts puppet8master\.example\.com",
                 "stdout": "192.168.56.10   puppet8master.example.com puppet8master\n"},
                # clock_check.py (HQ 2026-11-17 batch-8 ruling 4): every host's clock agrees with the laptop's
                {"match": r"date -u \+%s\.%N", "clock": 0},
                # test_class.sh's between-runs gate: the node's clock after run 1 and after run 2
                {"match": r"date \+%s$", "stdout": "1795000000\n"},
                # revert_node.sh's boot wait (HQ 2026-12-13 ruling 3): the restored node has finished booting
                {"match": r"systemctl is-system-running --wait", "stdout": "running\n"},
            ],
        }

    def save(self):
        tmp = self.world_path.with_name(f"{self.world_path.name}.{os.getpid()}.tmp")
        tmp.write_text(json.dumps(self.world))
        os.replace(tmp, self.world_path)  # atomic, as the stubs' own save()

    def run(self, argv, **kw):
        self.save()
        env = {k: v for k, v in os.environ.items() if k != "P8_NO_SLEEP_INHIBIT"}  # its stub systemd-inhibit
        env.update({
            "PATH": f"{self.bin}:{env['PATH']}",
            "FAKE_WORLD": str(self.world_path),
            "FAKE_CALLS": str(self.calls_path),
            "PYTHONDONTWRITEBYTECODE": "1",
            # never write GREEN stamps or metrics events into the real repo's logs from a stub run
            "P8_GREEN_DIR": str(self.root / "green"),
            "P8_METRICS_DIR": str(self.root / "metrics"),
            "P8_SSH_CONTROL_DIR": str(self.root / "ssh-cm"),
            "P8_REVERT_RECORD": str(self.root / "node_revert.json"),
            "P8_LAB_LOCK": str(self.root / "lab.lock"),
            "P8_SLEEP_GUARD_PID": str(self.root / "sleep_guard.pid"),
            "P8_SLEEP_GUARD_POLL": "0.2",
            "P8_NO_SLEEP_GUARD": "1",  # no tool under test starts a guard; test_lab_sleep_guard.py clears it
            "P8_MEMINFO": str(self.meminfo),
        })
        env.update(kw.pop("env", {}))
        return subprocess.run(argv, capture_output=True, text=True, env=env, timeout=60,
                              stdin=subprocess.DEVNULL, **kw)

    def calls(self, name=None, clock=False):
        """What the tool under test asked the lab to do. clock_check.py's `date` probes (the lab lock's and the
        revert's own clock check, HQ 2026-11-17 batch-8 ruling 4) are left out unless clock=True."""
        out = [json.loads(line) for line in self.calls_path.read_text().splitlines() if line]
        return [c for c in out if (name is None or c[0] == name)
                and (clock or not (c[0] == "ssh" and c[-1] == "date -u +%s.%N"))]

    def state(self):
        return json.loads(self.world_path.read_text())


@pytest.fixture
def lab(tmp_path):
    return FakeLab(tmp_path)


sys.dont_write_bytecode = True


@pytest.fixture(autouse=True)
def isolated_logs(tmp_path, monkeypatch):
    """No test, in-process or subprocess, writes GREEN stamps or metrics events into the real repo's logs."""
    monkeypatch.setenv("P8_GREEN_DIR", str(tmp_path / "iso_green"))
    monkeypatch.setenv("P8_METRICS_DIR", str(tmp_path / "iso_metrics"))
    monkeypatch.setenv("P8_RUNS_FILE", str(tmp_path / "iso_runs" / "metrics.jsonl"))
    monkeypatch.setenv("P8_REVERT_RECORD", str(tmp_path / "iso_reverts" / "node_revert.json"))
    monkeypatch.setenv("P8_LAB_LOCK", str(tmp_path / "iso_lock" / "lab.lock"))
    monkeypatch.delenv("P8_LAB_LOCKED", raising=False)
    meminfo = tmp_path / "iso_meminfo"
    meminfo.write_text(PLENTY_MEMINFO)
    monkeypatch.setenv("P8_MEMINFO", str(meminfo))  # HQ 2026-12-14 ruling 2: never the laptop's real memory
    monkeypatch.setenv("P8_NO_SLEEP_INHIBIT", "1")  # no real logind inhibitor from a test; FakeLab.run re-enables it
    # 2026-11-24 (HQ, resume on mains power, ruling 1): no test reads the laptop's real battery or writes the real
    # guard and idle state. On battery below 25% a guard inside a test read /sys/class/power_supply, ran its (stub)
    # lab down and held the test's lock, so the commit hook failed; it also appended to the real battery_down.log.
    supply = tmp_path / "iso_power_supply"
    for name, files in (("AC", {"type": "Mains", "online": "1"}),
                        ("BAT0", {"type": "Battery", "status": "Full", "capacity": "100"})):
        (supply / name).mkdir(parents=True)
        for key, value in files.items():
            (supply / name / key).write_text(value + "\n")
    monkeypatch.setenv("P8_POWER_SUPPLY", str(supply))
    monkeypatch.setenv("P8_BATTERY_LOG", str(tmp_path / "iso_guard" / "battery_down.log"))
    monkeypatch.setenv("P8_SLEEP_GUARD_PID", str(tmp_path / "iso_guard" / "sleep_guard.pid"))
    monkeypatch.setenv("P8_IDLE_DIR", str(tmp_path / "iso_idle"))



def pytest_configure(config):
    config.addinivalue_line("markers", "slow: clones, stub-lab harness runs; full suite only (pre-commit runs the rest)")
    config.addinivalue_line("markers", "repo_state: checks the live repo's consistency; full suite only")


PLANNED_KIND = "future"


def with_planned_kind(data: dict) -> dict:
    """The inventory plus one synthetic PLANNED kind (2026-11-18: every real kind is active since the master-role node's
    bring-up, so the tests of the planned-node rules bring their own)."""
    data["nodes"][PLANNED_KIND] = {
        "status": "planned", "vm": "p8lab-future", "alias": "p8lab-future", "certname": "p8lab-future",
        "hostname": "p8lab-future", "hostonly_ip": "192.168.56.29", "baseline_snapshot": None,
        "os_family": "Debian", "os": "a node not brought up yet (test fixture)", "capabilities": ["server"]}
    return data


def planned_inventory(tmp_path) -> str:
    """Path of a nodes.yml: the real inventory plus the synthetic planned kind (for P8_NODES)."""
    import yaml
    data = with_planned_kind(yaml.safe_load((TOOLS.parent / "lab" / "nodes.yml").read_text()))
    path = tmp_path / "nodes-planned.yml"
    path.write_text(yaml.safe_dump(data))
    return str(path)
