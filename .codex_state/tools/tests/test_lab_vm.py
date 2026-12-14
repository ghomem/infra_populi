"""lab_vm.sh (HQ 2026-11-16 item 3): guarded operations on p8lab-* VMs only; a clone's source is never modified;
no start below 4 GB free; no delete. Every refusal path."""

import json

import pytest

from conftest import TOOLS

pytestmark = pytest.mark.slow

SCRIPT = str(TOOLS / "lab_vm.sh")
MASTER, NODE = "Ubuntu24-puppet8-Master", "ubuntu24-puppet8-Node"


# The .vbox shape VirtualBox 7.2 writes: the current machine's adapter 0 holds the NAT DNS flags; a snapshot's
# hardware (nested under Snapshot) never counts.
VBOX = """<?xml version="1.0"?>
<VirtualBox xmlns="http://www.virtualbox.org/" version="1.19-linux">
  <Machine name="{name}">
    <Snapshot name="old"><Hardware><Network><Adapter slot="0"><NAT>{snap_dns}</NAT></Adapter></Network></Hardware></Snapshot>
    <Hardware><Network>
      <Adapter slot="0" enabled="true" type="82540EM"><NAT localhost-reachable="true">{dns}</NAT></Adapter>
      <Adapter slot="1" enabled="true" type="82540EM"><HostOnlyInterface name="vboxnet0"/></Adapter>
    </Network></Hardware>
  </Machine>
</VirtualBox>
"""
RESOLVER_ON = '<DNS use-host-resolver="true"/>'


def vbox_file(tmp_path, name, dns=RESOLVER_ON, snap_dns=""):
    path = tmp_path / f"{name}.vbox"
    path.write_text(VBOX.format(name=name, dns=dns, snap_dns=snap_dns))
    return path


@pytest.fixture
def vms(lab, tmp_path):
    lab.world["vms"].update({
        "RHEL9": {"state": "poweroff", "memory": 4096, "snapshots": [{"name": "clean", "uuid": "u-c"}],
                  "config": {"ostype": "RedHat_64"}},
        "kubuntu-desktop": {"state": "running", "memory": 4096, "snapshots": [{"name": "fresh", "uuid": "u-f"}]},
        "p8lab-rhel9": {"state": "poweroff", "memory": 4096, "snapshots": [{"name": "P8LAB_BASE", "uuid": "u-b"}],
                        "config": {"nic1": "nat", "nic2": "hostonly", "hostonlyadapter2": "vboxnet0",
                                   "CfgFile": str(vbox_file(tmp_path, "p8lab-rhel9"))}},
        "p8lab-busy": {"state": "running", "memory": 2048, "snapshots": []},
    })
    meminfo = tmp_path / "meminfo"

    class V:
        def run(self, *args, free_mb=1048576, **env):
            meminfo.write_text(f"MemTotal: 32000000 kB\nMemAvailable: {free_mb * 1024} kB\n")
            return lab.run([SCRIPT, *args], env={"P8_MEMINFO": str(meminfo), "ACPI_TIMEOUT_SECONDS": "6", **env})

        def mutating(self):
            return [c for c in lab.calls("VBoxManage") if c[1] not in ("showvminfo", "list")
                    and not (c[1] == "snapshot" and c[3] == "list")]
    return V()


def refused(proc, text):
    assert proc.returncode == 1 and "LAB_VM REFUSED" in proc.stderr and text in proc.stderr, proc.stderr
    return True


# ---- clone
def test_clone_from_a_powered_off_source_leaves_the_source_unchanged(vms, lab):
    proc = vms.run("clone", "RHEL9", "p8lab-rhel9b")
    assert proc.returncode == 0 and "source unchanged" in proc.stdout, proc.stderr
    assert "p8lab-rhel9b" in lab.state()["vms"] and lab.state()["vms"]["RHEL9"]["state"] == "poweroff"
    assert [c[1] for c in vms.mutating()] == ["clonevm", "modifyvm"]
    # HQ 2026-11-24: every clone gets the lab's paravirt provider (nodes.yml), whatever its source had
    assert vms.mutating()[1] == ["VBoxManage", "modifyvm", "p8lab-rhel9b", "--paravirtprovider", "hyperv"]
    assert lab.state()["vms"]["p8lab-rhel9b"]["config"]["paravirtprovider"] == "hyperv"
    assert "paravirt provider hyperv" in proc.stdout


