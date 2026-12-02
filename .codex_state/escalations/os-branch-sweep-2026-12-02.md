# OS-branch sweep of the 90 sets (HQ 2026-12-02 rulings on the canary stop, ruling 3) — for HQ

**Status: for HQ.** This was a static sweep; it ran nothing in the lab. No set beyond node_base has been changed. The
corrections below wait for HQ.

## How it was made
- **The tool:** `.codex_state/tools/os_branches.py table --catalogs <debian> <redhat>`. The table is regenerated from
  the files; nothing in it is hand-entered.
- **A branch:** an `if`/`elsif`/`else`/`unless` chain, a `case` or a selector whose condition reads an OS fact.
  - The facts: `$facts['os'][...]`, the legacy `$::osfamily` / `$::operatingsystem*` / `$::lsbdist*`, and a local
    variable set from one.
  - Where it looks: the class's baseline manifest and the ERB/EPP templates it uses, at the baseline's line numbers
    (the lines the sets' rows and checks cite).
  - Branches that only the current code has are listed as *local change*.
- **"Taken on":** evaluated from each lab kind's OS facts in nodes.yml (family, name, release, codename). The 26.04
  kinds are included, so the table also shows which arms 26.04 takes.
- **Coverage, mechanically:**

  | status | meaning |
  |---|---|
  | exercised | a check runs on a kind that takes the arm, and its row's `from` or its own `derived_from` cites the arm's lines |
  | named by an open row | an `uncovered` row cites the arm and names its platform |
  | taken on no lab node kind | no kind's facts take the arm |
  | NOT COVERED | none of the above |

  A broad accepted-gap row does not count. That is how node_base.pp:125-126 passed the earlier reviews.
- **Regression check:** the tool finds node_base's gap from the files. Against the set before round 1 (ddba6b43),
  125-127 is NOT COVERED; after (fa5f29e8) it is exercised (test_os_branches).
- **The catalogs:** the 2026-12-01 compile-only outputs of all 90 classes, Debian and RedHat facts on the lab master
  (the canary's post-change set).

## Totals
- 18 classes have OS branches of their own (manifest or templates), with 49 arms:
  - 37 exercised;
  - 8 NOT COVERED;
  - 2 local change;
  - 2 taken on no lab node kind.
- 72 classes have none. In 15 of them the Debian and RedHat catalogs still differ; that branch is in a class or module
  they use (table B).

## The 8 arms NOT COVERED, each read by hand

| class | arm (baseline lines) | taken on | my reading |
|---|---|---|---|
| nginx_static_domain | `case os.family: 'RedHat'` (63-67): the key directory /etc/pki/tls/private | rhel9 | **A gap, like node_base's.** The set has no rhel variant and no row for the RedHat branch. rhel9 is active, so the lab can test it. |
| nginx_static_domain | `default` (67-71): /etc/ssl/private | the Ubuntu kinds | **Exercised in effect, not cited.** The base checks serve HTTPS with the deployed key (served-certificate-is-the-bundle, https-name-verifies), which nginx reads from this directory. No row cites 63-71. |
| nginx_frontend | `default` (93-98) | the Ubuntu kinds | **Exercised in effect, not cited.** https-proxies-to-the-backend serves HTTPS with the key in /etc/ssl/private. The RedHat row cites 87-99, but its check runs on rhel9. |
| nginx_frontend_domain | `default` (278-283) | the Ubuntu kinds | **Exercised in effect, not cited.** The same as nginx_frontend. |
| ssl_base | `default` (62-67) | the Ubuntu kinds | **Exercised in effect, not cited.** the-key-is-private-and-matches-the-certificate probes /etc/ssl/private/<prefix>.key, but its derived_from cites 77-78 and 85-92. |
| mariadb_server | `else` of `major_release == '18.04'` (72-75): client package libmariadb3, "needed for ed25519 auth client side" | every kind | **Exercised in effect, not cited.** the-users-log-in-with-their-grants and another-host-logs-in-over-tls log in as ed25519 users with that client. No row cites 64-75. |
| sysmon_base | `case $os_family: 'Debian'` (7-10): `$packagename = monitoring-plugins-standard` | the Ubuntu kinds | **Nothing to observe.** `$packagename` is assigned on lines 9 and 12 and used nowhere in the class. The RedHat arm is the same dead assignment; its row mentions it. |
| filesystem_apt | `else` of `major_release == '24.04'` (123-126): openscap package libopenscap8 ("20.04 and 22.04"), inside `elsif ($relevant_updates_method == 2)` | rhel9 and the 26.04 kinds | **Not taken on any active kind the class runs on.** filesystem_apt is Debian-only (node_base gives RedHat filesystem_yum). **26.04 takes it**, and libopenscap8 is not in 26.04 (the plan, section 1). So with relevant_updates_method 2, 26.04 is expected to fail at the package. This is a 26.04 item, not a 24.04 gap. |

## Local-change and untaken arms
- **caching_nameserver.pp:50 (selector):** the IPv4-only named defaults by family, local change #9. Its RedHat arm (51)
  and default (52) are covered by #9's row and its after-checks (rules/local_changes.md), not by this sweep.
- **mariadb_server `major_release == '18.04'`** (69-71): no lab kind takes it (18.04 only).
- **sysmon_base `default`** (13-15): neither family; empty.

## Table A: every arm (generated)
See the appendix below. It is os_branches.py's output as of the commit that adds this file.

## Table B: no branch of their own, but the families' catalogs differ
Generated; the source of the difference was read by hand.

| class | where the difference comes from | the class's own set |
|---|---|---|
| ssl_nginx, ssl_nginx_domain, ssl_postfix, postfix_smtp_base (through ssl_postfix), nginx_frontend_mail (ssl_nginx_domain), hashman_web (ssl_nginx, nginx_frontend) | ssl_base's key-directory case (the key file's path) | ssl_nginx, ssl_nginx_domain and ssl_postfix run a rhel variant; postfix_smtp_base, nginx_frontend_mail and hashman_web do not |
| rsyslog_client, rsyslog_server | rsyslog_base's RedHat branch (the syslog user and group) | rsyslog_client runs a rhel variant; rsyslog_server does not |
| letsencrypt_base | the module (EPEL repositories on RedHat) | runs on puppetserver only |
| mysql_server | puppetlabs-mysql's per-family defaults (paths, log file) | ubuntu only |
| openvpn_server, network_vpn | the openvpn module (/etc/default/openvpn and openvpn-auth-ldap on Debian); for network_vpn also caching_nameserver's family branch (named's config path) | ubuntu only |
| dns_client | the resolv_conf module (Package[resolvconf] on Debian) | ubuntu only |
| node_base_desktop, node_base_domain_desktop | the node_base closure (apt vs dnf, chrony, sshd drop-ins) | desktop kinds only |
| sysmon_puppet_cert_status | its RedHat compile fails (Exec[apt_update] is not declared there), as at the canary | ubuntu only |

