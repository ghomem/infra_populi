#!/usr/bin/env bash
# ---------------------------------------------------------------------------
# Lab access (HQ 2026-11-20, after batch 16, item 3): every command run by hand on a lab machine goes through here.
#
#   lab_exec.sh <lab host> [remote command...]     stdin is passed through (`lab_exec.sh host 'sudo bash -s' <<'EOF'`)
#
# It takes the lab lock (lab_lock.sh) for as long as the command runs, so it refuses while another run holds the lab
# and no run starts under it. Found 2026-11-20: a command run on the node while a reviewer's run held the lab was cut by
# that run's revert. Inside an engine run that holds the lock already (P8_LAB_LOCKED=1) the command just runs.
# Lab hosts: the master's aliases (puppet8master, puppet8master-rsync), the node inventory's aliases (nodes.py list) and
# puppet8node-rsync. Exit: the remote command's status; 1 refused (the holder on stderr); 2 usage or not a lab host.
# A PreToolUse hook (hooks/lab_ssh_guard.py) refuses ssh/scp/sftp/rsync to a lab host that does not come through here.
# Nothing outlives the command (HQ 2026-12-03 ruling 2: node builds, release upgrades and other heavy downloads never
# run alongside a behaviour run): a command, or a script on stdin, that detaches on the lab host (nohup, setsid,
# systemd-run, disown, screen, tmux, at, a trailing `&`) is refused, so lab work holds the lab lock for as long as it
# runs and a behaviour run refuses meanwhile. Found 2026-12-03: two release upgrades started through systemd-run ran
# on while rsyslog_client's review reverted rhel9, whose `dnf makecache` then starved.
# ---------------------------------------------------------------------------
set -euo pipefail

TOOLS="$(cd "$(dirname "$(readlink -f "$0")")" && pwd)"

usage() { sed -n '4,6p' "$0" | sed 's/^# \{0,1\}//' >&2; exit 2; }
[[ $# -ge 1 && "$1" != -* ]] || usage
HOST="$1"
shift

lab_hosts() {
  printf '%s\n' puppet8master puppet8master-rsync puppet8node-rsync
  python3 "${TOOLS}/nodes.py" list 2>/dev/null | awk '{print $4}'
  python3 "${TOOLS}/nodes.py" services 2>/dev/null | awk '{print $3}'  # the lab's services (the apt cache)
}
# matched against the captured list: `lab_hosts | grep -q` would fail under pipefail when grep stops at an early match
hosts="$(lab_hosts)"
grep -qxF -- "$HOST" <<<"$hosts" || { echo "LAB_EXEC: '${HOST}' is not a lab host ($(paste -sd' ' <<<"$hosts"))" >&2; exit 2; }

# P8_LAB_LOCKED=1 counts only where the lock's live holder is an ancestor (HQ 2026-12-03 ruling 1): set by hand, it would
# skip the lock and its clock check.
if [[ -n "${P8_LAB_LOCKED:-}" ]] && ! "${TOOLS}/lab_lock.sh" inherited; then
  echo "LAB_EXEC REFUSED: P8_LAB_LOCKED is set but no ancestor of this command holds the lab lock" >&2
  exit 1
fi
if [[ "${P8_LAB_LOCKED:-}" != 1 ]]; then
  if ! out="$("${TOOLS}/lab_lock.sh" take "$$" "lab_exec.sh ${HOST}" 2>&1)"; then
    echo "LAB_EXEC REFUSED: ${out}" >&2
    exit 1
  fi
  trap '"${TOOLS}/lab_lock.sh" release "$$" >/dev/null 2>&1 || true' EXIT
fi

# A script on stdin (a pipe or a file: a heredoc) is read first (it is small), so it can be checked and then passed
# through unchanged. Any other stdin (a terminal, or the socket an agent's shell hands over, which never ends) passes
# through unread, as before: reading it to its end blocked forever (2026-12-03).
stdin_file=""
if [[ -p /dev/stdin || -f /dev/stdin ]]; then
  stdin_file="$(mktemp)"
  trap '"${TOOLS}/lab_lock.sh" release "$$" >/dev/null 2>&1 || true; rm -f "$stdin_file"' EXIT
  cat >"$stdin_file"
fi
if detached="$(python3 "${TOOLS}/hooks/lab_ssh_guard.py" --detaches "$*" ${stdin_file:+"$stdin_file"})"; then
  echo "LAB_EXEC REFUSED: \`${detached}\` would outlive this command on ${HOST}; lab work runs in the foreground, under the lab lock (HQ 2026-12-03 ruling 2)" >&2
  exit 1
fi

rc=0
if [[ -n "$stdin_file" ]]; then
  ssh -T "$HOST" "$@" <"$stdin_file" || rc=$?
else
  ssh -T "$HOST" "$@" || rc=$?
fi
exit "$rc"