def test_clone_from_a_named_snapshot_of_a_running_source(vms, lab):
    proc = vms.run("clone", "kubuntu-desktop", "p8lab-kubuntu", "--snapshot", "fresh")
    assert proc.returncode == 0, proc.stderr
    clone = vms.mutating()[0]
    assert clone[1:3] == ["clonevm", "kubuntu-desktop"] and "--snapshot" in clone and "fresh" in clone


@pytest.mark.parametrize("args, text", [
    (("clone", "RHEL9", "rhel9-copy"), "the clone must be named p8lab-*"),
    (("clone", MASTER, "p8lab-master"), "the master is never a clone source"),
    (("clone", "nope", "p8lab-x"), "no source VM named 'nope'"),
    (("clone", "RHEL9", "p8lab-rhel9"), "already exists"),
    (("clone", "kubuntu-desktop", "p8lab-k"), "clone a powered-off source or one of its snapshots"),
    (("clone", "RHEL9", "p8lab-x", "--snapshot", "missing"), "has no snapshot 'missing'"),
])
def test_clone_refusals_change_nothing(vms, args, text):
    assert refused(vms.run(*args), text)
    assert vms.mutating() == []


# ---- every verb is p8lab-* only
@pytest.mark.parametrize("args", [
    ("modify", NODE, "--memory", "4096"), ("modify", MASTER, "--memory", "4096"), ("start", "RHEL9"),
    ("stop", NODE), ("stop", MASTER, "--hard"), ("snapshot", NODE, "take", "X"), ("snapshot", MASTER, "restore", "X"),
    ("modify", "kubuntu-desktop", "--cpus", "2"), ("pause", NODE, "60"), ("pause", MASTER, "60"),
])
def test_non_lab_vms_are_refused_for_every_verb(vms, args):
    assert refused(vms.run(*args), "acts on p8lab-* VMs only")
    assert vms.mutating() == []


@pytest.mark.parametrize("flag", ["--paravirtprovider", "--paravirt-provider"])
def test_modify_keeps_the_lab_paravirt_provider(vms, flag):
    # HQ 2026-11-24: a lab VM stays on the lab's provider; under the default (kvm) one its clock drifted
    for other in ("kvm", "default", "none"):
        assert refused(vms.run("modify", "p8lab-rhel9", flag, other), "is not the lab's 'hyperv'")
    assert vms.mutating() == []
    assert vms.run("modify", "p8lab-rhel9", flag, "hyperv").returncode == 0


def test_modify_only_powered_off_and_names_stay_p8lab(vms):
    assert refused(vms.run("modify", "p8lab-busy", "--memory", "4096"), "modify a powered-off VM only")
    assert refused(vms.run("modify", "p8lab-rhel9", "--name", "rhel"), "--name must stay p8lab-*")
    assert vms.mutating() == []
    assert vms.run("modify", "p8lab-rhel9", "--nic1", "nat").returncode == 0
    assert vms.mutating()[0][1:3] == ["modifyvm", "p8lab-rhel9"]


def test_start_keeps_the_laptops_memory_floor(vms, tmp_path):
    # HQ 2026-12-14 ruling 2: the floor is the inventory's (lab_memory.py); here a test inventory's 4096 MB
    from conftest import inventory_with_floor
    inv = str(inventory_with_floor(tmp_path, 4096))
    assert refused(vms.run("start", "p8lab-rhel9", free_mb=8000, P8_NODES=inv), "would leave 3904 MB available")
    assert vms.mutating() == []
    proc = vms.run("start", "p8lab-rhel9", free_mb=8192, P8_NODES=inv)
    assert proc.returncode == 0 and "4096 MB left available" in proc.stdout
    assert vms.mutating()[0][1:3] == ["startvm", "p8lab-rhel9"]



