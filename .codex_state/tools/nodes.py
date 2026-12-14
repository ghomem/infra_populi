#!/usr/bin/env python3
"""Lab node inventory reader (HQ 2026-11-16 item 2): the only reader of .codex_state/lab/nodes.yml.

  nodes.py validate                                  exit 0 valid, 2 invalid (problems on stderr)
  nodes.py list                                      one line per kind: kind status vm alias hostonly_ip os_family
  nodes.py kinds                                     the kind names, one per line
  nodes.py provider                                  the lab's paravirtualization provider (every lab VM, the master
                                                     included, runs on it; HQ 2026-11-24)
  nodes.py platforms                                 one line per platform: name, default or the kinds it maps
  nodes.py platform NAME                             exit 0 if NAME is a platform (HQ 2026-12-02 ruling 4), else 2;
                                                     prints `<set kind> <platform kind>` per mapped kind
  nodes.py get   [--node KIND | --class CLS] FIELD   one field of the selected node
  nodes.py env   [--node KIND | --class CLS] [--allow-planned]
                                                     shell assignments (NODE_KIND, NODE_VM, NODE_ALIAS, NODE_CERTNAME,
                                                     NODE_HOSTNAME, NODE_HOSTONLY_IP, NODE_SNAPSHOT, NODE_OS_FAMILY,
                                                     NODE_PARAVIRT: the lab's provider)
                                                     for `eval` in the shell tools

Selection: --node KIND, else (with --class) the plan row's `node` column, else P8_NODE, else `default`. A planned
node is refused unless --allow-planned (bring-up). P8_NODES overrides the inventory path (tests).
"""

from __future__ import annotations

import ipaddress
import os
import re
import shlex
import sys
from pathlib import Path

import yaml

sys.dont_write_bytecode = True
TOOLS = Path(__file__).resolve().parent
REPO = TOOLS.parents[1]
sys.path.insert(0, str(TOOLS))
import module_name  # noqa: E402
FIELDS = ("status", "vm", "alias", "certname", "hostname", "hostonly_ip", "baseline_snapshot", "os_family", "os",
          "capabilities")
CAPABILITIES = {"server", "desktop", "kde", "gnome", "rhel-subscription", "second-node", "ad-dc", "puppet-server"}
LEGACY_VMS = {"ubuntu": "ubuntu24-puppet8-Node"}  # keeps its revert_node.sh rules (HQ 2026-11-16 item 3)
MASTER_VM = "Ubuntu24-puppet8-Master"
RESERVED_IPS = {"192.168.56.1", "192.168.56.10"}  # laptop, master
# HQ 2026-11-24: VirtualBox's paravirtualization providers. Under `default` (effective kvm) the lab's guest clocks ran
# about 4650 ppm slow after one host boot and 2.45% fast after another (escalations/lab-clock.md), beyond the 500 ppm
# that ntpd and timesyncd correct; under hyperv they kept time within 11 ppm. The inventory's `paravirt_provider`
# names the one every lab VM runs on.
PARAVIRT_PROVIDERS = {"none", "default", "legacy", "minimal", "hyperv", "kvm"}
NAME = re.compile(r"[a-z][a-z0-9-]{1,30}")
ENV_KEYS = {"kind": "NODE_KIND", "vm": "NODE_VM", "alias": "NODE_ALIAS", "certname": "NODE_CERTNAME",
            "hostname": "NODE_HOSTNAME", "hostonly_ip": "NODE_HOSTONLY_IP", "baseline_snapshot": "NODE_SNAPSHOT",
            "os_family": "NODE_OS_FAMILY", "os_name": "NODE_OS_NAME", "os_release": "NODE_OS_RELEASE"}


def path() -> Path:
    return Path(os.environ.get("P8_NODES") or REPO / ".codex_state" / "lab" / "nodes.yml")


def load() -> dict:
    data = yaml.safe_load(path().read_text())
    if not isinstance(data, dict) or not isinstance(data.get("nodes"), dict):
        raise SystemExit(f"ERROR: {path()} needs a `nodes` mapping")
    return data


