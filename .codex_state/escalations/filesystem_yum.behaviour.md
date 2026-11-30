# filesystem_yum — behaviour finding, ENVIRONMENT: the full-update check cannot finish within 600 s on the rhel9 node (RULED 2026-11-29: environment-limited, then a refreshed rhel9 baseline; CLOSED 2026-11-30: it passes on P8LAB_RHEL9_BASELINE_v4, and the surface script's report is local change #27)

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

## 2026-11-30: ruled (HQ 2026-11-29 rulings on the rename re-verification, ruling 2) and closed; local change #27
Recorded as environment-limited (rules/environment_rulings.yml). The rhel9 baseline was refreshed in one sitting on
mains: P8LAB_RHEL9_BASELINE_v4 (30644be2; 335 packages in 19 min 7 s, RHEL 9.5 -> 9.9, openvox-agent held at 8.24.2).
On v4 the full update finishes (results/filesystem_yum/20261129T211719Z-author: the run took 139 s).
The re-run's reviews found two purpose gaps that the refresh exposed, both corrected (notes/filesystem_yum.md):
- round 1: with every package current, the surface check held without the script doing anything; its action now puts
  ca-certificates one version behind first;
- round 2: the surface script's report of what it updated was in no outcome. The new check failed on the baseline
  script: dnf 4 prints `Upgrading`, the script filtered for yum 3's `Updating`, so the report was empty on RHEL 8 and
  later. Fixed as local change #27 (re-migration 84519683): before 20261129T223624Z-author (0 report lines), after
  20261129T225329Z-author (1).
Phase 1 PASS reviews/filesystem_yum/20261129T230937Z.json; Phase 3 PASS checks/reviews/filesystem_yum/20261129T231554Z.json;
rename review PASS reviews/rename/filesystem_yum/20261129T232225Z.json.
