#!/usr/bin/env bash
# One lab run at a time (2026-11-16, batch 4). Every engine run that writes the master's node file or acts on the
# node (test_class.sh in every mode but --render-only, revert_node.sh, phase3.py run) holds this lock; a second one
# refuses at once instead of rewriting the master's node file or reverting the node under the first. Found when an
# advisor compile-only for the next class rewrote the node file in the middle of a reviewer's harness apply.
#
#   lab_lock.sh take <owner-pid> <description...>   exit 0 = held by <owner-pid>; 1 = held by another live process
#                                                    (its line on stderr), or a lab clock is off (below). A holder that
#                                                    is no longer alive is replaced.
#   lab_lock.sh release <owner-pid>                  drops the lock if <owner-pid> holds it
#   lab_lock.sh holder                               prints the live holder's line, if any
#   lab_lock.sh take-for-down <owner-pid> <desc...>  `take` without the clock check, for `lab_power.sh down` only: the
#                                                    owner must be a running `lab_power.sh down` and this call's ancestor
#   lab_lock.sh inherited                            exit 0 when the live holder is an ancestor of the caller: a tool
#                                                    that finds P8_LAB_LOCKED=1 in its environment checks it first
#
# The lock is a holder line ("<pid> <UTC> <description>") in a file, read and written under a short flock on a
# separate mutex: no file descriptor stays open in the holder, so long-lived children (an ssh ControlMaster, a VBoxSVC
# started by VBoxManage) cannot keep the lock alive after the run. Callers export P8_LAB_LOCKED=1 so their children
# (the revert inside a --revert-first harness, the harness inside a phase3 run) do not try to take it again.
# Clocks (HQ 2026-11-17 batch-8 ruling 4): `take` refuses while the master's clock is more than a few seconds off the
# laptop's (clock_check.py; a laptop suspend left it 2 h 26 min behind). The node's clock is checked where the node is
# up: revert_node.sh after its boot, test_class.sh before run 1. A master VM that is not running has no clock to read
# (2026-11-19: both VMs crashed on a laptop resume and were powered off; the lock then refused the very revert that
# starts the master): `take` skips it, and revert_node.sh checks the master's clock right after starting it.
# Every command run under the mutex closes its descriptor (8>&-): the first `VBoxManage showvminfo` after the crash
# started a VBoxSVC that inherited it and held the mutex, so the next release waited forever (2026-11-19).
# No override of the clock check (HQ 2026-12-03 ruling 1): the master's clock is checked at every `take`. The
# P8_CLOCK_HOSTS variable that once named the hosts was used by hand on 2026-12-03 to run two commands on a master whose
# clock was off; `take` now refuses while it is set. `lab_power.sh down` is the one caller that may hold the lab while a
# clock is off (shutting down needs no clock), through `take-for-down`, which checks that its caller is that command.
# Likewise P8_LAB_LOCKED=1 only means "my parent holds the lock" where `inherited` confirms it.
# P8_LAB_LOCK overrides the lock path, P8_MASTER_VM the master's VM (tests).
set -euo pipefail

LOCK="${P8_LAB_LOCK:-${HOME}/.cache/infra_populi/lab.lock}"
mkdir -p "$(dirname "$LOCK")"

holder_pid() { [[ -s "$LOCK" ]] && cut -d' ' -f1 "$LOCK" || true; }
alive() { local pid; pid="$(holder_pid)"; [[ -n "$pid" ]] && kill -0 "$pid" 2>/dev/null; }

TOOLS_DIR="$(dirname "$(readlink -f "$0")")"

parent_of() { sed 's/.*) //' "/proc/$1/stat" 2>/dev/null | cut -d' ' -f2; }

# the caller's ancestors, from this script's parent up to init
ancestors() {
  local p="$PPID"
  while [[ -n "$p" && "$p" != 0 ]]; do
    echo "$p"
    p="$(parent_of "$p")"
  done
}

