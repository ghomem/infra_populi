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

## For HQ: a dependency that is a Forge module, with no set to carry it
The rule's second branch assumes the dependency has a set. Two classes' RedHat difference comes only from a Forge
module, which has none:
- **dns_client:** `class { 'resolv_conf': }` only (the module adds Package[resolvconf] on Debian).
- **letsencrypt_base:** its own resources use names the module's RedHat arm does not change (`/etc/letsencrypt/live`,
  the plugin package with `provider => apt` on Debian-only names); the module adds EPEL on RedHat.
Options: (a) the class's row cites the module and its RedHat arm, with no variant; (b) treat the module as the class's
own dependency and give the class a variant. Recommended: (a) for both, since neither class's own resources use a name
the module's arm changes.

## Not yet decided: openvpn_server
Its own resources notify `Service['openvpn-server@infra_populi']` and use `/etc/openvpn/keys`. Whether the openvpn
module's RedHat arm changes that service name or path must be read from the module on the master (the lab is down: the
laptop is on battery). It goes in the first group if the module names them differently on RedHat.
