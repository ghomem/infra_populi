# packages_base on RedHat: `unattended_upgrades => true` installs dnf-automatic but turns nothing on — for HQ

**Reason corrected 2026-12-13 (HQ 2026-12-13 (2) ruling 4):** the deferral below gave "no production node is on RHEL" as its reason. The production counts show 3 RedHat machines (8.10, 9.3, 9.7; diagnosis/fleet_os_counts.md). The reason is now Salatiel's decision of 2026-12-13 that RHEL is not a focus; the deferral stands.

**Status: ruled 2026-12-09 (HQ 2026-12-09 (2) ruling 1): recorded as a behaviour finding, not an open row (the lab tests it: check on-redhat-unattended-upgrades-are-turned-on-when-asked fails on rhel9), accepted as known by Salatiel (no production node is on RHEL); the fix goes to the Phase 5 backlog (row 17) and the limitation to the documentation list (item 4). Before the ruling: open; a behaviour finding of the baseline class (release-0.9.10, unchanged in this migration). Escalated
under the run rule because the fix has more than one reasonable design; the run continued. Not a Phase 1 FAIL: the
manifest is the baseline's.**

## How it was found
packages_base's review on the default platform (20261209T072614Z, 24.04/RHEL 9, FAIL on coverage). It ran on the set
as corrected in the 26.04 pass, whose Ubuntu unattended run now shows unattended upgrades in effect. The reviewer named
the RedHat counterpart: the rhel-unattended run (production sets the parameter on 1 node statement) is shown only as
dnf-automatic installed (`rpm -q`).

## What the class does on RedHat (manifests/packages_base.pp:53-58)
With `unattended_upgrades` true it declares `package { 'dnf-automatic': ensure => installed }` and nothing else: no timer
or service, and no `/etc/dnf/automatic.conf`.

## Measured on p8lab-rhel9 (P8LAB_RHEL9_BASELINE_v5, RHEL 9.9), 2026-12-09
After a revert, `dnf install dnf-automatic` (what the resource does) installed dnf-automatic-4.14.0-37.el9. Then:
- dnf-automatic.timer, dnf-automatic-download.timer, dnf-automatic-install.timer and dnf-automatic-notifyonly.timer:
  all `disabled` and `inactive`, with no systemd preset line naming them;
- /etc/dnf/automatic.conf: `upgrade_type = default`, `download_updates = yes`, `apply_updates = no`.

So on RedHat nothing ever runs dnf-automatic, and if something did, it would only download. Unattended upgrades stay
off although the parameter says on.
- On Ubuntu the same parameter works: unattended-upgrades' package turns on the daily step (20auto-upgrades), and the
  apt timers are on by default on production. In the lab they are off in the baselines, so the set shows it with a dry
  run, check unattended-upgrades-run-when-asked.

## Production
- The parameter is true only where node_base_domain_desktop declares packages_base (`unattended_upgrades => true`); the
  fleet count is 1 node statement.
- node_base and node_base_desktop pass false.
- Whether that node is RedHat was not read (fleet data is read by names and counts only). A domain desktop is most
  likely Ubuntu, where the parameter works.

## Options
1. **Enable `dnf-automatic-install.timer`** when the parameter is true on RedHat: download and apply all updates daily.
   This is the nearest to the parameter's name, but broader than Ubuntu's default, which applies security updates only.
2. **Enable `dnf-automatic.timer` and manage automatic.conf** with `upgrade_type = security` and `apply_updates = yes`:
   the nearest to Ubuntu's unattended-upgrades default (security only).
3. **Leave the class as it is:** record an open row that on RedHat the class only installs dnf-automatic, and add it to
   the Phase 5 backlog. No behaviour change.

Recommended: 3 for Phase 1, and 2 in Phase 5. Production's only user of the parameter is a domain desktop, and the
choice between 1 and 2 is an update policy for RedHat nodes, which is Salatiel's. Until HQ rules, packages_base's
default-platform state is this finding; its 26.04 review passed (RedHat is not run there).

## Reproduced (HQ 2026-12-09 (2) ruling 1 applied)
- Check on-redhat-unattended-upgrades-are-turned-on-when-asked (rhel-unattended run on rhel9) failed in the author run
  20261209T213912Z and again in the reviewer's run: `dnf-automatic` installed, 0 enabled dnf-automatic timers.
- Review 20261209T223900Z: PASS with this finding reproduced. The other runs pass, and coverage is 10 items, all shown
  by a check. `phase3.py state packages_base` reads "finding", which Salatiel accepts as known.
