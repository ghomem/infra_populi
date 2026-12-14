# Drafts (HQ 2026-11-23 ruling 3: scratch is not storage)
Work in progress worth keeping, committed as drafts: nothing here is applied by a tool. A draft moves to its real place
(and out of this directory) when it is used.
- (test_suite_notes.md moved into .codex_state/test_suite_design.md's appendix, 2026-11-26.)
- (sweep/ emptied 2026-11-26: the sweep's drafts were run, reviewed and committed as .codex_state/checks/<class>.yml,
  and its run helper removed.)
- `bootstrap2604.sh` (HQ 2026-12-02 (2) ruling 8, moved from the session scratch): the bring-up of a 26.04 server node
  built fresh from the cloud image (`lab_vm.sh create`), run as root on the node over lab_exec.sh: the master in
  /etc/hosts, OpenVox's 26.04 apt repository, openvox-agent 8.34.0, puppet.conf as on puppet8node, the agent service
  and apt's daily timers disabled, the facts printed. Used for ubuntu2604 and puppetserver2604 (2026-12-03), corrected
  on the way: it waits for a first-boot apt run, holds the agent, and survives `systemctl is-enabled`'s exit code.
- The 26.04 desktop clones (2026-12-03, HQ 2026-12-01 ruling 4), as used, kept for the next clone:
  - `reidentify.sh <old> <new> <old ip> <new ip>`: new host keys, hostname, machine-id, certname and host-only
    address, run over the session verified at the source's address (first_contact.py --static);
  - `upgrade2604.sh` and `upgrade2604_leg2.sh`: the 24.04 updates, then do-release-upgrade, detached and measured;
  - `finish_desktop2604.sh <certname>`: OpenVox's 26.04 repository and agent 8.34.0 held, and the services off.
  - Lessons, also in escalations/ubuntu-2604-build-2026-12-03.md: set GRUB's install device to the clone's own disk
    before the upgrade, and pass dpkg `--force-confdef --force-confold`.
- `report-1213.md` (HQ 2026-12-14 ruling 4, moved from the session scratch): the draft of the report on HQ 2026-12-13's
  three messages, with `{{...}}` placeholders for the parts still open. It moves to
  `.codex_state/escalations/hq-2026-12-14-report.md` when it is finished.
