# The static coverage sweep and the ruling 4 queue (HQ 2026-12-03 (2) ruling 4) — for HQ

**Status: the sweep is done; the corrections run in the queue's order.** 90 sets, each judged by the reviewer's
`<class> --coverage` form against the committed set, nothing run (records: .codex_state/checks/coverage/, one commit
each, 2026-12-03 23:27Z to 2026-12-04 05:17Z). It does not replace a `--phase3` review.

## Totals
- **73 PASS, 17 FAIL.** 47 gaps: 41 on production-set parameters (to ruling 4's queue), 6 on OS-branch arms (to HQ),
  0 on parameters production does not set (the acceptance list gains nothing).

## The 6 arm gaps (to HQ)
| set | arm | the reviewer's reason | already ruled or queued |
|---|---|---|---|
| caching_nameserver | manifests/caching_nameserver.pp:51 (RedHat: OPTIONS="-4" in /etc/sysconfig/named) | the rhel run only greps the line; no check reads named's running command line on rhel9 | no: new |
| filesystem_apt | manifests/filesystem_apt.pp:123-126 (the libopenscap8 arm) | taken by every release but 24.04, the 26.04 kinds included | yes: fixed in the 26.04 pass (HQ 2026-12-02 (2) ruling 5) |
| mariadb_server | manifests/mariadb_server.pp:69-71 (18.04) | no lab kind takes it and no open row names it | yes: the open row is due at the set's next run (same ruling) |
| nginx_frontend | manifests/nginx_frontend.pp:87-93 (RedHat key directory) | the rhel run only greps nginx -T; no TLS request on rhel9 | no: new (nginx_static_domain's own rhel variant does this for its class) |
| node_base | manifests/node_base.pp:135-148 (RedHat: include ::chrony) | `systemctl is-active chronyd` is already true on a clean RHEL 9 | no: new |
| sysmon_base | manifests/sysmon_base.pp:13-15 (the default arm) | no lab kind takes it and no open row names it | yes: the open row is due at the set's next run |

Proposed: the three new arms join the queue with their sets' corrections (each a rhel-run check of the effect); the
three already ruled stay as ruled.

## Where the static reviews and the hand reading (2026-12-03) differ
- **The reviews found gaps the hand reading had not:**
  - nginx_frontend's prod run (9 pairs), nginx_frontend_domain's set_headers, pass_suffix, www_fix_redirect,
    security_headers and x_frame_options_value: no prod check requests the www server, so every proxied-location
    parameter is shown only in `nginx -T`.
  - node_base ssh_strict and run_puppet_on_boot; rsyslog_server active_days and retention_days;
    user_sudoer mykey and myppwrapped.
  - Pairs the hand reading had put in group D (the state is the effect): node_base ssh_acl,
    firewall_secure_extra acl (base), user_base and user_sudoer ignorekey (ecryptfs). The reviews count only a check of
    the run that sets the parameter.
  - Pairs the hand reading had put in group C (ruled stand-ins): network_vpn openvpn_client_dns and openvpn_server
    push_dns_server. The reviews read that the lab's ubuntu2 peer can be the VPN client that receives the pushed DNS
    (it is in the base runs); the stand-in ruling (HQ 2026-11-23 ruling 4) was about a VPN gateway and clients outside
    the lab. **For HQ:** keep them on the queue (recommended: the peer exists) or under the ruling.
- **The reviews judged covered what the hand reading listed as gaps** (they stay on the queue: HQ ruled "correct all
  27"): nginx_base my_configs (stream), docker_container network (nonet), ssl_base owner and group, rsyslog_base and
  rsyslog_client ssldir_override, sync localuser, backup_rsnapshot hour and minute (open rows), user_sysmon ×3 (its
  three open rows: no Naemon in the lab, Salatiel's accepted stand-in, cutover row 11).
- **Ruling 3 over the reviews:** the reviews entered filesystem_base customize_syslog_mode, rsyslog_client
  forward_auth_log and sync bwlimit_mbitps as class_default (the tool allows it); ruling 3 put them on the queue (37
  and 35 statements on the default, and an undeterminable one, with no check of the default's effect).
- postfix_smtp_base: the reviewer judged all 8 items shown by checks where the parameter tool read several as rendering
  or NOT SHOWN (all production 0). Noted; no queue change.

## The ruling 4 queue (56 pairs in 20 sets), in production order
Each set is one correction cycle (author run, then reviewer run), in the order of its highest count. rsyslog_client's
two pairs are its one cycle (HQ 2026-12-03 (2) ruling 1). user_sysmon comes last: its three pairs are named by open
rows for a Naemon server the lab does not have; HQ to confirm whether a cycle is still wanted.

| class | parameter | run | production | source |
|---|---|---|---|---|
| filesystem_base | customize_syslog_mode | default | 37 on the default | ruling 3 |
| firewall_secure_extra | acl | base | 37 | static review |
| node_base | ssh_acl | base | 37 | static review |
| node_base | ssh_strict | prod | 37 | static review |
| rsyslog_client | forward_auth_log | failover | 35 on the default | ruling 3 |
| nginx_frontend | domain_backend_set_headers | prod | 11 | static review |
| nginx_frontend_domain | domain_backend_set_headers | prod | 11 | static review |
| nginx_base | my_configs | custom | 7 | hand reading (27), static review |
| nginx_base | my_configs | stream | 7 | hand reading (27) |
| nginx_frontend_domain | proxy_connect_timeout | prod | 7 | hand reading (27), static review |
| nginx_frontend_domain | proxy_locations_adhoc_config | prod | 7 | hand reading (27), static review |
| nginx_frontend_domain | proxy_read_timeout | prod | 7 | hand reading (27), static review |
| nginx_frontend_domain | proxy_send_timeout | prod | 7 | hand reading (27), static review |
| nginx_frontend | proxy_connect_timeout | prod | 4 | static review |
| nginx_frontend | proxy_locations_adhoc_config | prod | 4 | static review |
| nginx_frontend | proxy_read_timeout | prod | 4 | static review |
| nginx_frontend | proxy_send_timeout | prod | 4 | static review |
| nginx_frontend | proxy_locations_others_config | prod | 3 | static review |
| nginx_frontend_domain | proxy_locations_others_config | prod | 3 | hand reading (27), static review |
| nginx_frontend_domain | security_headers | prod | 3 | static review |
| nginx_frontend_domain | x_frame_options_value | prod | 3 | static review |
| docker_container | network | nonet | 2 | hand reading (27) |
| nginx_frontend | base_ssl_protocols_prefix | prod | 2 | static review |
| node_base | run_puppet_on_boot | prod | 2 | static review |
| network_vpn | openvpn_client_dns | clientdns | 1 | static review |
| nginx_base | ad_hoc_configs | custom | 1 | hand reading (27), static review |
| nginx_frontend | domain_backend_pass_suffix | prod | 1 | static review |
| nginx_frontend | www_fix_redirect | prod | 1 | static review |
| nginx_frontend_domain | domain_backend_pass_suffix | prod | 1 | static review |
| nginx_frontend_domain | www_fix_redirect | prod | 1 | static review |
| openvpn_server | push_dns_server | other | 1 | static review |
| rsyslog_base | ssldir_override | override | 1 | hand reading (27) |
| rsyslog_client | ssldir_override | options | 1 | hand reading (27) |
| rsyslog_server | active_days | custom | 1 | static review |
| rsyslog_server | retention_days | custom | 1 | static review |
| ssl_base | group | owners | 1 | hand reading (27) |
| ssl_base | owner | owners | 1 | hand reading (27) |
| backup_rsnapshot | backdir | other | undeterminable | hand reading (27), static review |
| backup_rsnapshot | basedir | other | undeterminable | hand reading (27), static review |
| backup_rsnapshot | hour | other | undeterminable | hand reading (27) |
| backup_rsnapshot | minute | other | undeterminable | hand reading (27) |
| backup_rsnapshot | ndays | other | undeterminable | hand reading (27), static review |
| backup_rsnapshot | prefix | other | undeterminable | hand reading (27), static review |
| backup_rsnapshot | user | other | undeterminable | hand reading (27), static review |
| sftp_only | ip_whitelist | open | undeterminable | hand reading (27), static review |
| sftp_only | password_authentication | open | undeterminable | hand reading (27), static review |
| sync | bwlimit_mbitps | other | undeterminable | ruling 3 |
| sync | hostlist | other | undeterminable | hand reading (27), static review |
| sync | localuser | other | undeterminable | hand reading (27) |
| user_base | ignorekey | ecryptfs | undeterminable | static review |
| user_sudoer | mykey | base | undeterminable | static review |
| user_sudoer | ignorekey | ecryptfs | undeterminable | static review |
| user_sudoer | myppwrapped | ecryptfs | undeterminable | static review |
| user_sysmon | myemail | base | undeterminable | hand reading (27) |
| user_sysmon | mygrouplist | base | undeterminable | hand reading (27) |
| user_sysmon | myname | base | undeterminable | hand reading (27) |

## Appendix: the table (generated by `review_coverage.py table`)

| class | verdict | items | gaps | where they go |
|---|---|---:|---:|---|
| backup | PASS | 11 | 0 | - |
| backup_rsnapshot | FAIL | 11 | 5 | param other basedir -> ruling 4 queue; param other prefix -> ruling 4 queue; param other backdir -> ruling 4 queue; param other ndays -> ruling 4 queue; param other user -> ruling 4 queue |
| backup_rsnapshot_pre | PASS | 0 | 0 | - |
| caching_nameserver | FAIL | 5 | 1 | branch manifests/caching_nameserver.pp:51-51 -> HQ |
| dns_client | PASS | 2 | 0 | - |
| docker_container | PASS | 13 | 0 | - |
| extra_packages_el | PASS | 0 | 0 | - |
| filesystem_apt | FAIL | 7 | 1 | branch manifests/filesystem_apt.pp:123-126 -> HQ |
| filesystem_base | PASS | 4 | 0 | - |
| filesystem_base_desktop | PASS | 3 | 0 | - |
| filesystem_lib64 | PASS | 0 | 0 | - |
| filesystem_sec | PASS | 6 | 0 | - |
| filesystem_yum | PASS | 0 | 0 | - |
| firewall | PASS | 0 | 0 | - |
| firewall_addon_caching_nameserver | PASS | 1 | 0 | - |
| firewall_addon_hosting | PASS | 0 | 0 | - |
| firewall_addon_openvpn_server | PASS | 2 | 0 | - |
| firewall_addon_web | PASS | 0 | 0 | - |
| firewall_addon_xrdp | PASS | 0 | 0 | - |
| firewall_ipv6_drop | PASS | 0 | 0 | - |
| firewall_ipv6_drop_policy | PASS | 0 | 0 | - |
| firewall_ipv6_drop_policy_desktop | PASS | 0 | 0 | - |
| firewall_secure | PASS | 5 | 0 | - |
| firewall_secure_extra | FAIL | 14 | 1 | param base acl -> ruling 4 queue |
| gnome_lock_screen | PASS | 4 | 0 | - |
| hashman_base | PASS | 0 | 0 | - |
| hashman_web | PASS | 0 | 0 | - |
| hello_world_flask | PASS | 5 | 0 | - |
| hello_world_flask_common | PASS | 0 | 0 | - |
| letsencrypt_base | PASS | 7 | 0 | - |
| letsencrypt_certificate | PASS | 0 | 0 | - |
| linux_policies_common | PASS | 0 | 0 | - |
| linux_policies_user | PASS | 2 | 0 | - |
| mariadb_server | FAIL | 7 | 1 | branch manifests/mariadb_server.pp:69-71 -> HQ |
| mount_shares_desktop | PASS | 4 | 0 | - |
| mysql_db | PASS | 5 | 0 | - |
| mysql_server | PASS | 6 | 0 | - |
| network_dhcp | PASS | 1 | 0 | - |
| network_static | PASS | 3 | 0 | - |
| network_vpn | FAIL | 7 | 1 | param clientdns openvpn_client_dns -> ruling 4 queue |
| nginx_base | FAIL | 5 | 2 | param custom my_configs -> ruling 4 queue; param custom ad_hoc_configs -> ruling 4 queue |
| nginx_default_removal | PASS | 0 | 0 | - |
| nginx_frontend | FAIL | 20 | 10 | branch manifests/nginx_frontend.pp:87-93 -> HQ; param prod proxy_read_timeout -> ruling 4 queue; param prod proxy_connect_timeout -> ruling 4 queue; param prod proxy_send_timeout -> ruling 4 queue; param prod proxy_locations_adhoc_config -> ruling 4 queue; param prod domain_backend_set_headers -> ruling 4 queue; param prod base_ssl_protocols_prefix -> ruling 4 queue; param prod www_fix_redirect -> ruling 4 queue; param prod domain_backend_pass_suffix -> ruling 4 queue; param prod proxy_locations_others_config -> ruling 4 queue |
| nginx_frontend_domain | FAIL | 21 | 10 | param prod proxy_read_timeout -> ruling 4 queue; param prod proxy_connect_timeout -> ruling 4 queue; param prod proxy_send_timeout -> ruling 4 queue; param prod proxy_locations_adhoc_config -> ruling 4 queue; param prod domain_backend_set_headers -> ruling 4 queue; param prod www_fix_redirect -> ruling 4 queue; param prod domain_backend_pass_suffix -> ruling 4 queue; param prod security_headers -> ruling 4 queue; param prod x_frame_options_value -> ruling 4 queue; param prod proxy_locations_others_config -> ruling 4 queue |
| nginx_frontend_mail | PASS | 4 | 0 | - |
| nginx_static | PASS | 2 | 0 | - |
| nginx_static_domain | PASS | 11 | 0 | - |
| node_base | FAIL | 12 | 4 | branch manifests/node_base.pp:135-148 -> HQ; param base ssh_acl -> ruling 4 queue; param prod ssh_strict -> ruling 4 queue; param prod run_puppet_on_boot -> ruling 4 queue |
| node_base_desktop | PASS | 3 | 0 | - |
| node_base_domain_desktop | PASS | 0 | 0 | - |
| openvpn_domain | PASS | 7 | 0 | - |
| openvpn_nm_connection | PASS | 4 | 0 | - |
| openvpn_server | FAIL | 14 | 1 | param other push_dns_server -> ruling 4 queue |
| openvpn_set_vpn_passwd_file | PASS | 2 | 0 | - |
| packages_base | PASS | 10 | 0 | - |
| postfix_smtp_base | PASS | 8 | 0 | - |
| postfix_smtp_node | PASS | 2 | 0 | - |
| puppet_backup | PASS | 0 | 0 | - |
| puppet_boot_run | PASS | 0 | 0 | - |
| puppet_commush | PASS | 0 | 0 | - |
| puppet_reports_cleanup | PASS | 0 | 0 | - |
| rsyslog_apparmor_exception | PASS | 1 | 0 | - |
| rsyslog_base | PASS | 2 | 0 | - |
| rsyslog_client | PASS | 13 | 0 | - |
| rsyslog_server | FAIL | 8 | 2 | param custom active_days -> ruling 4 queue; param custom retention_days -> ruling 4 queue |
| sftp_only | FAIL | 5 | 2 | param open ip_whitelist -> ruling 4 queue; param open password_authentication -> ruling 4 queue |
| ssh_secure | PASS | 4 | 0 | - |
| ssl_base | PASS | 8 | 0 | - |
| ssl_nginx | PASS | 1 | 0 | - |
| ssl_nginx_domain | PASS | 2 | 0 | - |
| ssl_postfix | PASS | 3 | 0 | - |
| sync | FAIL | 12 | 1 | param other hostlist -> ruling 4 queue |
| sysmon_backup | PASS | 0 | 0 | - |
| sysmon_base | FAIL | 3 | 1 | branch manifests/sysmon_base.pp:13-15 -> HQ |
| sysmon_fs_health | PASS | 3 | 0 | - |
| sysmon_integrity_master | PASS | 1 | 0 | - |
| sysmon_integrity_node | PASS | 1 | 0 | - |
| sysmon_mysqldump_health | PASS | 3 | 0 | - |
| sysmon_puppet_cert_status | PASS | 0 | 0 | - |
| user | PASS | 10 | 0 | - |
| user_base | FAIL | 15 | 1 | param ecryptfs ignorekey -> ruling 4 queue |
| user_desktop | PASS | 8 | 0 | - |
| user_desktop_sudoer | PASS | 8 | 0 | - |
| user_kde_lock_screen | PASS | 3 | 0 | - |
| user_kde_lock_screen_common | PASS | 0 | 0 | - |
| user_lock | PASS | 0 | 0 | - |
| user_samba | PASS | 2 | 0 | - |
| user_sudoer | FAIL | 13 | 3 | param base mykey -> ruling 4 queue; param ecryptfs ignorekey -> ruling 4 queue; param ecryptfs myppwrapped -> ruling 4 queue |
| user_sysmon | PASS | 4 | 0 | - |
| users_sudoers | PASS | 2 | 0 | - |

90 sets; 73 PASS; gaps: 6 to HQ, 41 to ruling 4 queue
