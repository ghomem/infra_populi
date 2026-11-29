# filesystem_yum — behaviour finding, ENVIRONMENT: the full-update check cannot finish within 600 s on the rhel9 node (OPEN 2026-11-28; more than one reasonable design)

Found by the re-verification after the module rename (HQ review of the behaviour suite, ruling 9):
`results/filesystem_yum/20261128T043502Z-author.json`, FINDINGS on one check only.
`the-full-update-script-leaves-nothing-to-update` ran `yum-update-dist.sh` as an operator runs it; the runner ended the
action at a mutating check's 600 s limit (action rc 124), and the effect then found updates still pending
(`pending rc=100`: `dnf check-update` exits 100 when updates exist). Every other check of the set passed, and the same
check passed in the reviewed runs of 2026-11-19 (`20261119T035907Z-author`, `20261119T040638Z-reviewer`).

This is filesystem_apt's ruled item (escalations/filesystem_apt.behaviour.md, ruled 2026-11-26) on the RedHat node:
the class's script does what the baseline says; the rhel9 node baseline (P8LAB_RHEL9_BASELINE_v3) falls further behind
the RHEL 9 repositories every day, and the downloads go through this uplink. Taking P8NODE_BASELINE_GREEN_v6 (option A
for the Ubuntu node) lifted the item there: filesystem_apt's dist-upgrade check passed in the same re-verification.

Options (as for filesystem_apt):
- **A:** a rhel9 node baseline with the repositories' updates applied (Salatiel takes the snapshot; the same procedure
  as P8NODE_BASELINE_GREEN_v6). Every RHEL variant would then run against it.
- **B:** let a mutating check's action run longer than 600 s (a runner change with tests), for this check.
- **C:** record the check as environment-limited on this uplink for the approval report, with its 2026-11-19 passes as
  the evidence that yum-update-dist.sh works.

Recommendation: C now, and A, as it worked for the Ubuntu node.

Related, not this class: on 2026-11-28 four RHEL variant runs (extra_packages_el, hello_world_flask, node_base,
packages_base) failed when `subscription-manager repos --list-enabled`, the guard of extra_packages_el's
codeready-builder exec, exceeded Puppet's exec timeout (300 s), while the same command took 7.6-8.1 s at 11:50 UTC on a
fresh rhel9 node; the four re-runs passed (extra_packages_el, hello_world_flask, node_base, packages_base: results/<class>/ of 2026-11-28).

## 2026-11-29: the rename review fails on this item (for HQ; ruling 9 asks for identical runs)
Rename review 20261129T063918Z: rename_only ok, rerun ok (the reviewer's re-run 20261129T062150Z-reviewer agrees with
the author's run), reverified fail. The only differences from the last run reviewed before the rename
(20261119T040638Z-reviewer) are the-full-update-script-leaves-nothing-to-update: action rc 0 -> 124, passed True ->
False, outcome ALL_PASS -> FINDINGS. The reviewer's re-run repeats it: `probe timed out after 600s` (rc 124), then
`pending rc=100`. Every other check keeps its verdict. This is the environment item above (options A-C, recommendation
C now and A); the class stays FAIL in the rename review until a ruling. Unlike filesystem_apt (option A lifted it there),
the rhel9 baseline has not been refreshed.
