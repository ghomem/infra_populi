#!/usr/bin/env bash
# ---------------------------------------------------------------------------
# Heavy lab work on the laptop under the lab lock (HQ 2026-12-03 ruling 2: node builds, release upgrades and other
# heavy downloads never run alongside a behaviour run).
#
#   lab_heavy.sh <command> [args...]     run a laptop-side command for the lab (a cloud image download, a checksum of
#                                        it, ...) holding the lab lock; refused while another run holds it
#
# Work on a lab host goes through lab_exec.sh, which holds the lock and refuses a command that detaches there; node
# builds through lab_vm.sh create|clone, which hold it too. A behaviour run (phase3.py run, the reviewer's) holds the
# lock for its whole length, so none of these starts during one, and none of them is under way when one starts.
# Exit: the command's status; 1 refused; 2 usage.
# ---------------------------------------------------------------------------
set -euo pipefail

TOOLS="$(cd "$(dirname "$(readlink -f "$0")")" && pwd)"
[[ $# -ge 1 && "$1" != -* ]] || { sed -n '5,6p' "$0" | sed 's/^# \{0,1\}//' >&2; exit 2; }

if [[ -n "${P8_LAB_LOCKED:-}" ]]; then
  "${TOOLS}/lab_lock.sh" inherited ||
    { echo "LAB_HEAVY REFUSED: P8_LAB_LOCKED is set but no ancestor holds the lab lock" >&2; exit 1; }
else
  if ! out="$("${TOOLS}/lab_lock.sh" take "$$" "lab_heavy.sh $*" 2>&1)"; then
    echo "LAB_HEAVY REFUSED: ${out}" >&2
    exit 1
  fi
  trap '"${TOOLS}/lab_lock.sh" release "$$" >/dev/null 2>&1 || true' EXIT
  export P8_LAB_LOCKED=1
fi

rc=0
"$@" || rc=$?
exit "$rc"
