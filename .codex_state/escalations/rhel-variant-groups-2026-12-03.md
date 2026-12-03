# Which classes need their own RHEL variant (HQ 2026-12-03 ruling 6) — the list

**Status: the first group queues after the parameter-table corrections (ruling 4).** Read from the baseline manifests
and templates; nothing was run. The classes are Table B of escalations/os-branch-sweep-2026-12-02.md: no OS branch of
their own, but their RedHat catalog differs through a dependency.

**The rule (ruling 6):** a class needs its own RHEL variant only where its own resources use something the
dependency's RedHat arm changes (a path, user, service or package name). Where it only includes the dependency, the
dependency's set carries it and the class's row cites that set.

## First group: their own resources use a name the RedHat arm changes (variants queue after item 4)
| class | its own resource | what the dependency's RedHat arm changes |
|---|---|---|
| postfix_smtp_base | `$key_filename = "/etc/ssl/private/${smtp_sslprefix}..."` (manifests/postfix_smtp_base.pp:57-61), handed to main.cf | ssl_base (through ssl_postfix) installs the key under `/etc/pki/tls/private` on RedHat (ssl_base.pp:59-68) |
| nginx_frontend_mail | `$ssl_key_path = "/etc/ssl/private/${frontend_sslprefix}..."` (manifests/nginx_frontend_mail.pp:35-39), the mailhosts' ssl_key | the same key directory (through ssl_nginx_domain) |
| mysql_server | `/etc/mysql/ssl`, `/etc/mysql/mysql.conf.d/zz-infra-populi.cnf`, `/etc/apparmor.d/local/usr.sbin.mysqld`, `Package['mysql-server']` (manifests/mysql_server.pp:16-104) | puppetlabs-mysql's RedHat defaults (its config and include directories, its log file) |
| sysmon_puppet_cert_status | `require => Exec['apt_update']` (manifests/sysmon_puppet_cert_status.pp:8) | the apt class, which declares that exec, is not declared on RedHat; its RedHat compile already fails (the canary) |

The first two would install the key where the dependency does not put it: on RedHat each points its service at
`/etc/ssl/private/...` while ssl_base writes `/etc/pki/tls/private/...`. That is a lead for the variant's check, not
observed.

## Second group: they only include the dependency; their row cites the dependency's set
| class | what it uses | the set that carries the RedHat arm |
|---|---|---|
| hashman_web | its own files use `${localdir}/ssl/hashman-key.pem` and its own paths; the key directory comes only through `class { 'infra_populi::nginx_frontend': ... }` | nginx_frontend (and ssl_nginx) |
| rsyslog_server | its own files use `/etc/rsyslog.d/tls/...` (the same on both families) and root-owned files; the syslog user and group come only through `include infra_populi::rsyslog_base` | rsyslog_base (and rsyslog_client's rhel variant) |
| network_vpn | no resource of its own: class declarations only | caching_nameserver, openvpn_server |
| node_base_desktop, node_base_domain_desktop | `service { 'puppet': }` (the same name on both), otherwise class declarations | the node_base closure's sets |

## A dependency that is a Forge module (HQ 2026-12-03 (2) ruling 2)
No variant of their own; their rows cite the Forge module, and the citation holds only if the module's metadata on the
master declares RedHat 9. Read on the master (environments/production/modules/*/metadata.json, 2026-12-03):
| class | module on the master | its operatingsystem_support for RedHat | result |
|---|---|---|---|
| letsencrypt_base | puppet-letsencrypt 13.4.0 | RedHat 8, 9, 10 | holds: the row cites the module |
| dns_client | saz-resolv_conf 8.0.1 | RedHat, with no release list (no entry names any release) | does not name RedHat 9, so read conservatively: **dns_client gets a RHEL variant** (queued with the first group). If HQ counts a release-less entry as declaring every release, the row cites the module instead |

## openvpn_server: second group (read on the master)
puppet-openvpn 12.0.0's family data (data/family/RedHat.yaml and Debian.yaml) gives both families the same
`server_service_name` (`openvpn-server`) and `server_directory` (`/etc/openvpn/server`). The class's own resources use
`Service['openvpn-server@infra_populi']` and its own `/etc/openvpn/keys`, which the RedHat arm does not change. What
the arm does change (the group `nobody` for `nogroup`, the PAM plugin path, no openvpn-auth-ldap) the class leaves to
the module: it passes `user => 'nobody'` and `pam => true`, not a group or a plugin path. So its row cites the module,
whose metadata declares RedHat 8 and 9. Noted, outside the rule: the class's own `service { 'networking': }` and
ifupdown/bridge-utils packages are Debian's; the class has no RedHat production use to show (ubuntu-only set).

## The first group, as it stands
postfix_smtp_base, nginx_frontend_mail, mysql_server, sysmon_puppet_cert_status, and dns_client (above). Their
variants queue after the ruling 4 corrections.
