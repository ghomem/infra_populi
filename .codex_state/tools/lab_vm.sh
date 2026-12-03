#!/usr/bin/env bash
# ---------------------------------------------------------------------------
# TRACKED TOOLING (HQ 2026-11-16 item 3). Guarded VM operations for NEW lab VMs, the counterpart of
# snapshot_master.sh: it acts ONLY on VMs named p8lab-*. Raw mutating VBoxManage stays denied; the master and
# ubuntu24-puppet8-Node keep their own rules (snapshot_master.sh, revert_node.sh).
#
#   lab_vm.sh clone <source> <p8lab-name> [--snapshot <source snapshot>]
#       full clone of an existing VM into a new p8lab-* VM. The source is never modified: it must be powered off,
#       or be cloned from one of its named snapshots; its configuration and snapshot list are compared before and
#       after. Never the master as a source. The clone gets the lab's paravirt provider (nodes.yml, HQ 2026-11-24).
#   lab_vm.sh create <kind> --image <cloud image .vmdk> --sha256 <hex> --user <name> --ssh-key <public key file>
#                    [--memory MB] [--cpus N] [--disk-gb G]
#       a new VM for a PLANNED kind of the node inventory, built fresh from a cloud image (HQ 2026-12-01 rulings on
#       the 26.04 plan, ruling 3). The image is verified against its published sha256 before and after and is never
#       attached or written: the VM's disk is a VDI copy of it, resized. The VM gets the lab network (NIC1 NAT with
#       the host resolver, NIC2 host-only vboxnet0), the lab's paravirt provider, its serial console in a file beside
#       the VM (console.log: cloud-init prints the SSH host keys there; first_contact.py --console reads them) and a
#       cloud-init NoCloud seed (seed/ and seed.iso beside the VM: the kind's hostname, its host-only address from the
#       inventory, the user with that public key and sudo; no password). No port forward.
#   lab_vm.sh modify <p8lab-name> <modifyvm options...>   powered-off VM only; a --name must stay p8lab-*; no NAT
#                                    port forward may be added (--natpfN delete only; first contact: first_contact.py);
#                                    a paravirt provider other than the lab's is refused
#   lab_vm.sh start <p8lab-name>     headless; refused if it would leave under 4 GB free on the laptop
#                                    (MemAvailable minus the VM's memory), or unless the VM has the lab network:
#                                    NIC1 NAT with the host resolver, NIC2 host-only vboxnet0 (HQ NAT review G)
#   lab_vm.sh stop <p8lab-name> [--hard]   ACPI with a timeout (default), or a hard poweroff
#   lab_vm.sh pause <p8lab-name> <seconds>  pause a running VM for 1-3600 s, then resume it (resumed on any exit): what a
#                                    laptop suspend does to a VM, for testing a guest's clock recovery (HQ 2026-11-17)
#   lab_vm.sh snapshot <p8lab-name> take <NAME> [--description TEXT]   powered-off VM only (offline snapshots)
#   lab_vm.sh snapshot <p8lab-name> restore <NAME>                      powered-off VM only
#
# There is no delete: deleting a VM or a baseline snapshot stays Salatiel's. Exit 0 done, 1 refused (nothing
# changed), 2 usage. P8_MEMINFO overrides /proc/meminfo (tests).
# ---------------------------------------------------------------------------
set -euo pipefail

readonly MASTER_VM="Ubuntu24-puppet8-Master"
readonly MIN_FREE_MB=4096
readonly ACPI_TIMEOUT_SECONDS="${ACPI_TIMEOUT_SECONDS:-180}"
MEMINFO="${P8_MEMINFO:-/proc/meminfo}"
TOOLS_DIR="$(cd "$(dirname "$(readlink -f "$0")")" && pwd)"
# HQ 2026-11-24: the lab's paravirtualization provider (nodes.yml `paravirt_provider`), set on every clone.
lab_provider() { python3 "${TOOLS_DIR}/nodes.py" provider; }

refuse() { echo "LAB_VM REFUSED: $*" >&2; exit 1; }
usage() { sed -n '5,32p' "$0" | sed 's/^# \{0,1\}//' >&2; exit 2; }