Whether a class must test a dependency's RedHat branch in its own set is the open question here. node_base's case
was its own branch. These are not.

## Outside this sweep (stated, not swept)
- **OS detection at run time inside shipped scripts:** files/sysmon/check_os_version.sh,
  files/sysmon/check_package_count.sh, files/user_kde_lock_screen/configure_lock_screen.sh and
  templates/apt/apt-check-updates-v2.sh.erb. sysmon_base's set has RedHat rows for the first two.
- **Conditions on package-version facts:** ssh_secure's `ssh_server_version_release` (local change #8).

## Decisions for HQ
1. **nginx_static_domain's RedHat arm.** Correct it as node_base was corrected: a rhel variant on rhel9, with a check
   that HTTPS serves with the key read from /etc/pki/tls/private, as on Ubuntu. Recommended.
2. **The five arms exercised in effect but not cited:** nginx_static_domain, nginx_frontend and nginx_frontend_domain
   (default), ssl_base (default), mariadb_server (else).
   - (a) Add the arm's lines to the existing row's `from`, so the tool and the reviewer see the coverage. Each changed
     set then needs a reviewer pass. Recommended.
   - (b) Accept them as they are, recorded in the approval report.
3. **sysmon_base's dead assignment:** record it, with no set change, as an upstream oddity for the Phase 5 backlog.
4. **Table B:** whether a class whose RedHat behaviour comes only from a dependency needs its own rhel variant
   (postfix_smtp_base, nginx_frontend_mail, hashman_web, rsyslog_server have none), or whether the dependency's set
   covers it.