def problems(data: dict) -> list[str]:
    out: list[str] = []
    nodes = data["nodes"]
    if data.get("paravirt_provider") not in PARAVIRT_PROVIDERS - {"default"}:
        out.append(f"paravirt_provider {data.get('paravirt_provider')!r} must name the lab's provider, one of "
                   f"{sorted(PARAVIRT_PROVIDERS - {'default'})} (VirtualBox's effective value; HQ 2026-11-24: hyperv)")
    ips = [n.get("hostonly_ip") for n in nodes.values()]
    for name, s in (data.get("services") or {}).items():
        if not isinstance(s, dict) or set(s) != {"vm", "alias", "hostname", "hostonly_ip", "port"}:
            out.append(f"service {name}: takes vm, alias, hostname, hostonly_ip and port")
            continue
        if not str(s["vm"]).startswith("p8lab-"):
            out.append(f"service {name}: vm {s['vm']!r} is not a p8lab-* VM")
        if s["hostonly_ip"] in ips:
            out.append(f"service {name}: address {s['hostonly_ip']} is a node's")
        ips.append(s["hostonly_ip"])
    # HQ 2026-12-14 ruling 2: the laptop's memory floor for lab VM starts (lab_memory.py), with how it was measured
    laptop = data.get("laptop")
    if laptop is not None and (not isinstance(laptop, dict) or set(laptop) != {"memory_floor_mb", "measured"}
                               or not isinstance(laptop["memory_floor_mb"], int) or laptop["memory_floor_mb"] <= 0
                               or len(str(laptop["measured"])) < 40):
        out.append("laptop takes memory_floor_mb (a positive whole number of MB) and measured (how, >= 40 characters)")
    if data.get("default") not in nodes:
        out.append(f"default {data.get('default')!r} is not a node kind")
    elif nodes[data["default"]].get("status") != "active":
        out.append("the default node must be active")
    seen: dict[str, dict[str, str]] = {f: {} for f in ("vm", "alias", "certname", "hostname", "hostonly_ip")}
    for kind, n in nodes.items():
        where = f"node {kind}"
        if not NAME.fullmatch(str(kind)):
            out.append(f"{where}: kind must be a lowercase slug")
        if not isinstance(n, dict):
            out.append(f"{where}: not a mapping")
            continue
        missing = [f for f in FIELDS if f not in n]
        if missing:
            out.append(f"{where}: missing {', '.join(missing)}")
            continue
        if n["status"] not in ("active", "planned"):
            out.append(f"{where}: status must be active|planned")
        if n["status"] == "active" and not n["baseline_snapshot"]:
            out.append(f"{where}: an active node needs its baseline_snapshot")
        vm = str(n["vm"])
        if vm == MASTER_VM:
            out.append(f"{where}: the master VM is never a node")
        elif LEGACY_VMS.get(kind) != vm and not re.fullmatch(r"p8lab-[a-z0-9-]+", vm):
            out.append(f"{where}: vm {vm!r} must be named p8lab-* (only `ubuntu` keeps {LEGACY_VMS['ubuntu']})")
        try:
            ip = ipaddress.ip_address(str(n["hostonly_ip"]))
            if ip not in ipaddress.ip_network("192.168.56.0/24") or str(ip) in RESERVED_IPS:
                out.append(f"{where}: hostonly_ip {ip} must be a free address on vboxnet0 192.168.56.0/24")
        except ValueError:
            out.append(f"{where}: hostonly_ip {n['hostonly_ip']!r} is not an address")
        if n["os_family"] not in ("Debian", "RedHat"):
            out.append(f"{where}: os_family must be Debian|RedHat")
        for f in ("os_name", "os_release", "os_codename"):  # optional: the OS facts the branch sweep evaluates
            if f in n and not (isinstance(n[f], str) and n[f].strip()):
                out.append(f"{where}: {f} must be a non-empty string (quote a release: '24.04')")
        caps = n["capabilities"]
        if not isinstance(caps, list) or not caps or not set(caps) <= CAPABILITIES:
            out.append(f"{where}: capabilities must be a non-empty subset of {sorted(CAPABILITIES)}")
        for f, owners in seen.items():
            value = str(n[f])
            if value in owners:
                out.append(f"{where}: {f} {value!r} is also node {owners[value]}'s")
            owners[value] = kind
    return out + platform_problems(data)