lab_name() { [[ "$1" =~ ^p8lab-[a-z0-9][a-z0-9-]{0,40}$ ]]; }
vm_exists() { VBoxManage showvminfo "$1" --machinereadable >/dev/null 2>&1; }
vm_state() { VBoxManage showvminfo "$1" --machinereadable | sed -n 's/^VMState="\(.*\)"$/\1/p'; }
vm_memory_mb() { VBoxManage showvminfo "$1" --machinereadable | sed -n 's/^memory=\([0-9]*\)$/\1/p'; }
snapshot_names() { VBoxManage snapshot "$1" list --machinereadable 2>/dev/null | sed -n 's/^SnapshotName[-0-9]*="\(.*\)"$/\1/p'; }
has_snapshot() { snapshot_names "$1" | grep -qxF "$2"; }
# The source's identity for the never-modified check: its configuration (minus run-time state) and snapshots.
fingerprint() {
  { VBoxManage showvminfo "$1" --machinereadable | grep -vE '^(VMState|VMStateChangeTime|GuestOSType|SessionName|SessionPid)=' || true
    snapshot_names "$1"; } | sha256sum | cut -d' ' -f1
}
target() {
  lab_name "$1" || refuse "'$1' is not a p8lab-* VM; lab_vm.sh acts on p8lab-* VMs only"
  vm_exists "$1" || refuse "no VM named '$1'"
}
# HQ NAT review G: every lab VM runs on the lab network, NIC1 VirtualBox NAT with the host resolver
# (natdnshostresolver1 on) and NIC2 host-only on vboxnet0. showvminfo does not print the host-resolver flag, so it is
# read from the VM's .vbox file: the current machine's adapter 0, not a snapshot's. Prints what is wrong.
lab_network_problem() {
  local info cfg
  info="$(VBoxManage showvminfo "$1" --machinereadable)"
  grep -qx 'nic1="nat"' <<<"$info" || { echo "NIC1 is not NAT"; return 0; }
  { grep -qx 'nic2="hostonly"' <<<"$info" && grep -qx 'hostonlyadapter2="vboxnet0"' <<<"$info"; } ||
    { echo "NIC2 is not host-only on vboxnet0"; return 0; }
  cfg="$(sed -n 's/^CfgFile="\(.*\)"$/\1/p' <<<"$info")"
  python3 - "$cfg" <<'PY' 2>/dev/null || echo "NIC1 NAT does not use the host resolver (natdnshostresolver1 on), or ${cfg:-the .vbox file} is unreadable"
import sys
import xml.etree.ElementTree as ET
dns = ET.parse(sys.argv[1]).getroot().find("./{*}Machine/{*}Hardware/{*}Network/{*}Adapter[@slot='0']/{*}NAT/{*}DNS")
sys.exit(0 if dns is not None and dns.get("use-host-resolver") == "true" else 1)
PY
}
powered_off() { [[ "$(vm_state "$1")" == "poweroff" || "$(vm_state "$1")" == "aborted" ]]; }
file_sha256() { sha256sum "$1" | cut -d' ' -f1; }
in_range() { [[ "$1" =~ ^[0-9]+$ ]] && (($1 >= $2 && $1 <= $3)); }
# A VirtualBox MAC (08:00:27 prefix) as VBoxManage takes it (12 hex digits, no colons).
new_mac() { printf '080027%06X' "$(( (RANDOM << 9 ^ RANDOM) & 0xFFFFFF ))"; }
colon_mac() { sed 's/../&:/g; s/:$//' <<<"${1,,}"; }
# The NoCloud seed for a created VM: meta-data, user-data and network-config (matched by the MACs create sets).
write_seed() {
  python3 - "$@" <<'PY'
import sys
from pathlib import Path
out, hostname, address, user, keyfile, mac1, mac2 = sys.argv[1:8]
key = Path(keyfile).read_text().strip()
out = Path(out)
out.mkdir(parents=True)
(out / "meta-data").write_text(f"instance-id: {hostname}\nlocal-hostname: {hostname}\n")
(out / "user-data").write_text(
    "#cloud-config\n"
    f"hostname: {hostname}\n"
    "manage_etc_hosts: true\n"
    "ssh_pwauth: false\n"
    "disable_root: true\n"
    "users:\n"
    f"  - name: {user}\n"
    "    groups: [sudo]\n"
    "    shell: /bin/bash\n"
    "    sudo: 'ALL=(ALL) NOPASSWD:ALL'\n"
    "    lock_passwd: true\n"
    f"    ssh_authorized_keys: ['{key}']\n")
(out / "network-config").write_text(
    "version: 2\n"
    "ethernets:\n"
    "  nat:\n"
    f"    match: {{macaddress: '{mac1}'}}\n"
    "    dhcp4: true\n"
    "  hostonly:\n"
    f"    match: {{macaddress: '{mac2}'}}\n"
    "    dhcp4: false\n"
    f"    addresses: [{address}/24]\n")
PY
}

