# The 26.04 behaviour pass stops at its first class: saz-sudo 9.0.2's fact fails on sudo-rs — for HQ

**Status: the pass is stopped (HQ 2026-12-03 ruling 9) after 0 of its first ten classes, and the lab is down. Every
26.04 harness run is refused while this stands, so the run rule's "escalate the class and continue" does not apply: no
class can continue.**

## What happened
`phase3.py run packages_base --platform ubuntu2604` (author run 20261204T184708Z,
`checks/platforms/ubuntu2604/results/packages_base/`):
- **The base run is RED in the harness.** The agent run logged
  `Error: Facter: Error while resolving custom fact fact='sudoversion', resolution='<anonymous>': undefined method '[]'
  for nil:NilClass`, and the gate refuses a run that logs an error (`ERROR: A run logged an error.`). The checks did not
  run.
- **The unattended run's apply failed** at `E: Unable to acquire the dpkg frontend lock (/var/lib/dpkg/lock-frontend),
  is another process using it?` (agent run 1, exit 6). Which process held the lock was not observed: the runner had
  powered the node off by the time it was read. A second item, below.
- The rhel and rhel-unattended runs show "not run on this platform", as ruled.

## Cause of the first item (measured and read)
- The fact is saz-sudo 9.0.2's `lib/facter/sudoversion.rb` (the master's Puppetfile pins `mod 'saz-sudo', '9.0.2'`).
  It runs `sudo -V` and takes `%r{^Sudo version ([\w.]+)}.match(...)[1]` with no nil check.
- Ubuntu 26.04 installs sudo-rs by default (escalations/ubuntu-2604-build-2026-12-03.md: "the fresh-install choices"),
  and sudo-rs does not print "Sudo version". The build doc recorded this error as a lead ("The agent run still
  succeeds"). It did not note that the harness gate turns it RED.
- pluginsync puts the fact on every node, whatever class is applied, so every 26.04 run logs it.
- Upstream (saz/puppet-sudo, read 2026-12-04): v10.0.0 (2026-09-29) changed the regex to
  `%r{^(?:Sudo version|sudo-rs)\s+([\w.]+)}i` with `match[1] if match` ("Update facter regex to work for Rust sudo variant
  (sudo-rs) #334"). The newest release is v10.0.1 (2026-10-02), whose metadata requires `openvox >= 8.19.0 < 9.0.0` (the
  lab runs openvox 8.24.2). The voxpupuli/puppet-sudo paths returned 404; the module is still published from saz's
  repository.
- Classes that declare saz-sudo resources: sysmon_fs_health and sysmon_puppet_cert_status (`sudo::conf`).

## Options for the first item
1. **Upgrade saz-sudo to 10.0.1 on the master** (a recorded master step with a snapshot, `puppet module list` clean,
   `puppet generate types`), then the 24.04 canary: the two classes that use `sudo::conf` re-run on 24.04, plus a
   24.04 harness run to show the fact resolves there as before. A major version: its other changes (the Facter API
   change #340, the openvox requirement #329) are read before the step.
2. **Classic sudo on the 26.04 nodes:** install the `sudo` package (sudo.ws) in each 26.04 baseline, so `sudo -V` prints
   "Sudo version". It changes four baselines and moves the nodes away from 26.04's default, which production nodes
   built on 26.04 would have.
3. **A gate exception for this one fact on 26.04.** It weakens the gate, and production 26.04 nodes would still log the
   error on every agent run.

Recommended: 1. It is the module's own fix, it keeps the nodes at 26.04's defaults, and it matters for production too:
every production node that moves to 26.04 with saz-sudo 9.0.2 logs this error on every run.

## The second item: the dpkg lock in the unattended run
Not diagnosed. The build doc found that a first boot runs apt-daily (`unattended-upgrade --download-only`, 6 min 30 s,
holding apt's locks), and the bring-up now disables those timers. Whether the 26.04 server baseline
(P8LAB_UBUNTU2604_BASELINE_v1) still starts an apt job after a revert is the first thing to read when the lab is up again
(`systemctl list-timers` and the journal after a revert, before any apply).

## What HQ is asked
- Which option for saz-sudo.
- Whether the pass restarts from packages_base once it is in place. The pass's first ten classes are, in fleet order:
  packages_base, filesystem_base, firewall_secure, extra_packages_el, rsyslog_base, rsyslog_client, dns_client,
  filesystem_lib64, firewall_ipv6_drop, filesystem_sec.

## Appendix: the coverage table (HQ 2026-12-03 (2) ruling 6)
Coverage verdicts per set, the newer of the static review and the latest --phase3 review (24.04/RHEL 9; generated 2026-12-04T18:56Z): 86 PASS, 4 FAIL.

| set | verdict | from | items | gaps | gap items |
|---|---|---|---:|---:|---|
| backup | PASS | static 20261203T232757Z | 11 | 0 | - |
| backup_rsnapshot | PASS | phase3 review 20261204T155924Z | 11 | 0 | - |
| backup_rsnapshot_pre | PASS | static 20261203T233611Z | 0 | 0 | - |
| caching_nameserver | FAIL | static 20261203T234015Z | 5 | 1 | branch manifests/caching_nameserver.pp:51-51 |
| dns_client | PASS | phase3 review 20261204T184340Z | 2 | 0 | - |
| docker_container | PASS | phase3 review 20261204T131352Z | 13 | 0 | - |
| extra_packages_el | PASS | static 20261203T235245Z | 0 | 0 | - |
| filesystem_apt | FAIL | static 20261203T235717Z | 7 | 1 | branch manifests/filesystem_apt.pp:123-126 |
| filesystem_base | PASS | phase3 review 20261204T061951Z | 4 | 0 | - |
| filesystem_base_desktop | PASS | static 20261204T000450Z | 3 | 0 | - |
| filesystem_lib64 | PASS | static 20261204T000814Z | 0 | 0 | - |
| filesystem_sec | PASS | static 20261204T001221Z | 6 | 0 | - |
| filesystem_yum | PASS | static 20261204T001552Z | 0 | 0 | - |
| firewall | PASS | static 20261204T001921Z | 0 | 0 | - |
| firewall_addon_caching_nameserver | PASS | static 20261204T002256Z | 1 | 0 | - |
| firewall_addon_hosting | PASS | static 20261204T002625Z | 0 | 0 | - |
| firewall_addon_openvpn_server | PASS | static 20261204T002957Z | 2 | 0 | - |
| firewall_addon_web | PASS | static 20261204T003328Z | 0 | 0 | - |
| firewall_addon_xrdp | PASS | static 20261204T003656Z | 0 | 0 | - |
| firewall_ipv6_drop | PASS | static 20261204T004026Z | 0 | 0 | - |
| firewall_ipv6_drop_policy | PASS | static 20261204T004352Z | 0 | 0 | - |
| firewall_ipv6_drop_policy_desktop | PASS | static 20261204T004723Z | 0 | 0 | - |
| firewall_secure | PASS | static 20261204T005115Z | 5 | 0 | - |
| firewall_secure_extra | PASS | phase3 review 20261204T074247Z | 12 | 0 | - |
| gnome_lock_screen | PASS | static 20261204T005951Z | 4 | 0 | - |
| hashman_base | PASS | static 20261204T010330Z | 0 | 0 | - |
| hashman_web | PASS | static 20261204T010705Z | 0 | 0 | - |
| hello_world_flask | PASS | static 20261204T011047Z | 5 | 0 | - |
| hello_world_flask_common | PASS | static 20261204T011415Z | 0 | 0 | - |
| letsencrypt_base | PASS | static 20261204T011834Z | 7 | 0 | - |
| letsencrypt_certificate | PASS | static 20261204T012207Z | 0 | 0 | - |
| linux_policies_common | PASS | static 20261204T012536Z | 0 | 0 | - |
| linux_policies_user | PASS | static 20261204T012919Z | 2 | 0 | - |
| mariadb_server | FAIL | static 20261204T013358Z | 7 | 1 | branch manifests/mariadb_server.pp:69-71 |
| mount_shares_desktop | PASS | static 20261204T013805Z | 4 | 0 | - |
| mysql_db | PASS | static 20261204T014143Z | 5 | 0 | - |
| mysql_server | PASS | static 20261204T014532Z | 6 | 0 | - |
| network_dhcp | PASS | static 20261204T014912Z | 1 | 0 | - |
| network_static | PASS | static 20261204T015245Z | 3 | 0 | - |
| network_vpn | PASS | phase3 review 20261204T141944Z | 7 | 0 | - |
| nginx_base | PASS | phase3 review 20261204T122603Z | 5 | 0 | - |
| nginx_default_removal | PASS | static 20261204T020458Z | 0 | 0 | - |
| nginx_frontend | PASS | phase3 review 20261204T113836Z | 20 | 0 | - |
| nginx_frontend_domain | PASS | phase3 review 20261204T120225Z | 21 | 0 | - |
| nginx_frontend_mail | PASS | phase3 review 20261204T182626Z | 4 | 0 | - |
| nginx_static | PASS | static 20261204T022231Z | 2 | 0 | - |
| nginx_static_domain | PASS | static 20261204T022634Z | 11 | 0 | - |
| node_base | PASS | phase3 review 20261204T091912Z | 12 | 0 | - |
| node_base_desktop | PASS | static 20261204T023614Z | 3 | 0 | - |
| node_base_domain_desktop | PASS | static 20261204T023947Z | 0 | 0 | - |
| openvpn_domain | PASS | static 20261204T024353Z | 7 | 0 | - |
| openvpn_nm_connection | PASS | static 20261204T024737Z | 4 | 0 | - |
| openvpn_server | PASS | phase3 review 20261204T140000Z | 14 | 0 | - |
| openvpn_set_vpn_passwd_file | PASS | static 20261204T025544Z | 2 | 0 | - |
| packages_base | PASS | static 20261204T030001Z | 10 | 0 | - |
| postfix_smtp_base | PASS | static 20261204T030352Z | 8 | 0 | - |
| postfix_smtp_node | PASS | static 20261204T030748Z | 2 | 0 | - |
| puppet_backup | PASS | static 20261204T031119Z | 0 | 0 | - |
| puppet_boot_run | PASS | static 20261204T031447Z | 0 | 0 | - |
| puppet_commush | PASS | static 20261204T031818Z | 0 | 0 | - |
| puppet_reports_cleanup | PASS | static 20261204T032147Z | 0 | 0 | - |
| rsyslog_apparmor_exception | PASS | static 20261204T032520Z | 1 | 0 | - |
| rsyslog_base | PASS | phase3 review 20261204T144412Z | 2 | 0 | - |
| rsyslog_client | PASS | phase3 review 20261204T100930Z | 13 | 0 | - |
| rsyslog_server | PASS | phase3 review 20261204T145836Z | 8 | 0 | - |
| sftp_only | PASS | phase3 review 20261204T162330Z | 5 | 0 | - |
| ssh_secure | PASS | static 20261204T034554Z | 4 | 0 | - |
| ssl_base | PASS | phase3 review 20261204T154404Z | 8 | 0 | - |
| ssl_nginx | PASS | static 20261204T035344Z | 1 | 0 | - |
| ssl_nginx_domain | PASS | static 20261204T035725Z | 2 | 0 | - |
| ssl_postfix | PASS | static 20261204T040114Z | 3 | 0 | - |
| sync | PASS | phase3 review 20261204T165114Z | 12 | 0 | - |
| sysmon_backup | PASS | static 20261204T040925Z | 0 | 0 | - |
| sysmon_base | FAIL | static 20261204T041339Z | 3 | 1 | branch manifests/sysmon_base.pp:13-15 |
| sysmon_fs_health | PASS | static 20261204T041721Z | 3 | 0 | - |
| sysmon_integrity_master | PASS | static 20261204T042053Z | 1 | 0 | - |
| sysmon_integrity_node | PASS | static 20261204T042429Z | 1 | 0 | - |
| sysmon_mysqldump_health | PASS | static 20261204T042805Z | 3 | 0 | - |
| sysmon_puppet_cert_status | PASS | static 20261204T043136Z | 0 | 0 | - |
| user | PASS | static 20261204T043616Z | 10 | 0 | - |
| user_base | PASS | phase3 review 20261204T171430Z | 15 | 0 | - |
| user_desktop | PASS | static 20261204T044530Z | 8 | 0 | - |
| user_desktop_sudoer | PASS | static 20261204T044955Z | 8 | 0 | - |
| user_kde_lock_screen | PASS | static 20261204T045354Z | 3 | 0 | - |
| user_kde_lock_screen_common | PASS | static 20261204T045723Z | 0 | 0 | - |
| user_lock | PASS | static 20261204T050057Z | 0 | 0 | - |
| user_samba | PASS | static 20261204T050439Z | 2 | 0 | - |
| user_sudoer | PASS | phase3 review 20261204T175240Z | 15 | 0 | - |
| user_sysmon | PASS | static 20261204T051333Z | 4 | 0 | - |
| users_sudoers | PASS | static 20261204T051721Z | 2 | 0 | - |

The four FAILs are the OS-branch arms sent to HQ by the static sweep (escalations/coverage-sweep-2026-12-04.md): filesystem_apt, mariadb_server and sysmon_base are already ruled; caching_nameserver's RHEL `-4` arm is new and still open. Every parameter gap of the sweep is closed by a --phase3 review, except user_sysmon's three pairs, which are named by open rows and wait for HQ.