# HQ NAT review G: a p8lab VM starts only on the lab network (NIC1 NAT + host resolver, NIC2 host-only vboxnet0).
@pytest.mark.parametrize("change, text", [
    ({"nic1": "bridged"}, "NIC1 is not NAT"),
    ({"nic2": "none"}, "NIC2 is not host-only on vboxnet0"),
    ({"hostonlyadapter2": "vboxnet1"}, "NIC2 is not host-only on vboxnet0"),
    ({"dns": ""}, "does not use the host resolver"),
    ({"dns": "", "snap_dns": RESOLVER_ON}, "does not use the host resolver"),  # only a snapshot has it: not enough
    ({"CfgFile": "/nonexistent/p8lab-rhel9.vbox"}, "unreadable"),
])
def test_start_requires_the_lab_network(vms, lab, tmp_path, change, text):
    config = lab.world["vms"]["p8lab-rhel9"]["config"]
    if "dns" in change:
        config["CfgFile"] = str(vbox_file(tmp_path, "p8lab-rhel9", dns=change.pop("dns"),
                                          snap_dns=change.pop("snap_dns", "")))
    config.update(change)
    assert refused(vms.run("start", "p8lab-rhel9"), text)
    assert vms.mutating() == []

def test_stop_acpi_then_hard(vms, lab):
    lab.world["acpi_works"] = False
    assert refused(vms.run("stop", "p8lab-busy"), "did not power off within")
    proc = vms.run("stop", "p8lab-busy", "--hard")
    assert proc.returncode == 0 and lab.state()["vms"]["p8lab-busy"]["state"] == "poweroff"


@pytest.mark.parametrize("opts", [["--natpf1", "p8tmpssh,tcp,127.0.0.1,2222,,22"], ["--memory", "4096", "--natpf2", "x,tcp,,2200,,22"]])
def test_modify_refuses_a_new_port_forward(vms, opts):
    # HQ 2026-11-17 batch-8 ruling 9: Incus holds 127.0.0.1:2222; first contact goes over the host-only lease
    assert refused(vms.run("modify", "p8lab-rhel9", *opts), "no NAT port forwards on lab VMs")
    assert vms.mutating() == []


def test_modify_may_remove_a_port_forward(vms):
    assert vms.run("modify", "p8lab-rhel9", "--natpf1", "delete", "p8tmpssh").returncode == 0
    assert vms.mutating()[0][1:] == ["modifyvm", "p8lab-rhel9", "--natpf1", "delete", "p8tmpssh"]


def test_pause_pauses_a_running_lab_vm_then_resumes_it(vms, lab):
    proc = vms.run("pause", "p8lab-busy", "120")
    assert proc.returncode == 0 and "paused p8lab-busy for 120s and resumed it" in proc.stdout
    ops = [c[1:4] for c in vms.mutating()]
    assert ops == [["controlvm", "p8lab-busy", "pause"], ["controlvm", "p8lab-busy", "resume"]]
    assert ["sleep", "120"] in lab.calls("sleep")


@pytest.mark.parametrize("args,text", [
    (("pause", "p8lab-rhel9", "60"), "pause a running VM only"),
    (("pause", "p8lab-busy", "0"), "between 1 and 3600"),
    (("pause", "p8lab-busy", "3601"), "between 1 and 3600"),
])
def test_pause_refusals_change_nothing(vms, args, text):
    assert refused(vms.run(*args), text)
    assert vms.mutating() == []


