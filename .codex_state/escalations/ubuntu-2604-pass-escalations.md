# The 26.04 pass after its first ten (HQ 2026-12-09 (2) ruling 6): escalations, in the order they came — for HQ

The pass continues through these; each is escalated here in full and listed in the end report.

## 1. filesystem_apt, the pre-24.04 arm (waits on HQ 2026-12-09 (2) ruling 3)
- **The item:** manifests/filesystem_apt.pp:127-130, the `else` arm of local change #29: libopenscap8 for Ubuntu releases
  before 24.04, kept for re-pointed production nodes that may still be on 22.04 (HQ 2026-12-02 (2) ruling 5).
- **The state:**
  - On 26.04 it is "not run on this platform", and the 26.04 review passed (20261210T025033Z).
  - On the default platform no lab kind runs it: os_branches lists rhel9, from RedHat facts, but no lab kind is Ubuntu
    before 24.04, and node_base declares filesystem_apt only on Debian. So the default-platform review FAILs on it
    (20261210T010920Z). Its other item (the desktop run's server_mode) is corrected (round 1).
- **What it needs:** the open row naming the arm, lifted by a planned 22.04 kind. That entry is what ruling 3 decides
  from the production counts (prod_os_counts.sh, prepared for Salatiel).
  - The rhel9 listing would also go away with a platform-scope record for filesystem_apt (Debian-only: it installs apt
    scripts; node_base declares it on Debian only). That is a ruling, as for the four classes of HQ 2026-12-04 ruling 4.
- **Recommended:**
  - Rule filesystem_apt Debian-only (rules/platform_scope.yml).
  - Add the 22.04 entry if the counts show 22.04 nodes.
  - Then one default-platform run and review of the set.