[[ $# -ge 1 ]] || usage
verb="$1"; shift

# Node builds hold the lab lock (HQ 2026-12-03 ruling 2: never alongside a behaviour run): create and clone copy whole
# disks. Inside a run that holds it already, P8_LAB_LOCKED=1 counts only under an ancestor holder (lab_lock.sh).
if [[ "$verb" == create || "$verb" == clone ]]; then
  if [[ -n "${P8_LAB_LOCKED:-}" ]]; then
    "${TOOLS_DIR}/lab_lock.sh" inherited || refuse "P8_LAB_LOCKED is set but no ancestor holds the lab lock"
  else
    lock_out="$("${TOOLS_DIR}/lab_lock.sh" take "$$" "lab_vm.sh ${verb} $*" 2>&1)" ||
      refuse "another lab run holds the lab lock (${lock_out}); a node build never runs alongside it"
    trap '"${TOOLS_DIR}/lab_lock.sh" release "$$" >/dev/null 2>&1 || true' EXIT
  fi
fi
case "$verb" in
  create)
    [[ $# -ge 1 ]] || usage
    kind="$1"; shift
    image="" sha="" user="" keyfile="" memory=4096 cpus=2 disk_gb=20
    while [[ $# -gt 0 ]]; do
      [[ $# -ge 2 ]] || usage
      case "$1" in
        --image) image="$2" ;; --sha256) sha="$2" ;; --user) user="$2" ;; --ssh-key) keyfile="$2" ;;
        --memory) memory="$2" ;; --cpus) cpus="$2" ;; --disk-gb) disk_gb="$2" ;;
        *) usage ;;
      esac
      shift 2
    done
    [[ -n "$image" && -n "$sha" && -n "$user" && -n "$keyfile" ]] || usage
    status="$(python3 "${TOOLS_DIR}/nodes.py" get --node "$kind" status --allow-planned 2>/dev/null)" ||
      refuse "'$kind' is not a node kind of the inventory (nodes.yml)"
    [[ "$status" == "planned" ]] || refuse "node kind '$kind' is ${status}; create builds a planned kind only"
    eval "$(python3 "${TOOLS_DIR}/nodes.py" env --node "$kind" --allow-planned)"
    name="$NODE_VM"
    lab_name "$name" || refuse "the inventory's vm for '$kind' must be named p8lab-* (got '$name')"
    ! vm_exists "$name" || refuse "a VM named '$name' already exists"
    [[ "$image" == *.vmdk && -f "$image" && ! -L "$image" ]] || refuse "--image must be an existing .vmdk file (got '$image')"
    [[ "$sha" =~ ^[0-9a-f]{64}$ ]] || refuse "--sha256 must be 64 lowercase hex digits"
    before="$(file_sha256 "$image")"
    [[ "$before" == "$sha" ]] || refuse "the image's sha256 is ${before}, not the published ${sha}"
    [[ "$user" =~ ^[a-z_][a-z0-9_-]{0,31}$ ]] || refuse "--user '$user' is not a user name"
    [[ -f "$keyfile" ]] && grep -qE '^(ssh-ed25519|ssh-rsa|ecdsa-sha2-[a-z0-9-]+) [A-Za-z0-9+/=]+( [^ ]*)?$' "$keyfile" &&
      [[ "$(grep -c '' "$keyfile")" == 1 ]] || refuse "--ssh-key must be a file holding one public key"
    in_range "$memory" 1024 16384 || refuse "--memory must be 1024-16384 MB"
    in_range "$cpus" 1 8 || refuse "--cpus must be 1-8"
    in_range "$disk_gb" 10 200 || refuse "--disk-gb must be 10-200"
    provider="$(lab_provider)" || refuse "the inventory names no paravirt provider"
    command -v genisoimage >/dev/null || refuse "genisoimage is not installed (it writes the cloud-init seed)"
    mac1="$(new_mac)" mac2="$(new_mac)"
    VBoxManage createvm --name "$name" --ostype Ubuntu_64 --register || refuse "VBoxManage createvm failed"
    # From here a failure leaves a partly built VM: it is reported, never deleted (deleting a VM stays Salatiel's).
    partial() { echo "LAB_VM ERROR: ${name} is partly built ($*); it stays registered: deleting a VM is Salatiel's" >&2; exit 3; }
    dir="$(dirname "$(VBoxManage showvminfo "$name" --machinereadable | sed -n 's/^CfgFile="\(.*\)"$/\1/p')")"
    [[ -d "$dir" ]] || partial "no VM folder"
    VBoxManage modifyvm "$name" --memory "$memory" --cpus "$cpus" --paravirtprovider "$provider" \
      --nic1 nat --natdnshostresolver1 on --macaddress1 "$mac1" \
      --nic2 hostonly --hostonlyadapter2 vboxnet0 --macaddress2 "$mac2" \
      --uart1 0x3F8 4 --uartmode1 file "${dir}/console.log" || partial "modifyvm failed"
    VBoxManage clonemedium disk "$image" "${dir}/${name}.vdi" --format VDI || partial "clonemedium failed"
    VBoxManage closemedium disk "$image" >/dev/null 2>&1 || true  # the image leaves VirtualBox's registry; the file stays
    VBoxManage modifymedium disk "${dir}/${name}.vdi" --resize $((disk_gb * 1024)) || partial "the disk resize failed"
    write_seed "${dir}/seed" "$NODE_HOSTNAME" "$NODE_HOSTONLY_IP" "$user" "$keyfile" "$(colon_mac "$mac1")" \
      "$(colon_mac "$mac2")" || partial "the seed could not be written"
    genisoimage -quiet -output "${dir}/seed.iso" -volid cidata -joliet -rock \
      "${dir}/seed/user-data" "${dir}/seed/meta-data" "${dir}/seed/network-config" || partial "genisoimage failed"
    VBoxManage storagectl "$name" --name SATA --add sata --controller IntelAhci --portcount 2 || partial "storagectl failed"
    VBoxManage storageattach "$name" --storagectl SATA --port 0 --device 0 --type hdd --medium "${dir}/${name}.vdi" ||
      partial "attaching the disk failed"
    VBoxManage storageattach "$name" --storagectl SATA --port 1 --device 0 --type dvddrive --medium "${dir}/seed.iso" ||
      partial "attaching the seed failed"
    after="$(file_sha256 "$image")"
    [[ "$after" == "$before" ]] || { echo "LAB_VM ERROR: the image '$image' changed during the create; stop and report" >&2; exit 3; }
    echo "LAB_VM created ${name} (kind ${kind}) from ${image##*/} (sha256 ${sha}, unchanged): ${memory} MB, ${cpus} CPUs, ${disk_gb} GB; NIC2 ${NODE_HOSTONLY_IP}; paravirt provider ${provider}; console ${dir}/console.log"
    ;;
  clone)
    [[ $# -eq 2 || ( $# -eq 4 && "$3" == "--snapshot" ) ]] || usage
    src="$1" name="$2" snap="${4:-}"
    lab_name "$name" || refuse "the clone must be named p8lab-* (got '$name')"
    [[ "$src" != "$MASTER_VM" ]] || refuse "the master is never a clone source"
    vm_exists "$src" || refuse "no source VM named '$src'"
    ! vm_exists "$name" || refuse "a VM named '$name' already exists"
    if [[ -n "$snap" ]]; then
      has_snapshot "$src" "$snap" || refuse "source '$src' has no snapshot '$snap'"
    else
      powered_off "$src" || refuse "source '$src' is $(vm_state "$src"): clone a powered-off source or one of its snapshots (--snapshot), so the source is never modified"
    fi
    before="$(fingerprint "$src")"
    VBoxManage clonevm "$src" ${snap:+--snapshot "$snap"} --name "$name" --mode machine --register ||
      refuse "VBoxManage clonevm failed"
    after="$(fingerprint "$src")"
    [[ "$before" == "$after" ]] || { echo "LAB_VM ERROR: the source '$src' changed during the clone (configuration or snapshots); stop and report" >&2; exit 3; }
    provider="$(lab_provider)" || refuse "cloned ${name}, but the inventory names no paravirt provider; set it before any start"
    VBoxManage modifyvm "$name" --paravirtprovider "$provider" ||
      refuse "cloned ${name}, but could not set paravirt provider ${provider}; set it before any start"
    echo "LAB_VM cloned ${src}${snap:+ (snapshot ${snap})} -> ${name}; source unchanged; paravirt provider ${provider}"
    ;;
  modify)
    [[ $# -ge 2 ]] || usage
    name="$1"; shift
    target "$name"
    powered_off "$name" || refuse "'$name' is $(vm_state "$name"); modify a powered-off VM only"
    args=("$@")
    for i in "${!args[@]}"; do
      if [[ "${args[$i]}" == "--name" ]]; then
        lab_name "${args[$((i + 1))]:-}" || refuse "--name must stay p8lab-* (got '${args[$((i + 1))]:-}')"
      fi
      # HQ 2026-11-17 batch-8 ruling 9: no NAT port forwards (a localhost port can be someone else's: Incus holds 2222).
      # First contact goes over the VM's host-only lease (first_contact.py); removing a forward stays allowed.
      if [[ "${args[$i]}" =~ ^--natpf[0-9]+$ && "${args[$((i + 1))]:-}" != "delete" ]]; then
        refuse "no NAT port forwards on lab VMs (${args[$i]} ${args[$((i + 1))]:-}); reach a new VM with first_contact.py"
      fi
      # HQ 2026-11-24: every lab VM stays on the lab's paravirt provider (the clock drifted under the default one).
      if [[ "${args[$i]}" == "--paravirtprovider" || "${args[$i]}" == "--paravirt-provider" ]] &&
        [[ "${args[$((i + 1))]:-}" != "$(lab_provider)" ]]; then
        refuse "paravirt provider '${args[$((i + 1))]:-}' is not the lab's '$(lab_provider)' (nodes.yml)"
      fi
    done
    VBoxManage modifyvm "$name" "$@" || refuse "VBoxManage modifyvm failed"
    echo "LAB_VM modified ${name}: $*"
    ;;
  start)
    [[ $# -eq 1 ]] || usage
    name="$1"
    target "$name"
    [[ "$(vm_state "$name")" != "running" ]] || { echo "LAB_VM ${name} already running"; exit 0; }
    problem="$(lab_network_problem "$name")"
    [[ -z "$problem" ]] || refuse "'$name' does not have the lab network: ${problem}. Set it with: lab_vm.sh modify ${name} --nic1 nat --natdnshostresolver1 on --nic2 hostonly --hostonlyadapter2 vboxnet0"
    avail_kb="$(awk '/^MemAvailable:/ {print $2}' "$MEMINFO")"
    [[ "$avail_kb" =~ ^[0-9]+$ ]] || refuse "cannot read MemAvailable from ${MEMINFO}"
    vm_mb="$(vm_memory_mb "$name")"
    [[ "$vm_mb" =~ ^[0-9]+$ ]] || refuse "cannot read the memory of '$name'"
    left_mb=$((avail_kb / 1024 - vm_mb))
    ((left_mb >= MIN_FREE_MB)) ||
      refuse "starting '$name' (${vm_mb} MB) would leave ${left_mb} MB free on the laptop; the floor is ${MIN_FREE_MB} MB"
    VBoxManage startvm "$name" --type headless || refuse "VBoxManage startvm failed"
    # Sleep is blocked for as long as a lab VM runs (2026-11-19); without logind's inhibitor this only warns.
    "$(dirname "$(readlink -f "$0")")/lab_sleep_guard.sh" ensure || echo "WARNING: the lab sleep guard did not start" >&2
    echo "LAB_VM started ${name} (${left_mb} MB left free)"
    ;;
  stop)
    [[ $# -ge 1 && $# -le 2 ]] || usage
    name="$1" hard="${2:-}"
    [[ -z "$hard" || "$hard" == "--hard" ]] || usage
    target "$name"
    ! powered_off "$name" || { echo "LAB_VM ${name} already powered off"; exit 0; }
    if [[ "$hard" == "--hard" ]]; then
      VBoxManage controlvm "$name" poweroff || refuse "VBoxManage controlvm poweroff failed"
    else
      VBoxManage controlvm "$name" acpipowerbutton || refuse "VBoxManage controlvm acpipowerbutton failed"
      waited=0
      until powered_off "$name"; do
        ((waited < ACPI_TIMEOUT_SECONDS)) || refuse "'$name' did not power off within ${ACPI_TIMEOUT_SECONDS}s (use --hard)"
        sleep 3; waited=$((waited + 3))
      done
    fi
    echo "LAB_VM stopped ${name}"
    ;;
  pause)
    [[ $# -eq 2 && "$2" =~ ^[0-9]+$ ]] || usage
    name="$1" seconds="$2"
    target "$name"
    ((seconds >= 1 && seconds <= 3600)) || refuse "pause between 1 and 3600 seconds (got ${seconds})"
    [[ "$(vm_state "$name")" == "running" ]] || refuse "'$name' is $(vm_state "$name"); pause a running VM only"
    VBoxManage controlvm "$name" pause || refuse "VBoxManage controlvm pause failed"
    trap 'VBoxManage controlvm "$name" resume' EXIT
    sleep "$seconds"
    trap - EXIT
    VBoxManage controlvm "$name" resume || { echo "LAB_VM ERROR: '$name' did not resume; resume it by hand" >&2; exit 3; }
    echo "LAB_VM paused ${name} for ${seconds}s and resumed it"
    ;;
  snapshot)
    [[ $# -ge 3 ]] || usage
    name="$1" action="$2" snap="$3"; shift 3
    target "$name"
    [[ "$snap" =~ ^[A-Za-z0-9_.-]+$ ]] || refuse "snapshot name '$snap' must match [A-Za-z0-9_.-]+"
    powered_off "$name" || refuse "'$name' is $(vm_state "$name"); snapshots are taken and restored offline only"
    case "$action" in
      take)
        ! has_snapshot "$name" "$snap" || refuse "'$name' already has a snapshot '$snap'"
        [[ $# -eq 0 || ( $# -eq 2 && "$1" == "--description" ) ]] || usage
        VBoxManage snapshot "$name" take "$snap" ${2:+--description "$2"} || refuse "VBoxManage snapshot take failed"
        echo "LAB_VM snapshot ${name}: took ${snap}"
        ;;
      restore)
        [[ $# -eq 0 ]] || usage
        has_snapshot "$name" "$snap" || refuse "'$name' has no snapshot '$snap'"
        VBoxManage snapshot "$name" restore "$snap" || refuse "VBoxManage snapshot restore failed"
        echo "LAB_VM snapshot ${name}: restored ${snap}"
        ;;
      *) refuse "snapshot action '$action' is not allowed (take|restore; deleting a snapshot stays Salatiel's)" ;;
    esac
    ;;
  delete | unregister | unregistervm)
    refuse "deleting a VM stays Salatiel's"
    ;;
  *) usage ;;
esac
