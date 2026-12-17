# Master installer rehearsal, pass 3 (HQ 2026-12-15 (5) item 8; resumed by HQ 2026-12-17 item 3)

A fresh agent, given only the two pages (Puppet Master Configuration, Node Configuration, as of wiki 74b2f8e / de71c15)
and the lab's access rules, built a master on a stock 26.04 cloud image (p8lab-inst2604 at P8LAB_INST2604_STOCK_v2) and
registered a stock 24.04 node (p8lab-inst2404 at P8LAB_INST2404_STOCK_v2) with the node installer.
The script ran from `main` at bd6f3720 (`git describe`: ubuntu2604-confirmed-111-gbd6f3720).

## Outcome: clean pass

- Master: `install-puppet-master.sh --answers FILE`, first run, RC=0, `Done: puppet.example.com is an OpenVox 8 master`.
  The page's checks: `puppet agent -t` exit 2 with no Error line (only `Exec[apt_update]`), `ca list --all` shows the
  master with `DNS:puppet, DNS:puppet.example.com`, `puppet module list` without `invalid` (the two expected Missing
  dependency warnings), `status/v1/simple` from the node-to-be answers `running`.
- Node: node statement written as `deployment`, installer run, fingerprint compared on the master and signed; the
  installer's first agent run reported `exit 2: it applied changes; 0 warning(s)` (`Applied catalog in 114.43 seconds`,
  no Error line). After a reboot: hostname and /etc/hosts line kept, `puppet agent -t` exit 2 with only
  `Exec[apt_update]`, the agent service inactive and disabled.
- No script defect. Not done: step 2's interactive Hashman password change (the lab wrapper has no terminal); the page
  now names the command that shows the temporary password.

## Page gaps found (all fixed in the wiki, local commit 2bf7859)

1. Node page: the signing needs a second session on the master, or the stop-and-rerun path; both are now named as
   normal routes. The agent took the stop-and-rerun route (the wrapper runs one command at a time); the rerun kept the
   pending request and went on, as the page says.
2. Master page: no expected length for the run; now the two measured lengths and the longest step.
3. Both pages: `Exec[apt_update] ... executed successfully (corrective)` appears on every run and is not drift.
4. Master page: the command that reads the temporary password file; the change needs an interactive terminal.
5. Master page: r10k's `puppetlabs-resource_api has been deprecated` warning (log only) is expected.

## Times (UTC, `date -u` around each script)

- Master installer: 22:09:38 to 23:02:26, 52 min 48 s (the `Installing openvox-server` step printed 23 "still working"
  lines). Pass 2's master run took 9 min 28 s.
- Node installer after signing: 23:12:20 to 23:15:28, 3 min 08 s; the first agent run 114.43 s by its own report.
- Check runs: node after reboot 8.03 s, master 5.74 s.
