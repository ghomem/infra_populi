#!/usr/bin/env bash
# The remote script's lines are written for the master's shell to expand, so they are single-quoted on purpose.
# shellcheck disable=SC2016
# ---------------------------------------------------------------------------
# HQ 2026-12-15 (3), the compile run: Salatiel's install step, run on the laptop after prod_compile_export.sh. It puts
# the bundle on the lab master, root-only, and converts its Hiera keys for the rename there (convert_consumers.py
# --quiet: counts only). It prints the bundle's own summary (counts) and the conversion's counts: never a hostname, a
# certname, a file name or a value. The lab must be up; the copy goes through lab_exec.sh, under the lab lock.
#
#   .codex_state/tools/fleet_compile_bundle.sh <infra_populi-compile-bundle.tar.gz>
#   .codex_state/tools/fleet_compile_bundle.sh --print-remote <bundle> <file>   write the script the master runs, send nothing
#
# On the master: /root/p8-fleet (0700) holds bundle/ (facts/, labels.tsv, hiera/, modules.txt, summary.txt) and the two
# tool files the conversion needs. labels.tsv is there for the run (fleet_compile.sh), which prints labels only; the run
# removes the whole directory at its end. The label map that stays with Salatiel is the copy beside the exported bundle.
# P8_FLEET_ROOT replaces /root/p8-fleet (tests).
# ---------------------------------------------------------------------------
set -euo pipefail
TOOLS="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

print_remote=""
if [[ "${1:-}" == "--print-remote" ]]; then print_remote="${3:-}"; shift; fi
bundle="${1:-}"
[[ -n "$bundle" && -f "$bundle" ]] || { echo "usage: fleet_compile_bundle.sh [--print-remote <bundle> <file>] <bundle.tar.gz>" >&2; exit 2; }

# Only the members the export writes; anything else is refused (its name is not printed).
members="$(tar -tzf "$bundle" 2>/dev/null)" || { echo "REFUSED: not a gzip tar file" >&2; exit 1; }
unexpected="$(grep -c -v -E '^(\./)?(facts/?|facts/[^/]+\.yaml|labels\.tsv|modules\.txt|summary\.txt|hiera/?|hiera/.*)$' <<<"$members" || true)"
[[ "$unexpected" == "0" ]] || { echo "REFUSED: ${unexpected} member(s) the export does not write" >&2; exit 1; }
grep -q -E '^(\./)?labels\.tsv$' <<<"$members" || { echo "REFUSED: no labels.tsv" >&2; exit 1; }
grep -q -E '^(\./)?hiera/hiera\.yaml$' <<<"$members" || { echo "REFUSED: no hiera/hiera.yaml" >&2; exit 1; }

root="${P8_FLEET_ROOT:-/root/p8-fleet}"
remote="$(mktemp)"
trap 'rm -f "$remote"' EXIT
{
  echo "set -euo pipefail"
  echo "umask 077"
  echo "root='${root}'"
  echo 'rm -rf "$root/bundle" "$root/tools"; mkdir -p "$root/bundle" "$root/tools"; chmod 0700 "$root"'
  echo "base64 -d > \"\$root/bundle.tar.gz\" <<'P8_BUNDLE_B64'"
  base64 -w 76 "$bundle"
  echo "P8_BUNDLE_B64"
  echo 'tar -C "$root/bundle" -xzf "$root/bundle.tar.gz" --no-same-owner; rm -f "$root/bundle.tar.gz"'
  for f in convert_consumers.py module_name.py; do
    echo "cat > \"\$root/tools/${f}\" <<'P8_TOOL_EOF'"
    cat "${TOOLS}/../../util/${f}"
    echo "P8_TOOL_EOF"
  done
  echo 'cat "$root/bundle/summary.txt"'
  echo 'echo "facts files on the master: $(find "$root/bundle/facts" -name "*.yaml" | wc -l); labels: $(wc -l < "$root/bundle/labels.tsv")"'
  echo 'P8_MODULE_NAME=infra_populi python3 "$root/tools/convert_consumers.py" convert "$root/bundle/hiera" --to infra_populi --quiet | sed "s#$root/##"'
  echo 'P8_MODULE_NAME=infra_populi python3 "$root/tools/convert_consumers.py" check "$root/bundle/hiera" --quiet | sed "s#$root/##" || echo "the Hiera check found leftovers (counts above); the compile run reports them by kind"'
  echo 'echo "BUNDLE INSTALLED on the lab master (root-only)"'
} > "$remote"

if [[ -n "$print_remote" ]]; then
  cp "$remote" "$print_remote"
  echo "remote script written; nothing sent"
  exit 0
fi
"${TOOLS}/lab_exec.sh" puppet8master 'sudo -n bash -s' < "$remote"