PLATFORM_KEYS = {"default", "label", "nodes", "classes"}


def platform_problems(data: dict) -> list[str]:
    """`platforms` (HQ 2026-12-02 ruling 4): one default platform (the nodes' own kinds), and others that map a node kind
    to the kind standing in for it, of the same OS family, each stand-in used once."""
    plats, nodes = data.get("platforms"), data["nodes"]
    if plats is None:
        return []
    if not isinstance(plats, dict) or not plats:
        return ["platforms must be a mapping of platform names"]
    out = []
    defaults = [n for n, p in plats.items() if isinstance(p, dict) and p.get("default") is True]
    if len(defaults) != 1:
        out.append(f"platforms: exactly one is the default, not {len(defaults)}")
    for name, p in plats.items():
        where = f"platform {name}"
        if not NAME.fullmatch(str(name)):
            out.append(f"{where}: name must be a lowercase slug")
        if not isinstance(p, dict) or not set(p) <= PLATFORM_KEYS or not str(p.get("label", "")).strip():
            out.append(f"{where}: takes a label, and default: true or nodes")
            continue
        if p.get("default") is True:
            if "nodes" in p:
                out.append(f"{where}: the default platform runs the nodes' own kinds and maps none")
            continue
        m = p.get("nodes")
        if not isinstance(m, dict) or not m:
            out.append(f"{where}: maps at least one node kind (nodes: {{<kind>: <kind on this platform>}})")
            continue
        for src, dst in m.items():
            if src not in nodes or dst not in nodes:
                out.append(f"{where}: {src} -> {dst}: both must be node kinds")
            elif nodes[src].get("os_family") != nodes[dst].get("os_family"):
                out.append(f"{where}: {src} -> {dst}: the OS families differ")
        if len(set(m.values())) != len(m):
            out.append(f"{where}: a kind stands in for two")
        # HQ 2026-12-13 (3) ruling 3: one class's runs on this platform may take another kind for a set kind
        for cls, cm in (p.get("classes") or {}).items():
            if not isinstance(cm, dict) or not cm:
                out.append(f"{where}: classes.{cls} maps at least one node kind")
                continue
            for src, dst in cm.items():
                if src not in m:
                    out.append(f"{where}: classes.{cls}: {src} is not a kind this platform maps")
                elif dst not in nodes or nodes[dst].get("os_family") != nodes[src].get("os_family"):
                    out.append(f"{where}: classes.{cls}: {src} -> {dst}: a node kind of the same OS family")
    return out


def platform_map(data: dict, name: str | None, cls: str | None = None) -> dict | None:
    """None for the default platform (every kind is its own); else {set kind: platform kind}, a kind it does not map
    being not run there, with the class's own entries (`classes: {<class>: {<set kind>: <kind>}}`, HQ 2026-12-13 (3)
    ruling 3) over the platform's. Refuses a name the inventory does not define."""
    plats = data.get("platforms") or {}
    if name is None:
        return None
    if name not in plats:
        raise SystemExit(f"ERROR: platform {name!r} is not defined in {path()} (defined: {', '.join(plats) or 'none'})")
    p = plats[name]
    if p.get("default"):
        return None
    return {**p["nodes"], **((p.get("classes") or {}).get(cls) or {})} if cls else dict(p["nodes"])


def platform_label(data: dict, name: str | None) -> str:
    plats = data.get("platforms") or {}
    if name is None:
        name = next((n for n, p in plats.items() if p.get("default")), None)
    return str((plats.get(name) or {}).get("label") or name or "default")


