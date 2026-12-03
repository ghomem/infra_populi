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
