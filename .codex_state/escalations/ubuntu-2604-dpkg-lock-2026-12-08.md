# The dpkg lock on the 26.04 nodes: apt 3's udev trigger, not a timer — for HQ (HQ 2026-12-04 ruling 2)

**Status: closed 2026-12-09: HQ 2026-12-09 ruling 1 approved option 1; the four 26.04 baselines are v2 with the empty override, verified quiet after a revert (DESIGN_DECISIONS 2026-12-09). Before that ruling: open. Ruling 2's own path (a timer or service the 24.04 baselines have off, turned off the same way) does not
fit: the 26.04 baseline already has the timer off the same way, and a new trigger starts the service anyway. It blocks
the 26.04 pass: any class that installs a package can meet the lock in its first agent run after a revert.**

## What holds the lock (measured on p8lab-ubuntu2604, 2026-12-08, right after `revert_node.sh --node ubuntu2604`)
- `fuser -v /var/lib/dpkg/lock-frontend /var/lib/dpkg/lock`: held by `unattended-upgr` (pid 1651) in every sample, at
  about 0, 30, 60, 90, 120 and 180 s after the revert; at the last sample the process had run 203 s and still held it.
- Its parents: `/bin/sh /usr/lib/apt/apt.systemd.daily update` and `apt.systemd.daily lock_is_held update`, i.e.
  apt-daily.service, which runs `unattended-upgrade --download-only`. `packagekitd` was also running.
- The system journal: `systemd[1]: Starting apt-daily.service - Daily apt download activities...` at 15.8 s after boot.
- **Not the timer:** `systemctl is-enabled apt-daily.timer apt-daily-upgrade.timer`: disabled, disabled;
  `systemctl is-active apt-daily.timer`: inactive. The timer is off exactly as on the 24.04 node, where `systemctl
  list-unit-files` shows the same states (apt-daily.timer and apt-daily-upgrade.timer disabled, unattended-upgrades.service
  disabled).
- **The trigger:** `systemctl show apt-daily.service -p WantedBy`:
  `WantedBy=sys-devices-pci0000:00-ACPI0003:00-power_supply-AC.device`. The rule is
  `/usr/lib/udev/rules.d/61-apt.rules`, from the package apt (3.2.1ubuntu0.1):
  `ACTION=="change", SUBSYSTEM=="power_supply", KERNEL=="AC", ATTR{online}=="1", TAG+="systemd",
  ENV{SYSTEMD_WANTS}+="apt-daily.service"`. VirtualBox's ACPI AC adapter reports online at boot, so every boot of a
  26.04 lab node starts it.

## Why the 24.04 and 26.04 baselines differ
The 24.04 nodes run apt 2.8.4ubuntu0.1, which has no `61-apt.rules` (the same search on puppet8node finds nothing).
apt 3 added the AC-power trigger. Disabling the timer, which is how the 24.04 baselines keep apt quiet, no longer covers
every way apt-daily.service starts.

## Options
1. **Override the rule in the four 26.04 baselines:** an empty `/etc/udev/rules.d/61-apt.rules`, which replaces the
   package's rule of the same name (udev's standard override). Then re-baseline (`lab_vm.sh snapshot take`, nodes.yml
   to v2). Narrowest: apt-daily.service and its timer stay as on 24.04; the package keeps its file.
2. **Mask apt-daily.service** in the four baselines. Also effective, but it is stronger than the 24.04 state (there the
   service can still be started by hand or by a dependency).
3. **Wait instead of turning it off:** revert_node.sh waits until apt is idle after each boot. Nothing on the nodes
   changes, but every 26.04 revert waits for the download to finish over the uplink, which this run did not see finish
   in 205 s.

Recommended: 1, for each 26.04 kind that has the rule (ubuntu2604, puppetserver2604, kubuntu2604, gnome2604). Only
ubuntu2604's apt version and rule were read (apt 3.2.1ubuntu0.1); the other three run 26.04 (agent read, 2026-12-08),
and each is checked for the file before its baseline is changed.

## Recorded meanwhile
- Cutover list row 16 (rules/documentation_list.md): a fresh 26.04 production node can meet the same lock in its first
  agent runs after a boot on mains power.
- Not done: no baseline is changed until HQ chooses.
