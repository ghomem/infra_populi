# filesystem_apt — behaviour findings: a custom apt_surface_list was not joined (CLOSED 2026-11-25: local change #24); the dist-upgrade check cannot finish within 600 s on this uplink (RULED 2026-11-26: option C now, option A before the rename's re-verification; CLOSED 2026-11-30: the rename review's PASS with the check environment-lifted, HQ 2026-11-29 ruling 1)

Found by the sweep's variant run `custom` (results/filesystem_apt/.json): with apt_surface_list ["vim", "less"] the
surface script renders `SURFACE="["vim", "less"]"`. At the baseline, manifests/filesystem_apt.pp:59-61 assigns the
array itself (`$_apt_surface_list = $apt_surface_list`), unlike the server and desktop lists, which are joined with
spaces (lines 52-58); the template writes `SURFACE="<%= @_apt_surface_list %>"` (apt-update-surface.sh.erb:5), which is
the array's text. The shell then reads SURFACE as `[vim,` and `less]`, so the script updates neither package.

Production use: no production node statement sets apt_surface_list on filesystem_apt or node_base
(diagnosis/fleet_variant_usage.md); node_base forwards its default [] (node_base.pp:117-122). So the defect does not
reach production today, but a custom list cannot work.

One clear fix: `$_apt_surface_list = join($apt_surface_list, " ")`, as for the other two lists. Under the run rule
this is a policy-B local change (before evidence: the run above; after: the same check). Queued after the sweep.

## 2026-11-25: second item, ENVIRONMENT (escalated): the dist-upgrade check cannot finish within 600 s on this uplink
Found by the before run of the surface-list local change (results/filesystem_apt/20261125T214543Z-author): the base
run's `the-full-update-script-leaves-nothing-to-upgrade` failed with action rc 124. phase3.py ended the action at its
600 s limit (a mutating check's `timeout` may not exceed 600 s, phase3.py:611) while apt-update-dist.sh was still
running `apt-get dist-upgrade`; the effect then read "199 upgraded, 20 newly installed" still pending. Measured on the
node afterwards (a later variant's fresh revert): 250 upgraded and 27 newly installed pending, 986 MB in 277 files
(`apt-get --print-uris`). The same check passed on 2026-11-23 in four author and reviewer runs (0 left to upgrade):
the node baseline (v5 = v4 + the paravirt provider, packages as v4 had them) falls further behind the Ubuntu archive
every day, and the downloads go through this uplink. The class's script does what the baseline says; the backlog is
the lab's.

Options (more than one reasonable design, so escalated under the run rule; the run continues):
- **A:** a node baseline with the archive's updates applied (P8NODE_BASELINE_GREEN_v6), taken by Salatiel. It moves
  every class's clean state forward, and every set would then run against it.
- **B:** let a mutating check's action run longer than 600 s (a phase3.py change with tests), and give this check the
  time the uplink needs.
- **C:** record the check as environment-limited on this uplink for the approval report, keeping its 2026-11-23
  passes as the evidence that the script works.
Recommendation: C now (the 2026-11-23 passes show the behaviour; nothing in the class changed since), and A at the
next baseline Salatiel takes for other reasons.

## 2026-11-26: local change #24 done; the timeout reproduced by the reviewer
- **Surface list (CLOSED):** local change #24 joins a custom list with spaces (bb5bafd). Before:
  results/filesystem_apt/20261125T214543Z-author (variant custom rendered `"["vim", "less"]"`); after:
  results/filesystem_apt/20261125T233018Z-author (`"vim less"`). Phase 1 PASS (reviews/filesystem_apt/20261126T005123Z),
  Phase 3 PASS (checks/reviews/filesystem_apt/20261126T014008Z). The first Phase 1 review failed on records only:
  review_class.py read a local change's after-check from the base run alone; fixed in 66e621d (a row names a variant's
  check as `<id> (variant <name>)`).
- **Dist-upgrade timeout (OPEN):** the reviewer's run reproduced it (action rc 124 at 600 s; 201 upgraded and 20 new
  pending after; 255 and 27 on the clean node) and judged it environment, not the class. The options above stand.

## 2026-11-26: ruled (HQ review of design note F, ruling 9)
Option C now: the check is recorded as environment-limited on this uplink, with its 2026-11-23 passes (four author and
reviewer runs, nothing left to upgrade) as the evidence that apt-update-dist.sh works. Option A, a fresh node baseline,
is taken just before the rename's full re-verification, so that pass runs on an up-to-date machine.

## 2026-11-28: the re-verification after the rename; one observation for the documentation list (needs HQ)
- **Dist-upgrade timeout: lifted by option A.** On P8NODE_BASELINE_GREEN_v6 the-full-update-script-leaves-nothing-to-upgrade
  passed (results/filesystem_apt/20261128T035659Z-author).
- **The relevant-updates checks (authoring, two rounds):** v6 has no pending High update, so the set now makes wget and
  libexpat1 pending (release versions; Canonical rates their fixes Medium): a High run leaves them out, a Medium run
  lists them (notes/filesystem_apt.md).
- **Observation, for the documentation list if HQ agrees:** on a machine without Ubuntu Pro the job also lists packages
  whose fix ships only through ESM (Canonical's USN OVAL file carries those fixes): measured on a fresh v6 node at Medium,
  liburiparser1 listed at Installed = Candidate = 0.9.7+dfsg-2build1, `pro status`: not attached, esm-apps and esm-infra
  available. apt-update-relevant.sh cannot install such an entry, so it stays on the list. Baseline behaviour on every
  release; production's threshold is High, where no such entry appeared in these runs.

## 2026-11-29: the rename review fails on an improvement (for HQ; ruling 9 asks for identical runs)
Rename review 20261129T015835Z: rename_only ok, the reviewer's re-run agrees with the author's (rerun ok), reverified
fail. The only differences from the last run reviewed before the rename (20261126, P8NODE_BASELINE_GREEN_v5) are
the-full-update-script-leaves-nothing-to-upgrade: action rc 124 -> 0, passed False -> True, outcome FINDINGS ->
ALL_PASS. That is the environment item ruled 2026-11-26 (option A, a fresh node baseline before this re-verification):
on P8NODE_BASELINE_GREEN_v6 the full update finishes. Every check both runs hold otherwise keeps its verdict, and the
set as it stands passed its phase 3 review (20261128T154620Z). Options: A. accept the difference as the ruled
environment item's lifting (the class's PASS for the rename); B. treat it as ruling 9 states it (a FAIL that stays
for the report). Recommendation: A.

## 2026-11-30: ruled (HQ 2026-11-29 rulings on the rename re-verification, ruling 1) and closed
Accepted as PASS. A check that failed only for a recorded environment reason and now passes on the new baseline is not a
rename difference. The record is rules/environment_rulings.yml, and rename_review.py leaves such a check out of the
comparison and says so in the verdict (478a5b40). Rename review reviews/rename/filesystem_apt/20261129T234315Z.json:
PASS with 1 environment-lifted check (the-full-update-script-leaves-nothing-to-upgrade); the reviewer's re-run
20261129T232526Z agrees with the author's.