def test_snapshots_offline_only_and_no_delete(vms, lab):
    assert refused(vms.run("snapshot", "p8lab-busy", "take", "S1"), "offline only")
    assert refused(vms.run("snapshot", "p8lab-rhel9", "take", "P8LAB_BASE"), "already has a snapshot")
    assert refused(vms.run("snapshot", "p8lab-rhel9", "restore", "nope"), "has no snapshot 'nope'")
    assert refused(vms.run("snapshot", "p8lab-rhel9", "delete", "P8LAB_BASE"), "deleting a snapshot stays Salatiel's")
    assert refused(vms.run("snapshot", "p8lab-rhel9", "take", "bad name;rm"), "must match")
    assert vms.mutating() == []
    assert vms.run("snapshot", "p8lab-rhel9", "take", "P8LAB_BASE_v2", "--description", "d").returncode == 0
    assert vms.run("snapshot", "p8lab-rhel9", "restore", "P8LAB_BASE").returncode == 0


def test_there_is_no_delete(vms):
    for verb in ("delete", "unregistervm"):
        assert refused(vms.run(verb, "p8lab-rhel9"), "deleting a VM stays Salatiel's")
    assert vms.mutating() == []


def test_settings_allow_the_script_and_deny_raw_mutating_vboxmanage():
    settings = json.loads((TOOLS.parents[1] / ".claude" / "settings.json").read_text())["permissions"]
    assert "Bash(.codex_state/tools/lab_vm.sh *)" in settings["allow"]
    for verb in ("clonevm *", "createvm *", "startvm *", "controlvm *", "modifyvm *", "unregistervm *",
                 "snapshot * take*", "snapshot * restore*", "snapshot * delete*"):
        assert f"Bash(VBoxManage {verb})" in settings["deny"], verb
    assert not any(a.startswith("Bash(VBoxManage") and a.split()[1] not in ("list", "showvminfo", "snapshot")
                   for a in settings["allow"])


# ---- create (HQ 2026-12-01 rulings on the 26.04 plan, ruling 3): a planned kind, fresh from a cloud image, with
# clone's guards: p8lab-* only, never over an existing VM, the image verified and never modified, the lab's provider
# and network, no port forward
@pytest.fixture
def image(tmp_path, lab, monkeypatch):
    import hashlib
    from conftest import planned_inventory
    img = tmp_path / "ubuntu-cloudimg-amd64.vmdk"
    img.write_bytes(b"p8test cloud image")
    key = tmp_path / "lab.pub"
    key.write_text("ssh-ed25519 AAAAC3NzaC1lZDI1NTE5AAAAIP8testP8testP8testP8testP8testP8testP8te p8test\n")
    lab.world["vbox_dir"] = str(tmp_path / "vbox")
    nodes = planned_inventory(tmp_path)

    class I:
        path, sha, keyfile = str(img), hashlib.sha256(img.read_bytes()).hexdigest(), str(key)

        def create(self, *extra, kind="future", sha=None, env=None):
            return lab.run([SCRIPT, "create", kind, "--image", self.path, "--sha256", sha or self.sha,
                            "--user", "p8test", "--ssh-key", self.keyfile, *extra],
                           env={"P8_NODES": nodes, **(env or {})})
    return I()


