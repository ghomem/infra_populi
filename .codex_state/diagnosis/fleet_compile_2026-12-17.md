# The fleet compile, 2026-12-17 (HQ 2026-12-17 ruling 5): passes 6-12
Same method as diagnosis/fleet_compile_2026-12-15.md (passes 1-5): every production machine's catalog compiled on the
lab master against infra_populi, nothing applied, machines by label only, the bundle and labels.tsv never read on the
laptop (modules.txt read for names and versions only, ruling 5). Every pass ended with the removal line
`REMOVED: the fleetcompile environment and /root/p8-fleet ... verified absent`.

## What changed from pass 5 (ruling 5)
- **Conversion rule for firewall** (convert_consumers.py): `action =>` becomes `jump =>` inside `firewall { }` bodies.
  Of the parameters the node files give firewall resources, it is the only one firewall 8 renamed or dropped (counted by
  the filter: names and counts only). `check` fails on a leftover; every pass printed `CONVERSION CHECK PASS: 0
  leftover(s)` for the node files, meaningful_puppet and Hiera.
- **Site modules:** the draft site Puppetfile `.codex_state/lab/site_Puppetfile.draft` (puppetlabs-postgresql 10.9.0,
  puppetlabs-vcsrepo 8.0.0, puppet-gitlab 11.1.0), installed by r10k into the compile environment only. Production's
  modules.txt lists 13 modules the lab master lacks; 9 are not used by name in the copied code (archive, boolean,
  posix_acl, rabbitmq, certregen, powershell, pwshlib, reboot, translate). npwalker-recursive_file_permissions has no
  Puppet 8 release (its metadata declares `< 8.0.0`), so it is not in the draft.
- **The passwd stand-in** declares the users node files require (`User['x']`, `User[$var]` resolved from the same file
  or common.pp), generated on the master; the run prints a count only (1 user).
- **The filter** prints identifiers (class, type, module, parameter names, Hiera keys); values stay hidden.
- Fixes to the run itself, each with tests: the OpenVox 8 fact sets carry the OpenVox 8 agent's `service_provider`
  (pass 6-7, 5afa7bcf); a whole-word guard (5afa7bcf); stand-ins for undefined top-level classes (pass 8, 1f698e5d), but
  none for a name a node statement uses (pass 9, 7c8b571a: OpenVox 8 refused the whole environment) or a module's main
  class (pass 10, 8ca9951e: a stand-in shadowed the real gitlab class on 6 machines); an undefined variable classified
  on the master without its name (pass 11, 9916cc04).

## Pass 12 (the last): results
Sources: infra_populi 8ca9951e (the run's tools at 9916cc04), meaningful_puppet a3c8910, puppet-nodes 4e82a65 (42 node
files). Lab master OpenVox 8.34.0, strict_variables on. 82 machines (79 Debian family, 3 RedHat). Compile wall time
426 s.

| fact set | compiled |
|---|---|
| as exported (Puppet 5 agent facts) | 41 of 82 |
| without legacy facts (OpenVox 8 agent) | 44 of 82 |
| as Ubuntu 26.04 (Debian family only) | 41 of 79 |

Every failure, by cause, with its labels (the first cause of each machine; identical under all three fact sets except
openvpn_server, exported set only):

| # | cause | labels | understood as |
|---|---|---|---|
| 1 | unknown class meaningful_puppet::meaningful_virtualization (node file:36) | m005 m006 m010 m014 m028 m032 m040 m043 m044 m047 m053 m054 m055 m058 m060 m065 m076 m082 | the laptop's meaningful_puppet clone is older than the node files |
| 2 | Hiera lookup without value adam::splunk_hec::token | m001 m020 m026 m030 m070 m081 | the key is not in the exported Hiera: production keeps it elsewhere (question for Salatiel) |
| 3 | Hiera lookup without value m078::splunk_hec::token | m078 | as 2, a per-host key |
| 4 | unknown class meaningful_puppet::vtlsuite_nginx23 (node file:80) | m037 m051 | stale clone, as 1 |
| 5 | unknown class meaningful_puppet::dpm_renderer (node file:54) | m009 | stale clone, as 1 |
| 6 | unknown class meaningful_puppet::splunk_hec (node file:37) | m003 | stale clone, as 1 |
| 7 | missing resource Service (in notify), infra_populi/manifests/openvpn_server.pp:125 | m004 m018 m038 (exported set only) | a Puppet 5 agent reports `service_provider` debian on Ubuntu; the openvpn module declares its service only under systemd. With OpenVox 8 facts all three compile. Cutover row 27 |
| 8 | Node <value> is already defined; cannot be redefined as a class (node file:1) | m011 m069 | the node file declares a class named like a node statement (the class is defined outside the copied files); OpenVox 8 refuses a class and a node of one name. Cutover row 26 |
| 9 | no node statement | m046 | no node file names this machine (question for Salatiel) |
| 10 | parameter type mismatch postgresql::server::pg_hba_rule address (meaningful_puppet/manifests/postgresql_server.pp:66) | m017 | postgresql 10's pg_hba_rule types `address`; the value meaningful_puppet passes is refused. Cutover row 28 |
| 11 | undefined variable: a site variable assigned nowhere in the copied code (node file:37) | m056 | assigned outside the copied files, perhaps the passwd/ layer, which is never read (question for Salatiel) |
| 12 | unknown parameter meaningful_puppet::log_scanner hour (node file:94) | m059 | stale clone, as 1 |
| 13 | unknown parameter meaningful_puppet::md_simple_app app_revision (node file:162) | m063 | stale clone, as 1 |
| 14 | unknown type recursive_file_permissions (node file:36, 42) | m033 m052 | the module has no Puppet 8 release. Cutover row 29 |

Classes of infra_populi in the compiled catalogs (exported set, 41 machines): dns_client, filesystem_base,
firewall_ipv6_drop, firewall_secure, node_base, packages_base, ssh_secure, sysmon_base 41; rsyslog_base, rsyslog_client
40; filesystem_apt, filesystem_lib64 38; nginx_base 27; nginx_default_removal 26; nginx_frontend 15; firewall_addon_web
5; puppet_boot_run 4; extra_packages_el, filesystem_yum 3; backup_rsnapshot_pre 2; mariadb_server, postfix_smtp_node,
puppet_commush, sysmon_backup 1.

## Open
- A final pass after Salatiel pulls ~/work/meaningful_puppet (causes 1, 4-6, 12, 13: 25 machines).
- Salatiel's answers on causes 2-3, 9 and 11, and a replacement for recursive_file_permissions (row 29).
