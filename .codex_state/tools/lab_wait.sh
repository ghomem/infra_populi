#!/usr/bin/env bash
# Wait for the lab run in progress to finish (HQ 2026-11-30 ruling 4): the one shared wait helper, so nobody writes a
# wait loop by hand. Every lab run (phase3.py run, test_class.sh, review_class.py check, rename_review.py's runs,
# revert_node.sh) holds the lab lock (lab_lock.sh) while it runs, so the helper waits on the lock's live holder, never on
# a process pattern. A hand-written `until ! pgrep -f "<pattern>"; do sleep 5; done` matches its own shell, whose
# command line holds the pattern, and never ends: on 2026-11-29 twelve such loops ran for up to 23 h.
#
#   lab_wait.sh [--timeout <s>] [--appear <s>] [--settle <s>] [--interval <s>]
#
#   --appear    when no run holds the lab yet, how long to wait for one to take it (a run just started in the
#               background); default 30
#   --settle    how long the lab must stay free before it counts as free (one tool's runs can take the lock in turn,
#               e.g. a revert, then the harness); default 10
#   --timeout   how long to wait in all; default 540, at most 590, so that one call fits a 10-minute tool call
#   --interval  seconds between the progress lines it prints while it waits; default 30
#
# Last line, and exit code:
#   LAB FREE after <n>s (<holder it waited for> | no run held the lab)   0
#   LAB STILL HELD after <n>s: <holder line>                             1  (call it again)
#   usage                                                                2
# P8_LAB_LOCK (as for lab_lock.sh) points it at another lock file (tests).
set -euo pipefail

timeout=540 appear=30 settle=10 interval=30
while [[ $# -gt 0 ]]; do
  case "$1" in
    --timeout | --appear | --settle | --interval)
      [[ $# -ge 2 && "$2" =~ ^[0-9]+$ ]] || { sed -n '8,20p' "$0" | sed 's/^# \{0,1\}//' >&2; exit 2; }
      printf -v "${1#--}" '%s' "$2"; shift 2 ;;
    *) sed -n '8,20p' "$0" | sed 's/^# \{0,1\}//' >&2; exit 2 ;;
  esac
done
((timeout <= 590)) || { echo "lab_wait: --timeout is at most 590 s (one tool call)" >&2; exit 2; }
((interval >= 1)) || interval=1

lock="$(dirname "$(readlink -f "$0")")/lab_lock.sh"
holder() { "$lock" holder 2>/dev/null || true; }

start=$SECONDS
seen="$(holder)"
while [[ -z "$seen" ]] && ((SECONDS - start < appear && SECONDS - start < timeout)); do
  sleep 1
  seen="$(holder)"
done
if [[ -z "$seen" ]]; then
  echo "LAB FREE after $((SECONDS - start))s (no run held the lab)"
  exit 0
fi
echo "waiting for: $seen"
last=$SECONDS free_since=""
while :; do
  now="$(holder)"
  if [[ -z "$now" ]]; then
    [[ -n "$free_since" ]] || free_since=$SECONDS
    if ((SECONDS - free_since >= settle)); then
      echo "LAB FREE after $((SECONDS - start))s (${seen})"
      exit 0
    fi
  else
    if [[ -n "$free_since" && "$now" != "$seen" ]]; then
      echo "waiting for: $now"
      seen="$now"
    fi
    free_since=""
  fi
  if ((SECONDS - start >= timeout)); then
    echo "LAB STILL HELD after $((SECONDS - start))s: ${now:-$seen (free for under ${settle}s)}"
    exit 1
  fi
  if [[ -n "$now" ]] && ((SECONDS - last >= interval)); then
    echo "still held after $((SECONDS - start))s: $now"
    last=$SECONDS
  fi
  sleep 1
done