5. **filesystem_apt on 26.04:** it goes into the 26.04 compile and behaviour results as expected-to-differ, not into
   the 24.04 sets.

## Appendix: os_branches.py table (generated 2026-12-02T15:48:53Z from a3ff2bac)

| class | branch (baseline lines) | arm | taken on | coverage | catalogs |
|---|---|---|---|---|---|
| caching_nameserver | manifests/caching_nameserver.pp:7 if | `if ( $facts['os']['family'] == 'RedHat' )` (7-14) | rhel9 | exercised: check on-redhat-bind-runs-with-the-options-as-named-conf (rhel run on rhel9); check on-redhat-the-node-gets-recursive-answers-from-127-0-0-1 (rhel run on rhel9) | Debian only 1, RedHat only 1 |
| caching_nameserver | manifests/caching_nameserver.pp:7 if | `else` (15-21) | dc, gnome, gnome2604, kubuntu, kubuntu2604, puppetserver, puppetserver2604, ubuntu, ubuntu2, ubuntu2604 | exercised: check named-runs-with-a-valid-configuration (base run on ubuntu) | Debian only 1, RedHat only 1 |
| caching_nameserver | manifests/caching_nameserver.pp:50 selector inside 49-61: if !$global_ipv6 | `$facts['os']['family'] ? 'RedHat'` (51-51) | rhel9 | local change (current code; its row in rules/local_changes.md) | Debian only 1, RedHat only 1 |
| caching_nameserver | manifests/caching_nameserver.pp:50 selector inside 49-61: if !$global_ipv6 | `$facts['os']['family'] ? default` (52-52) | dc, gnome, gnome2604, kubuntu, kubuntu2604, puppetserver, puppetserver2604, ubuntu, ubuntu2, ubuntu2604 | local change (current code; its row in rules/local_changes.md) | Debian only 1, RedHat only 1 |
| filesystem_apt | manifests/filesystem_apt.pp:120 if inside 115-157: elsif ($relevant_updates_method == 2) | `if $major_release == '24.04'` (120-122) | dc, gnome, kubuntu, puppetserver, ubuntu, ubuntu2 | exercised: check helper-scripts-installed (base run on ubuntu); check surface-list-and-daily-job (base run on ubuntu); check the-high-job-leaves-medium-updates-out (base run on ubuntu); check the-daily-job-lists-relevant-updates (base run on ubuntu); check the-job-s-list-is-installed-by-the-relevant-updates-script (base run on ubuntu); check the-relevant-updates-on-the-list-get-installed (base run on ubuntu); check method-0-installs-no-relevant-updates-script (method0 run on ubuntu); check no-kernel-and-a-custom-surface-list (custom run on ubuntu); check the-no-kernel-job-lists-no-kernel-package (nokernel run on ubuntu) | Debian only 1, RedHat only 1 |
| filesystem_apt | manifests/filesystem_apt.pp:120 if inside 115-157: elsif ($relevant_updates_method == 2) | `else` (123-126) | gnome2604, kubuntu2604, puppetserver2604, rhel9, ubuntu2604 | NOT COVERED | Debian only 1, RedHat only 1 |
| filesystem_base | manifests/filesystem_base.pp:34 case | `case $facts['os']['family']: 'RedHat'` (34-41) | rhel9 | exercised: check on-redhat-the-messages-file-is-managed (rhel run on rhel9) | Debian only 1, RedHat only 1 |
| filesystem_base | manifests/filesystem_base.pp:34 case | `case $facts['os']['family']: default` (41-47) | dc, gnome, gnome2604, kubuntu, kubuntu2604, puppetserver, puppetserver2604, ubuntu, ubuntu2, ubuntu2604 | exercised: check mypython-runs-python-3 (base run on ubuntu); check the-next-agent-run-restores-the-syslog-mode (base run on ubuntu) | Debian only 1, RedHat only 1 |
| filesystem_sec | manifests/filesystem_sec.pp:8 if inside 7-13: if $restricted_group == '' | `if $os_family == 'RedHat'` (8-10) | rhel9 | exercised: check on-redhat-the-commands-belong-to-wheel (rhel run on rhel9) | same |
| filesystem_sec | manifests/filesystem_sec.pp:8 if inside 7-13: if $restricted_group == '' | `else` (10-12) | dc, gnome, gnome2604, kubuntu, kubuntu2604, puppetserver, puppetserver2604, ubuntu, ubuntu2, ubuntu2604 | exercised: check restricted-commands-belong-to-the-sudo-group (base run on ubuntu) | same |
| hello_world_flask | templates/hello_world_flask/hello-world-flask.service.erb:7 if | `if @facts['os']['family'] == 'RedHat'` (7-8) | rhel9 | exercised: check on-redhat-the-unit-starts-gunicorn-directly (rhel run on rhel9); check on-redhat-the-app-serves-the-welcome-message (rhel run on rhel9) | same |
| hello_world_flask | templates/hello_world_flask/hello-world-flask.service.erb:7 if | `else` (9-10) | dc, gnome, gnome2604, kubuntu, kubuntu2604, puppetserver, puppetserver2604, ubuntu, ubuntu2, ubuntu2604 | exercised: check service-running-and-enabled (base run on ubuntu); check unit-runs-gunicorn-in-the-app-dir (base run on ubuntu); check not-served-on-another-address (base run on ubuntu) | same |
| mariadb_server | manifests/mariadb_server.pp:69 if | `if $major_release == '18.04'` (69-71) | none | taken on no lab node kind | Debian only 6, RedHat only 2 |
| mariadb_server | manifests/mariadb_server.pp:69 if | `else` (72-75) | dc, gnome, gnome2604, kubuntu, kubuntu2604, puppetserver, puppetserver2604, rhel9, ubuntu, ubuntu2, ubuntu2604 | NOT COVERED | Debian only 6, RedHat only 2 |
| nginx_base | manifests/nginx_base.pp:101 if | `if ( $facts['os']['name'] == 'Ubuntu' )` (101-106) | dc, gnome, gnome2604, kubuntu, kubuntu2604, puppetserver, puppetserver2604, ubuntu, ubuntu2, ubuntu2604 | exercised: check nginx-config-valid (base run on ubuntu); check a-dynamic-module-is-loaded-once-and-nginx-runs (base run on ubuntu); check with-stream-enabled-the-stream-block-logs-nothing (stream run on ubuntu) | same |
| nginx_base | manifests/nginx_base.pp:101 if | `else` (106-110) | rhel9 | exercised: check on-redhat-nginx-comes-from-the-distribution (rhel run on rhel9); check on-redhat-nginx-runs-valid-with-modules-enabled-once (rhel run on rhel9); check on-redhat-workers-tokens-and-log-formats (rhel run on rhel9); check on-redhat-dh-group-2048-bits-not-world-readable (rhel run on rhel9); check on-redhat-the-server-header-names-no-version (rhel run on rhel9) | same |
| nginx_frontend | manifests/nginx_frontend.pp:87 case | `case $::facts['os']['family']: 'RedHat'` (87-93) | rhel9 | exercised: check on-redhat-the-key-is-read-from-pki-tls-private (rhel run on rhel9) | Debian only 1, RedHat only 1 |
| nginx_frontend | manifests/nginx_frontend.pp:87 case | `case $::facts['os']['family']: default` (93-98) | dc, gnome, gnome2604, kubuntu, kubuntu2604, puppetserver, puppetserver2604, ubuntu, ubuntu2, ubuntu2604 | NOT COVERED | Debian only 1, RedHat only 1 |
| nginx_frontend_domain | manifests/nginx_frontend_domain.pp:272 case | `case $::facts['os']['family']: 'RedHat'` (272-278) | rhel9 | exercised: check on-redhat-the-key-is-read-from-pki-tls-private (rhel run on rhel9) | Debian only 1, RedHat only 1 |
| nginx_frontend_domain | manifests/nginx_frontend_domain.pp:272 case | `case $::facts['os']['family']: default` (278-283) | dc, gnome, gnome2604, kubuntu, kubuntu2604, puppetserver, puppetserver2604, ubuntu, ubuntu2, ubuntu2604 | NOT COVERED | Debian only 1, RedHat only 1 |
| nginx_static_domain | manifests/nginx_static_domain.pp:63 case | `case $::facts['os']['family']: 'RedHat'` (63-67) | rhel9 | NOT COVERED | Debian only 1, RedHat only 1 |
| nginx_static_domain | manifests/nginx_static_domain.pp:63 case | `case $::facts['os']['family']: default` (67-71) | dc, gnome, gnome2604, kubuntu, kubuntu2604, puppetserver, puppetserver2604, ubuntu, ubuntu2, ubuntu2604 | NOT COVERED | Debian only 1, RedHat only 1 |
| node_base | manifests/node_base.pp:61 if | `if $os_family == 'RedHat'` (61-76) | rhel9 | exercised: check on-redhat-firewalld-masked-chrony-and-the-yum-scripts (rhel run on rhel9) | Debian only 33, RedHat only 24 |
| node_base | manifests/node_base.pp:110 if | `if $os_family == 'RedHat'` (110-112) | rhel9 | exercised: check on-redhat-firewalld-masked-chrony-and-the-yum-scripts (rhel run on rhel9) | Debian only 33, RedHat only 24 |
| node_base | manifests/node_base.pp:110 if | `else` (112-120) | dc, gnome, gnome2604, kubuntu, kubuntu2604, puppetserver, puppetserver2604, ubuntu, ubuntu2, ubuntu2604 | exercised: check the-base-components-are-all-applied (base run on ubuntu); check the-apt-scripts-are-in-server-mode (base run on ubuntu) | Debian only 33, RedHat only 24 |
| node_base | manifests/node_base.pp:125 if | `if $os_family == 'RedHat'` (125-127) | rhel9 | exercised: check on-redhat-the-tools-are-restricted-to-the-rhel-group (rhel run on rhel9) | Debian only 33, RedHat only 24 |
| node_base | manifests/node_base.pp:125 if | `else` (127-129) | dc, gnome, gnome2604, kubuntu, kubuntu2604, puppetserver, puppetserver2604, ubuntu, ubuntu2, ubuntu2604 | exercised: check the-tools-are-restricted-to-the-hiera-group (base run on ubuntu) | Debian only 33, RedHat only 24 |
| node_base | manifests/node_base.pp:135 if | `if $facts['os']['family'] == 'RedHat'` (135-148) | rhel9 | exercised: check on-redhat-firewalld-masked-chrony-and-the-yum-scripts (rhel run on rhel9) | Debian only 33, RedHat only 24 |
| node_base | manifests/node_base.pp:135 if | `else` (148-161) | dc, gnome, gnome2604, kubuntu, kubuntu2604, puppetserver, puppetserver2604, ubuntu, ubuntu2, ubuntu2604 | exercised: check ntp-keeps-the-time (base run on ubuntu) | Debian only 33, RedHat only 24 |
| packages_base | manifests/packages_base.pp:12 if | `if $os_family == 'RedHat'` (12-18) | rhel9 | exercised: check on-redhat-the-package-list-and-dnf-automatic-absent (rhel run on rhel9) | Debian only 17, RedHat only 7 |
| packages_base | manifests/packages_base.pp:12 if | `else` (18-20) | dc, gnome, gnome2604, kubuntu, kubuntu2604, puppetserver, puppetserver2604, ubuntu, ubuntu2, ubuntu2604 | exercised: check package-lists-refresh-on-every-agent-run (base run on ubuntu) | Debian only 17, RedHat only 7 |
| packages_base | manifests/packages_base.pp:24 if | `if $os_family == 'Debian'` (24-28) | dc, gnome, gnome2604, kubuntu, kubuntu2604, puppetserver, puppetserver2604, ubuntu, ubuntu2, ubuntu2604 | exercised: check the-package-list-is-installed (base run on ubuntu); check the-tools-work (base run on ubuntu) | Debian only 17, RedHat only 7 |
| packages_base | manifests/packages_base.pp:24 if | `elsif $os_family == 'RedHat'` (28-33) | rhel9 | exercised: check on-redhat-the-package-list-and-dnf-automatic-absent (rhel run on rhel9) | Debian only 17, RedHat only 7 |
| packages_base | manifests/packages_base.pp:54 if inside 53-59: if $unattended_upgrades | `if $os_family == 'Debian'` (54-56) | dc, gnome, gnome2604, kubuntu, kubuntu2604, puppetserver, puppetserver2604, ubuntu, ubuntu2, ubuntu2604 | exercised: check unattended-upgrades-installed-when-asked (unattended run on ubuntu) | Debian only 17, RedHat only 7 |
| packages_base | manifests/packages_base.pp:54 if inside 53-59: if $unattended_upgrades | `elsif $os_family == 'RedHat'` (56-58) | rhel9 | exercised: check on-redhat-dnf-automatic-installed-when-asked (rhel-unattended run on rhel9); check on-redhat-the-package-list-and-dnf-automatic-absent (rhel run on rhel9) | Debian only 17, RedHat only 7 |
| packages_base | manifests/packages_base.pp:60 if inside 59-65: else | `if $os_family == 'Debian'` (60-62) | dc, gnome, gnome2604, kubuntu, kubuntu2604, puppetserver, puppetserver2604, ubuntu, ubuntu2, ubuntu2604 | exercised: check supervisor-cloud-init-and-unattended-upgrades-are-removed (base run on ubuntu) | Debian only 17, RedHat only 7 |
| packages_base | manifests/packages_base.pp:60 if inside 59-65: else | `elsif $os_family == 'RedHat'` (62-64) | rhel9 | exercised: check on-redhat-the-package-list-and-dnf-automatic-absent (rhel run on rhel9) | Debian only 17, RedHat only 7 |
| postfix_smtp_node | manifests/postfix_smtp_node.pp:24 case | `case $::osfamily: 'RedHat'` (24-28) | rhel9 | exercised: check on-redhat-sasl-plain-and-the-ca-bundle (rhel run on rhel9) | same |
| postfix_smtp_node | manifests/postfix_smtp_node.pp:24 case | `case $::osfamily: default` (28-32) | dc, gnome, gnome2604, kubuntu, kubuntu2604, puppetserver, puppetserver2604, ubuntu, ubuntu2, ubuntu2604 | exercised: check effective-relay-config (base run on ubuntu); check postfix-config-sane (base run on ubuntu); check postfix-running-and-enabled (base run on ubuntu); check sasl-plain-module-installed (base run on ubuntu) | same |
| rsyslog_base | manifests/rsyslog_base.pp:16 if | `if $facts['os']['family'] == 'RedHat'` (16-28) | rhel9 | exercised: check on-redhat-a-syslog-account-with-ids-0-exists (rhel run on rhel9); on an agent without the aio_agent_version fact (the pre-AIO packages), the copies come fro; check on-redhat-a-syslog-account-with-ids-0-exists (rhel run on rhel9) | Debian only 0, RedHat only 2 |
| ssh_secure | manifests/ssh_secure.pp:15 case | `case $::osfamily: 'RedHat'` (15-19) | rhel9 | exercised: check on-redhat-the-service-and-the-admin-group (rhel run on rhel9) | Debian only 1, RedHat only 7 |
| ssh_secure | manifests/ssh_secure.pp:15 case | `case $::osfamily: default` (19-23) | dc, gnome, gnome2604, kubuntu, kubuntu2604, puppetserver, puppetserver2604, ubuntu, ubuntu2, ubuntu2604 | exercised: check allow-groups (base run on ubuntu) | Debian only 1, RedHat only 7 |
| ssl_base | manifests/ssl_base.pp:57 case | `case $facts['os']['family']: 'RedHat'` (57-62) | rhel9 | exercised: check on-redhat-the-key-is-in-pki-tls-private (rhel run on rhel9) | Debian only 1, RedHat only 1 |
| ssl_base | manifests/ssl_base.pp:57 case | `case $facts['os']['family']: default` (62-67) | dc, gnome, gnome2604, kubuntu, kubuntu2604, puppetserver, puppetserver2604, ubuntu, ubuntu2, ubuntu2604 | NOT COVERED | Debian only 1, RedHat only 1 |
| sysmon_base | manifests/sysmon_base.pp:7 case | `case $os_family: 'Debian'` (7-10) | dc, gnome, gnome2604, kubuntu, kubuntu2604, puppetserver, puppetserver2604, ubuntu, ubuntu2, ubuntu2604 | NOT COVERED | same |
| sysmon_base | manifests/sysmon_base.pp:7 case | `case $os_family: 'RedHat'` (10-13) | rhel9 | exercised: check on-redhat-the-checks-are-installed (rhel run on rhel9); check on-redhat-the-os-version-check-reads-os-release (rhel run on rhel9) | same |
| sysmon_base | manifests/sysmon_base.pp:7 case | `case $os_family: default` (13-15) | none | taken on no lab node kind | same |
| user_sudoer | manifests/user_sudoer.pp:8 if | `if $facts['os']['family'] == 'RedHat'` (8-10) | rhel9 | exercised: check on-redhat-member-of-wheel-and-sudo-grants-all (rhel run on rhel9) | same |
| user_sudoer | manifests/user_sudoer.pp:8 if | `else` (10-12) | dc, gnome, gnome2604, kubuntu, kubuntu2604, puppetserver, puppetserver2604, ubuntu, ubuntu2, ubuntu2604 | exercised: check member-of-sudo (base run on ubuntu); check sudo-grants-all (base run on ubuntu); check the-user-becomes-root-with-sudo (base run on ubuntu); check forwarded-the-group-list-home-and-shell (forwarded run on ubuntu); check forwarded-the-group-list-home-and-shell (forwarded run on ubuntu) | same |