def test_create_builds_the_planned_kind_from_the_verified_image(image, lab, tmp_path):
    proc = image.create("--memory", "4096", "--cpus", "2", "--disk-gb", "20")
    assert proc.returncode == 0, proc.stderr
    assert "LAB_VM created p8lab-future (kind future)" in proc.stdout and "unchanged" in proc.stdout
    calls = [c for c in lab.calls("VBoxManage") if c[1] not in ("showvminfo", "list")]
    assert [c[1] for c in calls] == ["createvm", "modifyvm", "clonemedium", "closemedium", "modifymedium",
                                     "storagectl", "storageattach", "storageattach"]
    modify = calls[1]
    for pair in (("--paravirtprovider", "hyperv"), ("--nic1", "nat"), ("--natdnshostresolver1", "on"),
                 ("--nic2", "hostonly"), ("--hostonlyadapter2", "vboxnet0"), ("--memory", "4096")):
        assert modify[modify.index(pair[0]) + 1] == pair[1]
    assert not any(a.startswith("--natpf") for a in modify)  # no port forward
    vmdir = tmp_path / "vbox" / "p8lab-future"
    assert modify[modify.index("--uartmode1") + 1:modify.index("--uartmode1") + 3] == ["file", str(vmdir / "console.log")]
    # the image is copied, never attached: the disk is the VDI, the second port the seed
    assert calls[2][2:5] == ["disk", image.path, str(vmdir / "p8lab-future.vdi")]
    attached = [c[c.index("--medium") + 1] for c in calls if c[1] == "storageattach"]
    assert attached == [str(vmdir / "p8lab-future.vdi"), str(vmdir / "seed.iso")] and image.path not in attached
    assert calls[4][calls[4].index("--resize") + 1] == str(20 * 1024)
    # the seed: the inventory's hostname and address, the user with the key and no password, MACs as set
    seed = vmdir / "seed"
    user_data = (seed / "user-data").read_text()
    assert "hostname: p8lab-future" in user_data and "- name: p8test" in user_data and "lock_passwd: true" in user_data
    assert "ssh_pwauth: false" in user_data and "p8test'" in user_data
    net = (seed / "network-config").read_text()
    assert "addresses: [192.168.56.29/24]" in net
    mac2 = modify[modify.index("--macaddress2") + 1]
    assert f"macaddress: '{':'.join(mac2[i:i + 2] for i in range(0, 12, 2)).lower()}'" in net
    assert mac2.upper().startswith("080027")
    gen = lab.calls("genisoimage")[0]
    assert gen[gen.index("-volid") + 1] == "cidata"


@pytest.mark.parametrize("change, text", [
    (dict(kind="ubuntu"), "is active; create builds a planned kind only"),
    (dict(kind="nosuchkind"), "is not a node kind"),
    (dict(sha="0" * 64), "not the published"),
    (dict(sha="XYZ"), "64 lowercase hex"),
])
def test_create_refusals_change_nothing(image, lab, change, text):
    assert refused(image.create(**change), text)
    assert not [c for c in lab.calls("VBoxManage") if c[1] not in ("showvminfo", "list")]


@pytest.mark.parametrize("extra, text", [
    (("--memory", "512"), "--memory must be"), (("--cpus", "16"), "--cpus must be"),
    (("--disk-gb", "5"), "--disk-gb must be"), (("--bogus", "1"), ""),
])
def test_create_refuses_out_of_range_sizes(image, lab, extra, text):
    proc = image.create(*extra)
    assert proc.returncode in (1, 2) and text in proc.stderr
    assert not [c for c in lab.calls("VBoxManage") if c[1] not in ("showvminfo", "list")]


def test_create_refuses_an_existing_vm_a_bad_image_or_key(image, lab, tmp_path):
    lab.world["vms"]["p8lab-future"] = {"state": "poweroff", "memory": 2048, "snapshots": []}
    assert refused(image.create(), "already exists")
    del lab.world["vms"]["p8lab-future"]
    qcow = tmp_path / "x.img"
    qcow.write_bytes(b"x")
    image.path = str(qcow)
    assert refused(image.create(), "must be an existing .vmdk")
    image.path = str(tmp_path / "ubuntu-cloudimg-amd64.vmdk")
    (tmp_path / "two.pub").write_text("ssh-ed25519 AAAA a\nssh-ed25519 BBBB b\n")
    image.keyfile = str(tmp_path / "two.pub")
    assert refused(image.create(), "one public key")
    assert not [c for c in lab.calls("VBoxManage") if c[1] not in ("showvminfo", "list")]


def test_create_stops_when_the_image_changes_under_it(image, lab):
    lab.world["clonemedium_touches_source"] = True
    proc = image.create()
    assert proc.returncode == 3 and "changed during the create" in proc.stderr
