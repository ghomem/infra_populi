# The fleet compile, final pass (2026-12-24; HQ 2026-12-19 (5) items 1, 4, 5; HQ 2026-12-24 A)
Same method as diagnosis/fleet_compile_2026-12-15.md and fleet_compile_2026-12-17.md: every production machine's catalog
compiled on the lab master against infra_populi, nothing applied, master only (`lab_power.sh up --master-only`). Machines
by label only; the bundle and labels.tsv were never read on the laptop. The run ended with the removal line (end of the
results below).

## What changed from pass 12
- **Splunk keys (item 1):** they are site keys, kept in production's site Hiera and never in infra_populi. The compile
  Hiera gets placeholder values for the key forms the copied code looks up:
  - `<x>::splunk_hec::token` as a string, `<x>::splunk_hec::tokens` as an Array[String, 1];
  - expanded per machine on the master into a last, lowest Hiera level;
  - 2 lookup forms, 83 keys; names not printed.
- **Classes named like a node statement (item 4, cutover row 26):** convert_consumers.py's node-class rule renames
  the class by adding `_config`, never the node statement. The run renamed 2 classes, and each then got a stand-in like
  any site class defined outside the copied files.
  - The first run of this pass stopped all 82 machines on a syntax error in the stand-ins: a renamed class is declared
    with `name =>`, and its stand-in got `$name = undef`.
  - Fixed in 8f48d798: stand-ins never declare name, title or a metaparameter. Test added.
- **recursive_file_permissions 0.6.2 (item 5):** installed by r10k into the compile environment only, as it is (it
  declares Puppet < 8.0.0).
- **meaningful_puppet:** the laptop's clone is now at d542780 (2026-12-17); pass 12 used a3c8910. Its stale-clone
  causes (pass 12 causes 1, 4, 5, 6, 12, 13) are gone.

## Results
    node files: 42; common.pp: 4 secret-looking value(s) replaced; stand-ins: 13 passwd-layer class(es) (4 not named passwd*), 15 Hashman variable(s), 1 meaningful_puppet file(s) its repository lacks (empty); 2 class(es) named like a node statement renamed with _config (cutover row 26); 0 class(es) named like a node statement left without a stand-in
    sources: infra_populi 8f48d798; meaningful_puppet d542780; puppet-nodes 4e82a65
    site modules (r10k, this environment only): 4 installed: gitlab postgresql recursive_file_permissions vcsrepo
    lab master: 8.34.0 (strict_variables true)
    machines: 82; without a facts file: 0; os families: Debian 79; RedHat 3; 
    compile wall time: 406 s
    Splunk key placeholders: 83 key(s) (names not printed)

| fact set | compiled | pass 12 |
|---|---|---|
| as exported (Puppet 5 agent facts) | 73 of 82 | 41 of 82 |
| without legacy facts (OpenVox 8 agent) | 76 of 82 | 44 of 82 |
| as Ubuntu 26.04 (Debian family only) | 73 of 79 | 41 of 79 |

Every remaining failure, with its cause. The causes are identical under all three fact sets, except openvpn_server,
which fails in the exported set only.

| # | cause | labels | understood as |
|---|---|---|---|
| 1 | missing resource Service (in notify), infra_populi/manifests/openvpn_server.pp:125 | m004 m018 m038 (exported set only) | as pass 12: a Puppet 5 agent reports `service_provider` debian; with OpenVox 8 facts they compile. Cutover row 27 |
| 2 | duplicate declaration: package, infra_populi/manifests/packages_base.pp:54 | m063 | new. That line removes `supervisor` and `cloud-init`, unchanged from the baseline (cf477c6 line 51). Exactly one node file mentions `supervisor` (counted by name), so the machine's own statement most likely declares the package packages_base removes. Hidden in pass 12 behind a stale-clone cause. For the site to settle (FOR SALATIEL) |
| 3 | missing resource Service (in notify), infra_populi/manifests/ssl_base.pp:89 | m069 | new. The key file notifies `Service[$myservicename]`, unchanged from the baseline. The machine declares an ssl class for a service its catalog does not manage. Hidden in pass 12 by the class/node clash, which is now resolved by the `_config` rule. For the site (FOR SALATIEL) |
| 4 | missing resource Service (in notify), node file:115 | m011 | new, in the site's own node file. Hidden in pass 12 by the class/node clash. For the site (FOR SALATIEL) |
| 5 | no node statement | m046 | as pass 12 (FOR SALATIEL) |
| 6 | parameter type mismatch postgresql::server::pg_hba_rule address, meaningful_puppet/manifests/postgresql_server.pp:66 | m017 | as pass 12. Cutover row 28 |
| 7 | undefined variable: a site variable assigned nowhere in the copied code (node file:37) | m056 | as pass 12, perhaps the passwd/ layer (FOR SALATIEL) |

