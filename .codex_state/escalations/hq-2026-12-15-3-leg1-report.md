# HQ 2026-12-15 (3), first leg: report (stopped for HQ after item 7)
Items 1-7 of the instruction, with HQ 2026-12-15 (4) on the export script. Nothing was pushed to the wiki. The lab is
down. Two escalations are open, and Salatiel has steps of their own ("FOR SALATIEL"). Every number below is measured or
copied from a result file.

## What changed
1. **F2, the MySQL conversion rule** (ca5d5c8d).
   - convert_consumers.py turns an old-API `mysql_server` into `mariadb_server`: resource-like and include forms, their
     files' `Class[...]` references, and the Hiera keys. `check` fails on any leftover.
   - A declaration is the new API only if a new-only parameter is visible (`ssl_chain`, `ssl_key`, `ssl_cert`,
     `base_dir`, `version`).
   - Only parameter names are printed.
   - Cutover row 23 is added and row 21 corrected. The production reason given for #45 is recorded as not applying;
     #45 stands on the module's need (root's native hash; ERROR 1524 without the plugin).
2. **F3, local change #47 (mariadb_server).** The initialisation follows the data directory the merged options give.
   - **Before (24.04):** the datadir variant's catalog was refused.
   - **After:** 24.04 ALL_PASS, and the existing-data check still holds.
   - **Reviews:** Phase 1 PASS (after one records FAIL on the cell's form) and Phase 3 24.04 PASS.
   - **26.04: OPEN.** A moved directory meets AppArmor's enforcing `mariadbd` profile, which allows data only under
     /var/lib/mysql and /var/lib/mariadb. escalations/mariadb_server.datadir-2604.md gives two designs, and I recommend
     the class writing its local AppArmor rule, as mysql_server does. Production moves no data directory.
3. **F4, upstream defect (node_base_desktop):** `ssh_port` is passed to firewall_secure.
   - **Before:** the peer got `2222 none / 22 none`.
   - **After:** ALL_PASS on 24.04 and 26.04.
   - **Reviews:** Phase 1 PASS, and Phase 3 PASS on both releases.
4. **The compile run's preparation:**
   - prod_compile_export.sh, which per HQ 2026-12-15 (4):
     - scrubs secret-looking Hiera values in the agent's Ruby;
     - has `--list-keys` and `--scrub-key`;
     - drops only the SSH host keys;
     - words the labels correctly.
   - fleet_compile_bundle.sh, which puts the bundle on the lab master, and convert_consumers.py `--quiet`.
   - The compile runner itself is built once the bundle is on the master.
5. **F5:**
   - **util/install-puppet-node.sh on OpenVox 8:** Ubuntu 24.04 and 26.04 and RHEL 9, one script with `--desktop`. The
     /var/lib/puppet convention is kept, the agent is held, and `--agent-version` pins a version.
   - **node-examples migrated:** the 874f854 database examples, `jump`, no MCollective, a mandatory parameter and two
     variable errors fixed. All 29 compile on the lab master (examples_compile.sh, and test_node_examples' lab test).
   - **metadata.json** points here.
6. **Foolproofing:** five passes by fresh agents given only the page draft and the script, on stock Ubuntu 24.04.5 and
   26.04.1 cloud images (new planned kinds inst2404 and inst2604).
   - **Passes 1-4** found the defects listed below, each fixed and re-pushed.
   - **Pass 5:** clean on both releases. No stuck point, the fingerprints matched, and the check run matched the page.
   - **Then the baselines:** eight kinds rebuilt with the installer (see "Baselines").
7. **The agent-path sweep:** the table below.
   - **The module:** reads the agent's own ssldir from a new fact, `infra_populi_agent` (local change #48, rsyslog_base).
     - **Before:** APPLY_FAILED on the installer-built 26.04 node, which is F1 reproduced in the lab.
     - **After:** ALL_PASS on 26.04 (installer-built), 24.04 (default layout) and RHEL 9 (installer-built).
     - **Reviews:** Phase 1 PASS (round 3 of 3; both FAILs were the row's wording) and Phase 3 PASS on both platforms.
   - **The lab tools and 15 sets:** ask the agent for its paths.
   - **The hashman plugin example:** asks the agent for its lock. Before and after: see the sweep.
   - **The MCollective orphans:** retired.

## The foolproofing passes, in short
| pass | stuck or confused at | fixed |
|---|---|---|
| 1 | the master's name unresolved (my lab stand-in: cloud-init rewrote /etc/hosts at boot); no prerequisites on the page; the domain line never written on cloud images; silent apt wait; a harmless Error line in the log; the log wiped on rerun; locale rewritten after every boot | the stand-in into cloud-init's template (STOCK_v2); the page's "Before you start"; the script's /etc/hosts edit, apt progress, appended log; the locale escalated |
| 2 | 26.04: apt's own download held apt for more than 15 min; some messages only on screen; exit code 2 unexplained; no fingerprint check | Ubuntu's background apt jobs paused; every message logged; the page explains exit 2 and the fingerprint |
| 3 | the script printed the CRL's fingerprint, not the request's; the apt job never paused (a oneshot unit reads "activating"); 12 silent minutes of a slow download | the request's own line; `activating` handled; a "still working" line each minute |
| 4 | none blocking; 5 minor (timing text, a silent first run, a repeated warning, `(corrective)` unexplained, sudo in a hint) | all fixed |
| 5 | none: a clean pass on both releases | cosmetic notes kept for HQ, below |

Not covered by the passes: **desktops** (no stock desktop image). The desktop path ran in the baseline rebuilds, where
it found that a stock Ubuntu 24.04 desktop has no curl: `curl | bash` ran nothing and exited 0. The page now gives
desktops a `wget` command. **RHEL 9** ran only as the rhel9 kind's rebuild, from its existing baseline: no stock RHEL
image is in the lab.

## Baselines
| kind | new baseline | agent (held) |
|---|---|---|
| ubuntu2 | P8LAB_UBUNTU2_BASELINE_v4 | 8.24.2 |
| rhel9 | P8LAB_RHEL9_BASELINE_v6 | 8.24.2 |
| kubuntu | P8LAB_KUBUNTU_BASELINE_v4 | 8.24.2 |
| gnome | P8LAB_GNOME_BASELINE_v3 | 8.24.2 |
| ubuntu2604 | P8LAB_UBUNTU2604_BASELINE_v3 | 8.34.0 |
| ubuntu2604s | P8LAB_U2604S_BASELINE_v2 | 8.34.0 |
| kubuntu2604 | P8LAB_KUBUNTU2604_BASELINE_v3 | 8.34.0 |
| gnome2604 | P8LAB_GNOME2604_BASELINE_v4 | 8.34.0 |
| ubuntu (puppet8node) | prepared; **Salatiel takes P8NODE_BASELINE_GREEN_v7** | 8.24.2 |

Each rebuild:
- took the previous baseline and removed the old agent state;
- ran the page's command at the kind's tested agent version;
- signed the certificate after comparing its fingerprint;
- made one first run with an empty catalog;
- disabled the agent service for the lab (a desktop's installer enables it).

Not rebuilt: dc (the Samba domain controller stand-in) and the two Puppet-server kinds, whose agent shares the server's
ssldir, like the production master.

## Flags for HQ
- **The secure_path edit:** the installer adds /opt/puppetlabs/bin to sudo's secure_path, as production's installer
  always did. The installer-built baselines therefore carry the edit that HQ 2026-12-14 (2) ruling 3 told the next
  24.04 refresh to drop. That ruling aimed at a hand edit production does not have; this one production has. Keep it?
- **The static resolv.conf:** it goes with the ubuntu kind's v7 (the prepared state). Its dependent sets are in the
  re-run list.
- **The laptop's agent Ruby:** the export tests run the scrubber in the laptop's puppet-agent 5 Ruby. It only
  interprets the script; nothing is installed and puppet is not run.
- **Cosmetic notes from pass 5, not applied** (the clean pass ran on this text):
  - the page's `(corrective)` wording around apt_update;
  - "still working" lines that do not name the step;
  - ANSI codes and `WARNING:` prefixes in the install log;
  - how to become the deployment user and validate the node file;
  - a reboot command.
- **An SSH note:** OpenSSH 10's client warns that a node's SSH offers no post-quantum key exchange. That is ssh_secure's
  kex list. A lead for Phase 5, not measured further.

## Item 7: every assumed agent path (the sweep), and what was done
The rule (HQ 2026-12-15 (3)): nothing assumes an agent directory. The module reads the agent's own ssldir and vardir from
a fact (`infra_populi_agent`, lib/facter/infra_populi_agent.rb), `ssldir_override` still wins. Scripts outside a run ask
the agent (`puppet config print <setting> --section agent`). The package's binary path `/opt/puppetlabs/bin/puppet` is
fixed by the AIO/OpenVox packaging, not an agent directory, and stays.

### The module (manifests, templates, files)
| where | what it assumed | verdict | done |
|---|---|---|---|
| rsyslog_base.pp:32-42 (#23) | ssldir /etc/puppetlabs/puppet/ssl for any AIO agent (from aio_agent_version) | wrong on an installer-built node (F1; production confirmed) | #48: the fact; before APPLY_FAILED on the installer-built 26.04 node, after: see below |
| rsyslog_client (through rsyslog_base) | the same | follows #48 | its set re-runs (fixture and probes changed) |
| templates/hashman/plugins/1/hashman-puppet.sh.erb | lock /var/lib/puppet/state/agent_catalog_run.lock; `puppet` from PATH | an example the module does not render (hashman_base only creates plugins/1); right for installer nodes, wrong for a default agent such as the master's | rewritten to ask the agent (`config print agent_catalog_run_lockfile`) and to call /opt/puppetlabs/bin/puppet |
| templates/hashman/plugins/1/hashman-mco.sh.erb | MCollective | an MCollective orphan | retired with the other orphans (HQ ruling) |
| files/sysmon/nagios-puppet.sh (#4, #31) | none: finds the lock by its message text; adds /opt/puppetlabs/bin to PATH (the package path) | holds on both layouts | no change |
| files/etc/puppet_boot_run.sh (#13) | none: asks `puppet agent --configprint agent_catalog_run_lockfile` | already the rule | no change |
| files/sysmon/check_puppet_cert_health.py (#19) | the CA's signed directory (/etc/puppetlabs/puppetserver/ca, or Puppet <= 6's) | a Puppet server's CA, not an agent directory | no change |
| letsencrypt_base.pp:108 | /etc/puppetlabs/puppet/extra_files/ssl | the master's fileserver mount (a site convention), not an agent directory | no change |
| templates/fw_secure_extra/load_geoip_dbip_cron.sh.erb | `sudo puppet agent ...` through sudo's secure_path | an orphan: no manifest renders any fw_secure_extra template | none (listed for HQ) |
| files/mcollective/**, templates/mcollective/** | MCollective's agent paths | orphans | retired (HQ ruling) |

### The lab (tools and check sets)
| where | what it assumed | done |
|---|---|---|
| revert_node.sh node_state_token | /opt/puppetlabs/puppet/public/last_run_summary.yaml | the agent's `lastrunfile` |
| test_class.sh (coverage, run summary, run-2 report, pluginsync count) | /opt/puppetlabs/puppet/cache/client_data, .../public, .../state; pluginsync under /opt/puppetlabs/puppet/cache | the agent's `client_datadir`, `lastrunfile`, `lastrunreport`; pluginsync = File notices outside Stage[main] |
| 15 check sets (probes) | the cached catalog, last_run_summary/report, resources.txt, the run and disable locks, /etc/puppetlabs/puppet/ssl | probe helper `p8_agent SETTING` |
| node fixture p8test_ssldir_copy (both copies) | copied /etc/puppetlabs/puppet/ssl | copies the agent's own ssldir |
| prod_os_counts.sh, prod_compile_export.sh | the facts caches of the three layouts (they search all three) | no change |

The hashman example, before and after (the agent call replaced by an echo, the agent's own lock file held, 2026-12-15):
- **Default-layout 24.04 node** (as a master's agent):
  - old: went on at once (it watched /var/lib/puppet/state/...);
  - new: waited.
- **Installer-built 26.04 node:** both waited.

## Open escalations (for HQ)
- **escalations/mariadb_server.datadir-2604.md:** a moved MariaDB data directory on 26.04 needs an AppArmor rule. Two
  designs; I recommend the class adding it.
- **escalations/filesystem_base.locale-reboot.md:** /etc/default/locale is rewritten after every boot on Ubuntu 24.04
  and 26.04, by systemd's tmpfiles rule. The release-0.9.10 resource is unchanged, and 58 production statements declare
  the class. Three designs; I recommend managing /etc/locale.conf where the path is the tmpfiles link.

## The sets that need re-running on the new baselines
- **Every set's latest run predates the rebuilt baselines.** That is, in substance, cutover row 13's full pass, and HQ
  2026-12-14 (2) ruling 3's re-runs of the sets that depend on the sudoers edit and the static resolv.conf fall inside
  it.
- **First,** the sets whose files changed in this leg (their reviews are stale), on both platforms:
  - dns_client, filesystem_base, filesystem_base_desktop, firewall_addon_hosting, nginx_static_domain, node_base,
    packages_base, puppet_boot_run, rsyslog_client, ssl_nginx, ssl_postfix, sysmon_base, user_desktop,
    user_desktop_sudoer (probes through `p8_agent`; rsyslog_client also through its fixture);
  - mariadb_server, on 26.04, after HQ's ruling on the AppArmor escalation.
  - Already re-run and reviewed on the new baselines: rsyslog_base (#48) and, before the rebuild, node_base_desktop
    (F4).
- **On 24.04/RHEL 9:**
  - 52 sets touch a rebuilt kind (their node, a variant or a peer): caching_nameserver dns_client docker_container
    extra_packages_el filesystem_base filesystem_sec filesystem_yum firewall firewall_addon_web firewall_addon_xrdp
    firewall_ipv6_drop firewall_ipv6_drop_policy firewall_ipv6_drop_policy_desktop firewall_secure firewall_secure_extra
    gnome_lock_screen hashman_base hashman_web hello_world_flask hello_world_flask_common linux_policies_user
    mariadb_server mount_shares_desktop mysql_db network_vpn nginx_base nginx_frontend nginx_frontend_domain
    nginx_frontend_mail nginx_static_domain node_base node_base_desktop openvpn_nm_connection openvpn_server
    openvpn_set_vpn_passwd_file packages_base postfix_smtp_base postfix_smtp_node rsyslog_base rsyslog_client
    ssh_secure ssl_base ssl_nginx ssl_nginx_domain ssl_postfix sync sysmon_base user_base user_desktop
    user_desktop_sudoer user_kde_lock_screen user_sudoer.
  - The other 37 run only on the ubuntu kind and wait for its P8NODE_BASELINE_GREEN_v7.
- **On 26.04:** every set. All four 26.04 kinds were rebuilt.

## The draft Node Configuration page
~/work/infra_populi.wiki/Node-Configuration.md, committed locally only (not pushed: HQ 2026-12-15 (3) item 8). Its
pass-5 text, plus the desktop `wget` command found in the baseline rebuilds.

## FOR SALATIEL
1. **The main 24.04 node's new baseline.** puppet8node is prepared, cleanly powered off and unchanged since. Take its
   offline snapshot:
   ```
   VBoxManage snapshot ubuntu24-puppet8-Node take P8NODE_BASELINE_GREEN_v7 --description "HQ 2026-12-15 (3) item 6: P8NODE_BASELINE_GREEN_v6 with its agent reinstalled by util/install-puppet-node.sh (openvox-agent 8.24.2 held; ssldir /var/lib/puppet/ssl, vardir /var/lib/puppet; old agent state removed first; secure_path with /opt/puppetlabs/bin; fqdn puppet8node.example.com; one first run with an empty catalog; agent service disabled for the lab); the static resolv.conf replaced by systemd-resolved's stub (HQ 2026-12-14 (2) ruling 3)."
   ```
   Then tell me, and I point nodes.yml at it. Until then no run may revert the ubuntu kind: a revert would restore v6
   and lose the prepared state.
2. **Unused snapshots (optional; deleting is yours):** P8LAB_KUBUNTU_BASELINE_v3, P8LAB_GNOME_BASELINE_v2 and
   P8LAB_GNOME2604_BASELINE_v3 hold a failed first desktop attempt (the desktops have no curl). Nothing refers to them.
3. **The compile run's bundle:** unchanged since the steps sent after HQ 2026-12-15 (4) (prod_compile_export.sh
   `--list-keys` first, then the export, then fleet_compile_bundle.sh).