8 NOT COVERED, 37 exercised, 2 local change, 2 taken on no lab node kind

No OS branch of their own, but the Debian and RedHat catalogs differ (the branch is in a class or module they use):

| class | Debian only | RedHat only | the set's runs |
|---|---|---|---|
| dns_client | Package[resolvconf] | – | base on ubuntu, empty on ubuntu |
| hashman_web | File[/etc/ssl/private/star.example.com.key] | File[/etc/pki/tls/private/star.example.com.key] | base on puppetserver |
| letsencrypt_base | – | Epel::Rpm_gpg_key[EPEL-9], Exec[import-EPEL-9], File[/etc/pki/rpm-gpg/RPM-GPG-KEY-EPEL-9], Yumrepo[epel-debuginfo], Yumrepo[epel-source], Yumrepo[epel-testing-debuginfo] (+3) | base on puppetserver, hetzner on puppetserver, hetzner-dns on puppetserver |
| mysql_server | Exec[datadir-managed_dir-chmod], Exec[datadir-managed_dir-mkdir], File[/etc/mysql/conf.d], File[/etc/mysql], File[/var/log/mysql/error.log], File[datadir-managed_dir] | File[/var/log/mariadb/mariadb.log] | base on ubuntu |
| network_vpn | Concat::Fragment[openvpn.default.header], Concat[/etc/default/openvpn], Concat_file[/etc/default/openvpn], Concat_fragment[/etc/default/openvpn_header], Concat_fragment[openvpn.default.header], File[/etc/bind/named.conf.options] (+1) | File[/etc/named.conf] | base on ubuntu, clientdns on ubuntu |
| nginx_frontend_mail | File[/etc/ssl/private/p8test-key.pem] | File[/etc/pki/tls/private/p8test-key.pem] | base on ubuntu |
| node_base_desktop | Apt::Setting[conf-update-stamp], Exec[apt_update], File[/etc/apt/apt.conf.d/15update-stamp], File[/etc/apt/auth.conf], File[apt.conf.d], File[auth.conf.d] (+13) | Concat::Fragment[sshd_config_file 50-redhat], Concat[/etc/ssh/sshd_config.d/50-redhat.conf], Concat_file[/etc/ssh/sshd_config.d/50-redhat.conf], Concat_fragment[sshd_config_file 50-redhat], Exec[dnf-makecache], Exec[enable-codeready-builder-repo] (+11) | base on gnome |
| node_base_domain_desktop | Apt::Setting[conf-update-stamp], Exec[apt_update], File[/etc/apt/apt.conf.d/15update-stamp], File[/etc/apt/auth.conf], File[/etc/ntpsec/ntp.conf], File[apt.conf.d] (+15) | Concat::Fragment[sshd_config_file 50-redhat], Concat[/etc/ssh/sshd_config.d/50-redhat.conf], Concat_file[/etc/ssh/sshd_config.d/50-redhat.conf], Concat_fragment[sshd_config_file 50-redhat], Exec[dnf-makecache], Exec[enable-codeready-builder-repo] (+12) | base on ubuntu |
| openvpn_server | Concat::Fragment[openvpn.default.header], Concat[/etc/default/openvpn], Concat_file[/etc/default/openvpn], Concat_fragment[/etc/default/openvpn_header], Concat_fragment[openvpn.default.header], Package[openvpn-auth-ldap] | – | base on ubuntu, other on ubuntu, nocomp on ubuntu |
| postfix_smtp_base | File[/etc/ssl/private/p8test.key] | File[/etc/pki/tls/private/p8test.key] | base on ubuntu |
| rsyslog_client | – | Group[syslog], User[syslog] | base on ubuntu, options on ubuntu, failover on ubuntu, rhel on rhel9 |
| rsyslog_server | – | Group[syslog], User[syslog] | base on ubuntu, custom on ubuntu |
| ssl_nginx | File[/etc/ssl/private/p8test.key] | File[/etc/pki/tls/private/p8test.key] | base on ubuntu, rhel on rhel9 |
| ssl_nginx_domain | File[/etc/ssl/private/p8test.key] | File[/etc/pki/tls/private/p8test.key] | base on ubuntu, letsencrypt on ubuntu, rhel on rhel9 |
| ssl_postfix | File[/etc/ssl/private/p8test.key] | File[/etc/pki/tls/private/p8test.key] | base on ubuntu, rhel on rhel9, letsencrypt on ubuntu |

