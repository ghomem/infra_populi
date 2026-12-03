# Acceptance list: parameter pairs production does not set — for Salatiel (HQ 2026-12-03 ruling 4)

**Status: for Salatiel's acceptance.** These are the 41 (parameter, run) pairs of the parameter sweep
(escalations/param-sweep-2026-12-03.md, 346 pairs at ee716774) that are not shown in effect and are not among the 65
production-set ones. Nothing here was run; it is read from the sweep's generated table and the sets' `outcomes:` rows.

## How many already have open rows
- **1 of the 41** has an open row naming it: linux_policies_user `policies` (base), an `uncovered` row with
  `accepted_gap: [username, policies]` and its fleet evidence.
- **The other 40** have none (no `uncovered` row lists them in `accepted_gap` or names them in its outcome, why or
  lifted_by). They are the list below.

## What the 40 are
- **29 pairs production sets nowhere** (fleet_variants.py count 0): the run sets a value no production node statement
  sets, and no check shows its effect. The accepted-gap rule allows them (HQ 2026-11-23 ruling 1c); this list asks
  Salatiel to accept them as one.
- **11 pairs where the run sets the class's own default** ("the class default"): nothing differs from leaving the
  parameter out, so there is no effect to show for that run. 7 are production 0. For the other 4 production sets the
  parameter, and the set's base run shows a non-default value in effect:
  filesystem_base_desktop customize_syslog_mode (the-syslog-file-drifts), rsyslog_client forward_auth_log
  (forwarding checks of the base run), sync bwlimit_mbitps (the-script-mirrors-the-remote-dir) and user_kde_lock_screen
  screenlock_timeout_minutes (applied in the base run).

## The list
| # | class | parameter | run | production | the sweep's coverage |
|---:|---|---|---|---:|---|
| 1 | dns_client | nameservers | empty | 0 | rendering only |
| 2 | filesystem_apt | server_mode | desktop | 0 | rendering only |
| 3 | filesystem_apt | relevant_updates_method | method0 | 0 | rendering only |
| 4 | filesystem_apt | relevant_updates_no_kernel | custom | 0 | rendering only |
| 5 | filesystem_apt | apt_surface_list | custom | 0 | rendering only |
| 6 | filesystem_base | customize_syslog_mode | default | 0 | the class default |
| 7 | filesystem_base_desktop | customize_syslog_mode | default | 1 | the class default |
| 8 | filesystem_base_desktop | syslog_mode | mode | 0 | rendering only |
| 9 | filesystem_sec | restricted_mode | base | 0 | the class default |
| 10 | filesystem_sec | restricted_mode | custom | 0 | rendering only |
| 11 | filesystem_sec | restricted_group | custom | 0 | rendering only |
| 12 | firewall_secure_extra | ddos_limit_time_unit | base | 0 | the class default |
| 13 | firewall_secure_extra | ip_filter | ddosonly | 0 | the class default |
| 14 | firewall_secure_extra | anti_ddos | plain | 0 | the class default |
| 15 | mount_shares_desktop | username | base | 0 | rendering only |
| 16 | node_base_desktop | log_target | base | 0 | rendering only |
| 17 | node_base_desktop | log_target_ip | base | 0 | rendering only |
| 18 | openvpn_domain | join_password | base | 0 | whole-file citation only |
| 19 | openvpn_server | lan_iface | base | 0 | the class default |
| 20 | openvpn_server | lan_bridge_iface | base | 0 | the class default |
| 21 | openvpn_server | cipher | other | 0 | state read only |
| 22 | openvpn_server | client_isolation | other | 0 | state read only |
| 23 | openvpn_set_vpn_passwd_file | file_path | base | 0 | rendering only |
| 24 | postfix_smtp_base | postfix_port | base | 0 | rendering only |
| 25 | postfix_smtp_base | smtp_users | base | 0 | whole-file citation only |
| 26 | postfix_smtp_base | allowed_client_ips | base | 0 | NOT SHOWN |
| 27 | postfix_smtp_base | allowed_mail_from_addresses | base | 0 | NOT SHOWN |
| 28 | postfix_smtp_base | allowed_users_per_mail_from_address | base | 0 | NOT SHOWN |
| 29 | rsyslog_client | failover_ip | options | 0 | rendering only |
| 30 | rsyslog_client | target_ip | failover | 0 | NOT SHOWN |
| 31 | rsyslog_client | forward_auth_log | failover | 1 | the class default |
| 32 | ssl_nginx | sslprefix | base | 0 | rendering only |
| 33 | ssl_postfix | sslprefix | base | 0 | rendering only |
| 34 | ssl_postfix | letsencrypt_certificate | base | 0 | rendering only |
| 35 | ssl_postfix | letsencrypt_certificate | letsencrypt | 0 | NOT SHOWN |
| 36 | sync | bwlimit_mbitps | other | undeterminable | the class default |
| 37 | user_desktop | mygrouplist | base | 0 | state read only |
| 38 | user_desktop | mygrouplist | sudofirst | 0 | state read only |
| 39 | user_desktop_sudoer | mygrouplist | sudofirst | 0 | state read only |
| 40 | user_kde_lock_screen | screenlock_timeout_minutes | timing | 1 | the class default |

## What acceptance does
On acceptance, each pair gets an `uncovered` row with `accepted_gap` and its fleet evidence at its set's next run (no
dedicated runs), so the validator and the review's item-by-item coverage (ruling 5) hold it. Until then the review
records each as `production_unset` or `class_default`, which is not a coverage gap.