def plan_node(cls: str) -> str:
    sys.path.insert(0, str(TOOLS.parent))
    import gen_migration_order as gen  # noqa: PLC0415
    row = gen.parse_plan().get(module_name.short(cls))
    return (getattr(row, "node", "") or "") if row is not None else ""


def select(data: dict, kind: str | None = None, cls: str | None = None, allow_planned: bool = False) -> dict:
    chosen = kind or (plan_node(cls) if cls else "") or os.environ.get("P8_NODE") or data["default"]
    if chosen not in data["nodes"]:
        raise SystemExit(f"ERROR: unknown node kind {chosen!r} (known: {', '.join(data['nodes'])})")
    node = {"kind": chosen, **data["nodes"][chosen]}
    if node["status"] != "active" and not allow_planned:
        raise SystemExit(f"ERROR: node {chosen} is {node['status']} (no verified baseline yet); not used by the engine")
    return node


def main(argv: list[str]) -> int:
    data = load()
    if argv == ["validate"]:
        found = problems(data)
        for p in found:
            print(f"INVALID nodes.yml: {p}", file=sys.stderr)
        if not found:
            print(f"VALID nodes.yml: {len(data['nodes'])} kinds, default {data['default']}")
        return 2 if found else 0
    found = problems(data)
    if found:
        raise SystemExit(f"ERROR: nodes.yml is invalid: {found[0]} (run nodes.py validate)")
    if argv == ["list"]:
        for kind, n in data["nodes"].items():
            print(f"{kind} {n['status']} {n['vm']} {n['alias']} {n['hostonly_ip']} {n['os_family']}")
        return 0
    if argv == ["services"]:  # name vm alias hostonly_ip port
        for name, s in (data.get("services") or {}).items():
            print(f"{name} {s['vm']} {s['alias']} {s['hostonly_ip']} {s['port']}")
        return 0
    if argv[:1] == ["service"] and len(argv) == 2:  # one service's address and port, or nothing
        s = (data.get("services") or {}).get(argv[1])
        if s:
            print(f"{s['hostonly_ip']} {s['port']}")
        return 0
    if argv == ["platforms"]:
        for name, p in (data.get("platforms") or {}).items():
            pairs = [f"{a}={b}" for a, b in (p.get("nodes") or {}).items()]
            pairs += [f"{c}:{a}={b}" for c, cm in (p.get("classes") or {}).items() for a, b in cm.items()]
            print(f"{name} {'default' if p.get('default') else ' '.join(pairs)}")
        return 0
    if argv[:1] == ["platform"] and len(argv) == 2:
        if argv[1] not in (data.get("platforms") or {}):
            print(f"ERROR: platform {argv[1]!r} is not defined", file=sys.stderr)
            return 2
        for a, b in (platform_map(data, argv[1]) or {}).items():
            print(f"{a} {b}")
        return 0
    if argv == ["kinds"]:
        print("\n".join(data["nodes"]))
        return 0
    if argv == ["provider"]:
        print(data["paravirt_provider"])
        return 0
    if argv[:1] in (["get"], ["env"]):
        cmd, rest = argv[0], argv[1:]
        kind = cls = None
        allow = "--allow-planned" in rest
        rest = [a for a in rest if a != "--allow-planned"]
        if rest[:1] == ["--node"]:
            kind, rest = rest[1], rest[2:]
        elif rest[:1] == ["--class"]:
            cls, rest = rest[1], rest[2:]
        node = select(data, kind, cls, allow_planned=allow)
        if cmd == "get":
            if len(rest) != 1 or (rest[0] not in node):
                raise SystemExit(f"ERROR: get needs one field of {', '.join(node)}")
            value = node[rest[0]]
            print(" ".join(value) if isinstance(value, list) else ("" if value is None else value))
            return 0
        if rest:
            raise SystemExit("ERROR: env takes no field")
        for field, var in ENV_KEYS.items():
            print(f"{var}={shlex.quote('' if node.get(field) is None else str(node[field]))}")
        print(f"NODE_PARAVIRT={shlex.quote(str(data['paravirt_provider']))}")
        return 0
    print(__doc__.strip(), file=sys.stderr)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