No OS branch in their own manifest or templates (72): backup, backup_rsnapshot, backup_rsnapshot_pre, dns_client, docker_container, extra_packages_el, filesystem_base_desktop, filesystem_lib64, filesystem_yum, firewall, firewall_addon_caching_nameserver, firewall_addon_hosting, firewall_addon_openvpn_server, firewall_addon_web, firewall_addon_xrdp, firewall_ipv6_drop, firewall_ipv6_drop_policy, firewall_ipv6_drop_policy_desktop, firewall_secure, firewall_secure_extra, gnome_lock_screen, hashman_base, hashman_web, hello_world_flask_common, letsencrypt_base, letsencrypt_certificate, linux_policies_common, linux_policies_user, mount_shares_desktop, mysql_db, mysql_server, network_dhcp, network_static, network_vpn, nginx_default_removal, nginx_frontend_mail, nginx_static, node_base_desktop, node_base_domain_desktop, openvpn_domain, openvpn_nm_connection, openvpn_server, openvpn_set_vpn_passwd_file, postfix_smtp_base, puppet_backup, puppet_boot_run, puppet_commush, puppet_reports_cleanup, rsyslog_apparmor_exception, rsyslog_client, rsyslog_server, sftp_only, ssl_nginx, ssl_nginx_domain, ssl_postfix, sync, sysmon_backup, sysmon_fs_health, sysmon_integrity_master, sysmon_integrity_node, sysmon_mysqldump_health, sysmon_puppet_cert_status, user, user_base, user_desktop, user_desktop_sudoer, user_kde_lock_screen, user_kde_lock_screen_common, user_lock, user_samba, user_sysmon, users_sudoers