Gone since pass 12:
- the Splunk lookups (m001 m020 m026 m030 m070 m078 m081): placeholders;
- `recursive_file_permissions` unknown type (m033 m052): the module as it is compiles, so the catalogs carry the type.
  Whether it applies is the separate lab apply;
- the stale-clone classes and parameters (18 + 2 + 1 + 1 + 1 + 1 machines);
- the class/node clash (m011 m069): renamed, and now stopped by causes 3 and 4.

The run's own output, whitelisted by fleet_compile_filter.py (labels, error kinds, public class names, file:line):

```
COMPILE RESULTS
machines: 82

## Fact set: as exported (Puppet 5 agent facts, legacy facts included)
compiled 73 of 82
| label | compiled | resources | infra_populi classes | cause (first) |
|---|---|---|---|---|
| m001 | yes | 317 | 15 |  |
| m002 | yes | 196 | 13 |  |
| m003 | yes | 285 | 14 |  |
| m004 | NO | - | 0 | missing resource: Service (in notify) @ infra_populi/manifests/openvpn_server.pp:125 |
| m005 | yes | 115 | 7 |  |
| m006 | yes | 115 | 7 |  |
| m007 | yes | 313 | 15 |  |
| m008 | yes | 296 | 16 |  |
| m009 | yes | 305 | 16 |  |
| m010 | yes | 115 | 7 |  |
| m011 | NO | - | 0 | missing resource: Service (in notify) @ node file:115 |
| m012 | yes | 304 | 15 |  |
| m013 | yes | 332 | 14 |  |
| m014 | yes | 123 | 7 |  |
| m015 | yes | 306 | 14 |  |
| m016 | yes | 147 | 12 |  |
| m017 | NO | - | 0 | parameter type mismatch: postgresql::server::pg_hba_rule address @ meaningful_puppet/manifests/postgresql_server.pp:66 |
| m018 | NO | - | 0 | missing resource: Service (in notify) @ infra_populi/manifests/openvpn_server.pp:125 |
| m019 | yes | 321 | 14 |  |
| m020 | yes | 317 | 15 |  |
| m021 | yes | 783 | 12 |  |
| m022 | yes | 268 | 15 |  |
| m023 | yes | 321 | 16 |  |
| m024 | yes | 321 | 14 |  |
| m025 | yes | 331 | 16 |  |
| m026 | yes | 317 | 15 |  |
| m027 | yes | 270 | 15 |  |
| m028 | yes | 123 | 7 |  |
| m029 | yes | 298 | 15 |  |
| m030 | yes | 317 | 15 |  |
| m031 | yes | 275 | 12 |  |
| m032 | yes | 115 | 7 |  |
| m033 | yes | 290 | 13 |  |
| m034 | yes | 322 | 14 |  |
| m035 | yes | 272 | 15 |  |
| m036 | yes | 171 | 12 |  |
| m037 | yes | 300 | 15 |  |
| m038 | NO | - | 0 | missing resource: Service (in notify) @ infra_populi/manifests/openvpn_server.pp:125 |
| m039 | yes | 304 | 15 |  |
| m040 | yes | 115 | 7 |  |
| m041 | yes | 146 | 12 |  |
| m042 | yes | 287 | 16 |  |
| m043 | yes | 123 | 7 |  |
| m044 | yes | 115 | 7 |  |
| m045 | yes | 151 | 12 |  |
| m046 | NO | - | 0 | no node statement: - @ - |
| m047 | yes | 123 | 7 |  |
| m048 | yes | 322 | 14 |  |
| m049 | yes | 321 | 14 |  |
| m050 | yes | 335 | 16 |  |
| m051 | yes | 300 | 15 |  |
| m052 | yes | 247 | 15 |  |
| m053 | yes | 123 | 7 |  |
| m054 | yes | 115 | 7 |  |
| m055 | yes | 115 | 7 |  |
| m056 | NO | - | 0 | undefined variable: a site variable assigned nowhere in the copied code @ node file:37 |
| m057 | yes | 287 | 15 |  |
| m058 | yes | 123 | 7 |  |
| m059 | yes | 163 | 13 |  |
| m060 | yes | 123 | 7 |  |
| m061 | yes | 322 | 14 |  |
| m062 | yes | 270 | 15 |  |
| m063 | NO | - | 0 | duplicate declaration: package @ infra_populi/manifests/packages_base.pp:54 |
| m064 | yes | 304 | 15 |  |
| m065 | yes | 123 | 7 |  |
| m066 | yes | 160 | 12 |  |
| m067 | yes | 291 | 16 |  |
| m068 | yes | 209 | 13 |  |
| m069 | NO | - | 0 | missing resource: Service (in notify) @ infra_populi/manifests/ssl_base.pp:89 |
| m070 | yes | 317 | 15 |  |
| m071 | yes | 196 | 13 |  |
| m072 | yes | 272 | 15 |  |
| m073 | yes | 547 | 12 |  |
| m074 | yes | 270 | 12 |  |
| m075 | yes | 150 | 12 |  |
| m076 | yes | 123 | 7 |  |
| m077 | yes | 280 | 15 |  |
| m078 | yes | 304 | 15 |  |
| m079 | yes | 196 | 13 |  |
| m080 | yes | 185 | 13 |  |
| m081 | yes | 317 | 15 |  |
| m082 | yes | 115 | 7 |  |

Causes, grouped (a machine can show more than one):
| kind | what | where | machines | labels |
|---|---|---|---|---|
| missing resource | Service (in notify) | infra_populi/manifests/openvpn_server.pp:125 | 3 | m004 m018 m038 |
| duplicate declaration | package | infra_populi/manifests/packages_base.pp:54 | 1 | m063 |
| missing resource | Service (in notify) | infra_populi/manifests/ssl_base.pp:89 | 1 | m069 |
| missing resource | Service (in notify) | node file:115 | 1 | m011 |
| no node statement | - | - | 1 | m046 |
| parameter type mismatch | postgresql::server::pg_hba_rule address | meaningful_puppet/manifests/postgresql_server.pp:66 | 1 | m017 |
| undefined variable | a site variable assigned nowhere in the copied code | node file:37 | 1 | m056 |

## Fact set: without legacy facts (what an OpenVox 8 agent sends)
compiled 76 of 82
| label | compiled | resources | infra_populi classes | cause (first) |
|---|---|---|---|---|
| m001 | yes | 317 | 15 |  |
| m002 | yes | 196 | 13 |  |
| m003 | yes | 285 | 14 |  |
| m004 | yes | 213 | 18 |  |
| m005 | yes | 115 | 7 |  |
| m006 | yes | 115 | 7 |  |
| m007 | yes | 313 | 15 |  |
| m008 | yes | 296 | 16 |  |
| m009 | yes | 305 | 16 |  |
| m010 | yes | 115 | 7 |  |
| m011 | NO | - | 0 | missing resource: Service (in notify) @ node file:115 |
| m012 | yes | 304 | 15 |  |
| m013 | yes | 332 | 14 |  |
| m014 | yes | 123 | 7 |  |
| m015 | yes | 306 | 14 |  |
| m016 | yes | 147 | 12 |  |
| m017 | NO | - | 0 | parameter type mismatch: postgresql::server::pg_hba_rule address @ meaningful_puppet/manifests/postgresql_server.pp:66 |
| m018 | yes | 212 | 18 |  |
| m019 | yes | 321 | 14 |  |
| m020 | yes | 317 | 15 |  |
| m021 | yes | 783 | 12 |  |
| m022 | yes | 268 | 15 |  |
| m023 | yes | 321 | 16 |  |
| m024 | yes | 321 | 14 |  |
| m025 | yes | 331 | 16 |  |
| m026 | yes | 317 | 15 |  |
| m027 | yes | 270 | 15 |  |
| m028 | yes | 123 | 7 |  |
| m029 | yes | 298 | 15 |  |
| m030 | yes | 317 | 15 |  |
| m031 | yes | 275 | 12 |  |
| m032 | yes | 115 | 7 |  |
| m033 | yes | 290 | 13 |  |
| m034 | yes | 322 | 14 |  |
| m035 | yes | 272 | 15 |  |
| m036 | yes | 171 | 12 |  |
| m037 | yes | 300 | 15 |  |
| m038 | yes | 213 | 18 |  |
| m039 | yes | 304 | 15 |  |
| m040 | yes | 115 | 7 |  |
| m041 | yes | 146 | 12 |  |
| m042 | yes | 287 | 16 |  |
| m043 | yes | 123 | 7 |  |
| m044 | yes | 115 | 7 |  |
| m045 | yes | 151 | 12 |  |
| m046 | NO | - | 0 | no node statement: - @ - |
| m047 | yes | 123 | 7 |  |
| m048 | yes | 322 | 14 |  |
| m049 | yes | 321 | 14 |  |
| m050 | yes | 335 | 16 |  |
| m051 | yes | 300 | 15 |  |
| m052 | yes | 247 | 15 |  |
| m053 | yes | 123 | 7 |  |
| m054 | yes | 115 | 7 |  |
| m055 | yes | 115 | 7 |  |
| m056 | NO | - | 0 | undefined variable: a site variable assigned nowhere in the copied code @ node file:37 |
| m057 | yes | 287 | 15 |  |
| m058 | yes | 123 | 7 |  |
| m059 | yes | 163 | 13 |  |
| m060 | yes | 123 | 7 |  |
| m061 | yes | 322 | 14 |  |
| m062 | yes | 270 | 15 |  |
| m063 | NO | - | 0 | duplicate declaration: package @ infra_populi/manifests/packages_base.pp:54 |
| m064 | yes | 304 | 15 |  |
| m065 | yes | 123 | 7 |  |
| m066 | yes | 160 | 12 |  |
| m067 | yes | 291 | 16 |  |
| m068 | yes | 209 | 13 |  |
| m069 | NO | - | 0 | missing resource: Service (in notify) @ infra_populi/manifests/ssl_base.pp:89 |
| m070 | yes | 317 | 15 |  |
| m071 | yes | 196 | 13 |  |
| m072 | yes | 272 | 15 |  |
| m073 | yes | 547 | 12 |  |
| m074 | yes | 270 | 12 |  |
| m075 | yes | 150 | 12 |  |
| m076 | yes | 123 | 7 |  |
| m077 | yes | 280 | 15 |  |
| m078 | yes | 304 | 15 |  |
| m079 | yes | 196 | 13 |  |
| m080 | yes | 185 | 13 |  |
| m081 | yes | 317 | 15 |  |
| m082 | yes | 115 | 7 |  |

Causes, grouped (a machine can show more than one):
| kind | what | where | machines | labels |
|---|---|---|---|---|
| duplicate declaration | package | infra_populi/manifests/packages_base.pp:54 | 1 | m063 |
| missing resource | Service (in notify) | infra_populi/manifests/ssl_base.pp:89 | 1 | m069 |
| missing resource | Service (in notify) | node file:115 | 1 | m011 |
| no node statement | - | - | 1 | m046 |
| parameter type mismatch | postgresql::server::pg_hba_rule address | meaningful_puppet/manifests/postgresql_server.pp:66 | 1 | m017 |
| undefined variable | a site variable assigned nowhere in the copied code | node file:37 | 1 | m056 |

## Fact set: as Ubuntu 26.04 (OpenVox 8 facts, os rewritten; Debian-family machines only)
compiled 73 of 79; not applicable (not Debian-family): 3
| label | compiled | resources | infra_populi classes | cause (first) |
|---|---|---|---|---|
| m001 | yes | 318 | 15 |  |
| m002 | yes | 196 | 13 |  |
| m003 | yes | 285 | 14 |  |
| m004 | yes | 214 | 18 |  |
| m005 | yes | 115 | 7 |  |
| m006 | yes | 115 | 7 |  |
| m007 | yes | 314 | 15 |  |
| m008 | yes | 297 | 16 |  |
| m009 | yes | 306 | 16 |  |
| m010 | yes | 115 | 7 |  |
| m011 | NO | - | 0 | missing resource: Service (in notify) @ node file:115 |
| m012 | yes | 305 | 15 |  |
| m013 | yes | 332 | 14 |  |
| m014 | yes | 123 | 7 |  |
| m015 | yes | 306 | 14 |  |
| m016 | yes | 148 | 12 |  |
| m017 | NO | - | 0 | parameter type mismatch: postgresql::server::pg_hba_rule address @ meaningful_puppet/manifests/postgresql_server.pp:66 |
| m018 | yes | 213 | 18 |  |
| m019 | yes | 322 | 14 |  |
| m020 | yes | 318 | 15 |  |
| m021 | yes | 784 | 12 |  |
| m022 | yes | 268 | 15 |  |
| m023 | yes | 322 | 16 |  |
| m024 | yes | 322 | 14 |  |
| m025 | yes | 332 | 16 |  |
| m026 | yes | 318 | 15 |  |
| m027 | yes | 270 | 15 |  |
| m028 | yes | 123 | 7 |  |
| m030 | yes | 318 | 15 |  |
| m031 | yes | 276 | 12 |  |
| m032 | yes | 115 | 7 |  |
| m033 | yes | 290 | 13 |  |
| m034 | yes | 322 | 14 |  |
| m035 | yes | 272 | 15 |  |
| m036 | yes | 171 | 12 |  |
| m037 | yes | 301 | 15 |  |
| m038 | yes | 214 | 18 |  |
| m040 | yes | 115 | 7 |  |
| m041 | yes | 146 | 12 |  |
| m042 | yes | 288 | 16 |  |
| m043 | yes | 123 | 7 |  |
| m044 | yes | 115 | 7 |  |
| m045 | yes | 152 | 12 |  |
| m046 | NO | - | 0 | no node statement: - @ - |
| m047 | yes | 123 | 7 |  |
| m048 | yes | 322 | 14 |  |
| m049 | yes | 322 | 14 |  |
| m050 | yes | 335 | 16 |  |
| m051 | yes | 301 | 15 |  |
| m052 | yes | 248 | 15 |  |
| m053 | yes | 123 | 7 |  |
| m054 | yes | 115 | 7 |  |
| m055 | yes | 115 | 7 |  |
| m056 | NO | - | 0 | undefined variable: a site variable assigned nowhere in the copied code @ node file:37 |
| m057 | yes | 287 | 15 |  |
| m058 | yes | 123 | 7 |  |
| m059 | yes | 163 | 13 |  |
| m060 | yes | 123 | 7 |  |
| m061 | yes | 322 | 14 |  |
| m063 | NO | - | 0 | duplicate declaration: package @ infra_populi/manifests/packages_base.pp:54 |
| m064 | yes | 304 | 15 |  |
| m065 | yes | 123 | 7 |  |
| m066 | yes | 160 | 12 |  |
| m067 | yes | 292 | 16 |  |
| m068 | yes | 210 | 13 |  |
| m069 | NO | - | 0 | missing resource: Service (in notify) @ infra_populi/manifests/ssl_base.pp:89 |
| m070 | yes | 318 | 15 |  |
| m071 | yes | 196 | 13 |  |
| m072 | yes | 272 | 15 |  |
| m073 | yes | 548 | 12 |  |
| m074 | yes | 271 | 12 |  |
| m075 | yes | 151 | 12 |  |
| m076 | yes | 123 | 7 |  |
| m077 | yes | 280 | 15 |  |
| m078 | yes | 305 | 15 |  |
| m079 | yes | 196 | 13 |  |
| m080 | yes | 186 | 13 |  |
| m081 | yes | 318 | 15 |  |
| m082 | yes | 115 | 7 |  |

Causes, grouped (a machine can show more than one):
| kind | what | where | machines | labels |
|---|---|---|---|---|
| duplicate declaration | package | infra_populi/manifests/packages_base.pp:54 | 1 | m063 |
| missing resource | Service (in notify) | infra_populi/manifests/ssl_base.pp:89 | 1 | m069 |
| missing resource | Service (in notify) | node file:115 | 1 | m011 |
| no node statement | - | - | 1 | m046 |
| parameter type mismatch | postgresql::server::pg_hba_rule address | meaningful_puppet/manifests/postgresql_server.pp:66 | 1 | m017 |
| undefined variable | a site variable assigned nowhere in the copied code | node file:37 | 1 | m056 |

## infra_populi classes in the compiled catalogs (fact set: as exported)
| class | machines |
|---|---|
| infra_populi::firewall_secure | 73 |
| infra_populi::packages_base | 73 |
| infra_populi::rsyslog_base | 71 |
| infra_populi::rsyslog_client | 70 |
| infra_populi::dns_client | 55 |
| infra_populi::filesystem_base | 55 |
| infra_populi::firewall_ipv6_drop | 55 |
| infra_populi::node_base | 55 |
| infra_populi::ssh_secure | 55 |
| infra_populi::sysmon_base | 55 |
| infra_populi::filesystem_apt | 52 |
| infra_populi::filesystem_lib64 | 52 |
| infra_populi::nginx_base | 40 |
| infra_populi::nginx_default_removal | 39 |
| infra_populi::nginx_frontend | 23 |
| infra_populi::filesystem_base_desktop | 18 |
| infra_populi::firewall_ipv6_drop_policy_desktop | 18 |
| infra_populi::gnome_lock_screen | 9 |
| infra_populi::user_kde_lock_screen_common | 9 |
| infra_populi::firewall_addon_web | 8 |
| infra_populi::puppet_boot_run | 6 |
| infra_populi::extra_packages_el | 3 |
| infra_populi::filesystem_yum | 3 |
| infra_populi::backup_rsnapshot_pre | 2 |
| infra_populi::mariadb_server | 1 |
| infra_populi::postfix_smtp_node | 1 |
| infra_populi::puppet_commush | 1 |
| infra_populi::rsyslog_apparmor_exception | 1 |
| infra_populi::rsyslog_server | 1 |
| infra_populi::sysmon_backup | 1 |

## Production modules not on the lab master's modulepath (from the bundle's module list)
- npwalker-recursive_file_permissions 0.6.2
- puppet-archive 5.0.0
- puppet-boolean 2.0.2
- puppet-gitlab 9.0.0
- puppet-posix_acl 1.1.0
- puppet-rabbitmq 11.1.0
- puppetlabs-certregen 0.2.0
- puppetlabs-postgresql 6.10.2
- puppetlabs-powershell 4.0.0
- puppetlabs-pwshlib 1.1.1
- puppetlabs-reboot 2.4.0
- puppetlabs-translate 2.2.0
- puppetlabs-vcsrepo 3.2.1
REMOVED: the fleetcompile environment and /root/p8-fleet (bundle, labels, facts, Hiera, work files): verified absent; 0 cache file(s) written under a machine's name removed
```