# true when <pid> runs `lab_power.sh down` (argv: an interpreter or the script, the script's real path, then `down`)
is_lab_power_down() {
  local -a argv=()
  mapfile -d '' -t argv <"/proc/$1/cmdline" 2>/dev/null || return 1
  local i
  for i in 0 1; do
    local path="${argv[i]:-}"
    [[ "$path" == /* ]] || path="$(readlink -f "/proc/$1/cwd")/${path}"  # a relative path is the owner's, not ours
    if [[ "$path" == */lab_power.sh && "$(readlink -f "$path")" == "${TOOLS_DIR}/lab_power.sh" ]]; then
      [[ "${argv[i + 1]:-}" == down && ${#argv[@]} -eq $((i + 2)) ]]
      return
    fi
  done
  return 1
}

if [[ -n "${P8_CLOCK_HOSTS+set}" && "${1:-}" == take* ]]; then
  echo "lab_lock: P8_CLOCK_HOSTS is set; the lab's clock check has no override (HQ 2026-12-03 ruling 1)" >&2
  exit 2
fi

case "${1:-}" in
  take | take-for-down)
    mode="$1"
    [[ $# -ge 2 && "$2" =~ ^[0-9]+$ ]] || { echo "usage: $0 ${mode} <owner-pid> <description...>" >&2; exit 2; }
    pid="$2"; shift 2
    clock_hosts=(puppet8master)
    if [[ "$mode" == take-for-down ]]; then
      # captured first: `ancestors | grep -q` would fail under pipefail when grep stops at an early match
      chain="$(ancestors)"
      if ! is_lab_power_down "$pid" || ! grep -qxF "$pid" <<<"$chain"; then
        echo "lab_lock: take-for-down is for lab_power.sh down only (owner ${pid} is not a running lab_power.sh down that called this)" >&2
        exit 2
      fi
      clock_hosts=()
    fi
    exec 8>"${LOCK}.mutex"
    flock -x 8
    if alive && [[ "$(holder_pid)" != "$pid" ]]; then
      cat "$LOCK" >&2
      exit 1
    fi
    clock_check="${TOOLS_DIR}/clock_check.py"
    if [[ ${#clock_hosts[@]} -gt 0 ]] && ! "$clock_check" "${clock_hosts[@]}" >/dev/null 2>"${LOCK}.clock" 8>&-; then
      # A master VM that is not running has no clock to read: drop it and check the other hosts (if any) again.
      master_state="$(VBoxManage showvminfo "${P8_MASTER_VM:-Ubuntu24-puppet8-Master}" --machinereadable 2>/dev/null 8>&- |
        sed -n 's/^VMState="\(.*\)"$/\1/p')" || master_state=""
      kept=()
      if [[ -n "$master_state" && "$master_state" != "running" ]]; then
        for h in "${clock_hosts[@]}"; do [[ "$h" == "puppet8master" ]] || kept+=("$h"); done
        echo "lab_lock: the master VM is ${master_state}: its clock is checked once it runs (revert_node.sh)" >&2
      fi
      if [[ -z "$master_state" || "$master_state" == "running" ]] ||
        { [[ ${#kept[@]} -gt 0 ]] && ! "$clock_check" "${kept[@]}" >/dev/null 2>"${LOCK}.clock" 8>&-; }; then
        cat "${LOCK}.clock" >&2
        echo "the lab's clocks disagree with the laptop's (above); not taking the lab lock" >&2
        exit 1
      fi
    fi
    printf '%s %s %s\n' "$pid" "$(date -u +%Y-%m-%dT%H:%M:%SZ)" "$*" >"$LOCK"
    ;;
  release)
    [[ $# -eq 2 ]] || { echo "usage: $0 release <owner-pid>" >&2; exit 2; }
    exec 8>"${LOCK}.mutex"
    flock -x 8
    if [[ "$(holder_pid)" == "$2" ]]; then rm -f "$LOCK"; fi
    ;;
  holder)
    if alive; then cat "$LOCK"; fi
    ;;
  inherited)
    alive || exit 1
    chain="$(ancestors)"
    grep -qxF "$(holder_pid)" <<<"$chain"
    ;;
  *)
    sed -n '2,18p' "$0" | sed 's/^# \{0,1\}//' >&2
    exit 2
    ;;
esac
